"""
Stooq service — stock and index price data via httpx. No API key required.

Ticker formats:
  US stocks:  msft.us  aapl.us  nvda.us
  EU stocks:  asml.nl  sap.de   shel.uk  nesn.sw
  CA stocks:  ry.to    td.to
  Indices:    ^spx  ^ndq  ^dax  ^ukx  ^cac  ^omxs30  ^tsx
"""
import io
from datetime import date, timedelta

import httpx
import pandas as pd
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=128, ttl=settings.cache_ttl_fundamentals)
_quote_cache: TTLCache = TTLCache(maxsize=128, ttl=settings.cache_ttl_quotes)

STOOQ_BASE = "https://stooq.com/q/d/l/"

INDEX_CONFIG = [
    {"name": "S&P 500",          "ticker": "^spx",    "stooq": "^spx",    "yahoo": "^GSPC",   "region": "US", "currency": "USD"},
    {"name": "NASDAQ 100",       "ticker": "^ndq",    "stooq": "^ndq",    "yahoo": "^IXIC",   "region": "US", "currency": "USD"},
    {"name": "DAX",              "ticker": "^dax",    "stooq": "^dax",    "yahoo": "^GDAXI",  "region": "EU", "currency": "EUR"},
    {"name": "FTSE 100",         "ticker": "^ukx",    "stooq": "^ukx",    "yahoo": "^FTSE",   "region": "EU", "currency": "GBP"},
    {"name": "CAC 40",           "ticker": "^cac",    "stooq": "^cac",    "yahoo": "^FCHI",   "region": "EU", "currency": "EUR"},
    {"name": "OMX Stockholm 30", "ticker": "^omxs30", "stooq": "^omxs30", "yahoo": "^OMX",    "region": "EU", "currency": "SEK"},
    {"name": "TSX Composite",    "ticker": "^tsx",    "stooq": "^tsx",    "yahoo": "^GSPTSE", "region": "CA", "currency": "CAD"},
]

INDEX_PE_ESTIMATES: dict[str, float | None] = {
    "^spx":    24.5,
    "^ndq":    32.0,
    "^dax":    15.2,
    "^ukx":    12.8,
    "^cac":    14.1,
    "^omxs30": 18.0,
    "^tsx":    17.5,
}


async def _fetch_csv(stooq_ticker: str, days: int = 380) -> pd.DataFrame:
    d1 = (date.today() - timedelta(days=days)).strftime("%Y%m%d")
    d2 = date.today().strftime("%Y%m%d")
    url = f"{STOOQ_BASE}?s={stooq_ticker}&d1={d1}&d2={d2}&i=d"
    try:
        async with httpx.AsyncClient(timeout=15.0) as c:
            r = await c.get(url)
            if r.status_code != 200 or r.text.strip().startswith("No data"):
                return pd.DataFrame()
        df = pd.read_csv(io.StringIO(r.text))
        if df.empty or "Date" not in df.columns:
            return pd.DataFrame()
        df["Date"] = pd.to_datetime(df["Date"])
        return df.set_index("Date").sort_index().dropna(subset=["Close"])
    except Exception:
        return pd.DataFrame()


async def get_price_history(stooq_ticker: str, days: int = 380) -> list[dict]:
    cache_key = f"hist:{stooq_ticker}:{days}"
    if cache_key in _cache:
        return _cache[cache_key]
    df = await _fetch_csv(stooq_ticker, days)
    if df.empty:
        return []
    result = [
        {
            "date":   str(ts.date()),
            "open":   float(row["Open"])   if pd.notna(row.get("Open"))   else None,
            "high":   float(row["High"])   if pd.notna(row.get("High"))   else None,
            "low":    float(row["Low"])    if pd.notna(row.get("Low"))    else None,
            "close":  float(row["Close"])  if pd.notna(row.get("Close"))  else None,
            "volume": int(row["Volume"])   if pd.notna(row.get("Volume")) and row.get("Volume") else None,
        }
        for ts, row in df.iterrows()
    ]
    _cache[cache_key] = result
    return result


async def _yahoo_index_data(yahoo_symbol: str, client: httpx.AsyncClient) -> dict:
    """Fetch current price + historical closes from Yahoo Finance chart API."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_symbol}?range=ytd&interval=1d"
    try:
        r = await client.get(url, timeout=10.0)
        if r.status_code != 200:
            return {}
        data = r.json()
        result = data["chart"]["result"][0]
        meta = result["meta"]
        price = meta.get("regularMarketPrice")

        # Extract close prices (filter out None)
        closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        closes = [c for c in closes if c is not None]

        # Previous close = second-to-last actual close in the series
        prev_close = closes[-2] if len(closes) >= 2 else None

        return {
            "price": price,
            "prev_close": prev_close,
            "closes": closes,
        }
    except Exception:
        return {}


def _pct_change(current: float | None, ref: float | None) -> float | None:
    if current is None or ref is None or ref == 0:
        return None
    return round((current - ref) / ref * 100, 2)


def _find_close_n_days_ago(closes: list[float], n: int) -> float | None:
    """Get close price approximately n trading days ago."""
    if len(closes) <= n:
        return closes[0] if closes else None
    return closes[-(n + 1)]


async def get_all_indices() -> list[dict]:
    import asyncio
    from services.yahoo_limiter import HEADERS as _YH
    async with httpx.AsyncClient(headers=_YH) as client:
        raw = await asyncio.gather(*[_yahoo_index_data(cfg["yahoo"], client) for cfg in INDEX_CONFIG])
    results = []
    for cfg, d in zip(INDEX_CONFIG, raw):
        price = d.get("price")
        prev_close = d.get("prev_close")
        closes = d.get("closes", [])

        # YTD = first close of the year
        ytd_ref = closes[0] if closes else None
        # 1W ≈ 5 trading days, 1M ≈ 21 trading days
        week_ref = _find_close_n_days_ago(closes, 5)
        month_ref = _find_close_n_days_ago(closes, 21)

        results.append({
            "name":         cfg["name"],
            "ticker":       cfg["ticker"],
            "region":       cfg["region"],
            "price":        round(price, 2) if price else None,
            "change_pct":   _pct_change(price, prev_close),
            "change_1w":    _pct_change(price, week_ref),
            "change_1m":    _pct_change(price, month_ref),
            "change_ytd":   _pct_change(price, ytd_ref),
            "pe_ratio":     INDEX_PE_ESTIMATES.get(cfg["stooq"]),
            "currency":     cfg["currency"],
        })
    return results


def resolve_stooq_ticker(user_ticker: str) -> str:
    t = user_ticker.lower().strip()
    if "." in t or t.startswith("^"):
        return t
    return f"{t}.us"
