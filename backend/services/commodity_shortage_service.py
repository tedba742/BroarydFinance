"""
Commodity Shortage Monitor — supply-tightness signals via Yahoo Finance.

Tracks front-month futures (oil, copper, nat gas, lumber), the Baltic Dry
Index, and a CRB proxy to detect supply shortages.  Uses 6-month price
history for trend slopes, volatility, and momentum-based backwardation
proxies (real futures curves are not freely available).
"""
import asyncio
import logging
import math
from datetime import datetime

import httpx
from cachetools import TTLCache

from config import settings
from services.yahoo_limiter import HEADERS as YAHOO_HEADERS

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)

# Front-month futures
COMMODITY_SYMBOLS = {
    "oil": "CL=F",
    "copper": "HG=F",
    "natural_gas": "NG=F",
    "lumber": "LBS=F",
}

# Supplementary symbols
GOLD_SYMBOL = "GC=F"
BALTIC_DRY_SYMBOL = "^BDI"
CRB_SYMBOLS = ["^CRB", "DJP"]  # CRB first, DJP ETF as fallback


# ---------------------------------------------------------------------------
# Yahoo Finance helpers
# ---------------------------------------------------------------------------

async def _fetch_yahoo_6mo(
    symbol: str, client: httpx.AsyncClient
) -> dict | None:
    """Fetch 6-month daily data from Yahoo Finance chart API.

    Returns dict with keys: price, closes, timestamps  — or None on failure.
    """
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?range=6mo&interval=1d"
    )
    try:
        r = await client.get(url, timeout=12.0)
        if r.status_code != 200:
            return None
        data = r.json()
        result = data["chart"]["result"][0]
        price = result["meta"]["regularMarketPrice"]
        timestamps = result.get("timestamp", [])
        quotes = result.get("indicators", {}).get("quote", [{}])[0]
        closes = quotes.get("close", [])

        # Pair timestamps with closes, dropping nulls
        paired = [
            (ts, c)
            for ts, c in zip(timestamps, closes)
            if c is not None
        ]
        if not paired:
            return None

        ts_clean, closes_clean = zip(*paired)
        return {
            "price": price,
            "closes": list(closes_clean),
            "timestamps": list(ts_clean),
        }
    except Exception as exc:
        logger.debug("Yahoo fetch failed for %s: %s", symbol, exc)
        return None


# ---------------------------------------------------------------------------
# Math helpers
# ---------------------------------------------------------------------------

def _pct(current: float | None, ref: float | None) -> float | None:
    """Percentage change from ref to current."""
    if current is None or ref is None or ref == 0:
        return None
    return round((current - ref) / ref * 100, 2)


def _close_n_ago(closes: list[float], n: int) -> float | None:
    """Return the closing price approximately n trading days ago."""
    if not closes:
        return None
    if len(closes) <= n:
        return closes[0]
    return closes[-(n + 1)]


def _linear_slope_pct_per_month(closes: list[float]) -> float | None:
    """Simple OLS slope of closes, normalized as % per month.

    Uses integer day indices as x values (1 trading day = 1 unit).
    Result is slope / mean_price * 21 * 100  (21 trading days per month).
    """
    n = len(closes)
    if n < 20:
        return None
    x_mean = (n - 1) / 2.0
    y_mean = sum(closes) / n
    if y_mean == 0:
        return None

    numerator = sum((i - x_mean) * (c - y_mean) for i, c in enumerate(closes))
    denominator = sum((i - x_mean) ** 2 for i in range(n))
    if denominator == 0:
        return None

    slope = numerator / denominator
    # Convert to % per month (21 trading days)
    pct_per_month = slope / y_mean * 21 * 100
    return round(pct_per_month, 2)


def _annualized_volatility(closes: list[float]) -> float | None:
    """Annualized standard deviation of daily log returns."""
    if len(closes) < 10:
        return None
    returns = []
    for i in range(1, len(closes)):
        if closes[i - 1] > 0 and closes[i] > 0:
            returns.append(math.log(closes[i] / closes[i - 1]))
    if len(returns) < 5:
        return None
    mean_r = sum(returns) / len(returns)
    variance = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
    daily_vol = math.sqrt(variance)
    ann_vol = daily_vol * math.sqrt(252) * 100  # as percentage
    return round(ann_vol, 2)


def _build_history(timestamps: list[int], closes: list[float]) -> list[dict]:
    """Convert timestamps + closes into a list of {date, value} dicts."""
    history = []
    for ts, c in zip(timestamps, closes):
        try:
            dt = datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d")
        except Exception:
            continue
        history.append({"date": dt, "value": round(c, 4)})
    return history


# ---------------------------------------------------------------------------
# Signal classification
# ---------------------------------------------------------------------------

def _shortage_signal(
    change_1m: float | None, change_3m: float | None, trend_slope: float | None
) -> str:
    """Backwardation proxy signal for a single commodity.

    Since free data lacks real futures-curve info, we approximate supply
    tightness from price momentum.

    - SHORTAGE_RISK : 1M > 5% AND 3M > 10%
    - TIGHTENING    : 1M > 3% AND positive trend
    - OVERSUPPLY    : both 1M and 3M negative
    - NORMAL        : everything else
    """
    m1 = change_1m or 0.0
    m3 = change_3m or 0.0
    slope = trend_slope or 0.0

    if m1 > 5 and m3 > 10:
        return "SHORTAGE_RISK"
    if m1 > 3 and slope > 0:
        return "TIGHTENING"
    if m1 < 0 and m3 < 0:
        return "OVERSUPPLY"
    return "NORMAL"


def _copper_gold_signal(ratio: float | None) -> str:
    if ratio is None:
        return "UNKNOWN"
    if ratio > 1.5:
        return "RISK_ON"
    if ratio >= 1.0:
        return "NEUTRAL"
    return "RISK_OFF"


def _baltic_dry_signal(value: float | None) -> str:
    if value is None:
        return "UNKNOWN"
    if value > 2000:
        return "STRONG_DEMAND"
    if value >= 1500:
        return "NORMAL"
    if value >= 1000:
        return "WEAK"
    return "RECESSION_RISK"


def _compute_shortage_score(commodity_signals: list[str], bdi_signal: str | None) -> int:
    """Aggregate shortage score 0-10.

    Each commodity signal contributes:
      SHORTAGE_RISK = 2.5, TIGHTENING = 1.5, NORMAL = 0, OVERSUPPLY = -0.5
    BDI bonus: STRONG_DEMAND +1, WEAK -0.5, RECESSION_RISK -1
    Result is clamped to 0-10.
    """
    score = 0.0
    signal_scores = {
        "SHORTAGE_RISK": 2.5,
        "TIGHTENING": 1.5,
        "NORMAL": 0.0,
        "OVERSUPPLY": -0.5,
    }
    for sig in commodity_signals:
        score += signal_scores.get(sig, 0.0)

    if bdi_signal == "STRONG_DEMAND":
        score += 1.0
    elif bdi_signal == "WEAK":
        score -= 0.5
    elif bdi_signal == "RECESSION_RISK":
        score -= 1.0

    return max(0, min(10, round(score)))


def _overall_signal(score: int) -> str:
    if score >= 8:
        return "SEVERE"
    if score >= 5:
        return "SHORTAGE_RISK"
    if score >= 3:
        return "TIGHTENING"
    return "NORMAL"


def _build_description(
    commodity_results: dict, score: int, signal: str
) -> str:
    """Human-readable summary of the shortage monitor."""
    tight = []
    over = []
    for name, info in commodity_results.items():
        sig = info.get("signal", "NORMAL")
        if sig in ("SHORTAGE_RISK", "TIGHTENING"):
            tight.append(name.replace("_", " ").title())
        elif sig == "OVERSUPPLY":
            over.append(name.replace("_", " ").title())

    parts = []
    parts.append(f"Aggregate shortage score: {score}/10 ({signal}).")
    if tight:
        parts.append(f"Tightening: {', '.join(tight)}.")
    if over:
        parts.append(f"Oversupply: {', '.join(over)}.")
    if not tight and not over:
        parts.append("No clear shortage or oversupply signals detected.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

async def get_commodity_shortage() -> dict:
    """Monitor commodity supply shortages and return structured signals."""
    if "shortage" in _cache:
        return _cache["shortage"]

    # Gather all symbols we need to fetch
    fetch_map: dict[str, str] = {}
    fetch_map.update(COMMODITY_SYMBOLS)
    fetch_map["gold"] = GOLD_SYMBOL
    fetch_map["baltic_dry"] = BALTIC_DRY_SYMBOL
    # CRB / DJP fetched separately with fallback logic

    async with httpx.AsyncClient(headers=YAHOO_HEADERS) as client:
        # Parallel fetch for all main symbols
        tasks = {
            key: _fetch_yahoo_6mo(sym, client) for key, sym in fetch_map.items()
        }
        raw_results = dict(
            zip(tasks.keys(), await asyncio.gather(*tasks.values()))
        )

        # CRB with fallback
        crb_raw = None
        for crb_sym in CRB_SYMBOLS:
            crb_raw = await _fetch_yahoo_6mo(crb_sym, client)
            if crb_raw is not None:
                break

    # ------------------------------------------------------------------
    # Build per-commodity results
    # ------------------------------------------------------------------
    commodity_results: dict[str, dict] = {}
    commodity_signals: list[str] = []

    for name in COMMODITY_SYMBOLS:
        raw = raw_results.get(name)
        if raw is None:
            commodity_results[name] = {
                "price": None,
                "change_1d": None,
                "change_1w": None,
                "change_1m": None,
                "change_3m": None,
                "volatility": None,
                "trend_slope": None,
                "signal": "UNKNOWN",
                "history": [],
            }
            commodity_signals.append("NORMAL")
            continue

        price = raw["price"]
        closes = raw["closes"]
        timestamps = raw["timestamps"]

        change_1d = _pct(price, _close_n_ago(closes, 1))
        change_1w = _pct(price, _close_n_ago(closes, 5))
        change_1m = _pct(price, _close_n_ago(closes, 21))
        change_3m = _pct(price, _close_n_ago(closes, 63))
        vol = _annualized_volatility(closes)
        trend = _linear_slope_pct_per_month(closes)
        sig = _shortage_signal(change_1m, change_3m, trend)

        commodity_results[name] = {
            "price": round(price, 4),
            "change_1d": change_1d,
            "change_1w": change_1w,
            "change_1m": change_1m,
            "change_3m": change_3m,
            "volatility": vol,
            "trend_slope": trend,
            "signal": sig,
            "history": _build_history(timestamps, closes),
        }
        commodity_signals.append(sig)

    # ------------------------------------------------------------------
    # Copper / Gold ratio
    # ------------------------------------------------------------------
    copper_raw = raw_results.get("copper")
    gold_raw = raw_results.get("gold")
    copper_price = copper_raw["price"] if copper_raw else None
    gold_price = gold_raw["price"] if gold_raw else None

    cg_ratio = None
    if copper_price and gold_price and gold_price > 0:
        # Multiply by 1000 so the ratio is in a readable range (~0.5-2.5)
        cg_ratio = round(copper_price / gold_price * 1000, 2)

    copper_gold = {
        "ratio": cg_ratio,
        "signal": _copper_gold_signal(cg_ratio),
        "copper_price": round(copper_price, 2) if copper_price else None,
        "gold_price": round(gold_price, 2) if gold_price else None,
    }

    # ------------------------------------------------------------------
    # Baltic Dry Index
    # ------------------------------------------------------------------
    bdi_raw = raw_results.get("baltic_dry")
    baltic_dry = None
    bdi_signal_str: str | None = None
    if bdi_raw is not None:
        bdi_price = bdi_raw["price"]
        bdi_closes = bdi_raw["closes"]
        bdi_signal_str = _baltic_dry_signal(bdi_price)
        baltic_dry = {
            "value": round(bdi_price, 2),
            "signal": bdi_signal_str,
            "change_1m": _pct(bdi_price, _close_n_ago(bdi_closes, 21)),
            "history": _build_history(bdi_raw["timestamps"], bdi_closes),
        }

    # ------------------------------------------------------------------
    # CRB Index / DJP proxy
    # ------------------------------------------------------------------
    crb_index = None
    if crb_raw is not None:
        crb_price = crb_raw["price"]
        crb_closes = crb_raw["closes"]
        crb_change_1m = _pct(crb_price, _close_n_ago(crb_closes, 21))
        crb_change_3m = _pct(crb_price, _close_n_ago(crb_closes, 63))

        if crb_change_3m is not None and crb_change_3m > 10:
            crb_signal = "RISING"
        elif crb_change_3m is not None and crb_change_3m < -10:
            crb_signal = "FALLING"
        else:
            crb_signal = "STABLE"

        crb_index = {
            "value": round(crb_price, 2),
            "signal": crb_signal,
            "change_1m": crb_change_1m,
            "change_3m": crb_change_3m,
            "history": _build_history(crb_raw["timestamps"], crb_closes),
        }

    # ------------------------------------------------------------------
    # Aggregate score & signal
    # ------------------------------------------------------------------
    score = _compute_shortage_score(commodity_signals, bdi_signal_str)
    signal = _overall_signal(score)
    description = _build_description(commodity_results, score, signal)

    result = {
        "commodities": commodity_results,
        "copper_gold_ratio": copper_gold,
        "baltic_dry": baltic_dry,
        "crb_index": crb_index,
        "shortage_score": score,
        "shortage_signal": signal,
        "description": description,
    }

    _cache["shortage"] = result
    return result
