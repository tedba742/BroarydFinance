"""
US Housing Starts — leading indicator for economic cycles.

Sources (FRED CSV, no API key):
  - HOUST   : Housing Starts (monthly, thousands, seasonally adjusted)
  - HOUST1F : Single-Family Housing Starts (monthly, thousands)
  - PERMIT  : Building Permits (monthly, thousands, seasonally adjusted)

Housing starts lead GDP by ~9 months. Single-family starts are the
cleanest signal — multi-family is lumpy and permit-driven.
Starts-to-permits ratio > 1 means builders are confident; < 1 = cautious.
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def _parse_fred_csv(text: str) -> list[tuple[str, float]]:
    """Parse FRED CSV into list of (date, value) tuples."""
    rows = []
    for line in text.strip().split("\n")[1:]:
        parts = line.split(",")
        if len(parts) == 2 and parts[1].strip() not in (".", ""):
            try:
                rows.append((parts[0].strip(), float(parts[1].strip())))
            except ValueError:
                continue
    return rows


def _yoy(rows: list[tuple[str, float]], offset: int = 12) -> float | None:
    """Year-over-year percentage change for monthly data."""
    if len(rows) > offset and rows[-offset][1]:
        return round((rows[-1][1] - rows[-offset][1]) / rows[-offset][1] * 100, 1)
    return None


def _mom(rows: list[tuple[str, float]]) -> float | None:
    """Month-over-month percentage change."""
    if len(rows) >= 2 and rows[-2][1]:
        return round((rows[-1][1] - rows[-2][1]) / rows[-2][1] * 100, 1)
    return None


async def _fetch_fred(series: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    """Fetch a single FRED CSV series."""
    try:
        r = await client.get(f"{FRED_BASE}{series}", timeout=15.0)
        if r.status_code != 200:
            return []
        return _parse_fred_csv(r.text)
    except Exception:
        return []


def _signal_housing(yoy: float | None) -> str:
    """Classify housing starts signal based on YoY change.

    Thresholds:
      > 15%  = BOOM
      > 5%   = EXPANSION
      > -5%  = STABLE
      > -15% = SLOWING
      else   = CONTRACTION
    """
    if yoy is None:
        return "UNKNOWN"
    if yoy > 15:
        return "BOOM"
    if yoy > 5:
        return "EXPANSION"
    if yoy > -5:
        return "STABLE"
    if yoy > -15:
        return "SLOWING"
    return "CONTRACTION"


def _describe_signal(signal: str, yoy: float | None, value: float | None) -> str:
    """Human-readable description of housing starts signal."""
    val_str = f"{value:.0f}K" if value is not None else "N/A"
    yoy_str = f"{yoy:+.1f}%" if yoy is not None else "N/A"

    descriptions = {
        "BOOM": (
            f"Housing starts at {val_str} ({yoy_str} YoY). "
            f"Booming construction — strong economic confidence, "
            f"but watch for overbuilding risk."
        ),
        "EXPANSION": (
            f"Housing starts at {val_str} ({yoy_str} YoY). "
            f"Healthy growth in new construction — positive leading signal."
        ),
        "STABLE": (
            f"Housing starts at {val_str} ({yoy_str} YoY). "
            f"Flat to modest change — housing market in equilibrium."
        ),
        "SLOWING": (
            f"Housing starts at {val_str} ({yoy_str} YoY). "
            f"Construction pulling back — watch for broader slowdown in 6-9 months."
        ),
        "CONTRACTION": (
            f"Housing starts at {val_str} ({yoy_str} YoY). "
            f"Sharp decline in new construction — recession warning signal."
        ),
        "UNKNOWN": "Housing starts data unavailable.",
    }
    return descriptions.get(signal, "Housing starts data unavailable.")


async def get_housing_starts() -> dict:
    """Fetch US housing starts, single-family starts, and permits from FRED."""
    if "housing" in _cache:
        return _cache["housing"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        try:
            starts_rows, sf_rows, permit_rows = await asyncio.gather(
                _fetch_fred("HOUST", c),
                _fetch_fred("HOUST1F", c),
                _fetch_fred("PERMIT", c),
            )
        except Exception:
            return {"error": "Could not fetch housing starts data."}

    # --- Total Housing Starts ---
    starts_val = starts_rows[-1][1] if starts_rows else None
    starts_yoy = _yoy(starts_rows)
    starts_mom = _mom(starts_rows)
    starts_signal = _signal_housing(starts_yoy)

    # --- Single-Family Starts ---
    sf_val = sf_rows[-1][1] if sf_rows else None
    sf_yoy = _yoy(sf_rows)
    sf_signal = _signal_housing(sf_yoy)

    # --- Permits (for ratio calculation) ---
    permit_val = permit_rows[-1][1] if permit_rows else None

    # --- Starts-to-Permits Ratio ---
    # > 1 = builders confident (starting more than permitted recently)
    # < 1 = builders cautious (permits outpacing starts)
    starts_to_permits = None
    if starts_val and permit_val and permit_val > 0:
        starts_to_permits = round(starts_val / permit_val, 2)

    result = {
        "housing_starts": {
            "value": starts_val,
            "yoy_pct": starts_yoy,
            "mom_pct": starts_mom,
            "signal": starts_signal,
            "description": _describe_signal(starts_signal, starts_yoy, starts_val),
            "history": [{"date": d, "value": v} for d, v in starts_rows[-60:]],
        },
        "single_family": {
            "value": sf_val,
            "yoy_pct": sf_yoy,
            "signal": sf_signal,
            "description": (
                f"Single-family starts at {sf_val:.0f}K ({sf_yoy:+.1f}% YoY). "
                f"Cleanest housing cycle signal — less noise than multi-family."
                if sf_val is not None and sf_yoy is not None
                else "Single-family data unavailable."
            ),
            "history": [{"date": d, "value": v} for d, v in sf_rows[-60:]],
        },
        "starts_to_permits_ratio": starts_to_permits,
        "description": (
            f"Total housing starts {starts_val:.0f}K, single-family {sf_val:.0f}K. "
            f"Starts/permits ratio: {starts_to_permits:.2f} "
            f"({'builders confident' if starts_to_permits and starts_to_permits > 1 else 'builders cautious'})."
            if starts_val is not None and sf_val is not None and starts_to_permits is not None
            else "Housing data partially unavailable."
        ),
    }
    _cache["housing"] = result
    return result
