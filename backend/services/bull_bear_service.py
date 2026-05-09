"""
Bull/Bear Scorecard — aggregates every macro indicator into a single view.
Each indicator scored as BULLISH (+1), NEUTRAL (0), or BEARISH (-1).
Grouped by category: Liquidity, Credit, Valuation, Growth, Sentiment, Momentum.
"""
import asyncio
import logging

from cachetools import TTLCache

# All the services (all cached internally, no duplicate fetches)
from services.regime_service import get_regime
from services.recession_watch_service import get_recession_watch
from services.market_temperature_service import get_market_temperature
from services.financial_conditions_service import get_financial_conditions
from services.vix_term_structure_service import get_vix_term_structure
from services.credit_excess_service import get_credit_excess
from services.quality_spread_service import get_quality_spread
from services.cape_service import get_cape
from services.buffett_service import get_buffett_indicator
from services.fed_funds_service import get_fed_funds
from services.central_bank_service import get_central_banks
from services.m2_service import get_m2
from services.net_liquidity_service import get_net_liquidity
from services.money_velocity_service import get_money_velocity
from services.dxy_service import get_dxy
from services.inflation_service import get_inflation
from services.labor_service import get_labor
from services.sentiment_service import get_sentiment
from services.leading_indicators_service import get_leading_indicators
from services.housing_starts_service import get_housing_starts
from services.eu_sentiment_service import get_eu_sentiment
from services.commodity_service import get_commodities
from services.capital_flow_service import get_capital_flows
from services.margin_debt_service import get_margin_debt
from services.commodity_shortage_service import get_commodity_shortage

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=2, ttl=900)  # 15 min


def _ind(name: str, signal: str, value: str, reason: str) -> dict:
    return {"name": name, "signal": signal, "value": value, "reason": reason}


def _score_regime(data) -> list[dict]:
    out = []
    if isinstance(data, Exception) or not data:
        return out
    regime = data.get("regime", "")
    if regime in ("RISK_ON", "LOW_VOL"):
        out.append(_ind("Market Regime", "BULLISH", regime, "VIX + credit + curve all favorable"))
    elif regime in ("RISK_OFF", "CRISIS"):
        out.append(_ind("Market Regime", "BEARISH", regime, "Multiple risk signals flashing"))
    else:
        out.append(_ind("Market Regime", "NEUTRAL", regime, "Mixed signals"))

    vix = data.get("vix")
    if vix is not None:
        if vix < 16:
            out.append(_ind("VIX Level", "BULLISH", f"{vix:.1f}", "Low fear — calm market"))
        elif vix < 25:
            out.append(_ind("VIX Level", "NEUTRAL", f"{vix:.1f}", "Moderate volatility"))
        else:
            out.append(_ind("VIX Level", "BEARISH", f"{vix:.1f}", "Elevated fear"))
    return out


def _score_recession(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    score = data.get("score", 0)
    signal = data.get("signal", "")
    if score <= 2:
        return [_ind("Recession Watch", "BULLISH", f"{score}/12", "Few recession signals firing")]
    elif score <= 5:
        return [_ind("Recession Watch", "NEUTRAL", f"{score}/12", "Some caution warranted")]
    else:
        return [_ind("Recession Watch", "BEARISH", f"{score}/12", "Multiple recession indicators triggered")]


def _score_financial_conditions(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("nfci", {}).get("signal", "")
    val = data.get("nfci", {}).get("value")
    val_str = f"{val:.2f}" if val is not None else "—"
    if sig in ("VERY_LOOSE", "LOOSE"):
        return [_ind("Financial Conditions", "BULLISH", val_str, "Loose conditions — easy credit, supportive")]
    elif sig in ("TIGHT", "VERY_TIGHT"):
        return [_ind("Financial Conditions", "BEARISH", val_str, "Tight conditions — constrained credit")]
    return [_ind("Financial Conditions", "NEUTRAL", val_str, "Near average")]


def _score_vix_ts(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    struct = data.get("structure", "")
    ratio = data.get("ratio_spot_3m")
    val_str = f"{ratio:.3f}" if ratio else "—"
    if struct == "CONTANGO":
        return [_ind("VIX Term Structure", "BULLISH", val_str, "Contango — market calm, no near-term fear")]
    elif struct == "BACKWARDATION":
        return [_ind("VIX Term Structure", "BEARISH", val_str, "Backwardation — near-term fear exceeds forward")]
    return [_ind("VIX Term Structure", "NEUTRAL", val_str, "Flat term structure")]


def _score_credit_excess(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("signal", "")
    diff = data.get("ccc_bb_differential")
    val_str = f"{diff:.0f} bp" if diff is not None else "—"
    # Tight CCC-BB = risk appetite high = bullish for near-term prices
    if sig in ("EXTREME_GREED", "GREEDY"):
        return [_ind("CCC-BB Spread", "BULLISH", val_str, "Tight — high risk appetite, credit flowing")]
    elif sig in ("FEARFUL", "CAUTIOUS"):
        return [_ind("CCC-BB Spread", "BEARISH", val_str, "Wide — flight to quality in credit")]
    return [_ind("CCC-BB Spread", "NEUTRAL", val_str, "Normal range")]


def _score_quality(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    spread = data.get("spread")
    sig = data.get("signal", "")
    val_str = f"{spread:.2f}%" if spread is not None else "—"
    if sig in ("TIGHT", "COMPLACENT"):
        return [_ind("Quality Spread", "BULLISH", val_str, "BAA-AAA tight — credit confidence high")]
    elif sig in ("WIDE", "STRESSED", "VERY_WIDE"):
        return [_ind("Quality Spread", "BEARISH", val_str, "BAA-AAA wide — credit stress")]
    return [_ind("Quality Spread", "NEUTRAL", val_str, "Normal range")]


def _score_cape(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("signal", "")
    ratio = data.get("ratio")
    val_str = f"{ratio:.1f}" if ratio is not None else "—"
    if sig in ("CHEAP", "FAIR"):
        return [_ind("CAPE Ratio", "BULLISH", val_str, "Below or at historical mean — room for expansion")]
    elif sig in ("EXPENSIVE", "EXTREME"):
        return [_ind("CAPE Ratio", "BEARISH", val_str, "Well above mean — poor long-term return outlook")]
    return [_ind("CAPE Ratio", "NEUTRAL", val_str, "Somewhat elevated")]


def _score_buffett(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("signal", "")
    ratio = data.get("ratio")
    val_str = f"{ratio:.0f}%" if ratio is not None else "—"
    if sig in ("UNDERVALUED", "FAIR"):
        return [_ind("Buffett Indicator", "BULLISH", val_str, "Market cap / GDP reasonable")]
    elif sig in ("OVERVALUED", "EXTREME"):
        return [_ind("Buffett Indicator", "BEARISH", val_str, "Market cap / GDP extended")]
    return [_ind("Buffett Indicator", "NEUTRAL", val_str, "Moderately elevated")]


def _score_fed(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    trend = data.get("trend", "")
    rate = data.get("rate")
    val_str = f"{rate:.2f}%" if rate is not None else "—"
    if trend in ("EASING", "CUTTING"):
        return [_ind("Fed Funds Rate", "BULLISH", val_str, "Easing cycle — supportive for assets")]
    elif trend in ("HIKING", "TIGHTENING"):
        return [_ind("Fed Funds Rate", "BEARISH", val_str, "Tightening — headwind for risk")]
    return [_ind("Fed Funds Rate", "NEUTRAL", val_str, "On hold")]


def _score_central_banks(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    fed = data.get("fed", {})
    change_1y = fed.get("change_1y_pct")
    val_str = f"{change_1y:+.1f}% YoY" if change_1y is not None else "—"
    if change_1y is not None:
        if change_1y > 2:
            return [_ind("Central Bank Balance Sheets", "BULLISH", val_str, "Fed expanding — QE tailwind")]
        elif change_1y < -2:
            return [_ind("Central Bank Balance Sheets", "BEARISH", val_str, "Fed contracting — QT headwind")]
    return [_ind("Central Bank Balance Sheets", "NEUTRAL", val_str, "Roughly flat")]


def _score_m2(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("signal", "")
    yoy = data.get("yoy_pct")
    val_str = f"{yoy:+.1f}% YoY" if yoy is not None else "—"
    if sig in ("EXPANDING", "STRONG_EXPANSION"):
        return [_ind("M2 Money Supply", "BULLISH", val_str, "Liquidity expanding — Druckenmiller's #1")]
    elif sig in ("CONTRACTING", "SHARP_CONTRACTION"):
        return [_ind("M2 Money Supply", "BEARISH", val_str, "Liquidity contracting — risk-off")]
    return [_ind("M2 Money Supply", "NEUTRAL", val_str, "Low growth")]


def _score_net_liquidity(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("signal", "")
    val = data.get("net_liquidity_t")
    val_str = f"${val:.1f}T" if val is not None else "—"
    if sig in ("EXPANDING", "RISING"):
        return [_ind("Net Liquidity", "BULLISH", val_str, "Rising — fuel for asset prices")]
    elif sig in ("CONTRACTING", "FALLING", "DRAINING"):
        return [_ind("Net Liquidity", "BEARISH", val_str, "Falling — draining support")]
    return [_ind("Net Liquidity", "NEUTRAL", val_str, "Stable")]


def _score_velocity(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    trend = data.get("trend", "")
    vel = data.get("velocity")
    val_str = f"{vel:.2f}" if vel is not None else "—"
    if trend in ("RISING", "ACCELERATING"):
        return [_ind("Money Velocity", "NEUTRAL", val_str, "Rising — money circulating (inflationary)")]
    elif trend in ("FALLING", "DECELERATING"):
        return [_ind("Money Velocity", "NEUTRAL", val_str, "Falling — trapped liquidity")]
    return [_ind("Money Velocity", "NEUTRAL", val_str, "Stable")]


def _score_dxy(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("signal", "")
    level = data.get("level")
    val_str = f"{level:.1f}" if level is not None else "—"
    if sig in ("WEAK", "VERY_WEAK"):
        return [_ind("US Dollar (DXY)", "BULLISH", val_str, "Weak dollar — liquidity tailwind globally")]
    elif sig in ("STRONG", "VERY_STRONG"):
        return [_ind("US Dollar (DXY)", "BEARISH", val_str, "Strong dollar — tightens global conditions")]
    return [_ind("US Dollar (DXY)", "NEUTRAL", val_str, "Neutral range")]


def _score_inflation(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    out = []
    cpi = data.get("cpi", {})
    cpi_sig = cpi.get("signal", "")
    cpi_val = cpi.get("value")
    val_str = f"{cpi_val:.1f}%" if cpi_val is not None else "—"
    if cpi_sig in ("LOW", "FALLING", "TARGET"):
        out.append(_ind("CPI Inflation", "BULLISH", val_str, "Low/falling — Fed can ease"))
    elif cpi_sig in ("HIGH", "RISING", "HOT"):
        out.append(_ind("CPI Inflation", "BEARISH", val_str, "High/rising — forces tightening"))
    else:
        out.append(_ind("CPI Inflation", "NEUTRAL", val_str, "Moderate"))
    return out


def _score_labor(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    out = []
    unemp = data.get("unemployment", {})
    sig = unemp.get("signal", "")
    val = unemp.get("value")
    val_str = f"{val:.1f}%" if val is not None else "—"
    if sig in ("LOW", "STRONG"):
        out.append(_ind("Unemployment", "BULLISH", val_str, "Strong labor market"))
    elif sig in ("HIGH", "RISING", "WEAKENING"):
        out.append(_ind("Unemployment", "BEARISH", val_str, "Weakening labor market"))
    else:
        out.append(_ind("Unemployment", "NEUTRAL", val_str, "Normal range"))

    claims = data.get("jobless_claims", {})
    csig = claims.get("signal", "")
    cval = claims.get("value")
    cv_str = f"{cval:.0f}K" if cval is not None else "—"
    if csig in ("LOW", "HEALTHY", "STRONG"):
        out.append(_ind("Jobless Claims", "BULLISH", cv_str, "Low claims — no stress"))
    elif csig in ("HIGH", "RISING", "ELEVATED", "SPIKING"):
        out.append(_ind("Jobless Claims", "BEARISH", cv_str, "Rising claims — recession warning"))
    else:
        out.append(_ind("Jobless Claims", "NEUTRAL", cv_str, "Normal range"))
    return out


def _score_sentiment(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    out = []
    cs = data.get("consumer_sentiment", {})
    sig = cs.get("signal", "")
    val = cs.get("value")
    val_str = f"{val:.1f}" if val is not None else "—"
    if sig in ("HIGH", "STRONG", "OPTIMISTIC"):
        out.append(_ind("Consumer Sentiment", "BULLISH", val_str, "Consumers confident"))
    elif sig in ("LOW", "WEAK", "PESSIMISTIC"):
        out.append(_ind("Consumer Sentiment", "BEARISH", val_str, "Consumers pessimistic"))
    else:
        out.append(_ind("Consumer Sentiment", "NEUTRAL", val_str, "Moderate"))

    ip = data.get("industrial_production", {})
    isig = ip.get("signal", "")
    ival = ip.get("yoy_pct")
    iv_str = f"{ival:+.1f}% YoY" if ival is not None else "—"
    if isig in ("EXPANDING", "STRONG", "GROWING"):
        out.append(_ind("Industrial Production", "BULLISH", iv_str, "Output growing"))
    elif isig in ("CONTRACTING", "DECLINING", "WEAK"):
        out.append(_ind("Industrial Production", "BEARISH", iv_str, "Output declining"))
    else:
        out.append(_ind("Industrial Production", "NEUTRAL", iv_str, "Flat"))
    return out


def _score_leading(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    out = []
    for key, label in [
        ("building_permits", "Building Permits"),
        ("manufacturing_hours", "Mfg Hours"),
        ("financial_conditions", "Financial Conditions (LEI)"),
    ]:
        ind = data.get(key, {})
        sig = ind.get("signal", "")
        val = ind.get("value")
        val_str = f"{val:.1f}" if val is not None else "—"
        if sig in ("POSITIVE", "EXPANDING", "STRONG", "GROWING", "LOOSE", "HEALTHY"):
            out.append(_ind(label, "BULLISH", val_str, f"{label} positive"))
        elif sig in ("NEGATIVE", "CONTRACTING", "DECLINING", "WEAK", "TIGHT"):
            out.append(_ind(label, "BEARISH", val_str, f"{label} weakening"))
        else:
            out.append(_ind(label, "NEUTRAL", val_str, f"{label} mixed"))
    return out


def _score_housing(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    hs = data.get("housing_starts", {})
    sig = hs.get("signal", "")
    yoy = hs.get("yoy_pct")
    val_str = f"{yoy:+.1f}% YoY" if yoy is not None else "—"
    if sig in ("STRONG", "GROWING", "EXPANDING"):
        return [_ind("Housing Starts", "BULLISH", val_str, "Strong starts — leads GDP by 9 months")]
    elif sig in ("WEAK", "DECLINING", "CONTRACTING"):
        return [_ind("Housing Starts", "BEARISH", val_str, "Weak starts — recessionary signal")]
    return [_ind("Housing Starts", "NEUTRAL", val_str, "Flat")]


def _score_eu_sentiment(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    agg = data.get("aggregate_signal", "")
    if agg in ("EXPANDING", "STRONG", "IMPROVING"):
        return [_ind("Global Leading Indicators", "BULLISH", agg, "OECD CLI expanding globally")]
    elif agg in ("CONTRACTING", "DECLINING", "WEAKENING"):
        return [_ind("Global Leading Indicators", "BEARISH", agg, "OECD CLI declining")]
    return [_ind("Global Leading Indicators", "NEUTRAL", agg, "Mixed signals")]


def _score_commodities(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("cg_signal", "")
    ratio = data.get("copper_gold_ratio")
    val_str = f"{ratio:.2f}" if ratio is not None else "—"
    if sig == "RISK_ON":
        return [_ind("Copper/Gold Ratio", "BULLISH", val_str, "Growth optimism — copper outperforming gold")]
    elif sig == "RISK_OFF":
        return [_ind("Copper/Gold Ratio", "BEARISH", val_str, "Risk aversion — gold outperforming copper")]
    return [_ind("Copper/Gold Ratio", "NEUTRAL", val_str, "Neutral")]


def _score_flows(data) -> list[dict]:
    if isinstance(data, Exception) or not data or data.get("error"):
        return []
    regime = data.get("regime", {})
    r = regime.get("regime", "")
    desc = regime.get("description", "")
    if "RISK_ON" in r.upper() or "BULL" in r.upper():
        return [_ind("Capital Flows", "BULLISH", r, "Flows favoring risk assets")]
    elif "RISK_OFF" in r.upper() or "DEFENSE" in r.upper() or "BEAR" in r.upper():
        return [_ind("Capital Flows", "BEARISH", r, "Flows shifting to safety")]
    return [_ind("Capital Flows", "NEUTRAL", r, desc[:60] if desc else "Mixed")]


def _score_margin(data) -> list[dict]:
    if isinstance(data, Exception) or not data:
        return []
    sig = data.get("signal", "")
    yoy = data.get("yoy_change_pct")
    val_str = f"{yoy:+.1f}% YoY" if yoy is not None else "—"
    if sig in ("NORMAL", "HEALTHY"):
        return [_ind("Margin Debt", "BULLISH", val_str, "Normal leverage — no excess")]
    elif sig == "EUPHORIA":
        return [_ind("Margin Debt", "BEARISH", val_str, "Euphoric leverage — late cycle warning")]
    elif sig == "DELEVERAGING":
        return [_ind("Margin Debt", "BEARISH", val_str, "Rapid deleveraging — forced selling risk")]
    return [_ind("Margin Debt", "NEUTRAL", val_str, "Elevated but not extreme")]


# Category assignments
CATEGORIES = {
    "Liquidity": [
        "Financial Conditions", "M2 Money Supply", "Net Liquidity",
        "Fed Funds Rate", "Central Bank Balance Sheets", "Money Velocity",
    ],
    "Credit": [
        "Market Regime", "CCC-BB Spread", "Quality Spread", "Margin Debt",
    ],
    "Valuation": [
        "CAPE Ratio", "Buffett Indicator",
    ],
    "Growth": [
        "Recession Watch", "Housing Starts", "Unemployment", "Jobless Claims",
        "Building Permits", "Mfg Hours", "Industrial Production",
    ],
    "Sentiment": [
        "VIX Level", "VIX Term Structure", "Consumer Sentiment",
        "Global Leading Indicators",
    ],
    "Momentum": [
        "US Dollar (DXY)", "Copper/Gold Ratio", "Capital Flows",
        "CPI Inflation", "Financial Conditions (LEI)",
    ],
}


def _categorize(indicators: list[dict]) -> dict:
    name_to_cat = {}
    for cat, names in CATEGORIES.items():
        for n in names:
            name_to_cat[n] = cat

    cats = {c: [] for c in CATEGORIES}
    uncategorized = []
    for ind in indicators:
        cat = name_to_cat.get(ind["name"])
        if cat:
            cats[cat].append(ind)
        else:
            uncategorized.append(ind)
    if uncategorized:
        cats["Other"] = uncategorized
    return cats


async def get_bull_bear_scorecard() -> dict:
    if "data" in _cache:
        return _cache["data"]

    # Fetch all (all cached internally)
    results = await asyncio.gather(
        get_regime(),
        get_recession_watch(),
        get_financial_conditions(),
        get_vix_term_structure(),
        get_credit_excess(),
        get_quality_spread(),
        get_cape(),
        get_buffett_indicator(),
        get_fed_funds(),
        get_central_banks(),
        get_m2(),
        get_net_liquidity(),
        get_money_velocity(),
        get_dxy(),
        get_inflation(),
        get_labor(),
        get_sentiment(),
        get_leading_indicators(),
        get_housing_starts(),
        get_eu_sentiment(),
        get_commodities(),
        get_capital_flows(),
        get_margin_debt(),
        return_exceptions=True,
    )

    (regime, recession, fin_cond, vix_ts, credit_ex, quality,
     cape, buffett, fed, cb, m2, net_liq, velocity, dxy,
     inflation, labor, sentiment, leading, housing, eu_sent,
     commodities, flows, margin) = results

    # Score all indicators
    all_indicators = []
    all_indicators.extend(_score_regime(regime))
    all_indicators.extend(_score_recession(recession))
    all_indicators.extend(_score_financial_conditions(fin_cond))
    all_indicators.extend(_score_vix_ts(vix_ts))
    all_indicators.extend(_score_credit_excess(credit_ex))
    all_indicators.extend(_score_quality(quality))
    all_indicators.extend(_score_cape(cape))
    all_indicators.extend(_score_buffett(buffett))
    all_indicators.extend(_score_fed(fed))
    all_indicators.extend(_score_central_banks(cb))
    all_indicators.extend(_score_m2(m2))
    all_indicators.extend(_score_net_liquidity(net_liq))
    all_indicators.extend(_score_velocity(velocity))
    all_indicators.extend(_score_dxy(dxy))
    all_indicators.extend(_score_inflation(inflation))
    all_indicators.extend(_score_labor(labor))
    all_indicators.extend(_score_sentiment(sentiment))
    all_indicators.extend(_score_leading(leading))
    all_indicators.extend(_score_housing(housing))
    all_indicators.extend(_score_eu_sentiment(eu_sent))
    all_indicators.extend(_score_commodities(commodities))
    all_indicators.extend(_score_flows(flows))
    all_indicators.extend(_score_margin(margin))

    # Counts
    bull = sum(1 for i in all_indicators if i["signal"] == "BULLISH")
    bear = sum(1 for i in all_indicators if i["signal"] == "BEARISH")
    neut = sum(1 for i in all_indicators if i["signal"] == "NEUTRAL")
    total = len(all_indicators)

    bull_pct = round(bull / total * 100, 1) if total else 0
    bear_pct = round(bear / total * 100, 1) if total else 0

    # Overall signal
    net = bull - bear
    if total > 0:
        ratio = net / total
        if ratio > 0.3:
            overall = "BULLISH"
        elif ratio > 0.1:
            overall = "LEAN_BULLISH"
        elif ratio > -0.1:
            overall = "NEUTRAL"
        elif ratio > -0.3:
            overall = "LEAN_BEARISH"
        else:
            overall = "BEARISH"
    else:
        overall = "UNKNOWN"

    # Categorize
    cats = _categorize(all_indicators)
    category_summary = {}
    for cat, inds in cats.items():
        if not inds:
            continue
        cb_count = sum(1 for i in inds if i["signal"] == "BULLISH")
        cn_count = sum(1 for i in inds if i["signal"] == "NEUTRAL")
        cr_count = sum(1 for i in inds if i["signal"] == "BEARISH")
        c_net = cb_count - cr_count
        if len(inds) > 0 and c_net / len(inds) > 0.2:
            cat_signal = "BULLISH"
        elif len(inds) > 0 and c_net / len(inds) < -0.2:
            cat_signal = "BEARISH"
        else:
            cat_signal = "NEUTRAL"
        category_summary[cat] = {
            "signal": cat_signal,
            "bull": cb_count,
            "neutral": cn_count,
            "bear": cr_count,
            "total": len(inds),
            "indicators": inds,
        }

    # Description
    if overall == "BULLISH":
        desc = f"{bull}/{total} indicators bullish. Liquidity, credit, and growth broadly supportive. Favor risk assets."
    elif overall == "LEAN_BULLISH":
        desc = f"{bull}/{total} indicators bullish. Balance tilts positive but watch for deterioration."
    elif overall == "BEARISH":
        desc = f"{bear}/{total} indicators bearish. Broad weakness across categories. Defensive positioning warranted."
    elif overall == "LEAN_BEARISH":
        desc = f"{bear}/{total} indicators bearish. Caution warranted — headwinds building."
    else:
        desc = f"Mixed signals: {bull} bull, {bear} bear, {neut} neutral out of {total}. No clear directional bias."

    result = {
        "overall_signal": overall,
        "bull_count": bull,
        "bear_count": bear,
        "neutral_count": neut,
        "total": total,
        "bull_pct": bull_pct,
        "bear_pct": bear_pct,
        "net_score": net,
        "categories": category_summary,
        "description": desc,
    }
    _cache["data"] = result
    return result
