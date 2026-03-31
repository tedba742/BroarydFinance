"""
Cross-Asset Correlation Matrix — Simons-inspired regime detection.

Fetches daily closes for macro assets across 4 categories, computes rolling
return correlations, and flags divergences from historical norms.

Categories:
  Equities  — SPX, NASDAQ, STOXX50, NIKKEI, OMX30, TSX
  Macro     — UST 10Y, VIX, DXY
  Metals    — Gold, Silver, Copper
  Energy    — WTI, Brent, NatGas

Normal regimes have stable correlation structure.
When correlations break (e.g. stocks and bonds both falling), regime shift is underway.
"""
import asyncio
import json
import logging
import math
import time
from pathlib import Path

from cachetools import TTLCache

from config import settings
from services.yahoo_limiter import yahoo_get

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)

YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

# Disk cache — survives restarts, avoids Yahoo re-fetch within 30 minutes
_DISK_CACHE = Path(__file__).parent.parent / ".cache" / "correlations.json"
_DISK_CACHE_TTL = 1800  # 30 minutes

# ---------------------------------------------------------------------------
# Asset universe (ordered by category for the heatmap)
# ---------------------------------------------------------------------------

ASSET_CATEGORIES = {
    "Equities": ["SPX", "NDX", "STOXX50", "NIKKEI", "OMX30", "TSX"],
    "Macro": ["UST", "VIX", "DXY"],
    "Metals": ["GOLD", "SILVER", "COPPER"],
    "Energy": ["WTI", "BRENT", "NATGAS"],
}

ASSETS = {
    # Equities
    "SPX": "^GSPC",
    "NDX": "^IXIC",
    "STOXX50": "^STOXX50E",
    "NIKKEI": "^N225",
    "OMX30": "^OMX",
    "TSX": "^GSPTSE",
    # Macro
    "UST": "^TNX",
    "VIX": "^VIX",
    "DXY": "DX-Y.NYB",
    # Metals
    "GOLD": "GC=F",
    "SILVER": "SI=F",
    "COPPER": "HG=F",
    # Energy
    "WTI": "CL=F",
    "BRENT": "BZ=F",
    "NATGAS": "NG=F",
}

# Ordered list for consistent heatmap rendering
ASSET_ORDER = []
for _cat_assets in ASSET_CATEGORIES.values():
    ASSET_ORDER.extend(_cat_assets)


# ---------------------------------------------------------------------------
# Expected correlations under "normal" conditions
# Deviations from these are the signal
# ---------------------------------------------------------------------------

NORMAL_CORRELATIONS = {
    # Equities vs macro
    ("SPX", "VIX"): -0.75,
    ("SPX", "UST"): -0.30,
    ("SPX", "DXY"): -0.15,
    ("NDX", "VIX"): -0.75,
    # Equities cross-region (should be highly correlated in globalized markets)
    ("SPX", "STOXX50"): 0.80,
    ("SPX", "NIKKEI"): 0.55,
    ("SPX", "NDX"): 0.95,
    ("STOXX50", "OMX30"): 0.85,
    # Equities vs commodities
    ("SPX", "GOLD"): -0.15,
    ("SPX", "WTI"): 0.40,
    ("SPX", "COPPER"): 0.50,
    # Metals
    ("GOLD", "SILVER"): 0.80,
    ("GOLD", "UST"): -0.35,
    ("DXY", "GOLD"): -0.40,
    ("VIX", "GOLD"): 0.25,
    # Energy
    ("WTI", "BRENT"): 0.95,
    ("WTI", "COPPER"): 0.55,
    ("WTI", "NATGAS"): 0.25,
    # Commodities broad
    ("COPPER", "STOXX50"): 0.40,
    ("COPPER", "NIKKEI"): 0.35,
}


# ---------------------------------------------------------------------------
# Data fetching and math
# ---------------------------------------------------------------------------

_closes_cache: TTLCache = TTLCache(maxsize=32, ttl=settings.cache_ttl_quotes)


async def _fetch_closes(symbol: str, range_str: str = "6mo", interval: str = "1d") -> list[float]:
    """Fetch daily closing prices from Yahoo Finance via shared rate limiter.

    Results are cached per-symbol so capital_flow_service and cycle_service
    can reuse data without extra Yahoo requests.
    """
    cache_key = f"{symbol}_{range_str}_{interval}"
    if cache_key in _closes_cache:
        return _closes_cache[cache_key]

    url = YAHOO_CHART.format(symbol=symbol)
    try:
        r = await yahoo_get(url, params={"range": range_str, "interval": interval})
        if r is None or r.status_code != 200:
            status = r.status_code if r else "no response"
            logger.warning("Yahoo returned %s for %s", status, symbol)
            return []
        data = r.json()
        result = data.get("chart", {}).get("result", [])
        if not result:
            return []
        closes = result[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
        closes = [x for x in closes if x is not None]
        _closes_cache[cache_key] = closes
        return closes
    except Exception as e:
        logger.warning("Failed to fetch %s: %s", symbol, e)
        return []


def _daily_returns(closes: list[float]) -> list[float]:
    """Compute daily log returns."""
    if len(closes) < 2:
        return []
    return [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes)) if closes[i - 1] > 0]


def _correlation(x: list[float], y: list[float]) -> float | None:
    """Pearson correlation between two return series."""
    n = min(len(x), len(y))
    if n < 10:
        return None
    x, y = x[-n:], y[-n:]
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    cov = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(n)) / n
    var_x = sum((v - mean_x) ** 2 for v in x) / n
    var_y = sum((v - mean_y) ** 2 for v in y) / n
    denom = math.sqrt(var_x * var_y)
    if denom == 0:
        return None
    return round(cov / denom, 3)


def _compute_correlation_matrix(
    returns: dict[str, list[float]], window: int
) -> dict[str, dict[str, float | None]]:
    """Compute pairwise correlations using last `window` returns."""
    names = [a for a in ASSET_ORDER if a in returns]
    matrix: dict[str, dict[str, float | None]] = {}
    for a in names:
        matrix[a] = {}
        for b in names:
            if a == b:
                matrix[a][b] = 1.0
            else:
                ra = returns[a][-window:] if len(returns[a]) >= window else returns[a]
                rb = returns[b][-window:] if len(returns[b]) >= window else returns[b]
                matrix[a][b] = _correlation(ra, rb)
    return matrix


# ---------------------------------------------------------------------------
# Divergence detection
# ---------------------------------------------------------------------------

def _detect_divergences(
    matrix_30d: dict[str, dict[str, float | None]],
    matrix_90d: dict[str, dict[str, float | None]],
) -> list[dict]:
    """Detect pairs where current correlation diverges from normal or from its own longer-term."""
    divergences = []

    for (a, b), normal in NORMAL_CORRELATIONS.items():
        corr_30 = matrix_30d.get(a, {}).get(b)
        corr_90 = matrix_90d.get(a, {}).get(b)
        if corr_30 is None:
            continue

        # Divergence from historical norm
        deviation = corr_30 - normal
        if abs(deviation) >= 0.35:
            severity = "HIGH" if abs(deviation) >= 0.55 else "MEDIUM"
            direction = "above" if deviation > 0 else "below"
            interpretation = _interpret_divergence(a, b, corr_30, normal, deviation)

            divergences.append({
                "pair": f"{a}/{b}",
                "correlation_30d": corr_30,
                "correlation_90d": corr_90,
                "normal": normal,
                "deviation": round(deviation, 3),
                "severity": severity,
                "direction": direction,
                "interpretation": interpretation,
            })

        # Short-term vs medium-term shift (regime is changing)
        if corr_90 is not None:
            shift = corr_30 - corr_90
            if abs(shift) >= 0.30:
                divergences.append({
                    "pair": f"{a}/{b}",
                    "correlation_30d": corr_30,
                    "correlation_90d": corr_90,
                    "normal": normal,
                    "deviation": round(shift, 3),
                    "severity": "REGIME_SHIFT",
                    "direction": "strengthening" if shift > 0 else "weakening",
                    "interpretation": f"{a}/{b} correlation shifted {shift:+.2f} over 30d vs 90d — regime may be changing.",
                })

    # Deduplicate by pair (keep highest severity)
    severity_rank = {"HIGH": 3, "REGIME_SHIFT": 2, "MEDIUM": 1}
    seen: dict[str, dict] = {}
    for d in divergences:
        key = d["pair"]
        if key not in seen or severity_rank.get(d["severity"], 0) > severity_rank.get(seen[key]["severity"], 0):
            seen[key] = d
    return list(seen.values())


def _interpret_divergence(a: str, b: str, current: float, normal: float, dev: float) -> str:
    """Human-readable interpretation of a correlation divergence."""
    pair = (a, b)

    # Equities vs VIX
    if b == "VIX" and a in ("SPX", "NDX") and dev > 0:
        return f"{a} and VIX moving together — unusual. Possible complacency or structural shift in vol markets."
    if b == "VIX" and a in ("SPX", "NDX") and dev < 0:
        return f"{a}/VIX more negatively correlated than normal — fear is driving price action more than usual."

    # Equities vs bonds
    if pair == ("SPX", "UST") and current > 0.2:
        return "Stocks and yields rising together — growth/inflation trade. Risk: if yields rise too fast, stocks break."
    if pair == ("SPX", "UST") and current < -0.5:
        return "Strong flight-to-safety: stocks falling, bonds rallying. Classic risk-off."

    # Equity cross-region decoupling
    if a in ("SPX", "NDX") and b in ("STOXX50", "NIKKEI", "OMX30", "TSX") and current < 0.3:
        return f"{a} and {b} decoupling — regional divergence. One market sees something the other doesn't."
    if pair == ("STOXX50", "OMX30") and current < 0.5:
        return "European indices decoupling — Nordic sentiment diverging from continental Europe."

    # Gold and dollar
    if pair == ("SPX", "GOLD") and current > 0.3:
        return "Stocks and gold rising together — liquidity-driven rally. Everything bid."
    if pair == ("GOLD", "UST") and current > 0.2:
        return "Gold and yields rising together — unusual. Inflation fears overriding rate sensitivity."
    if pair == ("DXY", "GOLD") and current > 0.2:
        return "Dollar and gold both rising — safe-haven bid across the board. Extreme uncertainty."
    if pair == ("GOLD", "SILVER") and current < 0.4:
        return "Gold/Silver ratio breaking down — silver underperforming gold suggests industrial demand weakness."

    # Energy
    if pair == ("WTI", "BRENT") and current < 0.7:
        return "WTI/Brent spread widening — regional supply/demand imbalance (US vs global)."
    if pair == ("WTI", "COPPER") and current < 0:
        return "Oil and copper diverging — possible supply-side oil move or demand destruction signal."
    if pair == ("WTI", "NATGAS") and abs(dev) >= 0.35:
        return "Oil/NatGas correlation breaking — energy complex fragmenting. Check weather and LNG flows."

    # Industrial metals vs equities
    if b in ("STOXX50", "NIKKEI") and a == "COPPER" and current < 0:
        return f"Dr. Copper diverging from {b} — industrial demand weakening while equities hold."
    if pair == ("SPX", "COPPER") and current < 0:
        return "Dr. Copper diverging from equities — industrial demand weakening while stocks hold. Watch for equities to follow."

    # Dollar vs equities
    if pair == ("SPX", "DXY") and current > 0.3:
        return "Dollar and stocks rising together — US exceptionalism trade. Negative for non-US assets."

    return f"{a}/{b} correlation at {current:.2f} vs normal {normal:.2f} — {abs(dev):.2f} deviation."


# ---------------------------------------------------------------------------
# Regime classification
# ---------------------------------------------------------------------------

def _overall_regime(matrix_30d: dict, divergences: list) -> dict:
    """Summarize the correlation regime."""
    spx_vix = matrix_30d.get("SPX", {}).get("VIX")

    high_severity = sum(1 for d in divergences if d["severity"] == "HIGH")
    regime_shifts = sum(1 for d in divergences if d["severity"] == "REGIME_SHIFT")

    if high_severity >= 4 or regime_shifts >= 3:
        regime = "UNSTABLE"
        description = "Multiple correlation breakdowns — market structure is shifting. Historical relationships unreliable."
    elif high_severity >= 2 or regime_shifts >= 2:
        regime = "TRANSITIONING"
        description = "Several correlations breaking from norms — possible regime change underway."
    elif high_severity >= 1 or regime_shifts >= 1:
        regime = "STRESSED"
        description = "Some cross-asset relationships under stress. Monitor for escalation."
    elif spx_vix is not None and spx_vix > -0.3:
        regime = "COMPLACENT"
        description = "Low VIX sensitivity to equity moves — market may be underpricing risk."
    else:
        regime = "STABLE"
        description = "Cross-asset correlations near historical norms. Standard regime."

    return {
        "regime": regime,
        "description": description,
        "high_divergences": high_severity,
        "regime_shifts": regime_shifts,
    }


# ---------------------------------------------------------------------------
# Main API
# ---------------------------------------------------------------------------

def _load_disk_cache() -> dict | None:
    """Load correlation result from disk cache if fresh enough."""
    try:
        if not _DISK_CACHE.exists():
            return None
        data = json.loads(_DISK_CACHE.read_text())
        cached_at = data.get("_cached_at", 0)
        if time.time() - cached_at > _DISK_CACHE_TTL:
            return None
        logger.info("Loaded correlation matrix from disk cache (age: %ds)", int(time.time() - cached_at))
        return data
    except Exception as e:
        logger.warning("Disk cache read failed: %s", e)
        return None


def _save_disk_cache(result: dict) -> None:
    """Persist correlation result to disk."""
    try:
        _DISK_CACHE.parent.mkdir(parents=True, exist_ok=True)
        data = {**result, "_cached_at": time.time()}
        _DISK_CACHE.write_text(json.dumps(data))
        logger.info("Saved correlation matrix to disk cache")
    except Exception as e:
        logger.warning("Disk cache write failed: %s", e)


async def get_correlation_matrix() -> dict:
    """Main API: compute cross-asset correlation matrix with divergence detection."""
    if "corr" in _cache:
        return _cache["corr"]

    # Try disk cache first (survives server restarts)
    disk = _load_disk_cache()
    if disk:
        disk.pop("_cached_at", None)
        _cache["corr"] = disk
        return disk

    # Fetch all assets sequentially through shared rate limiter
    # 6mo is enough for 90-day rolling correlation window (~125 trading days)
    closes: dict[str, list[float]] = {}
    for name, symbol in ASSETS.items():
        closes[name] = await _fetch_closes(symbol, range_str="6mo", interval="1d")

    # Check we got enough data
    missing = [name for name, c in closes.items() if len(c) < 30]
    if len(missing) > 5:
        return {"error": f"Insufficient data for: {', '.join(missing)}"}

    # Compute returns (only for assets with enough data)
    returns = {name: _daily_returns(c) for name, c in closes.items() if len(c) >= 30}

    if len(returns) < 6:
        return {"error": "Not enough assets with valid data to compute correlations."}

    # Correlation matrices
    matrix_30d = _compute_correlation_matrix(returns, 30)
    matrix_90d = _compute_correlation_matrix(returns, 90)

    # Detect divergences
    divergences = _detect_divergences(matrix_30d, matrix_90d)

    # Overall regime
    regime = _overall_regime(matrix_30d, divergences)

    # Asset list in category order (only those with data)
    asset_names = [a for a in ASSET_ORDER if a in returns]

    # Category boundaries for frontend rendering
    categories = {}
    for cat, cat_assets in ASSET_CATEGORIES.items():
        present = [a for a in cat_assets if a in returns]
        if present:
            categories[cat] = present

    result = {
        "assets": asset_names,
        "categories": categories,
        "matrix_30d": matrix_30d,
        "matrix_90d": matrix_90d,
        "divergences": divergences,
        "regime": regime,
        "error": None,
    }
    _cache["corr"] = result
    _save_disk_cache(result)
    return result
