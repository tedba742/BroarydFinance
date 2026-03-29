"""
Labor Market — Unemployment rate and initial jobless claims.
FRED series: UNRATE (monthly), ICSA (weekly).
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


async def _fetch_fred(series: str) -> list[tuple[str, float]]:
    async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
        r = await c.get(f"{FRED_BASE}{series}")
        if r.status_code != 200:
            return []
        return _parse_fred_csv(r.text)


async def get_labor() -> dict:
    """Get unemployment rate and initial jobless claims."""
    if "labor" in _cache:
        return _cache["labor"]

    try:
        unrate_rows, claims_rows = await asyncio.gather(
            _fetch_fred("UNRATE"),
            _fetch_fred("ICSA"),
        )
    except Exception:
        return {
            "unemployment": {"value": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch unemployment data."},
            "jobless_claims": {"value": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch claims data."},
        }

    # --- Unemployment Rate ---
    ur_val = unrate_rows[-1][1] if unrate_rows else None
    ur_1y = unrate_rows[-13][1] if len(unrate_rows) >= 13 else None
    ur_change = round(ur_val - ur_1y, 1) if ur_val is not None and ur_1y is not None else None

    if ur_val is not None:
        if ur_val > 7:
            ur_signal, ur_desc = "RECESSION", f"Unemployment at {ur_val}%. Severe labor market distress."
        elif ur_val > 5.5:
            ur_signal, ur_desc = "WEAK", f"Unemployment at {ur_val}%. Labor market softening — recessionary risk."
        elif ur_val > 4.5:
            ur_signal, ur_desc = "NORMAL", f"Unemployment at {ur_val}%. Near historical average."
        elif ur_val > 3.5:
            ur_signal, ur_desc = "STRONG", f"Unemployment at {ur_val}%. Tight labor market — wage pressure likely."
        else:
            ur_signal, ur_desc = "VERY_TIGHT", f"Unemployment at {ur_val}%. Extremely tight — historically rare."
        if ur_change is not None:
            ur_desc += f" Change from 1Y ago: {ur_change:+.1f}pp."
    else:
        ur_signal, ur_desc = "UNKNOWN", "Insufficient unemployment data."

    ur_hist = [{"date": d, "value": v} for d, v in unrate_rows[-120:]]

    # --- Initial Jobless Claims (weekly) ---
    claims_val = claims_rows[-1][1] if claims_rows else None
    # 4-week moving average
    claims_4w = round(sum(r[1] for r in claims_rows[-4:]) / 4) if len(claims_rows) >= 4 else claims_val
    claims_1y = claims_rows[-52][1] if len(claims_rows) >= 52 else None
    claims_yoy = round((claims_val - claims_1y) / claims_1y * 100, 1) if claims_val and claims_1y else None

    if claims_4w is not None:
        claims_k = round(claims_4w / 1000)
        if claims_4w > 400_000:
            cl_signal, cl_desc = "RECESSION", f"Initial claims 4W avg at {claims_k}K. Layoffs surging — recessionary."
        elif claims_4w > 300_000:
            cl_signal, cl_desc = "RISING", f"Initial claims 4W avg at {claims_k}K. Rising layoffs — labor market cooling."
        elif claims_4w > 225_000:
            cl_signal, cl_desc = "NORMAL", f"Initial claims 4W avg at {claims_k}K. Healthy labor market churn."
        else:
            cl_signal, cl_desc = "LOW", f"Initial claims 4W avg at {claims_k}K. Very low layoffs — strong hiring."
        if claims_yoy is not None:
            cl_desc += f" YoY: {claims_yoy:+.1f}%."
    else:
        cl_signal, cl_desc = "UNKNOWN", "Insufficient claims data."

    # Downsample weekly claims to ~120 points (~2.3 years)
    cl_hist_raw = claims_rows[-120:] if len(claims_rows) > 120 else claims_rows
    cl_hist = [{"date": d, "value": round(v / 1000, 1)} for d, v in cl_hist_raw]

    result = {
        "unemployment": {
            "value": ur_val,
            "change_1y": ur_change,
            "signal": ur_signal,
            "description": ur_desc,
            "history": ur_hist,
        },
        "jobless_claims": {
            "value": round(claims_val / 1000, 1) if claims_val else None,
            "four_week_avg": round(claims_4w / 1000, 1) if claims_4w else None,
            "yoy_pct": claims_yoy,
            "signal": cl_signal,
            "description": cl_desc,
            "history": cl_hist,
        },
    }
    _cache["labor"] = result
    return result
