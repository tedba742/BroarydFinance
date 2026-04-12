"""
Druckenmiller Net Liquidity — Fed Balance Sheet minus TGA minus Reverse Repo.

"It's all about liquidity." The gross Fed balance sheet overstates actual
liquidity in the system. The Treasury General Account (TGA) and overnight
reverse repo (RRP) drain reserves. Net Liquidity = WALCL - WTREGEN - RRPONTSYD
is what actually drives asset prices.

FRED: WALCL  (Fed total assets, weekly, millions)
FRED: WTREGEN (Treasury General Account, weekly, millions)
FRED: RRPONTSYD (Overnight reverse repo, daily, billions)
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


def _align_and_compute(
    walcl: list[tuple[str, float]],
    tga: list[tuple[str, float]],
    rrp: list[tuple[str, float]],
) -> list[tuple[str, float]]:
    """Align three series by date and compute net liquidity.

    WALCL and WTREGEN are in millions. RRPONTSYD is in billions.
    We convert everything to trillions for the output.
    """
    tga_map = dict(tga)
    rrp_map = dict(rrp)

    # For weekly WALCL dates, find the nearest TGA and RRP values
    result = []
    # Build sorted date lists for nearest-date lookup
    tga_dates = sorted(tga_map.keys())
    rrp_dates = sorted(rrp_map.keys())

    def _nearest(target: str, dates: list[str]) -> str | None:
        if not dates:
            return None
        # Binary search approximation — just find closest
        best = dates[0]
        for d in dates:
            if d <= target:
                best = d
            else:
                break
        return best

    for date, walcl_val in walcl:
        tga_date = _nearest(date, tga_dates)
        rrp_date = _nearest(date, rrp_dates)

        tga_val = tga_map.get(tga_date, 0) if tga_date else 0
        rrp_val = rrp_map.get(rrp_date, 0) if rrp_date else 0

        # WALCL: millions, TGA: millions, RRP: billions → convert RRP to millions
        net = walcl_val - tga_val - (rrp_val * 1_000)
        result.append((date, round(net / 1_000_000, 3)))  # → trillions

    return result


async def get_net_liquidity() -> dict:
    """Druckenmiller Net Liquidity: Fed BS - TGA - RRP with history and signal."""
    if "nl" in _cache:
        return _cache["nl"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        walcl_rows, tga_rows, rrp_rows = await asyncio.gather(
            _fetch_fred("WALCL", c),
            _fetch_fred("WTREGEN", c),
            _fetch_fred("RRPONTSYD", c),
        )

    if not walcl_rows:
        return {
            "net_liquidity_t": None, "fed_bs_t": None, "tga_t": None, "rrp_t": None,
            "signal": "UNKNOWN",
            "description": "Could not fetch Fed balance sheet data.",
            "change_1m_t": None, "change_3m_t": None, "change_1y_t": None,
            "peak_t": None, "peak_date": None, "from_peak_pct": None,
            "history": [],
        }

    net_rows = _align_and_compute(walcl_rows, tga_rows, rrp_rows)

    if not net_rows:
        return {
            "net_liquidity_t": None, "fed_bs_t": None, "tga_t": None, "rrp_t": None,
            "signal": "UNKNOWN",
            "description": "Could not compute net liquidity.",
            "change_1m_t": None, "change_3m_t": None, "change_1y_t": None,
            "peak_t": None, "peak_date": None, "from_peak_pct": None,
            "history": [],
        }

    current = net_rows[-1][1]

    # Component values (latest, in trillions)
    fed_bs_t = round(walcl_rows[-1][1] / 1_000_000, 2)
    tga_t = round(tga_rows[-1][1] / 1_000_000, 3) if tga_rows else None
    rrp_t = round(rrp_rows[-1][1] / 1_000, 3) if rrp_rows else None  # billions → trillions

    # Changes (weekly data: ~4 per month)
    change_1m = round(current - net_rows[-4][1], 3) if len(net_rows) > 4 else None
    change_3m = round(current - net_rows[-13][1], 3) if len(net_rows) > 13 else None
    change_1y = round(current - net_rows[-52][1], 3) if len(net_rows) > 52 else None

    # Peak
    peak_date, peak_val = max(net_rows, key=lambda x: x[1])
    from_peak_pct = round((current - peak_val) / peak_val * 100, 1) if peak_val else None

    # History for chart (full history, downsample for perf)
    step = max(1, len(net_rows) // 300)
    history = [{"date": d, "value": v} for d, v in net_rows[::step]]
    if net_rows[-1][0] != history[-1]["date"]:
        history.append({"date": net_rows[-1][0], "value": net_rows[-1][1]})

    # Signal based on direction of change
    # Druckenmiller: rising liquidity = bullish, falling = bearish
    if change_3m is not None and change_1m is not None:
        if change_3m > 0.3 and change_1m > 0:
            signal = "SURGING"
            desc = (f"Net liquidity ${current:.2f}T, up ${change_3m:+.2f}T over 3 months. "
                    f"Liquidity tide rising fast — Druckenmiller's strongest bull signal.")
        elif change_3m > 0:
            signal = "EXPANDING"
            desc = (f"Net liquidity ${current:.2f}T, up ${change_3m:+.2f}T over 3 months. "
                    f"Liquidity improving — supportive for risk assets.")
        elif change_3m > -0.15:
            signal = "FLAT"
            desc = (f"Net liquidity ${current:.2f}T, roughly flat (3M: ${change_3m:+.2f}T). "
                    f"Neither tailwind nor headwind.")
        elif change_3m > -0.5:
            signal = "DRAINING"
            desc = (f"Net liquidity ${current:.2f}T, down ${change_3m:+.2f}T over 3 months. "
                    f"Liquidity contracting — headwind for risk assets.")
        else:
            signal = "PLUNGING"
            desc = (f"Net liquidity ${current:.2f}T, down ${change_3m:+.2f}T over 3 months. "
                    f"Severe liquidity drain — Druckenmiller's strongest bear signal.")
    else:
        signal = "UNKNOWN"
        desc = f"Net liquidity ${current:.2f}T. Insufficient history for trend."

    result = {
        "net_liquidity_t": current,
        "fed_bs_t": fed_bs_t,
        "tga_t": tga_t,
        "rrp_t": rrp_t,
        "signal": signal,
        "description": desc,
        "change_1m_t": change_1m,
        "change_3m_t": change_3m,
        "change_1y_t": change_1y,
        "peak_t": peak_val,
        "peak_date": peak_date,
        "from_peak_pct": from_peak_pct,
        "history": history,
    }
    _cache["nl"] = result
    return result
