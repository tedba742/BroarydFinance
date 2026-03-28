"""
ECB Statistical Data Warehouse API — no API key required.
Returns SDMX-JSON which requires custom parsing.

Note on SE 10Y: ECB coverage for Sweden is inconsistent; may return empty.
Note on UK 10Y: UK is no longer in the ECB dataset post-Brexit.
"""
import asyncio
from datetime import datetime, timedelta

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=32, ttl=settings.cache_ttl_fundamentals)

ECB_BASE = "https://data-api.ecb.europa.eu/service/data"

# ECB Financial Markets dataset series paths
ECB_SERIES: dict[str, str] = {
    "DE_10Y": "FM/B.DE.EUR.FR.BB.GR10YP.YLD",
    "FR_10Y": "FM/B.FR.EUR.FR.BB.GR10YP.YLD",
    "SE_10Y": "FM/B.SE.SEK.FR.BB.GR10YP.YLD",
}


def _parse_ecb_sdmx(data: dict) -> list[dict]:
    """Parse ECB SDMX-JSON response into list of {date, yield} dicts."""
    try:
        datasets = data.get("dataSets", [])
        if not datasets:
            return []
        structure = data.get("structure", {})
        obs_dims = structure.get("dimensions", {}).get("observation", [])
        if not obs_dims:
            return []

        # Date values are in the first observation dimension
        date_values = obs_dims[0].get("values", [])

        series_dict = datasets[0].get("series", {})
        if not series_dict:
            return []

        # Take first series key
        first_key = next(iter(series_dict))
        observations = series_dict[first_key].get("observations", {})

        result = []
        for idx_str, obs_vals in observations.items():
            idx = int(idx_str)
            if idx >= len(date_values):
                continue
            date_id = date_values[idx].get("id", "")
            val = obs_vals[0] if obs_vals else None
            if val is not None and date_id:
                result.append({"date": date_id, "yield": round(float(val), 3)})

        result.sort(key=lambda x: x["date"])
        return result
    except Exception:
        return []


async def _fetch_ecb_series(series_path: str, last_n: int = 260) -> list[dict]:
    cache_key = f"{series_path}:{last_n}"
    if cache_key in _cache:
        return _cache[cache_key]

    url = f"{ECB_BASE}/{series_path}?format=jsondata&lastNObservations={last_n}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return []
            data = resp.json()
            result = _parse_ecb_sdmx(data)
            if result:
                _cache[cache_key] = result
            return result
    except Exception:
        return []


def get_ecb_series_sync(series_key: str, last_n: int = 260) -> list[dict]:
    """Synchronous wrapper for use in FastAPI sync routes."""
    series_path = ECB_SERIES.get(series_key)
    if not series_path:
        return []
    return asyncio.run(_fetch_ecb_series(series_path, last_n))


def get_ecb_current_yield(series_key: str) -> float | None:
    data = get_ecb_series_sync(series_key)
    if not data:
        return None
    return data[-1]["yield"]


def get_ecb_1y_ago_yield(series_key: str) -> float | None:
    data = get_ecb_series_sync(series_key, last_n=520)
    if not data or len(data) < 2:
        return None
    # Approximately 260 trading days ago
    idx = max(0, len(data) - 261)
    return data[idx]["yield"]
