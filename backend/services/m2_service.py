"""
M2 Money Supply — Druckenmiller's #1 indicator.
FRED series M2SL (monthly, seasonally adjusted, in billions).
Liquidity expansion = bull, contraction = bear.
"""
import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=M2SL"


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


async def get_m2() -> dict:
    """Get M2 money supply with YoY growth and history."""
    if "m2" in _cache:
        return _cache["m2"]

    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
            r = await c.get(FRED_URL)
            if r.status_code != 200:
                return {"level_t": None, "yoy_pct": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch M2 data."}
            rows = _parse_fred_csv(r.text)
    except Exception:
        return {"level_t": None, "yoy_pct": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch M2 data."}

    if not rows:
        return {"level_t": None, "yoy_pct": None, "signal": "UNKNOWN", "history": [], "description": "No M2 data available."}

    latest_val = rows[-1][1]
    level_t = round(latest_val / 1000, 2)  # billions to trillions

    # YoY change (12 months ago)
    yoy_pct = None
    if len(rows) >= 13:
        prev = rows[-13][1]
        if prev > 0:
            yoy_pct = round((latest_val - prev) / prev * 100, 1)

    # MoM change
    mom_pct = None
    if len(rows) >= 2:
        prev_m = rows[-2][1]
        if prev_m > 0:
            mom_pct = round((latest_val - prev_m) / prev_m * 100, 2)

    # Signal based on YoY growth
    if yoy_pct is not None:
        if yoy_pct > 10:
            signal = "FLOOD"
            desc = f"M2 surging +{yoy_pct}% YoY. Massive liquidity injection — extremely bullish for risk assets."
        elif yoy_pct > 5:
            signal = "EXPANDING"
            desc = f"M2 growing +{yoy_pct}% YoY. Healthy liquidity expansion — supportive for markets."
        elif yoy_pct > 0:
            signal = "SLOW"
            desc = f"M2 growing +{yoy_pct}% YoY. Modest expansion — neutral."
        elif yoy_pct > -2:
            signal = "FLAT"
            desc = f"M2 at {yoy_pct:+.1f}% YoY. Liquidity stagnant — watch closely."
        else:
            signal = "CONTRACTING"
            desc = f"M2 contracting {yoy_pct}% YoY. Rare and bearish — last seen 2023. Druckenmiller's biggest red flag."
    else:
        signal = "UNKNOWN"
        desc = "Insufficient data."

    # History: downsample to ~120 points (10 years monthly)
    hist_rows = rows[-120:] if len(rows) > 120 else rows
    history = [{"date": d, "value": round(v / 1000, 2)} for d, v in hist_rows]

    result = {
        "level_t": level_t,
        "yoy_pct": yoy_pct,
        "mom_pct": mom_pct,
        "signal": signal,
        "history": history,
        "description": desc,
    }
    _cache["m2"] = result
    return result
