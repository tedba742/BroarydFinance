"""
Economic Profit service — Mauboussin-style value creation analysis.

Economic Profit = (ROIC - WACC) × Invested Capital
                = NOPAT - (Invested Capital × WACC)

We can't compute dollar EP (no IC / NOPAT from Börsdata), but we can compute
the ROIC - WACC spread, which is the key signal for value creation. The
through-cycle version (ROIC 5Y avg - WACC) is more robust than the current
single-year ROIC.

Quadrant classification (Mauboussin's 2×2):
  - Compounder     : high spread + growing          → growth creates value
  - Cash Cow       : high spread + not growing      → stable excess returns
  - Value Destroyer: negative spread + growing      → growth destroys value
  - Dead Money     : negative spread + not growing  → avoid
  - Neutral        : in between

WACC is a single universal proxy (config.default_wacc_pct, default 8%).
This is crude — a utility is really ~5%, a cyclical industrial ~10% — but
for relative ranking across the universe it's adequate. Sector-tier WACC
could be added later if we get sector data.
"""
import logging
from dataclasses import dataclass, asdict

from config import settings
from services.borsdata_service import get_all_companies

logger = logging.getLogger(__name__)


Quadrant = str  # "compounder" | "cash_cow" | "value_destroyer" | "dead_money" | "neutral" | "unknown"


@dataclass
class EPMetrics:
    wacc_used: float
    ep_spread_current: float | None   # roic - wacc (percentage points)
    ep_spread_5y: float | None        # roic_5y_avg - wacc (through-cycle)
    ep_sustainability: float | None   # roic / roic_5y_avg; ~1.0 = stable
    quadrant: Quadrant


def _classify_quadrant(
    spread_5y: float | None,
    growth_3y: float | None,
    spread_threshold: float,
    growth_threshold: float,
) -> Quadrant:
    """Mauboussin 2×2. spread_5y is the through-cycle ROIC - WACC."""
    if spread_5y is None:
        return "unknown"

    growing = growth_3y is not None and growth_3y >= growth_threshold

    if spread_5y >= spread_threshold:
        return "compounder" if growing else "cash_cow"
    if spread_5y <= 0:
        return "value_destroyer" if growing else "dead_money"
    return "neutral"


def compute_metrics(c: dict, wacc: float | None = None) -> EPMetrics:
    """Compute EP metrics for a single company dict from borsdata_service."""
    w = wacc if wacc is not None else settings.default_wacc_pct
    roic = c.get("roic")
    roic_5y = c.get("roic_5y_avg")
    growth = c.get("earnings_growth_3y")

    spread_current = roic - w if roic is not None else None
    spread_5y = roic_5y - w if roic_5y is not None else None

    sustainability: float | None = None
    if roic is not None and roic_5y is not None and roic_5y != 0:
        sustainability = roic / roic_5y

    quadrant = _classify_quadrant(
        spread_5y,
        growth,
        settings.ep_quadrant_spread_threshold,
        settings.ep_quadrant_growth_threshold,
    )

    return EPMetrics(
        wacc_used=w,
        ep_spread_current=spread_current,
        ep_spread_5y=spread_5y,
        ep_sustainability=sustainability,
        quadrant=quadrant,
    )


def compute_metrics_dict(c: dict, wacc: float | None = None) -> dict:
    """Same as compute_metrics but returns a dict for JSON serialization."""
    return asdict(compute_metrics(c, wacc))


def enrich_companies(companies: list[dict], wacc: float | None = None) -> list[dict]:
    """Return copies of each company dict with EP metrics merged in."""
    out: list[dict] = []
    for c in companies:
        enriched = dict(c)
        enriched.update(compute_metrics_dict(c, wacc))
        out.append(enriched)
    return out


def get_universe_ep_stats(wacc: float | None = None) -> dict:
    """Aggregate EP distribution across the Börsdata universe.

    Returns counts per quadrant, % of companies creating economic value,
    and median spreads. Used by the AI macro snapshot.
    """
    w = wacc if wacc is not None else settings.default_wacc_pct
    companies = get_all_companies()
    if not companies:
        return {
            "wacc_used": w,
            "universe_size": 0,
            "quadrants": {},
            "pct_value_creators": None,
            "median_spread_current": None,
            "median_spread_5y": None,
        }

    # Deduplicate by name
    seen: dict[str, dict] = {}
    for c in companies:
        name = c.get("name", "")
        if name and name not in seen:
            seen[name] = c
    unique = list(seen.values())

    enriched = enrich_companies(unique, w)

    # Quadrant distribution
    quadrant_counts: dict[str, int] = {
        "compounder": 0,
        "cash_cow": 0,
        "value_destroyer": 0,
        "dead_money": 0,
        "neutral": 0,
        "unknown": 0,
    }
    for c in enriched:
        q = c.get("quadrant", "unknown")
        quadrant_counts[q] = quadrant_counts.get(q, 0) + 1

    classified = len(enriched) - quadrant_counts["unknown"]
    value_creators = quadrant_counts["compounder"] + quadrant_counts["cash_cow"]
    pct_value_creators = (
        round(value_creators / classified * 100, 1) if classified else None
    )

    def _median(vals: list[float]) -> float | None:
        vals = sorted(v for v in vals if v is not None)
        if not vals:
            return None
        mid = len(vals) // 2
        return round(
            vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2, 2
        )

    median_current = _median([c.get("ep_spread_current") for c in enriched])
    median_5y = _median([c.get("ep_spread_5y") for c in enriched])

    return {
        "wacc_used": w,
        "universe_size": len(unique),
        "classified": classified,
        "quadrants": quadrant_counts,
        "pct_value_creators": pct_value_creators,
        "median_spread_current": median_current,
        "median_spread_5y": median_5y,
    }


def top_value_creators(limit: int = 30, wacc: float | None = None) -> list[dict]:
    """Return the top N companies by 5Y through-cycle ROIC-WACC spread."""
    companies = get_all_companies()
    if not companies:
        return []

    seen: dict[str, dict] = {}
    for c in companies:
        name = c.get("name", "")
        if name and name not in seen:
            seen[name] = c

    enriched = enrich_companies(list(seen.values()), wacc)
    # Only compounders and cash cows with a 5Y spread reading
    eligible = [c for c in enriched if c.get("ep_spread_5y") is not None]
    eligible.sort(key=lambda c: c["ep_spread_5y"], reverse=True)
    return eligible[:limit]
