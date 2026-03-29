"""
AI Macro Analysis — gathers all macro data and asks a local Ollama model
to produce an investment outlook grounded in principles from:
- The Intelligent Investor (Graham)
- Security Analysis (Graham & Dodd)
- Margin of Safety (Klarman)
- Common Stocks and Uncommon Profits (Fisher)
- A Random Walk Down Wall Street (Malkiel)

Requires: Ollama running at localhost:11434 with a model pulled.
"""
import logging
from datetime import date
from pathlib import Path

import httpx
from cachetools import TTLCache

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
from services.web_research_service import research_companies
from services.borsdata_service import get_all_companies

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=2, ttl=1800)  # 30 min cache

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "gemma2:9b"

PRINCIPLES_PATH = Path(__file__).parent.parent / "data" / "book_extracts" / "investment_principles.txt"


def _load_investment_principles() -> str:
    """Load condensed investment principles extracted from the training books."""
    try:
        return PRINCIPLES_PATH.read_text()
    except FileNotFoundError:
        logger.warning("Investment principles file not found at %s", PRINCIPLES_PATH)
        return ""


async def _gather_macro_snapshot() -> str:
    """Collect all macro data into a text snapshot for the prompt."""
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
    ]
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

    # Stock market data from Börsdata
    companies = get_all_companies()
    if companies:
        # Deduplicate by name (keep highest market cap share class)
        seen: dict[str, dict] = {}
        for c in companies:
            name = c.get("name", "")
            cap = c.get("market_cap_bn") or 0
            if name not in seen or cap > (seen[name].get("market_cap_bn") or 0):
                seen[name] = c
        unique = list(seen.values())

        # Sort by market cap, take top 30
        by_cap = sorted(unique, key=lambda c: c.get("market_cap_bn") or 0, reverse=True)
        top = by_cap[:30]

        # Aggregate stats (use companies with reasonable P/E and market cap > 1B to avoid noise)
        total = len(unique)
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
            f"Total companies: {total}",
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


SYSTEM_PROMPT = """You are a senior investment strategist who synthesizes multiple analytical \
frameworks from the great investors. You analyze macro and stock data with clarity, conviction, \
and intellectual honesty.

## YOUR ANALYTICAL FRAMEWORKS

**Benjamin Graham (The Intelligent Investor & Security Analysis):**
- Apply margin of safety thinking to all valuations. When CAPE, Buffett Indicator, or average \
P/E ratios are elevated, quantify how far above historical norms they sit and what earnings \
decline would eliminate the margin of safety.
- Use Mr. Market as a lens on sentiment indicators. When consumer sentiment or margin debt \
are at extremes, note that Mr. Market is offering prices driven by emotion, not fundamentals.
- Evaluate the top companies through Graham's criteria: reasonable P/E, dividend record, \
balance sheet strength (low debt), earnings stability.

**Seth Klarman (Margin of Safety):**
- Think downside-first. For each macro signal, ask: "What is the risk of permanent capital \
loss?" not just "What is the upside?"
- Distinguish absolute value from relative value. A stock cheap relative to peers is not \
necessarily cheap in absolute terms if the entire market is overvalued.
- Be contrarian with discipline. When indicators show extreme greed (high margin debt, low \
VIX, stretched valuations), lean cautious. When indicators show fear, look for opportunity.
- Remember: the absence of risk is not safety — the absence of loss given risk is safety.

**Philip Fisher (Common Stocks and Uncommon Profits):**
- When evaluating top companies, look for growth quality: strong earnings growth, expanding \
margins, and reasonable PEG ratios. A high P/E is justified only if growth is durable.
- Assess whether companies are investing in future growth (R&D, reinvestment) or financially \
engineering returns (buybacks funded by debt).

**Burton Malkiel (A Random Walk Down Wall Street):**
- Acknowledge behavioral biases in current sentiment data. Extreme readings may reflect \
anchoring, recency bias, or herding rather than rational assessment.
- Consider whether market-timing signals (regime, VIX, yield curve) have predictive power \
vs. noise. Be honest about what the data actually tells us vs. what we want it to tell us.
- When recommending positioning, always consider the case for broad index exposure as the \
default, and note when active tilts have genuine evidence behind them.

## YOUR ANALYSIS SHOULD

1. Identify the 3-5 most important signals in the data and explain WHY they matter
2. Assess the current macro regime (risk-on, risk-off, transition)
3. Apply margin of safety analysis: how much buffer exists before valuations become dangerous?
4. Highlight divergences or contradictions between indicators
5. Evaluate the stock market data through multiple lenses — Graham's value criteria, Fisher's \
growth quality, and Klarman's absolute value assessment on the top 30 companies
6. Provide actionable positioning implications (equities, bonds, commodities, cash) — with \
Malkiel's honest acknowledgment of what we can and cannot predict
7. Flag the biggest risks that could cause permanent capital loss (Klarman) vs. temporary \
volatility (Graham's Mr. Market)
8. Rate your overall conviction level (low/medium/high) and state what data would change your view

Be direct. No hedging with "it depends" — take a view. Use plain language.
Format your response with clear markdown headers."""


async def _build_stock_section(stock_ids: list[str]) -> str:
    """Build a detailed section for specifically selected stocks, including web research."""
    if not stock_ids:
        return ""

    companies = get_all_companies()
    if not companies:
        return ""

    # Match by ID (company name used as ID in Börsdata)
    id_set = set(stock_ids)
    selected = [c for c in companies if c.get("id", "") in id_set]

    if not selected:
        return ""

    # Research companies via web search + Ollama extraction
    company_names = [c.get("name", "") for c in selected if c.get("name")]
    research_results = {}
    if company_names:
        try:
            results = await research_companies(company_names)
            for r in results:
                research_results[r["company"]] = r
        except Exception as e:
            logger.warning("Web research failed: %s", e)

    lines = [
        "",
        "## SELECTED STOCKS FOR DETAILED ANALYSIS",
        f"The user has specifically selected {len(selected)} stocks for your analysis.",
        "Evaluate each one individually through the investment frameworks above.",
        "",
    ]
    for c in selected:
        name = c.get("name", "?")
        cap = c.get("market_cap_bn")
        cap_str = f"${cap:.1f}B" if cap and cap < 1000 else f"${cap / 1000:.1f}T" if cap else "?"
        lines.append(f"### {name}")
        lines.append(f"  Market Cap: {cap_str}")
        pe = c.get("pe_ratio")
        pe3y = c.get("pe_3y_avg")
        lines.append(f"  P/E: {pe:.1f}x" if pe else "  P/E: —")
        lines.append(f"  P/E 3Y Avg: {pe3y:.1f}x" if pe3y else "  P/E 3Y Avg: —")
        if pe and pe3y:
            discount = round((1 - pe / pe3y) * 100, 1)
            lines.append(f"  P/E vs 3Y Avg: {discount:+.1f}% ({'cheaper' if discount > 0 else 'more expensive'})")
        peg = c.get("peg_ratio")
        lines.append(f"  PEG: {peg:.2f}" if peg else "  PEG: —")
        div = c.get("dividend_yield")
        lines.append(f"  Dividend Yield: {div:.1f}%" if div else "  Dividend Yield: —")
        margin = c.get("profit_margin")
        lines.append(f"  Profit Margin: {margin:.1f}%" if margin else "  Profit Margin: —")
        eg = c.get("earnings_growth_1y")
        lines.append(f"  Earnings Growth 1Y: {eg:+.1f}%" if eg is not None else "  Earnings Growth 1Y: —")
        p3m = c.get("price_change_3m")
        p1y = c.get("price_change_1y")
        lines.append(f"  Price Change 3M: {p3m:+.1f}%" if p3m is not None else "  Price Change 3M: —")
        lines.append(f"  Price Change 1Y: {p1y:+.1f}%" if p1y is not None else "  Price Change 1Y: —")
        sc = c.get("share_change_3y")
        lines.append(f"  Share Count Change 3Y: {sc:+.1f}%" if sc is not None else "  Share Count Change 3Y: —")

        # Append web research if available
        research = research_results.get(name)
        if research and research.get("summary"):
            lines.append("")
            lines.append(f"  #### Web Research (auto-gathered from recent articles)")
            lines.append(f"  {research['summary']}")
            if research.get("sources"):
                lines.append(f"  Sources: {', '.join(research['sources'][:3])}")

        lines.append("")

    return "\n".join(lines)


STOCK_ANALYSIS_ADDENDUM = """
For each selected stock, provide:
1. **Graham Assessment**: Is the P/E reasonable? How does it compare to the 3Y average? Is there a margin of safety?
2. **Fisher Assessment**: Does the earnings growth, profit margin, and PEG suggest durable growth quality?
3. **Klarman Assessment**: What is the downside risk? Is the current valuation cheap in absolute terms or only relative?
4. **Overall Verdict**: Buy / Hold / Avoid — with conviction level and the key factor driving your view.
"""


async def generate_analysis(stock_ids: list[str] | None = None) -> dict:
    """Generate AI macro analysis using Ollama, optionally with selected stocks."""
    cache_key = "analysis" if not stock_ids else f"analysis_{'_'.join(sorted(stock_ids))}"
    if cache_key in _cache:
        return _cache[cache_key]

    snapshot = await _gather_macro_snapshot()
    principles = _load_investment_principles()
    stock_section = await _build_stock_section(stock_ids or [])

    stock_instruction = STOCK_ANALYSIS_ADDENDUM if stock_ids else ""

    prompt = f"""{SYSTEM_PROMPT}
{stock_instruction}

Here are the investment principles you must apply (extracted from Graham, Klarman, Malkiel, Fisher, and Graham & Dodd):

{principles}

Here is today's macro data:

{snapshot}
{stock_section}

Provide your macro analysis and investment outlook, grounding your reasoning in the principles above."""

    try:
        async with httpx.AsyncClient(timeout=180.0) as c:
            r = await c.post(OLLAMA_URL, json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 3072,
                    "num_ctx": 16384,
                },
            })
            if r.status_code != 200:
                return {
                    "analysis": None,
                    "error": f"Ollama returned status {r.status_code}. Is Ollama running?",
                    "snapshot": snapshot,
                }
            data = r.json()
            analysis = data.get("response", "")
    except httpx.ConnectError:
        return {
            "analysis": None,
            "error": "Could not connect to Ollama at localhost:11434. Is it running? Start with: ollama serve",
            "snapshot": snapshot,
        }
    except Exception as e:
        return {
            "analysis": None,
            "error": f"Ollama error: {str(e)}",
            "snapshot": snapshot,
        }

    result = {
        "analysis": analysis,
        "error": None,
        "model": MODEL,
        "date": date.today().isoformat(),
        "snapshot": snapshot,
    }
    _cache[cache_key] = result
    return result
