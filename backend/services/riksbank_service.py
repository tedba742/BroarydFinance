"""
Riksbank SWEA API — government bond yields.
Free, no API key. Rate limited to ~1 req/sec.

On startup, loads cached data from disk (instant), then refreshes from API in background.
All API endpoints serve from cache (TTL 4h). Only one fetch runs at a time.
"""
import asyncio
import json
import logging
from datetime import date, timedelta
from pathlib import Path

import httpx
from cachetools import TTLCache

from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=256, ttl=settings.cache_ttl_fundamentals)
_fetch_lock = asyncio.Lock()          # Only one Riksbank batch at a time
_fetch_event = asyncio.Event()        # Signals when initial data is ready

BASE = "https://api.riksbank.se/swea/v1"
DISK_CACHE_PATH = Path(__file__).parent.parent / ".cache" / "riksbank.json"

SERIES_MAP = {
    "US_3M":  ("EUDP3MUSD",  "US", "3M"),
    "US_6M":  ("EUDP6MUSD",  "US", "6M"),
    "US_5Y":  ("USGVB5Y",    "US", "5Y"),
    "US_10Y": ("USGVB10Y",   "US", "10Y"),
    "DE_5Y":  ("DEGVB5Y",    "DE", "5Y"),
    "DE_10Y": ("DEGVB10Y",   "DE", "10Y"),
    "FR_5Y":  ("FRGVB5Y",    "FR", "5Y"),
    "FR_10Y": ("FRGVB10Y",   "FR", "10Y"),
    "NL_5Y":  ("NLGVB5Y",    "NL", "5Y"),
    "NL_10Y": ("NLGVB10Y",   "NL", "10Y"),
    "GB_5Y":  ("GBGVB5Y",    "UK", "5Y"),
    "GB_10Y": ("GBGVB10Y",   "UK", "10Y"),
    "JP_5Y":  ("JPGVB5Y",    "JP", "5Y"),
    "JP_10Y": ("JPGVB10Y",   "JP", "10Y"),
    "NO_10Y": ("NOGVB10Y",   "NO", "10Y"),
    "DK_10Y": ("DKGVB10Y",   "DK", "10Y"),
    "FI_10Y": ("FIGVB10Y",   "FI", "10Y"),
    "SE_2Y":  ("SEGVB2YC",   "SE", "2Y"),
    "SE_5Y":  ("SEGVB5YC",   "SE", "5Y"),
    "SE_7Y":  ("SEGVB7YC",   "SE", "7Y"),
    "SE_10Y": ("SEGVB10YC",  "SE", "10Y"),
}

DISPLAY_SERIES = [
    "US_3M", "US_5Y", "US_10Y",
    "DE_10Y", "FR_10Y", "NL_10Y", "GB_10Y", "JP_10Y",
    "NO_10Y", "DK_10Y", "FI_10Y", "SE_10Y",
]


# ── Disk cache ──────────────────────────────────────────────

def _load_disk_cache() -> bool:
    """Load cached data from disk into memory. Returns True if loaded."""
    if not DISK_CACHE_PATH.exists():
        return False
    try:
        raw = json.loads(DISK_CACHE_PATH.read_text())
        count = 0
        for key, value in raw.items():
            _cache[key] = value
            count += 1
        logger.info("Loaded %d entries from disk cache", count)
        return count > 0
    except Exception as e:
        logger.warning("Failed to load disk cache: %s", e)
        return False


def _save_disk_cache() -> None:
    """Persist current memory cache to disk."""
    try:
        DISK_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {k: _cache[k] for k in _cache}
        DISK_CACHE_PATH.write_text(json.dumps(data))
        logger.info("Saved %d entries to disk cache", len(data))
    except Exception as e:
        logger.warning("Failed to save disk cache: %s", e)


# ── API fetching ────────────────────────────────────────────

async def _get(url: str, client: httpx.AsyncClient) -> httpx.Response | None:
    """Single GET with basic retry on 429."""
    for attempt in range(4):
        try:
            r = await client.get(url, timeout=12.0)
            if r.status_code == 429:
                msg = r.text
                wait = 4.0
                try:
                    wait = float(msg.split()[-2]) + 1.0
                except Exception:
                    pass
                await asyncio.sleep(wait)
                continue
            return r
        except (httpx.TimeoutException, httpx.ConnectError):
            await asyncio.sleep(2.0)
        except asyncio.CancelledError:
            raise
        except Exception:
            return None
    return None


async def _fetch_latest_single(series_id: str, client: httpx.AsyncClient) -> float | None:
    cache_key = f"latest:{series_id}"
    if cache_key in _cache:
        return _cache[cache_key]
    r = await _get(f"{BASE}/Observations/latest/{series_id}", client)
    if r and r.status_code == 200:
        try:
            val = r.json().get("value")
            if val is not None:
                result = round(float(val), 3)
                _cache[cache_key] = result
                return result
        except Exception:
            pass
    return None


async def _fetch_history_single(series_id: str, client: httpx.AsyncClient, days: int = 380) -> list[dict]:
    cache_key = f"history:{series_id}:{days}"
    if cache_key in _cache:
        return _cache[cache_key]
    from_date = (date.today() - timedelta(days=days)).isoformat()
    to_date = date.today().isoformat()
    r = await _get(f"{BASE}/Observations/{series_id}/{from_date}/{to_date}", client)
    if r and r.status_code == 200:
        try:
            raw = r.json()
            if isinstance(raw, list):
                result = [
                    {"date": pt["date"], "yield": round(float(pt["value"]), 3)}
                    for pt in raw if pt.get("value") is not None
                ]
                _cache[cache_key] = result
                return result
        except Exception:
            pass
    return []


async def _do_fetch_all() -> None:
    """Sequentially fetch all display series. Runs once; results go into cache."""
    async with httpx.AsyncClient() as client:
        for key in DISPLAY_SERIES:
            series_id = SERIES_MAP[key][0]
            if f"latest:{series_id}" not in _cache:
                await asyncio.sleep(1.3)
                await _fetch_latest_single(series_id, client)
            if f"history:{series_id}:380" not in _cache:
                await asyncio.sleep(1.3)
                await _fetch_history_single(series_id, client)
    _save_disk_cache()


async def warm_cache() -> None:
    """
    Called once at startup. Loads disk cache first (instant), then
    refreshes from API in background.
    """
    loaded = _load_disk_cache()
    if loaded:
        # Data available immediately — unblock endpoints
        _fetch_event.set()
        logger.info("Serving from disk cache while refreshing from API...")

    async with _fetch_lock:
        await _do_fetch_all()

    if not loaded:
        _fetch_event.set()


async def fetch_all_bonds() -> dict:
    """
    Returns cached bond data. If not yet fetched, waits for warm_cache() to finish.
    Times out after 90s and returns whatever is cached so far.
    """
    if not _fetch_event.is_set():
        try:
            await asyncio.wait_for(_fetch_event.wait(), timeout=90.0)
        except asyncio.TimeoutError:
            pass  # Return partial data

    results: dict = {}
    for key in DISPLAY_SERIES:
        series_id = SERIES_MAP[key][0]
        results[key] = {
            "current": _cache.get(f"latest:{series_id}"),
            "history": _cache.get(f"history:{series_id}:380", []),
        }
    return results


# _fetch_latest exposed for yield_curve router (with shared client)
fetch_latest = _fetch_latest_single


async def get_current_yield(series_key: str) -> float | None:
    sid = SERIES_MAP.get(series_key, (None,))[0]
    if not sid:
        return None
    cache_key = f"latest:{sid}"
    if cache_key in _cache:
        return _cache[cache_key]
    if not _fetch_event.is_set():
        try:
            await asyncio.wait_for(_fetch_event.wait(), timeout=60.0)
        except asyncio.TimeoutError:
            pass
    return _cache.get(cache_key)
