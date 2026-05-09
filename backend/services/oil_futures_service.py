"""
Oil Futures Curve — WTI & Brent forward curves via Yahoo Finance.
Contango vs backwardation is a key macro signal: backwardation = tight supply,
contango = ample supply / storage economics.
"""
import asyncio
from datetime import datetime

import httpx
from cachetools import TTLCache

from services.yahoo_limiter import HEADERS as YAHOO_HEADERS

_cache: TTLCache = TTLCache(maxsize=2, ttl=1800)  # 30 min

MONTH_CODES = ["F", "G", "H", "J", "K", "M", "N", "Q", "U", "V", "X", "Z"]
MONTH_NAMES = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def _generate_tickers(base: str, n_months: int = 12) -> list[dict]:
    """Generate futures tickers for the next n_months starting from next month."""
    now = datetime.now()
    start_month = now.month  # current month contract may still be active
    start_year = now.year
    contracts = []
    for i in range(n_months):
        m = (start_month + i) % 12  # 0-indexed
        y = start_year + (start_month + i) // 12
        code = MONTH_CODES[m]
        yy = y % 100
        ticker = f"{base}{code}{yy:02d}.NYM"
        label = f"{MONTH_NAMES[m]} {y}"
        contracts.append({"ticker": ticker, "label": label})
    return contracts


async def _fetch_price(
    ticker: str, client: httpx.AsyncClient, sem: asyncio.Semaphore
) -> float | None:
    async with sem:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        try:
            r = await client.get(url, params={"range": "5d", "interval": "1d"}, timeout=10.0)
            if r.status_code != 200:
                return None
            meta = r.json()["chart"]["result"][0]["meta"]
            return meta["regularMarketPrice"]
        except Exception:
            return None


def _analyze(prices: list[float | None]) -> dict:
    valid = [p for p in prices if p is not None]
    if len(valid) < 2:
        return {"structure": "UNKNOWN", "spread": None, "spread_pct": None}
    front, back = valid[0], valid[-1]
    spread = round(back - front, 2)
    spread_pct = round(spread / front * 100, 2) if front else None
    if spread > 0.5:
        structure = "CONTANGO"
    elif spread < -0.5:
        structure = "BACKWARDATION"
    else:
        structure = "FLAT"
    return {"structure": structure, "spread": spread, "spread_pct": spread_pct}


def _describe(wti_s: str, brent_s: str) -> str:
    parts = []
    if wti_s == "BACKWARDATION":
        parts.append("WTI in backwardation — physical demand exceeds supply, near-term tightness.")
    elif wti_s == "CONTANGO":
        parts.append("WTI in contango — supply comfortable, incentivizing storage.")
    if brent_s == "BACKWARDATION":
        parts.append("Brent in backwardation — global supply tight.")
    elif brent_s == "CONTANGO":
        parts.append("Brent in contango — global supply ample.")
    return " ".join(parts) if parts else "Futures curves are flat — market expects stable prices."


async def get_oil_futures() -> dict:
    if "data" in _cache:
        return _cache["data"]

    wti_tickers = _generate_tickers("CL", 12)
    brent_tickers = _generate_tickers("BZ", 12)

    sem = asyncio.Semaphore(4)
    async with httpx.AsyncClient(headers=YAHOO_HEADERS) as client:
        wti_prices = await asyncio.gather(
            *[_fetch_price(c["ticker"], client, sem) for c in wti_tickers]
        )
        brent_prices = await asyncio.gather(
            *[_fetch_price(c["ticker"], client, sem) for c in brent_tickers]
        )

    def build_curve(tickers, prices):
        return [
            {"label": t["label"], "ticker": t["ticker"],
             "price": round(p, 2) if p is not None else None}
            for t, p in zip(tickers, prices)
        ]

    wti_curve = build_curve(wti_tickers, wti_prices)
    brent_curve = build_curve(brent_tickers, brent_prices)

    wti_analysis = _analyze(list(wti_prices))
    brent_analysis = _analyze(list(brent_prices))

    wti_front = next((p for p in wti_prices if p is not None), None)
    brent_front = next((p for p in brent_prices if p is not None), None)
    wb_spread = round(brent_front - wti_front, 2) if wti_front and brent_front else None

    result = {
        "wti": {
            "contracts": wti_curve,
            "front_price": round(wti_front, 2) if wti_front else None,
            **wti_analysis,
        },
        "brent": {
            "contracts": brent_curve,
            "front_price": round(brent_front, 2) if brent_front else None,
            **brent_analysis,
        },
        "wti_brent_spread": wb_spread,
        "description": _describe(wti_analysis["structure"], brent_analysis["structure"]),
    }
    _cache["data"] = result
    return result
