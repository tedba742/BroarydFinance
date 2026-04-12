"""
Munger Quality Spread — Moody's BAA minus AAA corporate bond spread.

"Invert, always invert." When the spread is tight, investors are complacent —
buying junk at barely any premium over quality. When it widens, fear is real
and the market is pricing in defaults.

FRED: BAA (Moody's Seasoned Baa Corporate Bond Yield)
FRED: AAA (Moody's Seasoned Aaa Corporate Bond Yield)
Both are daily, no API key required.
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}


async def _fetch_fred(series_id: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        r = await client.get(url, timeout=15.0)
        if r.status_code != 200:
            return []
        rows = []
        for line in r.text.strip().split("\n")[1:]:
            parts = line.split(",")
            if len(parts) == 2 and parts[1].strip() not in (".", ""):
                try:
                    rows.append((parts[0].strip(), float(parts[1].strip())))
                except ValueError:
                    continue
        return rows
    except Exception:
        return []


def _compute_spread(
    baa_rows: list[tuple[str, float]], aaa_rows: list[tuple[str, float]]
) -> list[tuple[str, float]]:
    """Align by date and compute BAA - AAA spread."""
    aaa_map = dict(aaa_rows)
    spread = []
    for date, baa_val in baa_rows:
        aaa_val = aaa_map.get(date)
        if aaa_val is not None:
            spread.append((date, round(baa_val - aaa_val, 3)))
    return spread


async def get_quality_spread() -> dict:
    """Munger Quality Spread: BAA-AAA corporate bond spread with history and signal."""
    if "qs" in _cache:
        return _cache["qs"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        baa_rows, aaa_rows = await asyncio.gather(
            _fetch_fred("BAA", c),
            _fetch_fred("AAA", c),
        )

    if not baa_rows or not aaa_rows:
        return {
            "spread": None, "baa_yield": None, "aaa_yield": None,
            "signal": "UNKNOWN",
            "description": "Could not fetch Moody's yield data.",
            "change_1m": None, "change_3m": None, "change_1y": None,
            "mean_10y": None, "percentile": None,
            "history": [],
        }

    spread_rows = _compute_spread(baa_rows, aaa_rows)
    if not spread_rows:
        return {
            "spread": None, "baa_yield": None, "aaa_yield": None,
            "signal": "UNKNOWN",
            "description": "Could not align BAA/AAA series.",
            "change_1m": None, "change_3m": None, "change_1y": None,
            "mean_10y": None, "percentile": None,
            "history": [],
        }

    current_spread = spread_rows[-1][1]
    baa_yield = baa_rows[-1][1]
    aaa_yield = aaa_rows[-1][1]

    # Changes (daily data: ~22 trading days/month)
    change_1m = round(current_spread - spread_rows[-22][1], 3) if len(spread_rows) > 22 else None
    change_3m = round(current_spread - spread_rows[-66][1], 3) if len(spread_rows) > 66 else None
    change_1y = round(current_spread - spread_rows[-252][1], 3) if len(spread_rows) > 252 else None

    # 10-year mean for context (~2520 trading days)
    lookback_10y = spread_rows[-2520:] if len(spread_rows) > 2520 else spread_rows
    vals_10y = [v for _, v in lookback_10y]
    mean_10y = round(sum(vals_10y) / len(vals_10y), 3) if vals_10y else None

    # Percentile within 10-year range
    if vals_10y:
        below = sum(1 for v in vals_10y if v <= current_spread)
        percentile = round(below / len(vals_10y) * 100, 0)
    else:
        percentile = None

    # History for chart (last 5 years, downsample to ~weekly for perf)
    hist_raw = spread_rows[-1260:] if len(spread_rows) > 1260 else spread_rows
    step = max(1, len(hist_raw) // 260)  # ~260 points
    history = [{"date": d, "value": v} for d, v in hist_raw[::step]]
    if hist_raw[-1][0] != history[-1]["date"]:
        history.append({"date": hist_raw[-1][0], "value": hist_raw[-1][1]})

    # Signal thresholds (based on historical distributions)
    # Median ~0.9%, tight <0.7%, wide >1.3%, stress >2.0%
    if current_spread > 2.5:
        signal = "CRISIS"
        desc = (f"Quality spread at {current_spread:.2f}% — crisis levels. "
                f"Market pricing significant default risk. Munger: this is when you find bargains.")
    elif current_spread > 1.5:
        signal = "FEAR"
        desc = (f"Quality spread at {current_spread:.2f}% — elevated fear. "
                f"Investors demanding large premium for credit risk.")
    elif current_spread > 1.0:
        signal = "CAUTIOUS"
        desc = (f"Quality spread at {current_spread:.2f}% — moderate risk aversion. "
                f"10Y mean: {mean_10y}%.")
    elif current_spread > 0.7:
        signal = "COMPLACENT"
        desc = (f"Quality spread at {current_spread:.2f}% — narrow. "
                f"Investors buying junk at thin premiums. Munger would be wary.")
    else:
        signal = "EUPHORIA"
        desc = (f"Quality spread at {current_spread:.2f}% — extremely tight. "
                f"Maximum complacency — markets see no risk. Historically precedes trouble.")

    result = {
        "spread": current_spread,
        "baa_yield": round(baa_yield, 3),
        "aaa_yield": round(aaa_yield, 3),
        "signal": signal,
        "description": desc,
        "change_1m": change_1m,
        "change_3m": change_3m,
        "change_1y": change_1y,
        "mean_10y": mean_10y,
        "percentile": percentile,
        "history": history,
    }
    _cache["qs"] = result
    return result
