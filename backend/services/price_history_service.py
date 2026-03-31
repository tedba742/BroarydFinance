"""
Price History Service — Yahoo Finance chart API for historical OHLCV data.

Used for:
  - Backtesting factor model signals
  - Volatility calculation
  - Drawdown analysis
  - Price at time of verdict (for tracking service)

No API key required. Uses same Yahoo Finance chart endpoint as index service.
"""
import logging
import math
from datetime import datetime

import httpx
from cachetools import TTLCache

from config import settings
from services.yahoo_limiter import yahoo_get, HEADERS

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=128, ttl=settings.cache_ttl_quotes)

YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
YAHOO_SEARCH = "https://query1.finance.yahoo.com/v1/finance/search"

# Manual ticker map for known companies (Börsdata name → Yahoo ticker)
# Extend this as needed or use search fallback
_TICKER_MAP: dict[str, str] = {
    "Apple Inc": "AAPL",
    "Microsoft Corp": "MSFT",
    "NVIDIA Corp": "NVDA",
    "Alphabet Inc": "GOOGL",
    "Amazon.com Inc": "AMZN",
    "Meta Platforms Inc": "META",
    "Tesla Inc": "TSLA",
    "Berkshire Hathaway Inc": "BRK-B",
    "JPMorgan Chase & Co": "JPM",
    "Visa Inc": "V",
    "Johnson & Johnson": "JNJ",
    "Walmart Inc": "WMT",
    "Procter & Gamble Co": "PG",
    "Coca-Cola Co": "KO",
    "UnitedHealth Group Inc": "UNH",
    "Eli Lilly & Co": "LLY",
    "Broadcom Inc": "AVGO",
    "Costco Wholesale Corp": "COST",
    "PepsiCo Inc": "PEP",
    "Netflix Inc": "NFLX",
    "Adobe Inc": "ADBE",
    "Salesforce Inc": "CRM",
    "AMD Inc": "AMD",
    "Intel Corp": "INTC",
    "Cisco Systems Inc": "CSCO",
    "Nike Inc": "NKE",
    "McDonald's Corp": "MCD",
    "Walt Disney Co": "DIS",
    "Boeing Co": "BA",
    "Goldman Sachs Group Inc": "GS",
}


async def _search_ticker(company_name: str) -> str | None:
    """Search Yahoo Finance for a company's ticker symbol."""
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=10.0) as c:
            r = await c.get(YAHOO_SEARCH, params={
                "q": company_name,
                "quotesCount": 5,
                "newsCount": 0,
            })
            if r.status_code != 200:
                return None

            data = r.json()
            quotes = data.get("quotes", [])
            for q in quotes:
                # Prefer equity type
                if q.get("quoteType") == "EQUITY":
                    return q.get("symbol")
            # Fallback to first result
            if quotes:
                return quotes[0].get("symbol")
    except Exception as e:
        logger.warning("Yahoo ticker search failed for %s: %s", company_name, e)
    return None


async def resolve_ticker(company_name: str) -> str | None:
    """Resolve a company name to a Yahoo Finance ticker."""
    # Check manual map first
    if company_name in _TICKER_MAP:
        return _TICKER_MAP[company_name]
    # Search Yahoo Finance
    ticker = await _search_ticker(company_name)
    if ticker:
        _TICKER_MAP[company_name] = ticker  # Cache for session
    return ticker


async def get_price_history(
    ticker: str,
    range_str: str = "1y",
    interval: str = "1d",
) -> dict:
    """Fetch historical OHLCV from Yahoo Finance via shared rate limiter.

    Args:
        ticker: Yahoo Finance ticker (e.g. "AAPL")
        range_str: "1mo", "3mo", "6mo", "1y", "2y", "5y", "max"
        interval: "1d", "1wk", "1mo"

    Returns {ticker, prices: [{date, open, high, low, close, volume}], stats}.
    """
    cache_key = f"price_{ticker}_{range_str}_{interval}"
    if cache_key in _cache:
        return _cache[cache_key]

    url = YAHOO_CHART.format(ticker=ticker)
    try:
        r = await yahoo_get(url, params={
            "range": range_str,
            "interval": interval,
            "includePrePost": "false",
        })
        if r is None or r.status_code != 200:
            status = r.status_code if r else "no response"
            return {"ticker": ticker, "prices": [], "error": f"Yahoo returned {status}"}

        data = r.json()
        result = data.get("chart", {}).get("result", [])
        if not result:
            return {"ticker": ticker, "prices": [], "error": "No data"}

        chart = result[0]
        timestamps = chart.get("timestamp", [])
        indicators = chart.get("indicators", {}).get("quote", [{}])[0]
        opens = indicators.get("open", [])
        highs = indicators.get("high", [])
        lows = indicators.get("low", [])
        closes = indicators.get("close", [])
        volumes = indicators.get("volume", [])

        prices = []
        for i, ts in enumerate(timestamps):
            close = closes[i] if i < len(closes) else None
            if close is None:
                continue
            prices.append({
                "date": datetime.fromtimestamp(ts).strftime("%Y-%m-%d"),
                "open": round(opens[i], 2) if i < len(opens) and opens[i] else None,
                "high": round(highs[i], 2) if i < len(highs) and highs[i] else None,
                "low": round(lows[i], 2) if i < len(lows) and lows[i] else None,
                "close": round(close, 2),
                "volume": volumes[i] if i < len(volumes) else None,
            })

        if not prices:
            return {"ticker": ticker, "prices": [], "error": "No valid price data"}

        stats = _compute_stats(prices)

        output = {
            "ticker": ticker,
            "prices": prices,
            "stats": stats,
            "error": None,
        }
        _cache[cache_key] = output
        return output

    except Exception as e:
        logger.warning("Price history failed for %s: %s", ticker, e)
        return {"ticker": ticker, "prices": [], "error": str(e)}


def _compute_stats(prices: list[dict]) -> dict:
    """Compute volatility, drawdown, and return stats from price history."""
    closes = [p["close"] for p in prices if p["close"]]
    if len(closes) < 10:
        return {}

    # Daily returns
    returns = [(closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes))]

    # Annualized volatility
    if returns:
        mean_ret = sum(returns) / len(returns)
        var = sum((r - mean_ret) ** 2 for r in returns) / len(returns)
        daily_vol = math.sqrt(var)
        annual_vol = round(daily_vol * math.sqrt(252) * 100, 1)
    else:
        annual_vol = None

    # Max drawdown
    peak = closes[0]
    max_dd = 0
    for price in closes:
        if price > peak:
            peak = price
        dd = (peak - price) / peak
        if dd > max_dd:
            max_dd = dd
    max_drawdown = round(max_dd * 100, 1)

    # Total return
    total_return = round((closes[-1] - closes[0]) / closes[0] * 100, 1)

    # Current price
    current = closes[-1]

    # 52-week high/low
    high_52w = max(closes[-min(252, len(closes)):])
    low_52w = min(closes[-min(252, len(closes)):])
    pct_from_high = round((current - high_52w) / high_52w * 100, 1)

    return {
        "current_price": round(current, 2),
        "total_return_pct": total_return,
        "annualized_volatility": annual_vol,
        "max_drawdown_pct": max_drawdown,
        "high_52w": round(high_52w, 2),
        "low_52w": round(low_52w, 2),
        "pct_from_52w_high": pct_from_high,
        "data_points": len(closes),
    }


async def get_current_price(company_name: str) -> float | None:
    """Get the current price for a company (for verdict tracking)."""
    ticker = await resolve_ticker(company_name)
    if not ticker:
        return None

    result = await get_price_history(ticker, range_str="5d", interval="1d")
    prices = result.get("prices", [])
    if prices:
        return prices[-1].get("close")
    return None
