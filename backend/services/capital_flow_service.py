"""
Capital Flow Model — Armstrong Socrates-inspired capital rotation tracking.

Tracks capital movement between asset classes (equities, bonds, commodities, USD/cash)
and between geographic regions (US, Europe, Asia). Detects rotation patterns and
classifies the current capital flow regime.

Uses daily close data from correlation_service to avoid duplicate Yahoo fetches.
"""
import logging
import math

from cachetools import TTLCache
from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)


# ---------------------------------------------------------------------------
# Asset class composition (maps to correlation_service ASSETS)
# ---------------------------------------------------------------------------

ASSET_CLASSES = {
    "Equities": ["SPX", "NDX", "STOXX50", "NIKKEI", "OMX30", "TSX"],
    "Bonds": ["UST"],      # 10Y yield (inverse for price proxy)
    "Commodities": ["GOLD", "SILVER", "COPPER", "WTI", "BRENT", "NATGAS"],
    "USD": ["DXY"],
    "Volatility": ["VIX"],
}

REGIONS = {
    "US": ["SPX", "NDX"],
    "Europe": ["STOXX50", "OMX30"],
    "Asia": ["NIKKEI"],
    "Canada": ["TSX"],
}

# Flow regime definitions
FLOW_REGIMES = {
    "RISK_ON": {
        "description": "Capital flowing into equities and commodities, away from bonds and USD. Classic bull market rotation.",
        "conditions": "equities_up AND (commodities_up OR usd_down)",
    },
    "RISK_OFF": {
        "description": "Capital fleeing to bonds, USD, and gold. Defensive positioning — fear of drawdown.",
        "conditions": "equities_down AND (usd_up OR bonds_up)",
    },
    "STAGFLATION": {
        "description": "Equities weak, commodities rising, bonds falling. Worst environment for traditional portfolios.",
        "conditions": "equities_down AND commodities_up AND bonds_down",
    },
    "REFLATION": {
        "description": "Everything rising — equities, commodities, and bonds. Goldilocks or late-cycle liquidity flood.",
        "conditions": "equities_up AND commodities_up AND bonds_up",
    },
    "DEFLATION": {
        "description": "Bonds rallying, equities and commodities falling. Flight to duration — recession fear.",
        "conditions": "equities_down AND commodities_down AND bonds_up",
    },
    "DOLLAR_SQUEEZE": {
        "description": "USD surging, everything else under pressure. EM and commodity producers most vulnerable.",
        "conditions": "usd_strong_up AND equities_down",
    },
    "COMMODITY_SUPERCYCLE": {
        "description": "Commodities outperforming all other asset classes. Supply constraints or demand surge.",
        "conditions": "commodities_strongly_up AND commodities_best",
    },
    "ROTATION": {
        "description": "Mixed signals — capital rotating between asset classes. No clear directional bias.",
        "conditions": "default",
    },
}


# ---------------------------------------------------------------------------
# Computation helpers
# ---------------------------------------------------------------------------

def _pct_change(closes: list[float], period: int) -> float | None:
    """Percentage change over last `period` trading days."""
    if len(closes) < period + 1:
        return None
    start = closes[-(period + 1)]
    end = closes[-1]
    if start == 0:
        return None
    return round((end / start - 1) * 100, 2)


def _annualized_return(closes: list[float], period: int) -> float | None:
    """Annualized return from period-day change."""
    pct = _pct_change(closes, period)
    if pct is None:
        return None
    factor = 252 / period
    return round(pct * factor, 2)


def _relative_strength(closes_a: list[float], closes_b: list[float], period: int) -> float | None:
    """Relative performance of A vs B over period. Positive = A outperforming."""
    pct_a = _pct_change(closes_a, period)
    pct_b = _pct_change(closes_b, period)
    if pct_a is None or pct_b is None:
        return None
    return round(pct_a - pct_b, 2)


def _class_performance(
    closes_map: dict[str, list[float]],
    assets: list[str],
    period: int,
    invert: bool = False,
) -> dict:
    """Average performance of an asset class over period."""
    changes = []
    for asset in assets:
        c = closes_map.get(asset, [])
        pct = _pct_change(c, period)
        if pct is not None:
            changes.append(-pct if invert else pct)

    if not changes:
        return {"performance": None, "direction": "FLAT", "n_assets": 0}

    avg = round(sum(changes) / len(changes), 2)
    direction = "UP" if avg > 0.5 else "DOWN" if avg < -0.5 else "FLAT"
    return {
        "performance": avg,
        "direction": direction,
        "n_assets": len(changes),
    }


def _weekly_flows(
    closes_map: dict[str, list[float]],
) -> list[dict]:
    """Compute weekly asset class performance for the last 12 weeks."""
    weeks = []
    for w in range(12):
        end_idx = -(w * 5) if w > 0 else None
        start_idx = -((w + 1) * 5)

        week_data = {"week": -w}
        for cls_name, assets in ASSET_CLASSES.items():
            if cls_name == "Volatility":
                continue
            invert = cls_name == "Bonds"  # UST yield up = bond price down
            perfs = []
            for asset in assets:
                c = closes_map.get(asset, [])
                if len(c) < abs(start_idx):
                    continue
                start_val = c[start_idx]
                end_val = c[end_idx] if end_idx else c[-1]
                if start_val and start_val > 0:
                    pct = (end_val / start_val - 1) * 100
                    perfs.append(-pct if invert else pct)

            week_data[cls_name.lower()] = round(sum(perfs) / len(perfs), 2) if perfs else None

        weeks.append(week_data)

    weeks.reverse()
    return weeks


def _classify_regime(class_perfs: dict[str, dict], period_label: str) -> dict:
    """Classify the capital flow regime based on asset class performance."""
    eq = class_perfs.get("Equities", {})
    bd = class_perfs.get("Bonds", {})
    cm = class_perfs.get("Commodities", {})
    usd = class_perfs.get("USD", {})

    eq_dir = eq.get("direction", "FLAT")
    bd_dir = bd.get("direction", "FLAT")
    cm_dir = cm.get("direction", "FLAT")
    usd_dir = usd.get("direction", "FLAT")
    eq_perf = eq.get("performance") or 0
    cm_perf = cm.get("performance") or 0
    usd_perf = usd.get("performance") or 0

    # Classification logic (priority order)
    if eq_dir == "DOWN" and cm_dir == "UP" and bd_dir == "DOWN":
        regime = "STAGFLATION"
    elif usd_perf > 3 and eq_dir == "DOWN":
        regime = "DOLLAR_SQUEEZE"
    elif eq_dir == "DOWN" and cm_dir == "DOWN" and bd_dir == "UP":
        regime = "DEFLATION"
    elif eq_dir == "DOWN" and (usd_dir == "UP" or bd_dir == "UP"):
        regime = "RISK_OFF"
    elif cm_perf > 5 and cm_perf > eq_perf + 3:
        regime = "COMMODITY_SUPERCYCLE"
    elif eq_dir == "UP" and cm_dir == "UP" and bd_dir == "UP":
        regime = "REFLATION"
    elif eq_dir == "UP" and (cm_dir == "UP" or usd_dir == "DOWN"):
        regime = "RISK_ON"
    else:
        regime = "ROTATION"

    return {
        "regime": regime,
        "description": FLOW_REGIMES[regime]["description"],
        "period": period_label,
    }


def _region_flows(closes_map: dict[str, list[float]], period: int) -> list[dict]:
    """Compute relative performance by region."""
    # Compute global equity average as benchmark
    all_eq = []
    for assets in REGIONS.values():
        for asset in assets:
            pct = _pct_change(closes_map.get(asset, []), period)
            if pct is not None:
                all_eq.append(pct)
    global_avg = sum(all_eq) / len(all_eq) if all_eq else 0

    results = []
    for region, assets in REGIONS.items():
        perfs = []
        for asset in assets:
            pct = _pct_change(closes_map.get(asset, []), period)
            if pct is not None:
                perfs.append(pct)
        if not perfs:
            continue
        avg = sum(perfs) / len(perfs)
        vs_global = round(avg - global_avg, 2)
        results.append({
            "region": region,
            "performance": round(avg, 2),
            "vs_global": vs_global,
            "direction": "INFLOW" if vs_global > 1 else "OUTFLOW" if vs_global < -1 else "NEUTRAL",
            "assets": assets,
        })

    results.sort(key=lambda r: r["performance"], reverse=True)
    return results


def _commodity_flows(closes_map: dict[str, list[float]], period: int) -> list[dict]:
    """Breakdown of commodity sub-class performance."""
    sub_classes = {
        "Precious Metals": ["GOLD", "SILVER"],
        "Industrial": ["COPPER"],
        "Energy": ["WTI", "BRENT", "NATGAS"],
    }
    results = []
    for name, assets in sub_classes.items():
        perfs = []
        for asset in assets:
            pct = _pct_change(closes_map.get(asset, []), period)
            if pct is not None:
                perfs.append(pct)
        if perfs:
            avg = round(sum(perfs) / len(perfs), 2)
            results.append({
                "sub_class": name,
                "performance": avg,
                "direction": "UP" if avg > 0.5 else "DOWN" if avg < -0.5 else "FLAT",
            })
    return results


# ---------------------------------------------------------------------------
# Main API
# ---------------------------------------------------------------------------

async def get_capital_flows() -> dict:
    """Compute capital flow model from correlation service close data."""
    if "flows" in _cache:
        return _cache["flows"]

    # Import here to avoid circular imports — correlation_service fetches the data
    from services.correlation_service import get_correlation_matrix, _fetch_closes, ASSETS

    # First ensure correlation matrix is computed (which fetches all 15 assets)
    corr = await get_correlation_matrix()
    if corr.get("error"):
        return {"error": f"Correlation data unavailable: {corr['error']}"}

    # Fetch close data directly (may be cached from correlation service)
    closes_map: dict[str, list[float]] = {}
    for name, symbol in ASSETS.items():
        closes_map[name] = await _fetch_closes(symbol, range_str="6mo", interval="1d")

    # Compute asset class performance for multiple periods
    periods = {"1W": 5, "1M": 21, "3M": 63}
    class_performance = {}
    regimes = {}

    for label, days in periods.items():
        class_perf = {}
        for cls_name, assets in ASSET_CLASSES.items():
            if cls_name == "Volatility":
                continue
            invert = cls_name == "Bonds"  # yield up = price down
            class_perf[cls_name] = _class_performance(closes_map, assets, days, invert=invert)
        class_performance[label] = class_perf
        regimes[label] = _classify_regime(class_perf, label)

    # Weekly flow history (last 12 weeks)
    weekly = _weekly_flows(closes_map)

    # Regional flows
    region_1m = _region_flows(closes_map, 21)
    region_3m = _region_flows(closes_map, 63)

    # Commodity breakdown
    commodity_1m = _commodity_flows(closes_map, 21)

    # Determine primary regime (1M is most useful)
    primary_regime = regimes.get("1M", regimes.get("1W", {}))

    result = {
        "regime": primary_regime,
        "regimes": regimes,
        "class_performance": class_performance,
        "weekly_flows": weekly,
        "regions_1m": region_1m,
        "regions_3m": region_3m,
        "commodity_breakdown": commodity_1m,
        "error": None,
    }
    _cache["flows"] = result
    return result
