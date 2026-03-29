"""
Inflation & Real Yields — CPI, breakeven inflation, and real 10Y yield.
FRED series: CPIAUCSL (monthly CPI), T5YIE (5Y breakeven), DFII10 (real 10Y TIPS yield).
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def _parse_fred_csv(text: str) -> list[tuple[str, float]]:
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
    if len(rows) > offset and rows[-offset][1]:
        return round((rows[-1][1] - rows[-offset][1]) / rows[-offset][1] * 100, 1)
    return None


async def _fetch_fred(series: str) -> list[tuple[str, float]]:
    async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
        r = await c.get(f"{FRED_BASE}{series}")
        if r.status_code != 200:
            return []
        return _parse_fred_csv(r.text)


async def get_inflation() -> dict:
    """Get CPI inflation, breakeven inflation, and real yields."""
    if "inflation" in _cache:
        return _cache["inflation"]

    try:
        cpi_rows, breakeven_rows, real_yield_rows = await asyncio.gather(
            _fetch_fred("CPIAUCSL"),
            _fetch_fred("T5YIE"),
            _fetch_fred("DFII10"),
        )
    except Exception:
        return {
            "cpi": {"value": None, "yoy_pct": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch CPI data."},
            "breakeven_5y": {"value": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch breakeven data."},
            "real_yield_10y": {"value": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch real yield data."},
        }

    # --- CPI ---
    cpi_yoy = _yoy(cpi_rows) if cpi_rows else None
    if cpi_yoy is not None:
        if cpi_yoy > 5:
            cpi_signal, cpi_desc = "HOT", f"CPI at +{cpi_yoy}% YoY. Inflation running hot — Fed under pressure to tighten."
        elif cpi_yoy > 3:
            cpi_signal, cpi_desc = "ELEVATED", f"CPI at +{cpi_yoy}% YoY. Above the 2% target — sticky inflation."
        elif cpi_yoy > 1.5:
            cpi_signal, cpi_desc = "TARGET", f"CPI at +{cpi_yoy}% YoY. Near the Fed's 2% target — goldilocks zone."
        elif cpi_yoy > 0:
            cpi_signal, cpi_desc = "LOW", f"CPI at +{cpi_yoy}% YoY. Low inflation — room for easing."
        else:
            cpi_signal, cpi_desc = "DEFLATION", f"CPI at {cpi_yoy}% YoY. Deflationary — historically rare and dangerous."
    else:
        cpi_signal, cpi_desc = "UNKNOWN", "Insufficient CPI data."

    cpi_latest = cpi_rows[-1][1] if cpi_rows else None
    cpi_hist = [{"date": d, "value": round(v, 1)} for d, v in cpi_rows[-120:]]

    # --- Breakeven Inflation (5Y) ---
    be_val = breakeven_rows[-1][1] if breakeven_rows else None
    if be_val is not None:
        if be_val > 3.0:
            be_signal, be_desc = "HIGH", f"5Y breakeven at {be_val:.2f}%. Market expects elevated inflation."
        elif be_val > 2.0:
            be_signal, be_desc = "ANCHORED", f"5Y breakeven at {be_val:.2f}%. Expectations well-anchored near target."
        elif be_val > 1.0:
            be_signal, be_desc = "LOW", f"5Y breakeven at {be_val:.2f}%. Market expects sub-target inflation."
        else:
            be_signal, be_desc = "DEFLATION_RISK", f"5Y breakeven at {be_val:.2f}%. Market pricing deflationary risk."
    else:
        be_signal, be_desc = "UNKNOWN", "Insufficient breakeven data."

    be_hist = [{"date": d, "value": round(v, 2)} for d, v in breakeven_rows[-120:]]

    # --- Real 10Y Yield (TIPS) ---
    ry_val = real_yield_rows[-1][1] if real_yield_rows else None
    if ry_val is not None:
        if ry_val > 2.0:
            ry_signal, ry_desc = "RESTRICTIVE", f"Real 10Y yield at {ry_val:.2f}%. Tight real conditions — headwind for equities and gold."
        elif ry_val > 0.5:
            ry_signal, ry_desc = "POSITIVE", f"Real 10Y yield at {ry_val:.2f}%. Mildly positive — bonds offer real return."
        elif ry_val > -0.5:
            ry_signal, ry_desc = "NEUTRAL", f"Real 10Y yield at {ry_val:.2f}%. Near zero — financial repression zone."
        else:
            ry_signal, ry_desc = "NEGATIVE", f"Real 10Y yield at {ry_val:.2f}%. Deeply negative — bullish for gold and risk assets."
    else:
        ry_signal, ry_desc = "UNKNOWN", "Insufficient real yield data."

    ry_hist = [{"date": d, "value": round(v, 2)} for d, v in real_yield_rows[-120:]]

    result = {
        "cpi": {
            "value": cpi_latest,
            "yoy_pct": cpi_yoy,
            "signal": cpi_signal,
            "description": cpi_desc,
            "history": cpi_hist,
        },
        "breakeven_5y": {
            "value": round(be_val, 2) if be_val is not None else None,
            "signal": be_signal,
            "description": be_desc,
            "history": be_hist,
        },
        "real_yield_10y": {
            "value": round(ry_val, 2) if ry_val is not None else None,
            "signal": ry_signal,
            "description": ry_desc,
            "history": ry_hist,
        },
    }
    _cache["inflation"] = result
    return result
