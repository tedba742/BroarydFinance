"""
Quantitative Multi-Factor Scoring Engine

Renaissance-inspired approach: no single model explains everything.
Combine multiple weak signals across the entire universe of securities,
normalize cross-sectionally, and produce composite factor scores.

Factors:
  1. Value     — P/E discount to 3Y avg, P/E percentile (lower = cheaper), dividend yield
  2. Quality   — Mauboussin Economic Profit: 5Y ROIC-WACC spread, ROIC sustainability,
                 ROE, margin, buybacks
  3. Momentum  — price vs 200-day moving average (trend-following proxy)
  4. Growth    — earnings growth 3Y, EBIT growth YoY, FCF/share growth, equity growth, PEG efficiency
  5. Risk      — valuation stretch, leverage (net debt / EBITDA), dilution risk,
                 value destroyer penalty (growth with negative ROIC-WACC spread)

Each factor is Z-score normalized across the universe, then combined into
a weighted composite. Scores are 0-100 percentile ranks.
"""
import math
import logging
from dataclasses import dataclass

from config import settings
from services.borsdata_service import get_all_companies
from services.economic_profit_service import compute_metrics as _ep_metrics

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Stats helpers
# ---------------------------------------------------------------------------

def _zscore_array(values: list[float]) -> list[float]:
    """Z-score normalize a list. Returns 0.0 for missing/constant."""
    n = len(values)
    if n < 2:
        return [0.0] * n
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / n
    std = math.sqrt(var) if var > 0 else 1.0
    return [(v - mean) / std for v in values]


def _percentile_rank(value: float, sorted_values: list[float]) -> float:
    """Percentile rank of value within sorted list (0-100)."""
    n = len(sorted_values)
    if n == 0:
        return 50.0
    count_below = sum(1 for v in sorted_values if v < value)
    return round(count_below / n * 100, 1)


def _winsorize(values: list[float | None], lower: float = 1, upper: float = 99) -> list[float | None]:
    """Winsorize at given percentiles to limit outlier impact."""
    valid = sorted(v for v in values if v is not None)
    if len(valid) < 10:
        return values
    lo_idx = max(0, int(len(valid) * lower / 100))
    hi_idx = min(len(valid) - 1, int(len(valid) * upper / 100))
    lo_val = valid[lo_idx]
    hi_val = valid[hi_idx]
    return [
        None if v is None else max(lo_val, min(hi_val, v))
        for v in values
    ]


# ---------------------------------------------------------------------------
# Factor computation
# ---------------------------------------------------------------------------

@dataclass
class FactorScores:
    value: float       # 0-100, higher = cheaper/better value
    quality: float     # 0-100, higher = better quality
    momentum: float    # 0-100, higher = stronger momentum
    growth: float      # 0-100, higher = faster growth
    risk: float        # 0-100, higher = MORE risky
    composite: float   # 0-100, weighted combination (higher = more attractive)


# Factor weights for composite (Renaissance approach: roughly equal, slight quality tilt)
FACTOR_WEIGHTS = {
    "value": 0.25,
    "quality": 0.25,
    "momentum": 0.20,
    "growth": 0.20,
    "risk": -0.10,  # Negative — higher risk penalizes composite
}


def compute_universe_scores() -> dict[str, FactorScores]:
    """Compute factor scores for every company in the Börsdata universe.

    Returns {company_id: FactorScores}.
    Cross-sectional normalization: each factor ranked across the full universe.
    """
    companies = get_all_companies()
    if not companies:
        return {}

    # Deduplicate by name (keep first occurrence — no size field available anymore)
    seen: dict[str, dict] = {}
    for c in companies:
        name = c.get("name", "")
        if name and name not in seen:
            seen[name] = c
    universe = list(seen.values())

    # Filter to investable universe: require at least P/E + one return metric
    def _investable(c: dict) -> bool:
        if c.get("pe_ratio") is None:
            return False
        if c.get("roic") is None and c.get("roe") is None and c.get("profit_margin") is None:
            return False
        return True

    universe = [c for c in universe if _investable(c)]

    if len(universe) < 20:
        return {}

    # --- Extract raw factor inputs ---
    ids = [c.get("id", "") for c in universe]

    pe_ratios = [c.get("pe_ratio") for c in universe]
    pe_3y_avgs = [c.get("pe_3y_avg") for c in universe]
    div_yields = [c.get("dividend_yield") for c in universe]
    profit_margins = [c.get("profit_margin") for c in universe]
    share_changes = [c.get("share_change_3y") for c in universe]
    roics = [c.get("roic") for c in universe]
    roes = [c.get("roe") for c in universe]
    # Economic Profit metrics (Mauboussin): through-cycle ROIC - WACC spread
    ep_metrics_list = [_ep_metrics(c) for c in universe]
    ep_spread_5y = [m.ep_spread_5y for m in ep_metrics_list]
    ep_spread_current = [m.ep_spread_current for m in ep_metrics_list]
    ep_sustainability = [m.ep_sustainability for m in ep_metrics_list]
    ep_quadrants = [m.quadrant for m in ep_metrics_list]
    # Price vs 200-day MA as a momentum proxy (percent above/below MA200)
    ma_momentum: list[float | None] = []
    for c in universe:
        px = c.get("price")
        ma = c.get("ma_200d")
        if px is not None and ma is not None and ma > 0:
            ma_momentum.append((px / ma - 1.0) * 100)
        else:
            ma_momentum.append(None)
    earnings_growth = [c.get("earnings_growth_3y") for c in universe]
    ebit_growth = [c.get("ebit_growth_yoy") for c in universe]
    fcf_growth = [c.get("fcf_per_share_growth_1y") for c in universe]
    equity_growth = [c.get("equity_growth_3y") for c in universe]
    peg_ratios = [c.get("peg_ratio") for c in universe]
    net_debt_ebitda = [c.get("net_debt_ebitda") for c in universe]

    # Winsorize to cap outliers
    pe_ratios = _winsorize(pe_ratios)
    earnings_growth = _winsorize(earnings_growth, 2, 98)
    ebit_growth = _winsorize(ebit_growth, 2, 98)
    fcf_growth = _winsorize(fcf_growth, 2, 98)
    equity_growth = _winsorize(equity_growth, 2, 98)
    roics = _winsorize(roics, 2, 98)
    roes = _winsorize(roes, 2, 98)
    ma_momentum = _winsorize(ma_momentum)
    net_debt_ebitda = _winsorize(net_debt_ebitda)
    # EP spreads: ROIC values from emerging-market small caps can be absurd
    # (e.g. 8000%+ on tiny invested capital). Winsorize hard so they don't
    # dominate z-scores.
    ep_spread_5y = _winsorize(ep_spread_5y, 2, 98)
    ep_spread_current = _winsorize(ep_spread_current, 2, 98)

    n = len(universe)

    # --- Compute per-factor raw scores ---

    # VALUE FACTOR: lower P/E = better, P/E discount to 3Y avg, higher dividend = better
    value_raw: list[float] = []
    for i in range(n):
        signals = []
        pe = pe_ratios[i]
        pe3y = pe_3y_avgs[i]

        # P/E signal (inverted — lower P/E = higher score)
        if pe is not None and 0 < pe < 200:
            signals.append(-pe)  # Negative so lower P/E → higher value
        # P/E discount to 3Y avg
        if pe is not None and pe3y is not None and pe3y > 0 and 0 < pe < 200:
            discount = (pe3y - pe) / pe3y  # positive = cheaper than avg
            signals.append(discount * 100)
        # Dividend yield
        div = div_yields[i]
        if div is not None and div >= 0:
            signals.append(div)

        value_raw.append(sum(signals) / len(signals) if signals else 0.0)

    # QUALITY FACTOR: Mauboussin Economic Profit — the through-cycle ROIC-WACC
    # spread is the #1 signal. Sustainability (is today's ROIC consistent with
    # the 5Y average?) matters almost as much. Margins, ROE and buybacks are
    # secondary quality signals.
    quality_raw: list[float] = []
    for i in range(n):
        signals = []

        # PRIMARY: 5Y through-cycle ROIC - WACC spread (the EP rate)
        s5 = ep_spread_5y[i]
        if s5 is not None:
            signals.append(s5 * 1.5)  # heavy weight — this is the core EP signal

        # Current spread (single-year, noisier) as a confirmation signal
        sc_curr = ep_spread_current[i]
        if sc_curr is not None:
            signals.append(sc_curr * 0.5)

        # Sustainability: penalize if current ROIC is far from 5Y average.
        # We want ratio ≈ 1.0; big deviations imply one-off effects or fade.
        sus = ep_sustainability[i]
        if sus is not None and sus > 0:
            # |log(sus)| is 0 when sus=1, grows symmetrically in both directions
            deviation = abs(math.log(sus)) if sus > 0 else 1.0
            signals.append(-deviation * 10)  # penalty scaled so |log|=1 → -10

        roe = roes[i]
        if roe is not None:
            signals.append(roe * 0.3)

        margin = profit_margins[i]
        if margin is not None:
            signals.append(margin * 0.5)

        sc = share_changes[i]
        if sc is not None:
            # Negative share change = buybacks = good quality signal
            signals.append(-sc * 5)

        # Having positive earnings is a baseline quality signal
        pe = pe_ratios[i]
        if pe is not None and pe > 0:
            signals.append(10)
        elif pe is not None and pe < 0:
            signals.append(-10)

        quality_raw.append(sum(signals) / len(signals) if signals else 0.0)

    # MOMENTUM FACTOR: price vs 200-day moving average (trend-following)
    momentum_raw: list[float] = []
    for i in range(n):
        m = ma_momentum[i]
        # Positive = price above MA200 (uptrend); negative = downtrend
        momentum_raw.append(m if m is not None else 0.0)

    # GROWTH FACTOR: earnings growth 3Y, EBIT growth, FCF growth, equity growth, PEG
    growth_raw: list[float] = []
    for i in range(n):
        signals = []
        eg = earnings_growth[i]
        if eg is not None:
            signals.append(eg)

        ebit = ebit_growth[i]
        if ebit is not None:
            signals.append(ebit * 0.5)

        fcf = fcf_growth[i]
        if fcf is not None:
            signals.append(fcf * 0.5)

        eq = equity_growth[i]
        if eq is not None:
            signals.append(eq * 0.5)

        peg = peg_ratios[i]
        if peg is not None and 0 < peg < 10:
            # Lower PEG = more growth per unit of valuation = better
            signals.append((3.0 - peg) * 10)  # PEG 1 → +20, PEG 3 → 0

        growth_raw.append(sum(signals) / len(signals) if signals else 0.0)

    # RISK FACTOR: higher = more risky
    risk_raw: list[float] = []
    for i in range(n):
        signals = []
        pe = pe_ratios[i]
        pe3y = pe_3y_avgs[i]

        # Valuation stretch (high P/E vs history = risk)
        if pe is not None and pe3y is not None and pe3y > 0:
            stretch = (pe - pe3y) / pe3y * 100
            if stretch > 0:
                signals.append(stretch)

        # Leverage risk: high net debt / EBITDA
        nd = net_debt_ebitda[i]
        if nd is not None and nd > 2:
            signals.append(nd * 10)  # 3x leverage → 30 risk points

        # VALUE DESTROYER penalty: the Mauboussin warning.
        # A company growing fast with ROIC below WACC is destroying value
        # with every dollar reinvested. This is the most dangerous profile.
        if ep_quadrants[i] == "value_destroyer":
            signals.append(40)  # heavy risk penalty
        # Negative spread (even without growth) is a persistent red flag.
        s5 = ep_spread_5y[i]
        if s5 is not None and s5 < 0:
            signals.append(abs(s5) * 2)

        # ROIC fade risk: current ROIC far below 5Y avg = business eroding
        sus = ep_sustainability[i]
        if sus is not None and 0 < sus < 0.7:
            signals.append((0.7 - sus) * 50)  # 0.5 → +10, 0.3 → +20

        # Price below 200d MA = downtrend risk
        m = ma_momentum[i]
        if m is not None and m < -10:
            signals.append(abs(m))

        # Dilution risk
        sc = share_changes[i]
        if sc is not None and sc > 3:
            signals.append(sc)

        # Unprofitable
        if pe is not None and pe < 0:
            signals.append(20)

        risk_raw.append(sum(signals) / len(signals) if signals else 0.0)

    # --- Z-score normalize each factor ---
    value_z = _zscore_array(value_raw)
    quality_z = _zscore_array(quality_raw)
    momentum_z = _zscore_array(momentum_raw)
    growth_z = _zscore_array(growth_raw)
    risk_z = _zscore_array(risk_raw)

    # --- Convert Z-scores to percentile ranks ---
    sorted_value = sorted(value_z)
    sorted_quality = sorted(quality_z)
    sorted_momentum = sorted(momentum_z)
    sorted_growth = sorted(growth_z)
    sorted_risk = sorted(risk_z)

    # --- Compute composite and build results ---
    results: dict[str, FactorScores] = {}

    for i in range(n):
        v_pct = _percentile_rank(value_z[i], sorted_value)
        q_pct = _percentile_rank(quality_z[i], sorted_quality)
        m_pct = _percentile_rank(momentum_z[i], sorted_momentum)
        g_pct = _percentile_rank(growth_z[i], sorted_growth)
        r_pct = _percentile_rank(risk_z[i], sorted_risk)

        # Composite: weighted sum of factor percentiles
        composite = (
            FACTOR_WEIGHTS["value"] * v_pct
            + FACTOR_WEIGHTS["quality"] * q_pct
            + FACTOR_WEIGHTS["momentum"] * m_pct
            + FACTOR_WEIGHTS["growth"] * g_pct
            + FACTOR_WEIGHTS["risk"] * r_pct  # Negative weight
        )
        # Rescale composite to 0-100
        composite = max(0, min(100, composite))

        results[ids[i]] = FactorScores(
            value=v_pct,
            quality=q_pct,
            momentum=m_pct,
            growth=g_pct,
            risk=r_pct,
            composite=round(composite, 1),
        )

    return results


def get_scores_for_stocks(stock_ids: list[str]) -> dict[str, dict]:
    """Get factor scores for specific stocks. Returns {id: {factor_scores + metadata}}."""
    all_scores = compute_universe_scores()
    if not all_scores:
        return {}

    # Universe stats for context
    all_composites = [s.composite for s in all_scores.values()]
    universe_size = len(all_composites)
    universe_mean = round(sum(all_composites) / universe_size, 1) if universe_size else 50

    result = {}
    for sid in stock_ids:
        scores = all_scores.get(sid)
        if scores:
            result[sid] = {
                "value_score": scores.value,
                "quality_score": scores.quality,
                "momentum_score": scores.momentum,
                "growth_score": scores.growth,
                "risk_score": scores.risk,
                "composite_score": scores.composite,
                "universe_size": universe_size,
                "universe_mean_composite": universe_mean,
            }

    return result


def compute_portfolio_risk(stock_ids: list[str]) -> dict:
    """Portfolio-level risk analysis when multiple stocks are selected.

    Computes factor exposures, concentration, and diversification signals.
    """
    scores = get_scores_for_stocks(stock_ids)
    if len(scores) < 2:
        return {}

    score_list = list(scores.values())
    n = len(score_list)

    # Average factor exposures
    avg_value = round(sum(s["value_score"] for s in score_list) / n, 1)
    avg_quality = round(sum(s["quality_score"] for s in score_list) / n, 1)
    avg_momentum = round(sum(s["momentum_score"] for s in score_list) / n, 1)
    avg_growth = round(sum(s["growth_score"] for s in score_list) / n, 1)
    avg_risk = round(sum(s["risk_score"] for s in score_list) / n, 1)
    avg_composite = round(sum(s["composite_score"] for s in score_list) / n, 1)

    # Factor concentration: std dev of factor scores within portfolio
    # Low std = concentrated in similar factor profile
    def _std(vals: list[float]) -> float:
        m = sum(vals) / len(vals)
        return round(math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals)), 1)

    value_spread = _std([s["value_score"] for s in score_list])
    quality_spread = _std([s["quality_score"] for s in score_list])
    momentum_spread = _std([s["momentum_score"] for s in score_list])

    # Diversification score: average spread across factors (higher = more diversified)
    diversification = round((value_spread + quality_spread + momentum_spread) / 3, 1)

    # Factor tilt detection
    tilts = []
    if avg_value >= 70:
        tilts.append("Strong Value tilt")
    elif avg_value <= 30:
        tilts.append("Anti-Value (expensive stocks)")
    if avg_momentum >= 70:
        tilts.append("Strong Momentum tilt")
    elif avg_momentum <= 30:
        tilts.append("Contrarian/mean-reversion")
    if avg_quality >= 70:
        tilts.append("High Quality tilt")
    if avg_risk >= 70:
        tilts.append("HIGH RISK portfolio")
    elif avg_risk <= 30:
        tilts.append("Low Risk / Defensive")

    return {
        "num_stocks": n,
        "avg_composite": avg_composite,
        "factor_exposures": {
            "value": avg_value,
            "quality": avg_quality,
            "momentum": avg_momentum,
            "growth": avg_growth,
            "risk": avg_risk,
        },
        "factor_diversification": diversification,
        "factor_tilts": tilts if tilts else ["Balanced factor exposure"],
        "signals": {
            "value_spread": value_spread,
            "quality_spread": quality_spread,
            "momentum_spread": momentum_spread,
        },
    }
