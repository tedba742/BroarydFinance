"""
Market Temperature — Howard Marks cycle position composite.
Combines financial conditions, VIX term structure, credit excess, and quality spread
into a single "where are we in the cycle" reading.

Score range: -10 (extreme fear) to +10 (extreme greed).
Positive = excess/complacency (Marks: be cautious).
Negative = fear/distress (Marks: be aggressive).
"""
import asyncio
import logging

from cachetools import TTLCache

from services.financial_conditions_service import get_financial_conditions
from services.vix_term_structure_service import get_vix_term_structure
from services.credit_excess_service import get_credit_excess
from services.quality_spread_service import get_quality_spread

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=2, ttl=900)  # 15 min


def _score_nfci(nfci_val: float | None) -> tuple[int, str]:
    """Score NFCI: loose = hot (+), tight = cold (-)."""
    if nfci_val is None:
        return 0, "No data"
    if nfci_val < -0.5:
        return 3, "Very loose — excess building"
    if nfci_val < 0:
        return 1, "Loose — easy conditions"
    if nfci_val < 0.5:
        return -1, "Tight — some constraint"
    return -3, "Very tight — distress"


def _score_vix(structure: str, percentile: float | None) -> tuple[int, str]:
    """Score VIX term structure: contango = complacent (+), backwardation = fear (-)."""
    base = 0
    if structure == "CONTANGO":
        base = 2
        label = "Contango — complacency"
    elif structure == "BACKWARDATION":
        base = -2
        label = "Backwardation — fear"
    else:
        label = "Flat — transitional"

    # Boost if VIX percentile is extreme
    if percentile is not None:
        if percentile < 15:
            base = min(base + 1, 3)
            label += ", VIX unusually low"
        elif percentile > 85:
            base = max(base - 1, -3)
            label += ", VIX unusually high"

    return base, label


def _score_credit(signal: str, percentile: float | None) -> tuple[int, str]:
    """Score CCC-BB differential: tight = greedy (+), wide = fearful (-)."""
    scores = {
        "EXTREME_GREED": (3, "CCC-BB very tight — peak greed"),
        "GREEDY": (2, "CCC-BB tight — risk appetite high"),
        "NEUTRAL": (0, "CCC-BB normal"),
        "CAUTIOUS": (-1, "CCC-BB widening — caution"),
        "FEARFUL": (-3, "CCC-BB wide — fear in credit"),
    }
    return scores.get(signal, (0, "No data"))


def _score_quality(spread: float | None, percentile: float | None) -> tuple[int, str]:
    """Score BAA-AAA quality spread: tight = complacent (+), wide = stressed (-)."""
    if spread is None:
        return 0, "No data"
    # BAA-AAA typical range: 0.5 (very tight) to 3.0+ (stress)
    if spread < 0.7:
        return 2, "Very tight — investors ignoring quality"
    if spread < 1.0:
        return 1, "Tight — risk appetite elevated"
    if spread < 1.5:
        return 0, "Normal range"
    if spread < 2.5:
        return -1, "Widening — some stress"
    return -3, "Very wide — credit stress"


LABELS = {
    (8, 10): ("SCORCHING", "Extreme excess. Near cycle top. Marks: 'Move forward, but with caution.'"),
    (5, 7): ("HOT", "Elevated risk appetite, complacency high. Marks: 'The less prudence with which others conduct their affairs, the greater the prudence with which we should conduct our own.'"),
    (2, 4): ("WARM", "Above-average optimism. Not dangerous yet but getting there."),
    (-1, 1): ("NEUTRAL", "Balanced conditions. Neither extreme fear nor greed."),
    (-4, -2): ("COOL", "Caution emerging, conditions tightening. Opportunities may be forming."),
    (-7, -5): ("COLD", "Fear elevated, credit stressed. Marks: 'The best deals are available when the market is most fearful.'"),
    (-10, -8): ("FREEZING", "Extreme distress. Generational buying opportunity. Marks: 'Buy when others are despondent.'"),
}


def _get_label(score: int) -> tuple[str, str]:
    for (lo, hi), (label, desc) in LABELS.items():
        if lo <= score <= hi:
            return label, desc
    return "NEUTRAL", ""


async def get_market_temperature() -> dict:
    if "data" in _cache:
        return _cache["data"]

    # Fetch all sub-indicators (cached, so no duplicate work)
    fin_cond, vix_ts, credit, quality = await asyncio.gather(
        get_financial_conditions(),
        get_vix_term_structure(),
        get_credit_excess(),
        get_quality_spread(),
        return_exceptions=True,
    )

    components = []
    total_score = 0

    # 1. Financial Conditions
    if not isinstance(fin_cond, Exception):
        nfci_val = fin_cond.get("nfci", {}).get("value")
        s, reason = _score_nfci(nfci_val)
        total_score += s
        components.append({
            "name": "Financial Conditions (NFCI)",
            "score": s,
            "reason": reason,
            "value": nfci_val,
        })

    # 2. VIX Term Structure
    if not isinstance(vix_ts, Exception):
        s, reason = _score_vix(
            vix_ts.get("structure", "UNKNOWN"),
            vix_ts.get("percentile"),
        )
        total_score += s
        components.append({
            "name": "VIX Term Structure",
            "score": s,
            "reason": reason,
            "value": vix_ts.get("ratio_spot_3m"),
        })

    # 3. Credit Excess (CCC-BB)
    if not isinstance(credit, Exception):
        s, reason = _score_credit(
            credit.get("signal", "UNKNOWN"),
            credit.get("percentile"),
        )
        total_score += s
        components.append({
            "name": "Credit Excess (CCC-BB)",
            "score": s,
            "reason": reason,
            "value": credit.get("ccc_bb_differential"),
        })

    # 4. Quality Spread (BAA-AAA)
    if not isinstance(quality, Exception):
        s, reason = _score_quality(
            quality.get("spread"),
            quality.get("percentile"),
        )
        total_score += s
        components.append({
            "name": "Quality Spread (BAA-AAA)",
            "score": s,
            "reason": reason,
            "value": quality.get("spread"),
        })

    # Clamp to range
    total_score = max(-10, min(10, total_score))
    temperature, temp_desc = _get_label(total_score)

    result = {
        "score": total_score,
        "max_score": 10,
        "min_score": -10,
        "temperature": temperature,
        "description": temp_desc,
        "components": components,
        "n_components": len(components),
    }
    _cache["data"] = result
    return result
