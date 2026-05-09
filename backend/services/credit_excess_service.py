"""
Credit Excess Monitor — CCC/B/BB spreads and the CCC-BB differential.
Howard Marks: when investors reach for yield into CCC junk at tight spreads,
the credit cycle is near its peak. Wide CCC-BB = fear, tight = greed.
"""
import asyncio
from datetime import datetime, timedelta

import httpx
from cachetools import TTLCache

_cache: TTLCache = TTLCache(maxsize=2, ttl=43200)  # 12h

FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv"

SERIES = {
    "ccc": "BAMLH0A3HYC",
    "b": "BAMLH0A2HYB",
    "bb": "BAMLH0A1HYBB",
    "hy_total": "BAMLH0A0HYM2",
}


async def _fetch_fred(series_id: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    end = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=365 * 5)).strftime("%Y-%m-%d")
    url = f"{FRED_BASE}?id={series_id}&cosd={start}&coed={end}"
    try:
        r = await client.get(url, timeout=15.0)
        if r.status_code != 200:
            return []
        rows = []
        for line in r.text.strip().split("\n")[1:]:
            parts = line.strip().split(",")
            if len(parts) == 2 and parts[1] not in (".", ""):
                try:
                    rows.append((parts[0], float(parts[1])))
                except ValueError:
                    continue
        return rows
    except Exception:
        return []


def _latest(data: list[tuple[str, float]]) -> tuple[str | None, float | None]:
    return data[-1] if data else (None, None)


async def get_credit_excess() -> dict:
    if "data" in _cache:
        return _cache["data"]

    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(*[_fetch_fred(sid, client) for sid in SERIES.values()])

    raw = dict(zip(SERIES.keys(), results))

    ccc_date, ccc_val = _latest(raw["ccc"])
    _, b_val = _latest(raw["b"])
    _, bb_val = _latest(raw["bb"])
    _, hy_val = _latest(raw["hy_total"])

    # CCC-BB differential — the "reach for yield" indicator
    ccc_bb_diff = round(ccc_val - bb_val, 2) if ccc_val is not None and bb_val is not None else None

    # Build historical differential for percentile + chart
    bb_by_date = {d: v for d, v in raw["bb"]}
    diff_history = []
    for d, ccc_v in raw["ccc"]:
        bb_v = bb_by_date.get(d)
        if bb_v is not None:
            diff_history.append({"date": d, "value": round(ccc_v - bb_v, 2)})

    # Percentile
    if ccc_bb_diff is not None and diff_history:
        vals = [h["value"] for h in diff_history]
        below = sum(1 for v in vals if v <= ccc_bb_diff)
        percentile = round(below / len(vals) * 100, 1)
    else:
        percentile = None

    # Signal
    if percentile is not None:
        if percentile < 15:
            signal = "EXTREME_GREED"
        elif percentile < 30:
            signal = "GREEDY"
        elif percentile < 70:
            signal = "NEUTRAL"
        elif percentile < 85:
            signal = "CAUTIOUS"
        else:
            signal = "FEARFUL"
    else:
        signal = "UNKNOWN"

    ccc_history = [{"date": d, "value": v} for d, v in raw["ccc"][-260:]]

    if signal == "EXTREME_GREED":
        desc = "CCC-BB spread extremely tight — investors piling into worst junk. Marks: 'The riskiest thing is the belief that there's no risk.'"
    elif signal == "GREEDY":
        desc = "CCC-BB spread tight — elevated risk appetite, credit window wide open."
    elif signal == "FEARFUL":
        desc = "CCC-BB spread wide — flight to quality within high yield. Marks: 'The best buying comes when asset holders are forced to sell.'"
    elif signal == "CAUTIOUS":
        desc = "CCC-BB spread widening — caution emerging in credit markets."
    else:
        desc = "Credit excess indicators near average levels."

    result = {
        "ccc_spread": round(ccc_val, 2) if ccc_val is not None else None,
        "b_spread": round(b_val, 2) if b_val is not None else None,
        "bb_spread": round(bb_val, 2) if bb_val is not None else None,
        "hy_total_spread": round(hy_val, 2) if hy_val is not None else None,
        "ccc_bb_differential": ccc_bb_diff,
        "percentile": percentile,
        "signal": signal,
        "date": ccc_date,
        "ccc_history": ccc_history,
        "diff_history": diff_history[-260:],
        "description": desc,
    }
    _cache["data"] = result
    return result
