"""
AI Analysis Service — split-call architecture for macro and stock analysis.

Architecture:
  Macro flow:  gather snapshot → Ollama macro analysis → markdown
  Stock flow:  Börsdata fundamentals + 8-lens web research → compress → Ollama structured analysis → JSON per stock

Requires: Ollama running at localhost:11434 with a model pulled.
"""
import json
import logging
import re
from datetime import date
from pathlib import Path

import httpx
from cachetools import TTLCache

from config import settings
from services.regime_service import get_regime
from services.cape_service import get_cape
from services.buffett_service import get_buffett_indicator
from services.fed_funds_service import get_fed_funds
from services.central_bank_service import get_central_banks
from services.margin_debt_service import get_margin_debt
from services.m2_service import get_m2
from services.dxy_service import get_dxy
from services.sentiment_service import get_sentiment
from services.credit_health_service import get_credit_health
from services.commodity_service import get_commodities
from services.currency_service import get_all_currencies
from services.inflation_service import get_inflation
from services.labor_service import get_labor
from services.bond_aggregator import get_all_bonds
from services.erp_calculator import calculate_all_erp
from services.web_research_service import research_companies
from services.borsdata_service import get_all_companies
from services.quant_scoring_service import get_scores_for_stocks, compute_portfolio_risk
from services.leading_indicators_service import get_leading_indicators
from services.correlation_service import get_correlation_matrix
from services.capital_flow_service import get_capital_flows
from services.cycle_service import get_cycle_analysis
from services.edgar_service import get_company_filings
from services.price_history_service import get_price_history, resolve_ticker

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=16, ttl=1800)

OLLAMA_URL = "http://localhost:11434/api/generate"

PRINCIPLES_PATH = Path(__file__).parent.parent / "data" / "book_extracts" / "investment_principles.txt"


def _load_investment_principles() -> str:
    try:
        return PRINCIPLES_PATH.read_text()
    except FileNotFoundError:
        logger.warning("Investment principles file not found at %s", PRINCIPLES_PATH)
        return ""


# ---------------------------------------------------------------------------
# Ollama helper
# ---------------------------------------------------------------------------

async def _ollama_call(prompt: str, *, num_predict: int = 4096, temperature: float = 0.3,
                       timeout: float = 180.0) -> str:
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.post(OLLAMA_URL, json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": num_predict,
                    "num_ctx": 16384,
                },
            })
            if r.status_code != 200:
                logger.error("Ollama returned %d", r.status_code)
                return ""
            return r.json().get("response", "")
    except httpx.ConnectError:
        logger.error("Could not connect to Ollama at localhost:11434")
        return ""
    except Exception as e:
        logger.error("Ollama call failed: %s", e)
        return ""


# ---------------------------------------------------------------------------
# Macro snapshot
# ---------------------------------------------------------------------------

async def _gather_macro_snapshot() -> str:
    try:
        regime = await get_regime()
        cape = await get_cape()
        buffett = await get_buffett_indicator()
        fed = await get_fed_funds()
        cb = await get_central_banks()
        md = await get_margin_debt()
        m2 = await get_m2()
        dxy = await get_dxy()
        sent = await get_sentiment()
        credit = await get_credit_health()
        comm = await get_commodities()
        fx = await get_all_currencies()
        infl = await get_inflation()
        labor = await get_labor()
        bonds = await get_all_bonds()
        erp_result = await calculate_all_erp()
        leading = await get_leading_indicators()
        corr = await get_correlation_matrix()
        flows = await get_capital_flows()
        cycles = await get_cycle_analysis()
    except Exception as e:
        logger.error("Failed to gather macro data: %s", e)
        return "Error gathering macro data."

    lines = [
        f"=== MACRO SNAPSHOT — {date.today().isoformat()} ===",
        "",
        "## Market Regime",
        f"Overall: {regime.get('regime', '?')} — {regime.get('regime_description', '')}",
        f"VIX: {regime.get('vix')} ({regime.get('vix_signal')})",
        f"HY Credit Spread: {regime.get('hy_spread')}% ({regime.get('hy_signal')})",
        f"Yield Curve 2Y/10Y Spread: {regime.get('yield_spread')}% ({regime.get('yield_spread_signal')})",
        "",
        "## Valuation",
        f"Shiller CAPE: {cape.get('ratio')}x (signal: {cape.get('signal')}, historical mean: {cape.get('mean')}x)",
        f"Buffett Indicator: {buffett.get('ratio')}% (signal: {buffett.get('signal')})",
        f"  US Market Cap: ${buffett.get('market_cap_t')}T | GDP: ${buffett.get('gdp_t')}T",
        "",
        "## Monetary Policy & Liquidity",
        f"Fed Funds Rate: {fed.get('rate')}% (trend: {fed.get('trend')})",
        f"M2 Money Supply: ${m2.get('level_t')}T (YoY: {m2.get('yoy_pct')}%, signal: {m2.get('signal')})",
        f"DXY Dollar Index: {dxy.get('level')} (signal: {dxy.get('signal')})",
        f"  DXY changes — 1D: {dxy.get('change_1d')}%, 1W: {dxy.get('change_1w')}%, 1M: {dxy.get('change_1m')}%, 3M: {dxy.get('change_3m')}%",
        f"Fed Balance Sheet: ${cb.get('fed', {}).get('current_t')}T (from peak: {cb.get('fed', {}).get('from_peak_pct')}%, 1Y: {cb.get('fed', {}).get('change_1y_pct')}%)",
        f"ECB Balance Sheet: €{cb.get('ecb', {}).get('current_t')}T (from peak: {cb.get('ecb', {}).get('from_peak_pct')}%, 1Y: {cb.get('ecb', {}).get('change_1y_pct')}%)",
        "",
        "## Global Bond Yields",
    ]

    # Group bonds by country, show key tenors (2Y, 10Y, 30Y)
    KEY_TENORS = {"2Y", "5Y", "10Y", "30Y"}
    bonds_by_country: dict[str, list] = {}
    for b in bonds:
        if b.stale or b.current_yield is None:
            continue
        if b.tenor not in KEY_TENORS:
            continue
        bonds_by_country.setdefault(b.country, []).append(b)

    COUNTRY_NAMES = {
        "US": "United States", "DE": "Germany", "GB": "United Kingdom",
        "JP": "Japan", "SE": "Sweden", "FR": "France", "NL": "Netherlands",
        "NO": "Norway", "DK": "Denmark", "FI": "Finland",
    }
    TENOR_ORDER = {"2Y": 0, "5Y": 1, "10Y": 2, "30Y": 3}
    for country in ["US", "DE", "GB", "JP", "SE", "FR", "NO"]:
        cty_bonds = bonds_by_country.get(country, [])
        if not cty_bonds:
            continue
        cty_bonds.sort(key=lambda b: TENOR_ORDER.get(b.tenor, 9))
        parts = []
        for b in cty_bonds:
            chg_parts = []
            if b.change_1w is not None:
                chg_parts.append(f"1W:{b.change_1w:+.0f}bp")
            if b.change_1m is not None:
                chg_parts.append(f"1M:{b.change_1m:+.0f}bp")
            if b.change_3m is not None:
                chg_parts.append(f"3M:{b.change_3m:+.0f}bp")
            chg = f" ({', '.join(chg_parts)})" if chg_parts else ""
            parts.append(f"{b.tenor}:{b.current_yield:.2f}%{chg}")
        lines.append(f"  {COUNTRY_NAMES.get(country, country)}: {' | '.join(parts)}")

    # Yield curve slopes (from bonds data)
    us_2y = next((b.current_yield for b in bonds if b.country == "US" and b.tenor == "2Y" and not b.stale), None)
    us_10y = next((b.current_yield for b in bonds if b.country == "US" and b.tenor == "10Y" and not b.stale), None)
    us_30y = next((b.current_yield for b in bonds if b.country == "US" and b.tenor == "30Y" and not b.stale), None)
    de_2y = next((b.current_yield for b in bonds if b.country == "DE" and b.tenor == "2Y" and not b.stale), None)
    de_10y = next((b.current_yield for b in bonds if b.country == "DE" and b.tenor == "10Y" and not b.stale), None)

    if us_2y is not None and us_10y is not None:
        spread_2_10 = round(us_10y - us_2y, 2)
        curve_shape = "inverted" if spread_2_10 < 0 else "flat" if spread_2_10 < 0.25 else "normal"
        lines.append(f"  US 2Y/10Y Spread: {spread_2_10:+.2f}% ({curve_shape})")
    if us_10y is not None and us_30y is not None:
        spread_10_30 = round(us_30y - us_10y, 2)
        lines.append(f"  US 10Y/30Y Spread: {spread_10_30:+.2f}%")
    if de_2y is not None and de_10y is not None:
        de_spread = round(de_10y - de_2y, 2)
        lines.append(f"  DE 2Y/10Y Spread: {de_spread:+.2f}%")

    # ERP section
    erp_data = erp_result.erp_data if hasattr(erp_result, "erp_data") else erp_result.get("erp_data", [])
    if erp_data:
        lines.extend(["", "## Equity Risk Premium (Earnings Yield − 10Y Bond Yield)"])
        for e in erp_data:
            erp_val = getattr(e, "erp", None) if hasattr(e, "erp") else e.get("erp")
            if erp_val is None:
                continue
            idx = getattr(e, "index_name", "") if hasattr(e, "index_name") else e.get("index_name", "")
            pe = getattr(e, "pe_ratio", None) if hasattr(e, "pe_ratio") else e.get("pe_ratio")
            ey = getattr(e, "earnings_yield", None) if hasattr(e, "earnings_yield") else e.get("earnings_yield")
            by = getattr(e, "bond_yield_10y", None) if hasattr(e, "bond_yield_10y") else e.get("bond_yield_10y")
            sig = getattr(e, "signal", "?") if hasattr(e, "signal") else e.get("signal", "?")
            hist = getattr(e, "historical_avg_erp", None) if hasattr(e, "historical_avg_erp") else e.get("historical_avg_erp")
            tina = getattr(e, "tina_active", False) if hasattr(e, "tina_active") else e.get("tina_active", False)
            dur = getattr(e, "duration_warning", False) if hasattr(e, "duration_warning") else e.get("duration_warning", False)

            pe_str = f"P/E:{pe:.1f}x" if pe else "P/E:—"
            ey_str = f"EY:{ey:.2f}%" if ey else "EY:—"
            by_str = f"10Y:{by:.2f}%" if by else "10Y:—"
            erp_str = f"ERP:{erp_val:+.2f}%"
            hist_str = f"(hist avg: {hist:.1f}%)" if hist else ""
            flags = []
            if tina:
                flags.append("TINA")
            if dur:
                flags.append("DURATION-WARNING")
            flag_str = f" [{', '.join(flags)}]" if flags else ""

            lines.append(f"  {idx}: {pe_str} | {ey_str} | {by_str} | {erp_str} {hist_str} — signal: {sig}{flag_str}")

    lines.extend([
        "",
        "## Leverage & Speculation",
        f"Margin Debt: ${md.get('level_bn')}B (YoY: {md.get('yoy_change_pct')}%, QoQ: {md.get('qoq_change_pct')}%, signal: {md.get('signal')})",
        "",
        "## Economic Sentiment",
        f"Consumer Sentiment (UMich): {sent.get('consumer_sentiment', {}).get('value')} ({sent.get('consumer_sentiment', {}).get('signal')})",
        f"Industrial Production: {sent.get('industrial_production', {}).get('value')} (YoY: {sent.get('industrial_production', {}).get('yoy_pct')}%, signal: {sent.get('industrial_production', {}).get('signal')})",
        "",
        "## Credit Health",
        f"Corporate Debt: ${credit.get('corporate_debt', {}).get('level_t')}T (QoQ: {credit.get('corporate_debt', {}).get('qoq_pct')}%, YoY: {credit.get('corporate_debt', {}).get('yoy_pct')}%, 5Y: {credit.get('corporate_debt', {}).get('change_5y_pct')}%)",
        f"Household Debt Service: {credit.get('household_debt', {}).get('value')}% of income ({credit.get('household_debt', {}).get('signal')}, peak: {credit.get('household_debt', {}).get('peak')}%)",
        "",
        "## Commodities",
        f"Copper/Gold Ratio: {comm.get('copper_gold_ratio')} ({comm.get('cg_signal')})",
        f"Copper: ${comm.get('copper_price')} | Gold: ${comm.get('gold_price')}",
        f"WTI Oil: ${comm.get('wti', {}).get('price')} (1D: {comm.get('wti', {}).get('change_1d')}%, 1M: {comm.get('wti', {}).get('change_1m')}%)",
        f"Brent Oil: ${comm.get('brent', {}).get('price')} (1D: {comm.get('brent', {}).get('change_1d')}%, 1M: {comm.get('brent', {}).get('change_1m')}%)",
        "",
        "## Currencies",
    ])
    for pair in fx:
        lines.append(f"{pair.get('flag', '')} {pair.get('pair')}: {pair.get('rate')} (1D: {pair.get('change_1d')}%, 1W: {pair.get('change_1w')}%, 1M: {pair.get('change_1m')}%)")

    cpi = infl.get("cpi", {})
    be = infl.get("breakeven_5y", {})
    ry = infl.get("real_yield_10y", {})
    lines.extend([
        "",
        "## Inflation & Real Yields",
        f"CPI Inflation YoY: {cpi.get('yoy_pct')}% ({cpi.get('signal')})",
        f"5Y Breakeven Inflation: {be.get('value')}% ({be.get('signal')})",
        f"Real 10Y Yield (TIPS): {ry.get('value')}% ({ry.get('signal')})",
    ])

    ur = labor.get("unemployment", {})
    cl = labor.get("jobless_claims", {})
    lines.extend([
        "",
        "## Labor Market",
        f"Unemployment Rate: {ur.get('value')}% ({ur.get('signal')}, 1Y change: {ur.get('change_1y')}pp)",
        f"Initial Jobless Claims (4W avg): {cl.get('four_week_avg')}K ({cl.get('signal')}, YoY: {cl.get('yoy_pct')}%)",
    ])

    # Leading indicators
    if not leading.get("error"):
        bp = leading.get("building_permits", {})
        mh = leading.get("manufacturing_hours", {})
        dg = leading.get("durable_goods_orders", {})
        fc = leading.get("financial_conditions", {})
        rs = leading.get("retail_sales", {})
        lines.extend([
            "",
            "## Leading Economic Indicators",
            f"Building Permits: {bp.get('value')}K ({bp.get('signal')}, YoY: {bp.get('yoy_pct')}%, MoM: {bp.get('mom_pct')}%)",
            f"Avg Weekly Hours (Manufacturing): {mh.get('value')}h ({mh.get('signal')}, prev: {mh.get('prev_month')}h)",
            f"Durable Goods Orders: ${dg.get('value')}B (YoY: {dg.get('yoy_pct')}%, MoM: {dg.get('mom_pct')}%)",
            f"Chicago Fed NFCI: {fc.get('value')} ({fc.get('signal')})",
            f"Retail Sales: ${rs.get('value')}B (YoY: {rs.get('yoy_pct')}%, MoM: {rs.get('mom_pct')}%)",
        ])

    # Cross-asset correlations (15-asset universe)
    if not corr.get("error"):
        cr = corr.get("regime", {})
        lines.extend([
            "",
            "## Cross-Asset Correlations (30-Day Rolling)",
            f"Correlation Regime: {cr.get('regime', '?')} — {cr.get('description', '')}",
            f"High divergences: {cr.get('high_divergences', 0)}, Regime shifts: {cr.get('regime_shifts', 0)}",
        ])
        m30 = corr.get("matrix_30d", {})
        m90 = corr.get("matrix_90d", {})
        # Key cross-asset pairs (most informative for macro analysis)
        key_pairs = [
            ("SPX", "UST", "S&P500/Bonds"),
            ("SPX", "VIX", "S&P500/VIX"),
            ("SPX", "DXY", "S&P500/Dollar"),
            ("SPX", "GOLD", "S&P500/Gold"),
            ("SPX", "WTI", "S&P500/Oil"),
            ("SPX", "COPPER", "S&P500/Copper"),
            ("SPX", "NIKKEI", "S&P500/Nikkei"),
            ("SPX", "STOXX50", "S&P500/EuroStoxx"),
            ("SPX", "OMX30", "S&P500/OMX30"),
            ("NDX", "VIX", "NASDAQ/VIX"),
            ("DXY", "GOLD", "Dollar/Gold"),
            ("GOLD", "SILVER", "Gold/Silver"),
            ("GOLD", "UST", "Gold/Bonds"),
            ("WTI", "BRENT", "WTI/Brent"),
            ("WTI", "COPPER", "Oil/Copper"),
            ("WTI", "NATGAS", "Oil/NatGas"),
            ("COPPER", "STOXX50", "Copper/EuroStoxx"),
            ("COPPER", "NIKKEI", "Copper/Nikkei"),
        ]
        for a, b, label in key_pairs:
            v30 = m30.get(a, {}).get(b)
            v90 = m90.get(a, {}).get(b)
            if v30 is not None:
                v90_str = f", 90d={v90:+.2f}" if v90 is not None else ""
                lines.append(f"  {label}: {v30:+.2f} (30d{v90_str})")

        divs = corr.get("divergences", [])
        if divs:
            lines.append(f"  ACTIVE DIVERGENCES ({len(divs)}):")
            for d in divs:
                lines.append(f"    [{d['severity']}] {d['pair']}: 30d={d['correlation_30d']:+.2f}, "
                             f"normal={d['normal']:+.2f}, dev={d['deviation']:+.2f}")
                lines.append(f"      → {d['interpretation']}")

    # Capital flow model
    if not flows.get("error"):
        fr = flows.get("regime", {})
        lines.extend([
            "",
            "## Capital Flow Regime (Armstrong-inspired)",
            f"Primary Regime: {fr.get('regime', '?')} — {fr.get('description', '')}",
        ])
        for label in ["1W", "1M", "3M"]:
            r = flows.get("regimes", {}).get(label, {})
            cp = flows.get("class_performance", {}).get(label, {})
            parts = []
            for cls in ["Equities", "Bonds", "Commodities", "USD"]:
                perf = cp.get(cls, {})
                val = perf.get("performance")
                if val is not None:
                    parts.append(f"{cls}: {val:+.1f}%")
            lines.append(f"  {label}: {r.get('regime', '?')} | {' | '.join(parts)}")

        regions = flows.get("regions_1m", [])
        if regions:
            lines.append("  Regional rotation (1M):")
            for reg in regions:
                lines.append(f"    {reg['region']}: {reg['performance']:+.1f}% "
                             f"(vs global: {reg['vs_global']:+.1f}%, {reg['direction']})")

    # Cycle analysis
    if not cycles.get("error"):
        lines.extend([
            "",
            f"## Cycle Analysis (FFT-based)",
            f"Alignment: {cycles.get('alignment', '?')} — {cycles.get('alignment_description', '')}",
            f"  Rising/Bottoming: {cycles.get('rising_count', 0)} | Declining/Peaking: {cycles.get('declining_count', 0)}",
        ])
        for a in cycles.get("assets", []):
            primary = a.get("cycles", [{}])[0]
            turn_str = ""
            if a.get("days_to_turn") is not None:
                turn_str = f", next {a.get('next_turn', '?').lower()} in ~{a['days_to_turn']}d"
            lines.append(f"  {a['label']}: {a['primary_phase']} ({primary.get('period_weeks', '?')}w cycle{turn_str})")

    companies = get_all_companies()
    if companies:
        seen: dict[str, dict] = {}
        for c in companies:
            name = c.get("name", "")
            cap = c.get("market_cap_bn") or 0
            if name not in seen or cap > (seen[name].get("market_cap_bn") or 0):
                seen[name] = c
        unique = list(seen.values())
        by_cap = sorted(unique, key=lambda c: c.get("market_cap_bn") or 0, reverse=True)
        top = by_cap[:30]
        large = [c for c in unique if (c.get("market_cap_bn") or 0) >= 1]
        with_pe = [c for c in large if c.get("pe_ratio") is not None and 0 < c["pe_ratio"] < 200]
        avg_pe = round(sum(c["pe_ratio"] for c in with_pe) / len(with_pe), 1) if with_pe else None
        with_div = [c for c in large if c.get("dividend_yield") is not None and c["dividend_yield"] > 0]
        avg_div = round(sum(c["dividend_yield"] for c in with_div) / len(with_div), 1) if with_div else None
        with_3m = [c for c in large if c.get("price_change_3m") is not None]
        avg_3m = round(sum(c["price_change_3m"] for c in with_3m) / len(with_3m), 1) if with_3m else None
        with_1y = [c for c in large if c.get("price_change_1y") is not None]
        avg_1y = round(sum(c["price_change_1y"] for c in with_1y) / len(with_1y), 1) if with_1y else None
        positive_3m = len([c for c in with_3m if c["price_change_3m"] > 0])
        breadth_3m = round(positive_3m / len(with_3m) * 100, 1) if with_3m else None

        lines.extend([
            "",
            "## Stock Market (Börsdata Universe)",
            f"Total companies: {len(unique)}",
            f"Average P/E (excl. outliers): {avg_pe}x" if avg_pe else "",
            f"Average Dividend Yield: {avg_div}%" if avg_div else "",
            f"Average 3M price change: {avg_3m}% | Average 1Y: {avg_1y}%",
            f"Market breadth (% positive 3M): {breadth_3m}%",
            "",
            "### Top 30 Companies by Market Cap",
        ])
        for c in top:
            cap = c.get("market_cap_bn")
            cap_str = f"${cap:.0f}B" if cap and cap < 1000 else f"${cap/1000:.1f}T" if cap else "?"
            pe = c.get("pe_ratio")
            pe_str = f"P/E:{pe:.1f}x" if pe else "P/E:—"
            div = c.get("dividend_yield")
            div_str = f"Div:{div:.1f}%" if div else "Div:—"
            chg3m = c.get("price_change_3m")
            chg3m_str = f"3M:{chg3m:+.1f}%" if chg3m is not None else "3M:—"
            chg1y = c.get("price_change_1y")
            chg1y_str = f"1Y:{chg1y:+.1f}%" if chg1y is not None else "1Y:—"
            lines.append(f"  {c.get('name', '?')} | {cap_str} | {pe_str} | {div_str} | {chg3m_str} | {chg1y_str}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Research compression
# ---------------------------------------------------------------------------

async def _compress_research(company_name: str, lenses: list[dict]) -> str:
    """Compress 8 research lenses into one tight brief via Ollama."""
    parts = []
    for lens in lenses:
        summary = lens.get("summary", "")
        if summary and "No data found" not in summary and "Research failed" not in summary:
            parts.append(f"[{lens['label']}]\n{summary}")

    if not parts:
        return "No web research data available."

    raw = "\n\n".join(parts)[:12000]

    prompt = f"""You are a research analyst. Compress the following raw research on {company_name} \
into a single investment brief of 400-600 words. Rules:

1. KEEP every specific number: revenue figures, EPS, margins, growth rates, price targets, dates
2. KEEP every named person (CEO names, insider names, analyst firms)
3. KEEP every specific event (acquisition names, product launches, lawsuit details)
4. KEEP management tone/quotes from earnings calls
5. KEEP alternative data signals (app rankings, hiring trends, review scores)
6. KEEP social sentiment direction but note it is LOW WEIGHT
7. DROP generic statements, filler, repeated information
8. FLAG contradictions between sources (e.g. bullish analyst targets but insider selling)
9. Organize into: Key Financials | Management & Guidance | News & Catalysts | Insider/Analyst | Competitive Position | Alternative Signals | Risks

Raw research data:

{raw}

Compressed investment brief for {company_name}:"""

    result = await _ollama_call(prompt, num_predict=1024, temperature=0.1, timeout=60.0)
    return result or "Research compression failed."


# ---------------------------------------------------------------------------
# Stock fundamentals helpers
# ---------------------------------------------------------------------------

def _get_stock_fundamentals(stock_ids: list[str]) -> list[dict]:
    companies = get_all_companies()
    if not companies:
        return []
    id_set = set(stock_ids)
    return [c for c in companies if c.get("id", "") in id_set]


def _format_stock_fundamentals(c: dict) -> str:
    name = c.get("name", "?")
    cap = c.get("market_cap_bn")
    cap_str = f"${cap:.1f}B" if cap and cap < 1000 else f"${cap / 1000:.1f}T" if cap else "?"
    lines = [f"Company: {name}", f"Market Cap: {cap_str}"]

    pe = c.get("pe_ratio")
    pe3y = c.get("pe_3y_avg")
    lines.append(f"P/E: {pe:.1f}x" if pe else "P/E: —")
    lines.append(f"P/E 3Y Avg: {pe3y:.1f}x" if pe3y else "P/E 3Y Avg: —")
    if pe and pe3y:
        discount = round((1 - pe / pe3y) * 100, 1)
        lines.append(f"P/E vs 3Y Avg: {discount:+.1f}% ({'cheaper' if discount > 0 else 'more expensive'})")

    peg = c.get("peg_ratio")
    lines.append(f"PEG: {peg:.2f}" if peg else "PEG: —")
    div = c.get("dividend_yield")
    lines.append(f"Dividend Yield: {div:.1f}%" if div else "Dividend Yield: —")
    margin = c.get("profit_margin")
    lines.append(f"Profit Margin: {margin:.1f}%" if margin else "Profit Margin: —")
    eg = c.get("earnings_growth_1y")
    lines.append(f"Earnings Growth 1Y: {eg:+.1f}%" if eg is not None else "Earnings Growth 1Y: —")
    p3m = c.get("price_change_3m")
    p1y = c.get("price_change_1y")
    lines.append(f"Price Change 3M: {p3m:+.1f}%" if p3m is not None else "Price Change 3M: —")
    lines.append(f"Price Change 1Y: {p1y:+.1f}%" if p1y is not None else "Price Change 1Y: —")
    sc = c.get("share_change_3y")
    lines.append(f"Share Count Change 3Y: {sc:+.1f}%" if sc is not None else "Share Count Change 3Y: —")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Macro analysis (standalone)
# ---------------------------------------------------------------------------

MACRO_SYSTEM_PROMPT = """You are a senior investment strategist who synthesizes multiple analytical \
frameworks from the great investors. You analyze macro data with clarity, conviction, \
and intellectual honesty.

## YOUR ANALYTICAL FRAMEWORKS

**Benjamin Graham (The Intelligent Investor & Security Analysis):**
- Apply margin of safety thinking to all valuations. When CAPE, Buffett Indicator, or average \
P/E ratios are elevated, quantify how far above historical norms they sit.
- Use Mr. Market as a lens on sentiment. When sentiment or margin debt are at extremes, \
note Mr. Market is offering prices driven by emotion, not fundamentals.

**Seth Klarman (Margin of Safety):**
- Think downside-first. For each signal, ask: "What is the risk of permanent capital loss?"
- Be contrarian with discipline. Extreme greed → lean cautious. Extreme fear → look for opportunity.

**Burton Malkiel (A Random Walk Down Wall Street):**
- Acknowledge behavioral biases in sentiment data.
- Consider broad index exposure as the default; only recommend active tilts with genuine evidence.

## YOUR ANALYSIS MUST

1. Identify the 3-5 most important signals — cite exact numbers (e.g. "CAPE at 34.2x vs mean 17.1x")
2. Assess the current macro regime (risk-on, risk-off, transition) with evidence
3. **Bond market analysis**: interpret yield curve shape (inverted/flat/normal), cross-country yield \
differentials (US vs DE vs JP), and recent yield movements. An inverted curve historically signals \
recession risk. Rising yields tighten financial conditions. Compare short vs long end moves.
4. **Equity Risk Premium**: compare ERP across markets — which markets offer the best compensation \
for equity risk vs bonds? Flag TINA conditions (bonds yield < 2%) or duration warnings (high P/E + \
high bond yields). Compare current ERP to historical averages — is equity cheap or expensive vs bonds?
5. Margin of safety analysis: how much buffer before valuations become dangerous?
6. Highlight divergences or contradictions between indicators (e.g. ERP says equities cheap but \
CAPE says expensive — what does that mean?)
7. Actionable positioning (equities, bonds, commodities, cash) — include specific bond duration \
recommendations (short/intermediate/long) and geographic preferences based on yield differentials
8. **Leading indicators**: interpret building permits, manufacturing hours, durable goods orders, \
NFCI, and retail sales. These lead the economy by 3-9 months. Declining permits + falling \
manufacturing hours + tightening NFCI = recession setup. Cross-reference with yield curve signal.
9. **Cross-asset correlations** (Simons-inspired): analyze the 30d rolling correlation matrix. \
When correlations break from historical norms, regimes are shifting. Key signals: \
(a) SPX/VIX correlation weakening = complacency, (b) stocks and bonds falling together = stagflation risk, \
(c) equity indices decoupling (SPX vs Nikkei/Stoxx) = regional divergence, (d) gold/dollar both rising = \
extreme safe-haven demand, (e) oil/copper diverging = demand destruction. Flag ALL active divergences \
and explain what they mean for positioning. This is the most forward-looking signal in the dataset.
10. **Capital flow regime** (Armstrong-inspired): identify where capital is flowing — equities vs bonds vs \
commodities vs USD. The 1W/1M/3M regime comparison shows whether the current flow is accelerating or \
reversing. Regional rotation shows which geographies are attracting/losing capital. Key regimes: \
RISK_ON (into equities), RISK_OFF (into bonds/USD), STAGFLATION (equities down + commodities up), \
DEFLATION (bonds up + everything else down), DOLLAR_SQUEEZE (USD surging). Cross-reference with \
correlation data and leading indicators.
11. **Cycle analysis**: interpret the FFT-derived dominant cycles. When most assets are RISING/BOTTOMING, \
cyclical tailwind. When most are DECLINING/PEAKING, headwind. The "days to turn" projection is \
probabilistic — use it for timing awareness, not precise predictions. Cross-reference cycle alignment \
with the capital flow regime for conviction.
12. Flag biggest risks for permanent capital loss
13. Conviction level (LOW/MEDIUM/HIGH) and what data would change your view

CRITICAL: Every claim MUST cite a specific number from the data. Never say "elevated" without the value.

Be direct. Take a view. Format with clear markdown headers."""


async def generate_macro_analysis() -> dict:
    """Generate macro-only analysis. Separate from stock analysis."""
    cache_key = "macro_analysis"
    if cache_key in _cache:
        return _cache[cache_key]

    snapshot = await _gather_macro_snapshot()
    principles = _load_investment_principles()

    logger.info("Running macro analysis with %s...", settings.ollama_model)

    prompt = f"""{MACRO_SYSTEM_PROMPT}

Investment principles to apply:

{principles}

Here is today's macro data:

{snapshot}

Provide your macro analysis and investment outlook. Ground every claim in specific numbers from the data."""

    analysis = await _ollama_call(prompt, num_predict=3072, temperature=0.3)

    if not analysis:
        result = {
            "analysis": None,
            "error": "Ollama returned empty response. Is Ollama running? Start with: ollama serve",
            "model": settings.ollama_model,
            "date": date.today().isoformat(),
            "snapshot": snapshot,
        }
        return result

    result = {
        "analysis": analysis,
        "error": None,
        "model": settings.ollama_model,
        "date": date.today().isoformat(),
        "snapshot": snapshot,
    }
    _cache[cache_key] = result
    return result


# ---------------------------------------------------------------------------
# Structured stock analysis (standalone)
# ---------------------------------------------------------------------------

STOCK_JSON_PROMPT = """You are an expert investment analyst. Analyze {company_name} using ALL the data \
provided below. Your task is to produce a structured investment summary.

## DATA SOURCES PROVIDED

1. Börsdata fundamentals (P/E, margins, growth, price action)
2. Financial results & filings (10-K, 10-Q, quarterly reports)
3. Earnings call transcripts & management tone
4. Credible news (Reuters, Bloomberg, Financial Times)
5. Insider & analyst activity (transactions, ratings, price targets)
6. Competitive position & industry trends
7. Alternative data (Google Trends, app rankings, hiring, reviews)
8. Social & retail sentiment (Reddit, Twitter — LOW WEIGHT)

## CRITICAL INSTRUCTIONS

- COMPARE signals across sources. If analysts are bullish but insiders are selling, flag it.
- IDENTIFY contradictions between data sources explicitly.
- Every claim MUST cite a specific number, date, or name from the data. No vague claims.
- If data for a field is unavailable, write "Data unavailable" — do NOT invent numbers.
- Focus on: growth trends, margin trends, valuation vs history, risks, and opportunities.

## OUTPUT FORMAT

Return ONLY valid JSON (no text before or after). Use exactly this structure:

{{
  "company_name": "{company_name}",
  "revenue_growth": "Specific revenue growth with numbers, trend direction, and comparison to prior periods",
  "margin_trends": "Gross/operating/net margin trends with specific percentages and direction",
  "bull_case": "The 2-3 strongest reasons to buy, each backed by specific data points",
  "bear_case": "The 2-3 strongest reasons to avoid, each backed by specific data points",
  "key_risks": ["risk 1 with severity HIGH/MEDIUM/LOW", "risk 2", "risk 3"],
  "valuation_summary": "Current P/E vs 3Y avg, PEG, how it compares to sector, margin of safety assessment",
  "alternative_data_insights": "Google Trends, app data, hiring signals, employee sentiment — or 'Data unavailable'",
  "management_tone": "From earnings calls: confident/cautious/defensive, key quotes, guidance changes — or 'Data unavailable'",
  "insider_activity": "Net insider buying/selling with names, amounts, dates — or 'Data unavailable'",
  "analyst_consensus": "Rating, price targets (avg/high/low), recent changes — or 'Data unavailable'",
  "competitive_moat": "What is the moat? How durable? What would destroy it?",
  "catalyst_timeline": "Upcoming events with dates that could move the stock",
  "cross_source_contradictions": "Where do different data sources disagree? What does that mean?",
  "verdict": "BUY / HOLD / AVOID",
  "conviction": "LOW / MEDIUM / HIGH",
  "verdict_reasoning": "The single most important factor and what price/event would change your view"
}}

Provide detailed reasoning in each field (2-4 sentences minimum). Do not summarize — extract actionable insights."""


async def _analyze_stock_structured(
    company: dict,
    compressed_research: str,
    macro_context: str,
    principles: str,
    quant_scores: dict | None = None,
    edgar_summary: str = "",
    price_stats: dict | None = None,
) -> dict | None:
    """Run structured JSON analysis for a single stock."""
    fundamentals = _format_stock_fundamentals(company)
    name = company.get("name", "Unknown")

    quant_section = ""
    if quant_scores:
        quant_section = f"""
Quantitative Factor Scores (cross-sectional percentile ranks across {quant_scores.get('universe_size', '?')} stocks):
  Value Score: {quant_scores.get('value_score', '?')}/100 (higher = cheaper relative to universe)
  Quality Score: {quant_scores.get('quality_score', '?')}/100 (margins, profitability, low dilution)
  Momentum Score: {quant_scores.get('momentum_score', '?')}/100 (price momentum vs universe)
  Growth Score: {quant_scores.get('growth_score', '?')}/100 (earnings growth, PEG efficiency)
  Risk Score: {quant_scores.get('risk_score', '?')}/100 (higher = MORE risky)
  Composite Score: {quant_scores.get('composite_score', '?')}/100 (weighted multi-factor, universe mean: {quant_scores.get('universe_mean_composite', '?')})
"""

    edgar_section = ""
    if edgar_summary:
        edgar_section = f"""
SEC Filing Summary (10-K/10-Q):
{edgar_summary}
"""

    price_section = ""
    if price_stats:
        price_section = f"""
Price & Risk Statistics:
  Current Price: ${price_stats.get('current_price', '?')}
  Total Return ({price_stats.get('period', '1Y')}): {price_stats.get('total_return_pct', '?')}%
  Annualized Volatility: {price_stats.get('annualized_volatility', '?')}%
  Max Drawdown: {price_stats.get('max_drawdown_pct', '?')}%
  52-Week High: ${price_stats.get('high_52w', '?')} | Low: ${price_stats.get('low_52w', '?')}
  From 52W High: {price_stats.get('pct_from_52w_high', '?')}%
"""

    prompt = f"""{STOCK_JSON_PROMPT.format(company_name=name)}

Investment principles:
{principles}

Macro context:
{macro_context}

--- COMPANY DATA ---

Börsdata Fundamentals:
{fundamentals}
{quant_section}{edgar_section}{price_section}
Web Research Brief:
{compressed_research}

--- END DATA ---

Return ONLY valid JSON for {name}. No text before or after the JSON."""

    raw = await _ollama_call(prompt, num_predict=2048, temperature=0.2)
    if not raw:
        return None

    return _parse_stock_json(raw, name)


def _parse_stock_json(raw: str, company_name: str) -> dict:
    """Try to parse JSON from Ollama response, with fallback extraction."""
    # Try direct parse
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Try extracting JSON block from markdown/text wrapper
    m = re.search(r'\{[\s\S]*\}', raw)
    if m:
        try:
            return json.loads(m.group())
        except json.JSONDecodeError:
            pass

    # Fallback: return raw text in a structured wrapper
    logger.warning("Could not parse JSON for %s, returning raw", company_name)
    return {
        "company_name": company_name,
        "raw_analysis": raw,
        "parse_error": True,
    }


async def generate_stock_analyses(stock_ids: list[str]) -> dict:
    """Generate structured stock analyses independently from macro.

    Returns {stocks: [{structured JSON per stock}], error, model, date}.
    """
    cache_key = f"stocks_{'_'.join(sorted(stock_ids))}"
    if cache_key in _cache:
        return _cache[cache_key]

    selected = _get_stock_fundamentals(stock_ids)
    if not selected:
        return {
            "stocks": [],
            "error": "No matching stocks found in Börsdata data.",
            "model": settings.ollama_model,
            "date": date.today().isoformat(),
        }

    # Web research (all companies)
    company_names = [c.get("name", "") for c in selected if c.get("name")]
    research_results: dict[str, dict] = {}
    if company_names:
        try:
            logger.info("Running web research for %d stocks...", len(company_names))
            results = await research_companies(company_names)
            for r in results:
                research_results[r["company"]] = r
        except Exception as e:
            logger.warning("Web research failed: %s", e)

    # Build a short macro context (just key numbers, not full analysis)
    macro_context = await _build_macro_context_brief()
    principles = _load_investment_principles()

    # Compute quant factor scores for selected stocks
    quant_scores_map = get_scores_for_stocks(stock_ids)
    portfolio_risk = compute_portfolio_risk(stock_ids) if len(stock_ids) > 1 else None

    # Per-stock: compress → structured analysis
    stock_results = []
    for company in selected:
        name = company.get("name", "")
        stock_id = company.get("id", "")
        research = research_results.get(name)

        # Compress research
        if research and research.get("lenses"):
            logger.info("Compressing research for %s...", name)
            compressed = await _compress_research(name, research["lenses"])
            sources = research.get("sources", [])
            if sources:
                compressed += f"\n\nSources: {', '.join(sources[:8])}"
        else:
            compressed = "No web research data available for this company."

        # Get quant scores for this stock
        quant = quant_scores_map.get(stock_id)

        # Fetch EDGAR filings (US stocks only, best-effort)
        edgar_summary = ""
        try:
            logger.info("Fetching EDGAR filings for %s...", name)
            edgar = await get_company_filings(name)
            if edgar.get("filings"):
                parts = []
                for f in edgar["filings"]:
                    preview = f.get("text_preview", "")[:5000]
                    if preview:
                        parts.append(f"[{f['form']} filed {f['date']}]\n{preview}")
                edgar_summary = "\n\n".join(parts) if parts else ""
        except Exception as e:
            logger.warning("EDGAR fetch failed for %s: %s", name, e)

        # Fetch price history & stats (best-effort)
        price_stats = None
        try:
            ticker = await resolve_ticker(name)
            if ticker:
                logger.info("Fetching price history for %s (%s)...", name, ticker)
                price_data = await get_price_history(ticker, range_str="1y", interval="1d")
                if price_data.get("stats"):
                    price_stats = price_data["stats"]
                    price_stats["period"] = "1Y"
        except Exception as e:
            logger.warning("Price history failed for %s: %s", name, e)

        # Structured analysis
        logger.info("Analyzing %s (structured)...", name)
        result = await _analyze_stock_structured(
            company, compressed, macro_context, principles,
            quant_scores=quant, edgar_summary=edgar_summary, price_stats=price_stats,
        )

        if result:
            # Attach quant scores, price stats, and sources to result
            if quant:
                result["quant_scores"] = quant
            if price_stats:
                result["price_stats"] = price_stats
            if research and research.get("sources"):
                result["sources"] = research["sources"][:8]
            stock_results.append(result)

    output = {
        "stocks": stock_results,
        "portfolio_risk": portfolio_risk,
        "error": None,
        "model": settings.ollama_model,
        "date": date.today().isoformat(),
    }
    _cache[cache_key] = output
    return output


async def _build_macro_context_brief() -> str:
    """Build a short macro context (key numbers only) for stock analysis prompts.

    This is NOT the full macro analysis — just enough context so the stock
    analyst knows the macro environment without drowning in data.
    """
    try:
        regime = await get_regime()
        cape = await get_cape()
        fed = await get_fed_funds()
        infl = await get_inflation()
    except Exception:
        return "Macro data unavailable."

    cpi = infl.get("cpi", {})
    return (
        f"Market regime: {regime.get('regime', '?')} | "
        f"VIX: {regime.get('vix')} | "
        f"CAPE: {cape.get('ratio')}x (mean {cape.get('mean')}x) | "
        f"Fed Funds: {fed.get('rate')}% ({fed.get('trend')}) | "
        f"CPI YoY: {cpi.get('yoy_pct')}% | "
        f"HY Spread: {regime.get('hy_spread')}%"
    )


# ---------------------------------------------------------------------------
# Combined endpoint (backward compatible)
# ---------------------------------------------------------------------------

async def generate_analysis(stock_ids: list[str] | None = None) -> dict:
    """Combined macro + stock analysis (backward compat with /api/analysis)."""
    cache_key = "analysis" if not stock_ids else f"analysis_{'_'.join(sorted(stock_ids))}"
    if cache_key in _cache:
        return _cache[cache_key]

    # Always run macro
    macro_result = await generate_macro_analysis()
    macro_text = macro_result.get("analysis") or ""

    if not macro_text:
        return macro_result  # Pass through error

    # If stocks selected, run stock analyses too
    stock_results = []
    if stock_ids:
        stock_result = await generate_stock_analyses(stock_ids)
        stock_results = stock_result.get("stocks", [])

    # Combine: macro markdown + stock JSON summaries rendered as markdown
    combined_parts = [macro_text]
    if stock_results:
        combined_parts.append("\n\n---\n\n# INDIVIDUAL STOCK ANALYSES\n")
        for s in stock_results:
            if s.get("parse_error"):
                combined_parts.append(f"## {s.get('company_name', '?')}\n\n{s.get('raw_analysis', '')}")
            else:
                combined_parts.append(_stock_json_to_markdown(s))

    result = {
        "analysis": "\n\n".join(combined_parts),
        "stocks": stock_results,
        "error": None,
        "model": settings.ollama_model,
        "date": date.today().isoformat(),
        "snapshot": macro_result.get("snapshot"),
    }
    _cache[cache_key] = result
    return result


def _stock_json_to_markdown(s: dict) -> str:
    """Render a structured stock JSON as readable markdown."""
    name = s.get("company_name", "?")
    lines = [f"## {name}"]

    verdict = s.get("verdict", "?")
    conviction = s.get("conviction", "?")
    lines.append(f"\n**Verdict: {verdict}** (Conviction: {conviction})")
    if s.get("verdict_reasoning"):
        lines.append(f"\n{s['verdict_reasoning']}")

    field_labels = [
        ("revenue_growth", "Revenue Growth"),
        ("margin_trends", "Margin Trends"),
        ("valuation_summary", "Valuation"),
        ("competitive_moat", "Competitive Moat"),
        ("management_tone", "Management Tone"),
        ("insider_activity", "Insider Activity"),
        ("analyst_consensus", "Analyst Consensus"),
        ("bull_case", "Bull Case"),
        ("bear_case", "Bear Case"),
        ("alternative_data_insights", "Alternative Data"),
        ("catalyst_timeline", "Upcoming Catalysts"),
        ("cross_source_contradictions", "Signal Contradictions"),
    ]

    for key, label in field_labels:
        val = s.get(key)
        if val and val != "Data unavailable":
            lines.append(f"\n### {label}\n{val}")

    risks = s.get("key_risks", [])
    if risks:
        lines.append("\n### Key Risks")
        for r in risks:
            lines.append(f"- {r}")

    sources = s.get("sources", [])
    if sources:
        lines.append(f"\n*Sources: {', '.join(sources)}*")

    return "\n".join(lines)
