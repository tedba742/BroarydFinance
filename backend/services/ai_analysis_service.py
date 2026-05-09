"""
AI Analysis Service — split-call architecture for macro and stock analysis.

Architecture:
  Macro flow:  gather snapshot → Ollama macro analysis → markdown
  Stock flow:  Börsdata fundamentals + 8-lens web research → compress → Ollama structured analysis → JSON per stock

Requires: Ollama running at localhost:11434 with a model pulled.
"""
import asyncio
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
from services.economic_profit_service import (
    compute_metrics as _ep_metrics,
    get_universe_ep_stats,
)
from services.quant_scoring_service import get_scores_for_stocks, compute_portfolio_risk
from services.leading_indicators_service import get_leading_indicators
from services.correlation_service import get_correlation_matrix
from services.capital_flow_service import get_capital_flows
from services.cycle_service import get_cycle_analysis
from services.recession_watch_service import get_recession_watch
from services.commodity_shortage_service import get_commodity_shortage
from services.eu_sentiment_service import get_eu_sentiment
from services.swedish_tendency_service import get_nordic_macro
from services.housing_starts_service import get_housing_starts
from services.money_velocity_service import get_money_velocity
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
                       timeout: float = 180.0, num_ctx: int = 32768,
                       json_schema: dict | None = None) -> str:
    """Call Ollama. If json_schema is supplied, the model is constrained to emit
    JSON matching the schema (Ollama 0.5+ structured outputs)."""
    payload: dict = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
            "num_ctx": num_ctx,
        },
    }
    if json_schema is not None:
        payload["format"] = json_schema
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.post(OLLAMA_URL, json=payload)
            if r.status_code != 200:
                logger.error("Ollama returned %d", r.status_code)
                return ""
            return r.json().get("response", "")
    except httpx.ConnectError:
        logger.error("Could not connect to Ollama at localhost:11434")
        return ""
    except httpx.ReadTimeout:
        logger.error("Ollama timed out after %.0fs (prompt too large or model too slow)", timeout)
        return ""
    except Exception as e:
        logger.error("Ollama call failed: %s: %s", type(e).__name__, e)
        return ""


# Per-process semaphore to keep concurrent Ollama calls in check (one local GPU).
_OLLAMA_SEM = asyncio.Semaphore(2)


async def _ollama_call_bounded(prompt: str, **kwargs) -> str:
    async with _OLLAMA_SEM:
        return await _ollama_call(prompt, **kwargs)


# ---------------------------------------------------------------------------
# Macro snapshot
# ---------------------------------------------------------------------------

async def _gather_macro_snapshot() -> str:
    try:
        (
            regime, cape, buffett, fed, cb, md, m2, dxy,
            sent, credit, comm, fx, infl, labor, bonds,
            erp_result, leading, corr, flows, cycles, recession,
            comm_shortage, eu_sent, nordic, housing, m2v,
        ) = await asyncio.gather(
            get_regime(), get_cape(), get_buffett_indicator(), get_fed_funds(),
            get_central_banks(), get_margin_debt(), get_m2(), get_dxy(),
            get_sentiment(), get_credit_health(), get_commodities(), get_all_currencies(),
            get_inflation(), get_labor(), get_all_bonds(), calculate_all_erp(),
            get_leading_indicators(), get_correlation_matrix(), get_capital_flows(),
            get_cycle_analysis(), get_recession_watch(),
            get_commodity_shortage(), get_eu_sentiment(), get_nordic_macro(),
            get_housing_starts(), get_money_velocity(),
        )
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

    # Recession Watch
    if not recession.get("error"):
        ri = recession.get("indicators", {})
        sahm = ri.get("sahm", {})
        curve = ri.get("yield_curve_10y3m", {})
        lending = ri.get("bank_lending", {})
        delinq = ri.get("delinquencies", {})
        margins = ri.get("profit_margins", {})
        fwd_infl = ri.get("forward_inflation", {})
        tp = ri.get("term_premium", {})
        lines.extend([
            "",
            "## Recession Watch",
            f"Aggregate Score: {recession.get('score')}/10 ({recession.get('signal')})",
            f"  {recession.get('description')}",
            f"Sahm Rule: {sahm.get('value')} ({sahm.get('signal')}) — trigger at ≥0.50",
            f"10Y-3M Spread: {curve.get('value')}% ({curve.get('signal')}, 1M: {curve.get('change_1m')}, 3M: {curve.get('change_3m')})",
            f"Bank Lending: C&I tightening {lending.get('ci_tightening')}%, CC tightening {lending.get('cc_tightening')}% ({lending.get('signal')})",
            f"Delinquencies: CC {delinq.get('cc_delinquency')}%, Mortgage {delinq.get('mtg_delinquency')}% ({delinq.get('signal')})",
            f"Corporate Profits/GDP: {margins.get('value')}% ({margins.get('signal')})",
            f"5Y5Y Forward Inflation: {fwd_infl.get('value')}% ({fwd_infl.get('signal')})",
            f"ACM Term Premium 10Y: {tp.get('value')}% ({tp.get('signal')}, 1M: {tp.get('change_1m')}, 3M: {tp.get('change_3m')})",
            f"Conference Board LEI: {ri.get('lei', {}).get('value')} ({ri.get('lei', {}).get('signal')}, 6M: {ri.get('lei', {}).get('change_6m_pct')}%)",
            f"Temp Employment: {ri.get('temp_employment', {}).get('value')}K ({ri.get('temp_employment', {}).get('signal')}, YoY: {ri.get('temp_employment', {}).get('yoy_pct')}%)",
            f"JOLTS Quit Rate: {ri.get('quit_rate', {}).get('value')}% ({ri.get('quit_rate', {}).get('signal')})",
            f"Continuing Claims: {ri.get('continuing_claims', {}).get('value')} ({ri.get('continuing_claims', {}).get('signal')}, YoY: {ri.get('continuing_claims', {}).get('yoy_pct')}%)",
            f"Inventory/Sales Ratio: {ri.get('inventory_sales', {}).get('value')} ({ri.get('inventory_sales', {}).get('signal')})",
        ])

    # Commodity Shortage Monitor
    if not comm_shortage.get("error"):
        lines.extend([
            "",
            "## Commodity Shortage Monitor",
            f"Shortage Score: {comm_shortage.get('shortage_score')}/10 ({comm_shortage.get('shortage_signal')})",
            f"  {comm_shortage.get('description', '')}",
        ])
        for name, c in comm_shortage.get("commodities", {}).items():
            lines.append(f"  {name.title()}: ${c.get('price')} (1M: {c.get('change_1m')}%, 3M: {c.get('change_3m')}%, vol: {c.get('volatility')}%, signal: {c.get('signal')})")
        crb = comm_shortage.get("crb_index")
        if crb and crb.get("value"):
            lines.append(f"  CRB Index: {crb['value']} (1M: {crb.get('change_1m')}%, 3M: {crb.get('change_3m')}%)")
        bdi = comm_shortage.get("baltic_dry")
        if bdi and bdi.get("value"):
            lines.append(f"  Baltic Dry Index: {bdi['value']} ({bdi.get('signal')}, 1M: {bdi.get('change_1m')}%)")

    # EU/Global Leading Indicators (OECD CLI)
    if not eu_sent.get("error"):
        lines.extend(["", "## Global Leading Indicators (OECD CLI + ZEW)"])
        lines.append(f"Aggregate: {eu_sent.get('aggregate_signal', '?')} — {eu_sent.get('description', '')}")
        for code, entry in eu_sent.get("indicators", {}).items():
            lines.append(f"  {code}: CLI {entry.get('cli')} ({entry.get('trend')}, prev: {entry.get('cli_prev')})")
        zew = eu_sent.get("zew_eurozone")
        if zew and zew.get("value") is not None:
            lines.append(f"  ZEW Eurozone Expectations: {zew['value']} ({zew.get('signal')})")

    # Nordic Macro
    if not nordic.get("error"):
        lines.extend(["", "## Nordic Macro"])
        lines.append(f"Nordic Outlook: {nordic.get('nordic_outlook', '?')} — {nordic.get('description', '')}")
        for key, ind in nordic.get("sweden", {}).items():
            yoy_str = f", YoY: {ind.get('yoy_pct')}%" if ind.get("yoy_pct") is not None else ""
            lines.append(f"  Sweden {key}: {ind.get('value')} ({ind.get('signal')}{yoy_str})")
        for key, ind in nordic.get("norway", {}).items():
            yoy_str = f", YoY: {ind.get('yoy_pct')}%" if ind.get("yoy_pct") is not None else ""
            lines.append(f"  Norway {key}: {ind.get('value')} ({ind.get('signal')}{yoy_str})")

    # Housing Starts
    if not housing.get("error"):
        hs = housing.get("housing_starts", {})
        sf = housing.get("single_family", {})
        lines.extend([
            "",
            "## US Housing Starts",
            f"Total: {hs.get('value')}K ({hs.get('signal')}, YoY: {hs.get('yoy_pct')}%, MoM: {hs.get('mom_pct')}%)",
            f"Single-Family: {sf.get('value')}K ({sf.get('signal')}, YoY: {sf.get('yoy_pct')}%)",
            f"Starts/Permits Ratio: {housing.get('starts_to_permits_ratio')} ({'builders confident' if (housing.get('starts_to_permits_ratio') or 0) >= 1 else 'builders cautious'})",
        ])

    # Money Velocity
    if not m2v.get("error"):
        lines.extend([
            "",
            "## Money Velocity (M2V)",
            f"Velocity: {m2v.get('velocity')} ({m2v.get('signal')}, trend: {m2v.get('trend')})",
            f"QoQ: {m2v.get('change_qoq')}, YoY: {m2v.get('change_yoy')}",
            f"  {m2v.get('m2_growth_adjusted', '')}",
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
            f"Primary Regime (1M): {fr.get('regime', '?')} — {fr.get('description', '')}",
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

        # Regime trend analysis (is the regime accelerating or reversing?)
        r_1w = flows.get("regimes", {}).get("1W", {}).get("regime", "")
        r_1m = flows.get("regimes", {}).get("1M", {}).get("regime", "")
        r_3m = flows.get("regimes", {}).get("3M", {}).get("regime", "")
        if r_1w == r_1m == r_3m:
            lines.append(f"  Trend: PERSISTENT — same regime ({r_1m}) across all timeframes")
        elif r_1w != r_1m:
            lines.append(f"  Trend: SHIFTING — 1W regime ({r_1w}) differs from 1M ({r_1m}) — possible regime change")
        else:
            lines.append(f"  Trend: ESTABLISHED — 1W/1M aligned ({r_1m}), 3M was {r_3m}")

        regions_1m = flows.get("regions_1m", [])
        regions_3m = flows.get("regions_3m", [])
        if regions_1m:
            lines.append("  Regional capital rotation (1M vs 3M):")
            for reg_1m in regions_1m:
                reg_3m_match = next((r for r in regions_3m if r["region"] == reg_1m["region"]), None)
                perf_3m = f", 3M: {reg_3m_match['performance']:+.1f}%" if reg_3m_match else ""
                lines.append(f"    {reg_1m['region']}: 1M: {reg_1m['performance']:+.1f}% "
                             f"(vs global: {reg_1m['vs_global']:+.1f}%, {reg_1m['direction']}{perf_3m})")

        # Commodity breakdown
        commod = flows.get("commodity_breakdown", [])
        if commod:
            lines.append("  Commodity breakdown (1M):")
            for c in commod:
                lines.append(f"    {c['sub_class']}: {c['performance']:+.1f}% ({c['direction']})")

        # Weekly flow trend (last 4 weeks summary)
        weekly = flows.get("weekly_flows", [])
        if len(weekly) >= 4:
            recent = weekly[-4:]
            lines.append("  Weekly flow trend (last 4 weeks):")
            for w in recent:
                week_label = "This week" if w.get("week") == 0 else f"W{w['week']}"
                parts = []
                for cls in ["equities", "bonds", "commodities", "usd"]:
                    val = w.get(cls)
                    if val is not None:
                        parts.append(f"{cls.title()}: {val:+.1f}%")
                lines.append(f"    {week_label}: {' | '.join(parts)}")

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
            if name and name not in seen:
                seen[name] = c
        unique = list(seen.values())

        # Enrich with EP metrics so we can show Mauboussin signals
        for c in unique:
            m = _ep_metrics(c)
            c["_ep_spread_5y"] = m.ep_spread_5y
            c["_ep_spread_current"] = m.ep_spread_current
            c["_ep_quadrant"] = m.quadrant
            c["_ep_sustainability"] = m.ep_sustainability

        quality = [
            c for c in unique
            if c.get("pe_ratio") is not None and c.get("roic") is not None
        ]
        # Sort the leaderboard by through-cycle ROIC-WACC spread — this is
        # the Mauboussin "value creators" list.
        by_ep = sorted(
            [c for c in quality if c.get("_ep_spread_5y") is not None],
            key=lambda c: c["_ep_spread_5y"],
            reverse=True,
        )
        top = by_ep[:30]
        with_pe = [c for c in quality if 0 < (c.get("pe_ratio") or 0) < 200]
        avg_pe = round(sum(c["pe_ratio"] for c in with_pe) / len(with_pe), 1) if with_pe else None
        with_div = [c for c in quality if c.get("dividend_yield") is not None and c["dividend_yield"] > 0]
        avg_div = round(sum(c["dividend_yield"] for c in with_div) / len(with_div), 1) if with_div else None
        with_roic = [c for c in quality if c.get("roic") is not None]
        avg_roic = round(sum(c["roic"] for c in with_roic) / len(with_roic), 1) if with_roic else None
        with_roe = [c for c in quality if c.get("roe") is not None]
        avg_roe = round(sum(c["roe"] for c in with_roe) / len(with_roe), 1) if with_roe else None
        # Trend breadth: % of companies trading above their 200d MA
        with_ma = [
            c for c in quality
            if c.get("price") is not None and c.get("ma_200d") is not None and c["ma_200d"] > 0
        ]
        above_ma = len([c for c in with_ma if c["price"] > c["ma_200d"]])
        breadth_ma = round(above_ma / len(with_ma) * 100, 1) if with_ma else None

        # Universe-level Mauboussin Economic Profit stats
        ep_stats = get_universe_ep_stats()
        wacc = ep_stats.get("wacc_used")
        q = ep_stats.get("quadrants", {})

        lines.extend([
            "",
            "## Stock Market (Börsdata Universe)",
            f"Total companies: {len(unique)}",
            f"Average P/E (excl. outliers): {avg_pe}x" if avg_pe else "",
            f"Average Dividend Yield: {avg_div}%" if avg_div else "",
            f"Average ROIC: {avg_roic}% | Average ROE: {avg_roe}%",
            f"Trend breadth (% above 200d MA): {breadth_ma}%",
            "",
            "## Economic Profit (Mauboussin framework)",
            f"WACC assumption (universal proxy): {wacc:.1f}%",
            f"Median ROIC-WACC spread (current): {ep_stats.get('median_spread_current')} pp",
            f"Median ROIC-WACC spread (5Y avg): {ep_stats.get('median_spread_5y')} pp",
            f"% of universe creating economic value: {ep_stats.get('pct_value_creators')}%",
            f"Quadrant distribution — Compounders: {q.get('compounder', 0)} | "
            f"Cash Cows: {q.get('cash_cow', 0)} | Neutral: {q.get('neutral', 0)} | "
            f"Value Destroyers: {q.get('value_destroyer', 0)} | Dead Money: {q.get('dead_money', 0)}",
            "",
            "### Top 30 Companies by 5Y ROIC-WACC Spread (Value Creators)",
        ])
        for c in top:
            s5 = c.get("_ep_spread_5y")
            s5_str = f"EP5Y:{s5:+.1f}pp" if s5 is not None else "EP5Y:—"
            roic = c.get("roic")
            roic_str = f"ROIC:{roic:.1f}%" if roic is not None else "ROIC:—"
            quad = c.get("_ep_quadrant", "?")
            pe = c.get("pe_ratio")
            pe_str = f"P/E:{pe:.1f}x" if pe else "P/E:—"
            nd = c.get("net_debt_ebitda")
            nd_str = f"ND/EBITDA:{nd:+.1f}" if nd is not None else "ND/EBITDA:—"
            lines.append(f"  {c.get('name', '?')} | {s5_str} | {roic_str} | [{quad}] | {pe_str} | {nd_str}")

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

    raw = "\n\n".join(parts)[:20000]

    prompt = f"""You are a research analyst. Compress the following raw research on {company_name} \
into a comprehensive investment brief. Rules:

1. KEEP every specific number: revenue figures, EPS, margins, growth rates, price targets, dates
2. KEEP every named person (CEO names, insider names, analyst firms)
3. KEEP every specific event (acquisition names, product launches, lawsuit details)
4. KEEP management tone/quotes from earnings calls
5. KEEP alternative data signals (app rankings, hiring trends, review scores)
6. KEEP social sentiment direction but note it is LOW WEIGHT
7. DROP generic statements, filler, repeated information
8. FLAG contradictions between sources (e.g. bullish analyst targets but insider selling)
9. Organize into sections: Key Financials | Management & Guidance | News & Catalysts | Insider/Analyst | Competitive Position | Alternative Signals | Risks

Be comprehensive — do not leave out data points. Every number, name, and date matters.

Raw research data:

{raw}

Compressed investment brief for {company_name}:"""

    result = await _ollama_call_bounded(
        prompt, num_predict=2048, temperature=0.1, timeout=90.0, num_ctx=32768,
    )
    return result or "Research compression failed."


# ---------------------------------------------------------------------------
# EDGAR filing summarization
# ---------------------------------------------------------------------------

async def _extract_edgar_filing(company_name: str, form: str, date_filed: str,
                                 key_sections: str) -> str:
    """Extract structured financial data from a single SEC filing via Ollama.

    Uses JSON extraction to preserve hard numbers with minimal token waste.
    Returns a structured text block with all key financial data.
    """
    if not key_sections or key_sections == "Could not extract text from filing.":
        return ""

    # Feed as much filing text as the context window allows
    text = key_sections[:28000]

    prompt = f"""You are a SEC filing data extractor. Extract ALL financial data from this {form} \
filing by {company_name} (filed {date_filed}).

YOUR OUTPUT MUST follow this exact format. Fill in every field. Write "N/A" only if truly not present.

HEADLINE NUMBERS:
- Revenue: [total revenue for the period, with YoY comparison]
- Net Income: [net income figure, with YoY comparison]
- EPS (diluted): [earnings per share]
- Gross Margin: [percentage]
- Operating Margin: [percentage]
- Net Margin: [percentage]
- Free Cash Flow: [FCF figure]
- Cash & Equivalents: [total cash position]
- Total Debt: [total debt]
- Shares Outstanding: [share count, note any buyback]

SEGMENT BREAKDOWN:
[List each business segment with its revenue and growth rate]

GUIDANCE & OUTLOOK:
[Any forward-looking statements, revenue guidance ranges, EPS guidance, management commentary on future]

MATERIAL EVENTS:
[Acquisitions, divestitures, restructuring charges, impairments, legal settlements, new products]

RISK CHANGES:
[New risk factors or changes from prior filings — supply chain, regulatory, competitive, macro]

KEY MANAGEMENT QUOTES:
[Direct quotes from MD&A that reveal strategy or concerns — be specific]

--- {form} FILING TEXT (filed {date_filed}) ---

{text}

--- END FILING TEXT ---

Extract all data now:"""

    result = await _ollama_call_bounded(
        prompt, num_predict=2048, temperature=0.1, timeout=120.0, num_ctx=32768,
    )
    return result or ""


async def _synthesize_edgar_filings(company_name: str, filing_summaries: list[dict]) -> str:
    """Synthesize multiple filing extractions into a comprehensive quarterly trend analysis.

    Takes structured filing extractions and builds a data-dense trend analysis
    showing quarter-by-quarter progression of all key metrics.
    """
    if not filing_summaries:
        return ""

    parts = []
    for fs in filing_summaries:
        if fs.get("summary"):
            parts.append(f"=== {fs['form']} filed {fs['date']} ===\n{fs['summary']}")

    if not parts:
        return ""

    combined = "\n\n".join(parts)[:24000]

    prompt = f"""You are a senior equity analyst building a quarterly trend report for {company_name}. \
Below are structured data extractions from their recent SEC filings (annual + quarterly reports, \
in chronological order).

YOUR TASK: Build a data-dense trend analysis. This will be used for investment decisions.

REQUIRED OUTPUT FORMAT:

## FINANCIAL TRAJECTORY
Build a quarter-by-quarter table or progression for:
- Revenue: [Q1 → Q2 → Q3 → Q4 with exact numbers and YoY growth rates]
- EPS: [same quarterly progression]
- Margins: [gross, operating, net — track expansion/compression]
- Free Cash Flow: [quarterly or annual trend]

## GUIDANCE EVOLUTION
How has management's forward guidance changed across filings? Raised, maintained, or cut?
Quote specific guidance ranges from each filing period.

## BALANCE SHEET TRAJECTORY
- Cash position trend (growing/shrinking)
- Debt trajectory (deleveraging or loading up)
- Share count changes (buybacks?)

## EMERGING RISKS
What risks are NEW or WORSENING across filings? What risks have been resolved?

## BUSINESS INFLECTION POINTS
What materially changed between quarters? One-time items? New segments? Strategy shifts?

## TRAJECTORY ASSESSMENT
One paragraph: Is this business accelerating, stable, or deteriorating? What is the single most \
important trend? What would change the trajectory?

--- FILING EXTRACTIONS (chronological) ---

{combined}

--- END EXTRACTIONS ---

Write the full trend analysis now. Be specific — every claim must cite a number from the data:"""

    result = await _ollama_call_bounded(
        prompt, num_predict=3072, temperature=0.15, timeout=120.0, num_ctx=32768,
    )
    return result or ""


async def summarize_company_filings(company_name: str) -> dict:
    """Full EDGAR analysis pipeline: fetch filings → extract data → synthesize trends.

    Returns {company, filings: [{form, date, summary}], trend_analysis, error}.
    """
    edgar = await get_company_filings(company_name)
    if edgar.get("error") or not edgar.get("filings"):
        return {
            "company": company_name,
            "filings": [],
            "trend_analysis": "",
            "error": edgar.get("error", "No filings found."),
        }

    # Extract structured data from each filing (sequential to avoid overloading)
    filing_summaries = []
    for f in edgar["filings"]:
        logger.info("Extracting data from %s filed %s for %s...", f["form"], f["date"], company_name)
        summary = await _extract_edgar_filing(
            company_name, f["form"], f["date"], f.get("key_sections", ""),
        )
        filing_summaries.append({
            "form": f["form"],
            "date": f["date"],
            "url": f.get("url", ""),
            "summary": summary,
            "text_length": f.get("text_length", 0),
        })

    # Synthesize trend analysis across all filings
    logger.info("Synthesizing quarterly trends for %s...", company_name)
    trend_analysis = await _synthesize_edgar_filings(company_name, filing_summaries)

    return {
        "company": company_name,
        "cik": edgar.get("cik"),
        "filing_count": edgar.get("filing_count", {}),
        "filings": filing_summaries,
        "trend_analysis": trend_analysis,
        "error": None,
    }


# ---------------------------------------------------------------------------
# EDGAR analysis persistence (disk cache)
# ---------------------------------------------------------------------------

EDGAR_CACHE_DIR = Path(__file__).parent.parent / ".cache" / "edgar_analyses"


def _edgar_path(company_name: str) -> Path:
    safe = re.sub(r'[^\w\-.]', '_', company_name.strip().lower())
    return EDGAR_CACHE_DIR / f"{safe}.json"


def save_edgar_analysis(result: dict) -> dict:
    """Persist an EDGAR analysis result to disk.

    Returns {saved: True/False, path, company, date}.
    """
    company = result.get("company", "")
    if not company or result.get("error"):
        return {"saved": False, "error": "Nothing to save — analysis has errors or no company."}

    try:
        EDGAR_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            **result,
            "saved_at": date.today().isoformat(),
        }
        path = _edgar_path(company)
        path.write_text(json.dumps(payload, default=str))
        logger.info("Saved EDGAR analysis for %s to %s", company, path)
        return {"saved": True, "path": str(path), "company": company, "date": payload["saved_at"]}
    except Exception as e:
        logger.warning("Failed to save EDGAR analysis for %s: %s", company, e)
        return {"saved": False, "error": str(e)}


def load_edgar_analysis(company_name: str) -> dict | None:
    """Load a saved EDGAR analysis from disk."""
    path = _edgar_path(company_name)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except Exception as e:
        logger.warning("Failed to load EDGAR analysis from %s: %s", path, e)
        return None


def list_saved_edgar_analyses() -> list[dict]:
    """List all saved EDGAR analyses with metadata."""
    if not EDGAR_CACHE_DIR.exists():
        return []
    results = []
    for p in sorted(EDGAR_CACHE_DIR.glob("*.json")):
        try:
            data = json.loads(p.read_text())
            fc = data.get("filing_count", {})
            results.append({
                "company": data.get("company", p.stem),
                "saved_at": data.get("saved_at", "?"),
                "filing_count": fc,
                "has_trend": bool(data.get("trend_analysis")),
                "num_filings": len(data.get("filings", [])),
            })
        except Exception:
            continue
    return results


def delete_edgar_analysis(company_name: str) -> bool:
    """Delete a saved EDGAR analysis."""
    path = _edgar_path(company_name)
    if path.exists():
        path.unlink()
        return True
    return False


# ---------------------------------------------------------------------------
# Macro-aligned cross-reference analysis
# ---------------------------------------------------------------------------

async def generate_macro_aligned_analysis(company_names: list[str] | None = None) -> dict:
    """Cross-reference saved EDGAR company analyses with current macro conditions.

    Loads saved EDGAR analyses (or all if none specified), gathers a full macro
    snapshot, and asks: are company trends aligned with macro? Who's fighting
    the macro tide? Who's riding tailwinds?

    Returns {analysis, companies_used, macro_regime, error}.
    """
    # Load saved EDGAR analyses
    saved = list_saved_edgar_analyses()
    if not saved:
        return {
            "analysis": None,
            "companies_used": [],
            "error": "No saved SEC analyses found. Run EDGAR analysis on companies first, then save them.",
        }

    # Filter to requested companies, or use all
    if company_names:
        names_lower = {n.lower() for n in company_names}
        saved = [s for s in saved if s["company"].lower() in names_lower]
        if not saved:
            return {
                "analysis": None,
                "companies_used": [],
                "error": f"None of the requested companies have saved analyses.",
            }

    # Load full EDGAR data for each company
    company_sections = []
    companies_used = []
    for s in saved:
        data = load_edgar_analysis(s["company"])
        if not data:
            continue

        companies_used.append(s["company"])

        # Build a compact representation of the company's filing data
        parts = []
        for f in data.get("filings", []):
            if f.get("summary"):
                parts.append(f"  [{f['form']} {f['date']}] {f['summary'][:3000]}")

        trend = data.get("trend_analysis", "")
        company_block = f"""### {s['company']}
Filing data ({s.get('num_filings', '?')} filings):
{chr(10).join(parts)}

Quarterly trend synthesis:
{trend[:4000] if trend else 'No trend analysis available.'}"""
        company_sections.append(company_block)

    if not company_sections:
        return {
            "analysis": None,
            "companies_used": [],
            "error": "Could not load any saved analyses.",
        }

    # Gather current macro snapshot
    logger.info("Gathering macro snapshot for cross-reference...")
    macro_snapshot = await _gather_macro_snapshot()

    combined_companies = "\n\n".join(company_sections)

    prompt = f"""You are a senior macro-strategist and equity analyst. You have two datasets:

1. **MACRO ENVIRONMENT** — current economic indicators, market regime, liquidity, yields, sentiment
2. **COMPANY SEC FILINGS** — structured financial data from {len(companies_used)} companies' \
recent 10-K/10-Q filings with quarterly trend analyses

Your task: CROSS-REFERENCE these datasets to find alignment and divergence.

===== MACRO ENVIRONMENT =====

{macro_snapshot}

===== COMPANY SEC FILINGS =====

{combined_companies}

===== END DATA =====

## REQUIRED OUTPUT

### 1. MACRO-COMPANY ALIGNMENT MATRIX
For each company, assess:
- Is revenue trend ALIGNED or DIVERGENT with macro cycle? (e.g., company growing while macro slowing = strength)
- Are margins under pressure from macro factors (inflation, rates, FX)?
- Is guidance trajectory consistent with macro direction?

### 2. TAILWIND vs HEADWIND CLASSIFICATION
Classify each company:
- **MACRO TAILWIND** — company benefits from current macro (e.g., rate-sensitive company in cutting cycle)
- **MACRO HEADWIND** — company fights the macro (e.g., consumer discretionary in tightening cycle)
- **MACRO NEUTRAL** — company largely insulated from current macro forces
Explain WHY with specific data from both macro and filings.

### 3. CROSS-COMPANY PATTERNS
- Which companies show similar filing trends? What does that tell us about the sector/economy?
- Any company showing divergent trend from its peers? That's the most interesting signal.
- Are filing-level risks (from SEC documents) corroborated by macro indicators?

### 4. SECTOR ROTATION IMPLICATIONS
Based on the macro regime + company data:
- Where is capital likely flowing? (sectors, geographies)
- Which of these companies are best-positioned for the NEXT 6-12 months?
- Which face the highest risk of earnings disappointment given macro trajectory?

### 5. CONTRADICTIONS & HIDDEN SIGNALS
- Where do company filings contradict macro signals? (e.g., company guiding up while macro deteriorating)
- These contradictions are the most valuable — either the company knows something the macro doesn't, or they're about to hit a wall.

### 6. ACTIONABLE RANKING
Rank the companies from most to least attractive given the macro-alignment analysis. \
For each, give a 1-sentence verdict and the single most important factor.

Be specific. Every claim must cite a number from either the macro data or the SEC filings."""

    logger.info("Running macro-aligned analysis for %d companies...", len(companies_used))
    analysis = await _ollama_call(
        prompt, num_predict=8192, temperature=0.25, timeout=600.0, num_ctx=32768,
    )

    return {
        "analysis": analysis or None,
        "companies_used": companies_used,
        "macro_regime": None,
        "error": None if analysis else "Ollama analysis failed.",
        "model": settings.ollama_model,
        "date": date.today().isoformat(),
    }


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
    lines = [f"Company: {name}"]

    price = c.get("price")
    ma200 = c.get("ma_200d")
    if price is not None:
        lines.append(f"Price: {price:.2f}")
    if ma200 is not None and price is not None and ma200 > 0:
        delta = round((price / ma200 - 1) * 100, 1)
        lines.append(
            f"200d MA: {ma200:.2f} (price {delta:+.1f}% vs MA, {'above' if delta > 0 else 'below'} trend)"
        )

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

    roic = c.get("roic")
    roic5 = c.get("roic_5y_avg")
    lines.append(f"ROIC: {roic:.1f}%" if roic is not None else "ROIC: —")
    lines.append(f"ROIC 5Y Avg: {roic5:.1f}%" if roic5 is not None else "ROIC 5Y Avg: —")
    roe = c.get("roe")
    lines.append(f"ROE: {roe:.1f}%" if roe is not None else "ROE: —")
    roc3 = c.get("roc_3y_avg")
    lines.append(f"ROC 3Y Avg: {roc3:.1f}%" if roc3 is not None else "ROC 3Y Avg: —")

    # Mauboussin Economic Profit analysis — the value creation question
    ep = _ep_metrics(c)
    lines.append("")
    lines.append(f"## Economic Profit (Mauboussin, WACC={ep.wacc_used:.1f}%)")
    if ep.ep_spread_current is not None:
        lines.append(f"ROIC - WACC (current): {ep.ep_spread_current:+.1f} pp")
    else:
        lines.append("ROIC - WACC (current): —")
    if ep.ep_spread_5y is not None:
        tag = (
            "STRONG value creator" if ep.ep_spread_5y >= 10
            else "value creator" if ep.ep_spread_5y >= 0
            else "VALUE DESTROYER"
        )
        lines.append(f"ROIC 5Y - WACC (through-cycle): {ep.ep_spread_5y:+.1f} pp  [{tag}]")
    else:
        lines.append("ROIC 5Y - WACC (through-cycle): —")
    if ep.ep_sustainability is not None:
        if 0.85 <= ep.ep_sustainability <= 1.15:
            sus_tag = "stable"
        elif ep.ep_sustainability > 1.15:
            sus_tag = f"current {(ep.ep_sustainability-1)*100:+.0f}% vs 5Y — may fade"
        else:
            sus_tag = f"current {(ep.ep_sustainability-1)*100:+.0f}% vs 5Y — eroding"
        lines.append(f"ROIC Sustainability (current/5Y): {ep.ep_sustainability:.2f} [{sus_tag}]")
    else:
        lines.append("ROIC Sustainability: —")
    lines.append(f"Value Creation Quadrant: {ep.quadrant}")
    lines.append("")

    eg3 = c.get("earnings_growth_3y")
    lines.append(f"Earnings Growth 3Y: {eg3:+.1f}%" if eg3 is not None else "Earnings Growth 3Y: —")
    ebit = c.get("ebit_growth_yoy")
    lines.append(f"EBIT Growth YoY: {ebit:+.1f}%" if ebit is not None else "EBIT Growth YoY: —")
    fcf = c.get("fcf_per_share_growth_1y")
    lines.append(f"FCF/Share Growth 1Y: {fcf:+.1f}%" if fcf is not None else "FCF/Share Growth 1Y: —")
    eq1 = c.get("equity_growth_1y")
    lines.append(f"Equity Growth 1Y: {eq1:+.1f}%" if eq1 is not None else "Equity Growth 1Y: —")
    eq3 = c.get("equity_growth_3y")
    lines.append(f"Equity Growth 3Y: {eq3:+.1f}%" if eq3 is not None else "Equity Growth 3Y: —")

    cash = c.get("cash_per_share")
    lines.append(f"Cash per Share: {cash:.2f}" if cash is not None else "Cash per Share: —")
    nd = c.get("net_debt_ebitda")
    lines.append(f"Net Debt / EBITDA: {nd:+.1f}x" if nd is not None else "Net Debt / EBITDA: —")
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

**Martin Armstrong (Economic Confidence Model):**
- Capital flows drive everything. Money doesn't disappear — it moves between asset classes \
(equities → bonds → commodities → cash) and between regions (US → EU → Asia). Track where \
capital is flowing NOW and where it's accelerating. The capital flow regime is the single \
most important signal for understanding what's actually happening vs what people say is happening.
- Regime persistence matters. When 1W, 1M, and 3M show the same regime, the trend is entrenched. \
When 1W diverges from 1M, a regime change may be beginning — this is the highest-signal moment.
- Commodity breakdown reveals the type of inflation. Precious metals rising = monetary debasement fear. \
Energy rising + industrial metals falling = supply shock. Everything rising = demand-pull inflation.

**Jim Simons (Renaissance Technologies):**
- Correlations ARE the signal. When historically correlated assets diverge, something is breaking \
before it shows up in headlines. Every divergence has an interpretation — state it.
- Cycles are real but probabilistic. Use cycle phase alignment for timing awareness, not certainty.

**Michael Mauboussin (Return on Invested Capital):**
- Value creation = (ROIC − WACC) × Invested Capital. Growth only adds value when ROIC > WACC. \
A company growing fast with ROIC below its cost of capital is destroying value with every \
dollar reinvested — this is the single most dangerous profile.
- The through-cycle ROIC (5-year average) is more reliable than current ROIC; single-year \
figures fade toward the cost of capital as competition catches up.
- Classify companies into four quadrants: Compounders (high spread + growing), Cash Cows \
(high spread + stable), Value Destroyers (negative spread + growing), Dead Money (negative \
spread + flat). Compounders compound; value destroyers burn capital while looking busy.
- When judging universe quality, use % of companies creating economic value and median ROIC−WACC \
spread, not just average P/E.

## YOUR ANALYSIS — REQUIRED STRUCTURE

Use exactly these sections in order. Each section must cite specific numbers.

### 1. MACRO REGIME ASSESSMENT
- State the overall regime (risk-on, risk-off, transition, stagflation, etc.) with evidence
- Cite the capital flow regime across 1W/1M/3M — is it persistent, shifting, or conflicting?
- Identify the 3-5 most important signals driving the regime

### 2. CAPITAL FLOW ANALYSIS (Armstrong Framework)
This is the most important section. Capital flows reveal the truth that sentiment obscures.
- **Asset class flows**: Where is capital going? Which asset class is winning (1M, 3M)? \
Which is losing? Is the flow accelerating (1W same as 1M) or reversing (1W different from 1M)?
- **Regional rotation**: Which geographies are attracting capital? Compare 1M vs 3M to spot \
rotation. If Asia is -11% but was flat 3M ago, capital is actively fleeing. If Europe outperforms \
US, there's a reason — find it in the data.
- **Commodity structure**: Break down precious metals vs industrial vs energy. \
Gold + Silver up but Copper down = fear trade, not growth. Energy up + everything else flat = \
supply shock. All commodities up = reflation or inflation.
- **Weekly flow trend**: Use the 4-week trend to identify momentum. Are equity flows getting \
worse each week? Are commodity inflows accelerating? This is the pulse of the market.
- **Regime trend**: Is the regime PERSISTENT (same across 1W/1M/3M), SHIFTING (1W diverges), \
or ESTABLISHED? A persistent regime has momentum. A shifting regime is the highest-alpha signal.

### 3. CROSS-ASSET CORRELATIONS (Simons Framework)
- Flag EVERY active divergence and explain what it means
- Key patterns: (a) SPX/VIX correlation weakening = complacency, (b) stocks and bonds both \
falling = stagflation, (c) equity indices decoupling = regional divergence, (d) gold/dollar \
both rising = extreme fear, (e) oil/copper diverging = demand destruction
- The correlation regime (STABLE/STRESSED/TRANSITIONING) tells you how much to trust \
historical relationships for positioning

### 4. CYCLE ANALYSIS
- State the overall cycle alignment (bullish/bearish convergence or mixed)
- Highlight the 2-3 most actionable cycle signals (e.g., "VIX in declining phase suggests \
volatility compression for ~4 more days, but SPX approaching cycle peak in ~11d")
- Cross-reference with capital flows: do cycles confirm or contradict the flow regime?

### 5. BOND MARKET & YIELD CURVE
- Interpret yield curve shape, cross-country differentials, and recent yield movements
- Duration recommendation (short/intermediate/long) based on yield curve + inflation + flows

### 6. EQUITY RISK PREMIUM
- Compare ERP across markets — which offer best compensation for risk vs bonds?
- Flag TINA conditions or duration warnings

### 7. VALUATION & MARGIN OF SAFETY
- CAPE, Buffett Indicator, average P/E vs history
- How much buffer before valuations become dangerous?
- **Economic Profit scan (Mauboussin)**: cite the universe % value creators and median \
ROIC−WACC spread from the data. Is this a market where most companies earn their cost of \
capital, or a market of value destroyers? Highlight the top 3-5 compounders from the \
leaderboard. Flag any companies in the Value Destroyer quadrant — high growth without \
excess returns is a trap.

### 8. LEADING INDICATORS & LABOR
- Leading indicators lead by 3-9 months. What are they saying about the next 2 quarters?
- Cross-reference with yield curve and capital flow regime

### 9. LIQUIDITY & MONETARY POLICY
- M2, Fed/ECB balance sheets, DXY — is liquidity expanding or contracting?
- How does this align with capital flows? (tight liquidity + risk-on flows = fragile rally)

### 10. CONTRADICTIONS & DIVERGENCES
- List every contradiction between different data sources
- e.g., "Capital flows say STAGFLATION but cycles say BULLISH_CONVERGENCE — this likely means \
the cyclical bottom is near but the fundamental regime hasn't turned yet"

### 11. POSITIONING & ALLOCATION
Specific, actionable recommendations:
- **Equities**: overweight/underweight, geographic tilt (US vs EU vs Asia), rationale
- **Bonds**: duration, credit quality, geographic preference
- **Commodities**: precious vs industrial vs energy, direction
- **Cash/USD**: weight, rationale
- **Hedges**: if any warranted (e.g., VIX calls if complacency detected)

### 12. RISK ASSESSMENT & CONVICTION
- Top 3 risks for permanent capital loss (not just drawdown — permanent impairment)
- Conviction level (LOW/MEDIUM/HIGH)
- What specific data points would change your view (be precise: "if SPX weekly close > X" \
or "if capital flow regime shifts from STAGFLATION to RISK_ON")

## RULES

- Every claim MUST cite a specific number from the data. Never say "elevated" without the value.
- The Capital Flow section (#2) should be the longest and most detailed — it's the core signal.
- When capital flows and correlations agree, conviction is HIGH. When they disagree, explain why.
- Be direct. Take a view. Don't hedge with "on the other hand" unless there's a genuine contradiction.
- The weekly flow trend is your most granular timing signal — use it."""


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

    analysis = await _ollama_call(
        prompt, num_predict=8192, temperature=0.3, timeout=600.0, num_ctx=32768,
    )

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
provided below. Your task is to produce a comprehensive structured investment summary.

## DATA SOURCES PROVIDED (in order of reliability)

1. **SEC EDGAR filings** — Structured data extracted from last 4 quarterly reports (10-Q) + annual \
report (10-K), with quarterly trend analysis. THIS IS THE PRIMARY SOURCE OF TRUTH for all financial \
numbers. Revenue, margins, EPS, cash flow, debt, and guidance come from here.
2. **Deterministic Valuation Math** — Python-computed reverse-DCF implied growth, bear/base/bull \
scenarios, and probability-weighted expected return. THIS BLOCK IS GROUND TRUTH for any \
arithmetic — do not contradict it; do not recompute it; cite its numbers verbatim.
3. Börsdata fundamentals (P/E, margins, growth, price action)
4. Quantitative factor scores (value, quality, momentum, growth, risk — cross-sectional percentile ranks)
5. Price & risk statistics (returns, volatility, drawdown, 52-week range)
6. **Fundamentals peer set** — three closest companies by ROIC + 3Y growth profile. Use it to \
calibrate whether this name is cheap/expensive RELATIVE to peers, not just versus the universe.
7. Web research across 8 dimensions: earnings calls, news, insiders, analysts, competition, alt data, sentiment, risks

## CRITICAL INSTRUCTIONS

- **SEC filings are ground truth.** If web research contradicts SEC filings, trust the filings.
- Build your revenue and margin analysis from the QUARTERLY TREND data — show Q1→Q2→Q3→Q4 progression.
- Every claim MUST cite a specific number, date, or name from the data. No vague claims.
- COMPARE signals across ALL sources. Flag every contradiction explicitly.
- If data for a field is unavailable, write "Data unavailable" — do NOT invent numbers.
- Write DETAILED analysis in each field — 3-6 sentences with specific data points. This is a \
professional investment memo, not a summary.
- **Apply the Mauboussin Economic Profit test** to every verdict. The fundamentals block \
includes ROIC − WACC spread (current and 5Y), a sustainability ratio, and a value-creation \
quadrant. A high growth rate is WORTH nothing if the 5Y ROIC − WACC spread is negative — that \
business is destroying value as it grows. Conversely, a Cash Cow with a modest growth rate but \
a wide, sustained spread can outperform a flashy growth story. State the quadrant explicitly \
in your verdict_reasoning and let it constrain your BUY/HOLD/AVOID call.

## OUTPUT FORMAT

Return ONLY valid JSON (no text before or after). Use exactly this structure:

{{
  "company_name": "{company_name}",
  "revenue_growth": "Quarter-by-quarter revenue progression with exact figures (e.g. Q1: $X.XB, Q2: $X.XB). \
YoY growth rates per quarter. Is growth accelerating or decelerating? Segment drivers.",
  "margin_trends": "Gross margin Q1→Q4 progression (exact %). Operating margin same. Net margin same. \
What is driving expansion/compression? One-time items vs structural changes.",
  "bull_case": "The 3-4 strongest reasons to buy. Each must cite a specific number. Include: \
financial momentum, competitive advantages, upcoming catalysts, valuation support.",
  "bear_case": "The 3-4 strongest reasons to avoid. Each must cite a specific number. Include: \
financial deterioration signals, competitive threats, valuation risk, macro headwinds.",
  "key_risks": ["risk 1: [description] — severity HIGH/MEDIUM/LOW — [what SEC filings say about this]", \
"risk 2: same format", "risk 3", "risk 4", "risk 5"],
  "valuation_summary": "Current P/E vs 3Y avg. PEG ratio. CITE the deterministic valuation math \
verbatim: implied growth from reverse DCF, bear/base/bull fair values, probability-weighted \
expected return, margin of safety vs base case. State at what price the stock becomes a clear \
BUY (below bear case) or clear AVOID (above bull case). DO NOT do your own arithmetic.",
  "peer_relative": "How does this name look against its 3 fundamentals peers (provided in the \
data block)? Cite the peer P/E, ROIC, growth — is this stock cheaper or more expensive than \
peers WITH SIMILAR QUALITY? Peer-relative cheapness is a stronger signal than universe-relative.",
  "economic_profit": "Mauboussin EP analysis. State the 5Y ROIC-WACC spread (pp), the quadrant \
(Compounder/Cash Cow/Value Destroyer/Dead Money/Neutral), and the sustainability ratio. Is the \
business genuinely creating value, or is growth masking a sub-WACC return profile? Compare \
current spread to 5Y — is the moat widening, stable, or fading? This single field often \
determines whether growth is good or bad for the thesis.",
  "alternative_data_insights": "Google Trends direction, app rankings, hiring signals (growing/shrinking), \
Glassdoor/employee sentiment, patent filings — or 'Data unavailable'",
  "management_tone": "Direct quotes from MD&A or earnings calls. Confident/cautious/defensive? \
How has guidance changed across the 4 quarters? Any sandbagging or aggressive promises?",
  "insider_activity": "Net insider buying/selling with names, amounts, dates. Cluster buys or sells? \
Does insider behavior match management's public statements?",
  "analyst_consensus": "Rating distribution, average/high/low price targets, recent upgrades/downgrades \
with firm names and dates — or 'Data unavailable'",
  "competitive_moat": "Specific moat type (network effects, switching costs, IP, scale). Evidence from \
financials (margin stability, pricing power). What would erode it? Timeline of competitive threats.",
  "catalyst_timeline": "Upcoming events with specific dates: earnings, product launches, FDA approvals, \
contract renewals, debt maturities, regulatory decisions. Next 6-12 months.",
  "cross_source_contradictions": "Where do SEC filings vs web research vs quant scores disagree? \
E.g., filings show margin compression but analysts still bullish — what explains the gap?",
  "verdict": "BUY / HOLD / AVOID",
  "conviction": "LOW / MEDIUM / HIGH",
  "verdict_reasoning": "3-4 sentences. The primary factor driving the verdict. What price/event would \
reverse it. Specific downside risk and upside potential with numbers."
}}

Write a thorough analysis. Each field should be 3-6 detailed sentences with specific numbers."""


# ---------------------------------------------------------------------------
# Structured JSON schema (Ollama format param)
# ---------------------------------------------------------------------------

STOCK_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "company_name": {"type": "string"},
        "revenue_growth": {"type": "string"},
        "margin_trends": {"type": "string"},
        "bull_case": {"type": "string"},
        "bear_case": {"type": "string"},
        "key_risks": {"type": "array", "items": {"type": "string"}},
        "valuation_summary": {"type": "string"},
        "economic_profit": {"type": "string"},
        "alternative_data_insights": {"type": "string"},
        "management_tone": {"type": "string"},
        "insider_activity": {"type": "string"},
        "analyst_consensus": {"type": "string"},
        "competitive_moat": {"type": "string"},
        "catalyst_timeline": {"type": "string"},
        "cross_source_contradictions": {"type": "string"},
        "peer_relative": {"type": "string"},
        "verdict": {"type": "string", "enum": ["BUY", "HOLD", "AVOID"]},
        "conviction": {"type": "string", "enum": ["LOW", "MEDIUM", "HIGH"]},
        "verdict_reasoning": {"type": "string"},
    },
    "required": [
        "company_name", "revenue_growth", "margin_trends", "bull_case", "bear_case",
        "key_risks", "valuation_summary", "economic_profit", "competitive_moat",
        "verdict", "conviction", "verdict_reasoning",
    ],
}

CRITIQUE_SCHEMA = {
    "type": "object",
    "properties": {
        "unsupported_claims": {"type": "array", "items": {"type": "string"}},
        "math_errors": {"type": "array", "items": {"type": "string"}},
        "needs_revision": {"type": "boolean"},
        "revised": {"type": "object"},
    },
    "required": ["unsupported_claims", "math_errors", "needs_revision"],
}


# ---------------------------------------------------------------------------
# Regime tag builder (replaces 1-line macro brief with actionable tilts)
# ---------------------------------------------------------------------------

async def _build_regime_tag() -> dict:
    """Derive a regime tag + sector/factor tilts from macro signals.

    Returns {tag, summary, tilts} suitable for injection into the stock prompt.
    Pure-Python rule logic — no LLM. Deterministic so the same macro state
    always yields the same tilts.
    """
    try:
        regime, cape, fed, infl = await asyncio.gather(
            get_regime(), get_cape(), get_fed_funds(), get_inflation(),
        )
    except Exception:
        return {"tag": "UNKNOWN", "summary": "Macro data unavailable.", "tilts": []}

    vix = regime.get("vix") or 0
    hy = regime.get("hy_spread") or 0
    yc = regime.get("yield_spread")  # 2Y/10Y
    cpi_yoy = (infl.get("cpi") or {}).get("yoy_pct") or 0
    fed_trend = (fed.get("trend") or "").lower()
    cape_signal = (cape.get("signal") or "").lower()

    # Rule-based regime tag
    inverted = yc is not None and yc < 0
    high_inflation = cpi_yoy >= 4
    cutting = "cut" in fed_trend or "ease" in fed_trend
    hiking = "hike" in fed_trend or "tight" in fed_trend
    risk_off = vix >= 25 or hy >= 5
    risk_on = vix < 16 and hy < 3.5
    rich = "expensive" in cape_signal or "overvalued" in cape_signal

    if inverted and high_inflation:
        tag = "STAGFLATION_LATE_CYCLE"
    elif inverted and cutting:
        tag = "RECESSION_RISK_EASING"
    elif inverted:
        tag = "LATE_CYCLE"
    elif risk_off:
        tag = "RISK_OFF"
    elif risk_on and cutting:
        tag = "EARLY_CYCLE_REFLATION"
    elif risk_on and rich:
        tag = "MELT_UP_OVERVALUED"
    elif hiking and high_inflation:
        tag = "MID_CYCLE_TIGHTENING"
    else:
        tag = "MID_CYCLE_NEUTRAL"

    # Sector / factor tilts per regime
    TILT_TABLE = {
        "STAGFLATION_LATE_CYCLE": [
            "Prefer pricing power & short duration cash flows; penalize rate-sensitive growth.",
            "Favor energy, materials, defensives with proven cost pass-through.",
            "Heavy floating-rate debt is a HARD penalty.",
            "Long-duration unprofitable growth is a HARD avoid.",
        ],
        "RECESSION_RISK_EASING": [
            "Favor quality compounders with net cash; cyclicals will base before earnings trough.",
            "Avoid high-yield credit-sensitive names with refi walls inside 18 months.",
            "Defensives outperform on the way down; cyclicals lead on the way out — favor those with best balance sheets.",
        ],
        "LATE_CYCLE": [
            "Favor strong free cash flow yield and margin resilience over revenue growth.",
            "Penalize leverage; reward buybacks funded by FCF (not debt).",
        ],
        "RISK_OFF": [
            "Favor net cash, low beta, dividend coverage > 2x.",
            "Avoid recently IPO'd names, low-quality cyclicals, and any story stocks.",
        ],
        "EARLY_CYCLE_REFLATION": [
            "Favor cyclicals, small caps, operating leverage, and credit-sensitive names.",
            "Quality compounders may underperform sector rotation early in the cycle.",
        ],
        "MELT_UP_OVERVALUED": [
            "Demand wider margin of safety; raise the bar for valuation in BUY ratings.",
            "Favor demonstrably durable moats over momentum stories.",
            "Treat conviction with extra skepticism — sentiment is a tailwind that can reverse fast.",
        ],
        "MID_CYCLE_TIGHTENING": [
            "Favor pricing power and short-cycle businesses; penalize rate-sensitive long duration.",
            "Watch for margin compression from input costs hitting before pricing catches up.",
        ],
        "MID_CYCLE_NEUTRAL": [
            "No strong macro tilt — let bottom-up fundamentals drive the call.",
        ],
    }
    tilts = TILT_TABLE.get(tag, [])

    summary = (
        f"Regime: {regime.get('regime', '?')} | VIX {vix} | HY {hy}% | "
        f"2Y/10Y {yc}% | Fed {fed.get('rate')}% ({fed_trend or '?'}) | "
        f"CPI YoY {cpi_yoy}% | CAPE {cape.get('ratio')}x"
    )
    return {"tag": tag, "summary": summary, "tilts": tilts}


# ---------------------------------------------------------------------------
# Deterministic valuation math (no LLM arithmetic)
# ---------------------------------------------------------------------------

def _compute_valuation_math(company: dict, price_stats: dict | None,
                             regime_tag: str) -> dict:
    """Pure-Python valuation block fed into the stock prompt.

    Computes:
      - reverse-DCF implied perpetual growth at 10% required return
      - bear/base/bull EPS scenarios anchored on current P/E and 3Y avg P/E
      - probability-weighted expected return (probs nudged by regime + quality)
    All numbers are derived deterministically — the LLM does not do arithmetic.
    """
    out: dict = {"available": False}
    pe = company.get("pe_ratio")
    pe3y = company.get("pe_3y_avg")
    eg3 = company.get("earnings_growth_3y")  # %
    price = company.get("price") or (price_stats or {}).get("current_price")
    roic5 = company.get("roic_5y_avg")

    if not price or not pe or pe <= 0:
        return out

    out["available"] = True
    eps_ttm = round(price / pe, 4)
    out["eps_ttm"] = eps_ttm

    # Reverse DCF: P = E * (1+g) / (r - g) → g = (P*r - E) / (P + E)
    # Assume required return r = 10%
    r = 0.10
    g_implied = (price * r - eps_ttm) / (price + eps_ttm)
    out["reverse_dcf_implied_growth_pct"] = round(g_implied * 100, 1)
    out["reverse_dcf_required_return_pct"] = round(r * 100, 1)

    # Scenario fair value: anchor on the LOWER of (current P/E, 3Y avg P/E) for
    # base case so we don't extrapolate elevated multiples.
    pe_anchor = min(pe, pe3y) if pe3y and pe3y > 0 else pe

    # 3Y CAGR fallback if growth missing
    g_used = (eg3 or 0) / 100
    # Cap growth at 25% — beyond that single-year figures are unreliable
    g_used = max(min(g_used, 0.25), -0.25)

    bear_eps = eps_ttm * (1 + g_used * 0.3)   # 30% of trend
    base_eps = eps_ttm * (1 + g_used)
    bull_eps = eps_ttm * (1 + g_used * 1.6)   # 60% upside on growth

    # Multiple scenarios: bear = 0.7x anchor, base = anchor, bull = max(current, 3Y avg)
    bear_pe = pe_anchor * 0.7
    base_pe = pe_anchor
    bull_pe = max(pe, pe3y or pe)

    bear_fv = round(bear_eps * bear_pe, 2)
    base_fv = round(base_eps * base_pe, 2)
    bull_fv = round(bull_eps * bull_pe, 2)

    out["scenarios"] = {
        "bear": {"eps": round(bear_eps, 3), "pe": round(bear_pe, 2),
                 "fair_value": bear_fv, "return_pct": round((bear_fv / price - 1) * 100, 1)},
        "base": {"eps": round(base_eps, 3), "pe": round(base_pe, 2),
                 "fair_value": base_fv, "return_pct": round((base_fv / price - 1) * 100, 1)},
        "bull": {"eps": round(bull_eps, 3), "pe": round(bull_pe, 2),
                 "fair_value": bull_fv, "return_pct": round((bull_fv / price - 1) * 100, 1)},
    }

    # Probability weighting — quality + regime tweaks the base/bull/bear split
    p_bear, p_base, p_bull = 0.25, 0.50, 0.25
    if roic5 is not None and roic5 >= 15:
        p_bull += 0.05
        p_bear -= 0.05
    if roic5 is not None and roic5 < 5:
        p_bear += 0.05
        p_bull -= 0.05
    if regime_tag in ("RISK_OFF", "STAGFLATION_LATE_CYCLE", "RECESSION_RISK_EASING"):
        p_bear += 0.10
        p_bull -= 0.05
        p_base -= 0.05
    if regime_tag == "EARLY_CYCLE_REFLATION":
        p_bull += 0.10
        p_bear -= 0.10
    # Renormalize
    total = p_bear + p_base + p_bull
    p_bear, p_base, p_bull = p_bear / total, p_base / total, p_bull / total

    expected_value = p_bear * bear_fv + p_base * base_fv + p_bull * bull_fv
    expected_return = round((expected_value / price - 1) * 100, 1)
    out["probabilities"] = {"bear": round(p_bear, 2), "base": round(p_base, 2),
                            "bull": round(p_bull, 2)}
    out["expected_value"] = round(expected_value, 2)
    out["expected_return_pct"] = expected_return

    # Margin of safety vs base case
    out["margin_of_safety_vs_base_pct"] = round((base_fv / price - 1) * 100, 1)

    return out


def _format_valuation_math(v: dict) -> str:
    if not v.get("available"):
        return "Valuation math: insufficient inputs (missing price or P/E)."
    s = v["scenarios"]
    p = v["probabilities"]
    return (
        f"## Deterministic Valuation Math (Python-computed, no LLM arithmetic)\n"
        f"  EPS TTM (price / P/E): {v['eps_ttm']}\n"
        f"  Reverse-DCF implied growth at {v['reverse_dcf_required_return_pct']}% "
        f"required return: {v['reverse_dcf_implied_growth_pct']}%\n"
        f"  Scenarios (price → fair value):\n"
        f"    BEAR (p={p['bear']}): EPS {s['bear']['eps']} × {s['bear']['pe']}x = "
        f"${s['bear']['fair_value']} ({s['bear']['return_pct']:+.1f}%)\n"
        f"    BASE (p={p['base']}): EPS {s['base']['eps']} × {s['base']['pe']}x = "
        f"${s['base']['fair_value']} ({s['base']['return_pct']:+.1f}%)\n"
        f"    BULL (p={p['bull']}): EPS {s['bull']['eps']} × {s['bull']['pe']}x = "
        f"${s['bull']['fair_value']} ({s['bull']['return_pct']:+.1f}%)\n"
        f"  Expected fair value (prob-weighted): ${v['expected_value']}\n"
        f"  Expected return: {v['expected_return_pct']:+.1f}%\n"
        f"  Margin of safety vs base case: {v['margin_of_safety_vs_base_pct']:+.1f}%"
    )


# ---------------------------------------------------------------------------
# Peer comparison (fundamentals-similarity, since CSV has no sector field)
# ---------------------------------------------------------------------------

def _find_peers(company: dict, k: int = 3) -> list[dict]:
    """Find k closest peers by fundamental profile.

    The Börsdata CSV has no sector/industry/market-cap columns, so we form a
    'fundamentals peer set' — companies with similar quality (ROIC) and growth
    profile (3Y earnings growth). This surfaces 'apples-to-apples' valuation
    comparisons within the universe.
    """
    target_roic = company.get("roic")
    target_eg = company.get("earnings_growth_3y")
    target_id = company.get("id")
    if target_roic is None or target_eg is None:
        return []

    # Bound ROIC search range to plausible business returns. The Börsdata feed
    # produces nonsensical 1000%+ ROIC for companies with tiny invested capital.
    # Match within ±15pp of the target's ROIC, clipped to [-30, 100].
    target_roic_clip = max(-30, min(target_roic, 100))
    roic_lo = target_roic_clip - 15
    roic_hi = target_roic_clip + 15

    universe = get_all_companies()
    scored: list[tuple[float, dict]] = []
    for c in universe:
        if c.get("id") == target_id:
            continue
        roic = c.get("roic")
        eg = c.get("earnings_growth_3y")
        if roic is None or eg is None:
            continue
        if not (roic_lo <= roic <= roic_hi):
            continue
        # Need P/E for the comparison to be useful
        if not c.get("pe_ratio") or c["pe_ratio"] <= 0 or c["pe_ratio"] > 80:
            continue
        # Distance: normalized euclidean on (ROIC, EG3Y). ROIC weighted higher.
        d = ((roic - target_roic_clip) / 10) ** 2 * 1.5 + ((eg - target_eg) / 10) ** 2
        scored.append((d, c))

    scored.sort(key=lambda x: x[0])
    return [c for _, c in scored[:k]]


def _format_peers(target: dict, peers: list[dict]) -> str:
    if not peers:
        return ""
    lines = ["## Fundamentals Peer Set (closest by ROIC + 3Y earnings growth)"]
    headers = "  Company | P/E | P/E 3Y | ROIC | ROIC 5Y | EarnGrowth3Y | NetDebt/EBITDA | DivYld"
    lines.append(headers)

    def _row(c: dict, prefix: str = "  ") -> str:
        def f(v, suf="", fmt=".1f"):
            return f"{v:{fmt}}{suf}" if v is not None else "—"
        return (
            f"{prefix}{c.get('name', '?')[:30]} | "
            f"{f(c.get('pe_ratio'), 'x')} | {f(c.get('pe_3y_avg'), 'x')} | "
            f"{f(c.get('roic'), '%')} | {f(c.get('roic_5y_avg'), '%')} | "
            f"{f(c.get('earnings_growth_3y'), '%', '+.1f')} | "
            f"{f(c.get('net_debt_ebitda'), 'x', '+.1f')} | "
            f"{f(c.get('dividend_yield'), '%')}"
        )

    lines.append(_row(target, prefix="  >> "))  # >> marks the target
    for p in peers:
        lines.append(_row(p))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Verdict log (JSONL — for later hit-rate grading)
# ---------------------------------------------------------------------------

VERDICT_LOG_PATH = Path(__file__).parent.parent / ".cache" / "verdict_log.jsonl"


def _append_verdict_log(entry: dict) -> None:
    """Append one verdict to the JSONL log. Never raises."""
    try:
        VERDICT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with VERDICT_LOG_PATH.open("a") as f:
            f.write(json.dumps(entry, default=str) + "\n")
    except Exception as e:
        logger.warning("Failed to append verdict log: %s", e)


def read_verdict_log(limit: int = 500) -> list[dict]:
    """Return the most recent N verdict log entries."""
    if not VERDICT_LOG_PATH.exists():
        return []
    try:
        with VERDICT_LOG_PATH.open() as f:
            lines = f.readlines()
        return [json.loads(line) for line in lines[-limit:] if line.strip()]
    except Exception as e:
        logger.warning("Failed to read verdict log: %s", e)
        return []


# ---------------------------------------------------------------------------
# Critique-and-revise pass
# ---------------------------------------------------------------------------

async def _critique_and_revise(stock_json: dict, data_block: str) -> dict:
    """Skeptical PM pass: flag unsupported claims and return a corrected JSON.

    Single round of self-critique. Cheap (small input) and catches the bulk
    of fabricated numbers and contradictions.
    """
    if stock_json.get("parse_error"):
        return stock_json

    initial_str = json.dumps(stock_json, indent=2)[:10000]
    name = stock_json.get("company_name", "?")

    prompt = f"""You are a skeptical portfolio manager reviewing an analyst memo on {name}.

You will see (1) the SOURCE DATA the analyst had, and (2) their MEMO as JSON.

Your job:
1. List every CLAIM in the memo that is not directly supported by a number/quote in the source data.
2. List every MATH ERROR (wrong arithmetic, contradicted figures, units mismatched).
3. Decide if revision is needed. If yes, produce a CORRECTED JSON in the same shape — fix unsupported claims by either removing them or grounding them in the actual data, and reconcile any math errors with the deterministic valuation math block.

Be ruthless. If a claim cites a number that does not appear in the source, it is unsupported.
If the verdict contradicts the deterministic valuation math (e.g. BUY when expected return is -20%), flag it and revise.

===== SOURCE DATA =====
{data_block[:18000]}
===== END SOURCE =====

===== ANALYST MEMO (JSON) =====
{initial_str}
===== END MEMO =====

Respond with JSON only."""

    raw = await _ollama_call_bounded(
        prompt, num_predict=4096, temperature=0.1, timeout=300.0,
        num_ctx=32768, json_schema=CRITIQUE_SCHEMA,
    )
    if not raw:
        return stock_json

    try:
        critique = json.loads(raw)
    except json.JSONDecodeError:
        return stock_json

    if not critique.get("needs_revision"):
        # Attach critique notes for transparency even when no revision was made
        stock_json["_critique"] = {
            "unsupported_claims": critique.get("unsupported_claims", []),
            "math_errors": critique.get("math_errors", []),
            "revised": False,
        }
        return stock_json

    revised = critique.get("revised") or {}
    if not isinstance(revised, dict) or not revised:
        # Critique flagged issues but didn't return a usable revision — keep original
        stock_json["_critique"] = {
            "unsupported_claims": critique.get("unsupported_claims", []),
            "math_errors": critique.get("math_errors", []),
            "revised": False,
        }
        return stock_json

    # Merge: the revised dict wins on overlapping fields, but keep any extras
    # the critic dropped (e.g. quant_scores, sources are attached later).
    merged = {**stock_json, **revised}
    merged["_critique"] = {
        "unsupported_claims": critique.get("unsupported_claims", []),
        "math_errors": critique.get("math_errors", []),
        "revised": True,
    }
    return merged


async def _analyze_stock_structured(
    company: dict,
    compressed_research: str,
    macro_context: str,
    principles: str,
    quant_scores: dict | None = None,
    edgar_summary: str = "",
    price_stats: dict | None = None,
    valuation_math: dict | None = None,
    peers_block: str = "",
    regime_tilts: list[str] | None = None,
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
===== SEC EDGAR FILINGS (PRIMARY DATA SOURCE) =====
Data extracted from the last 4 quarterly reports (10-Q) and most recent annual report (10-K).
These are OFFICIAL SEC filings — the most reliable financial data available.
Use this data to ground ALL claims about revenue, margins, EPS, guidance, and financial health.

{edgar_summary}
===== END SEC FILINGS =====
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

    valuation_section = ""
    if valuation_math:
        valuation_section = "\n" + _format_valuation_math(valuation_math) + "\n"

    peers_section = f"\n{peers_block}\n" if peers_block else ""

    tilts_section = ""
    if regime_tilts:
        tilts_section = "\nRegime tilts (apply when scoring this name):\n" + \
            "\n".join(f"  - {t}" for t in regime_tilts) + "\n"

    prompt = f"""{STOCK_JSON_PROMPT.format(company_name=name)}

Investment principles:
{principles}

Macro context:
{macro_context}
{tilts_section}
--- COMPANY DATA ---

Börsdata Fundamentals:
{fundamentals}
{quant_section}{edgar_section}{price_section}{valuation_section}{peers_section}
Web Research Brief:
{compressed_research}

--- END DATA ---

Return JSON for {name} matching the required schema."""

    raw = await _ollama_call_bounded(
        prompt, num_predict=6144, temperature=0.2, timeout=600.0,
        num_ctx=32768, json_schema=STOCK_ANALYSIS_SCHEMA,
    )
    if not raw:
        return None

    parsed = _parse_stock_json(raw, name)
    # Schema-constrained output should always parse, but fall back gracefully.
    if parsed.get("parse_error"):
        return parsed

    # Critique-and-revise pass — uses the same data block the analyst saw.
    data_block = (
        f"Börsdata Fundamentals:\n{fundamentals}\n{quant_section}"
        f"{edgar_section}{price_section}{valuation_section}{peers_section}"
        f"Web Research Brief:\n{compressed_research}"
    )
    parsed = await _critique_and_revise(parsed, data_block)
    return parsed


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


async def _process_one_stock(
    company: dict,
    research_results: dict[str, dict],
    macro_context: str,
    regime: dict,
    principles: str,
    quant_scores_map: dict,
) -> dict | None:
    """Full per-stock pipeline. Designed to run concurrently with peers."""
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

    quant = quant_scores_map.get(stock_id)

    # EDGAR fetch + per-filing extraction + trend synthesis
    edgar_summary = ""
    edgar_result = None
    try:
        logger.info("Fetching & summarizing EDGAR filings for %s...", name)
        edgar_result = await summarize_company_filings(name)
        if edgar_result and not edgar_result.get("error"):
            parts = []
            for f in edgar_result.get("filings", []):
                if f.get("summary"):
                    parts.append(f"--- {f['form']} (filed {f['date']}) ---\n{f['summary']}")
            if edgar_result.get("trend_analysis"):
                parts.append(
                    f"--- QUARTERLY TREND SYNTHESIS (across all filings) ---\n"
                    f"{edgar_result['trend_analysis']}"
                )
            edgar_summary = "\n\n".join(parts) if parts else ""
    except Exception as e:
        logger.warning("EDGAR fetch failed for %s: %s", name, e)

    # Price history (best-effort)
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

    # Deterministic valuation math + peer set (pure Python, fast)
    valuation_math = _compute_valuation_math(company, price_stats, regime.get("tag", "UNKNOWN"))
    peers = _find_peers(company, k=3)
    peers_block = _format_peers(company, peers)

    logger.info("Analyzing %s (structured + critique)...", name)
    result = await _analyze_stock_structured(
        company, compressed, macro_context, principles,
        quant_scores=quant, edgar_summary=edgar_summary, price_stats=price_stats,
        valuation_math=valuation_math, peers_block=peers_block,
        regime_tilts=regime.get("tilts", []),
    )
    if not result:
        return None

    if quant:
        result["quant_scores"] = quant
    if price_stats:
        result["price_stats"] = price_stats
    if research and research.get("sources"):
        result["sources"] = research["sources"][:8]
    if valuation_math.get("available"):
        result["valuation_math"] = valuation_math
    if peers:
        result["peers"] = [
            {k: p.get(k) for k in ("name", "id", "pe_ratio", "pe_3y_avg",
                                    "roic", "roic_5y_avg", "earnings_growth_3y",
                                    "net_debt_ebitda", "dividend_yield")}
            for p in peers
        ]
    result["regime_tag"] = regime.get("tag")
    if edgar_result and not edgar_result.get("error"):
        result["edgar_filings"] = {
            "filing_count": edgar_result.get("filing_count", {}),
            "filings": [
                {"form": f["form"], "date": f["date"], "url": f.get("url", "")}
                for f in edgar_result.get("filings", [])
            ],
            "trend_analysis": edgar_result.get("trend_analysis", ""),
        }

    # Append verdict to the JSONL log so we can grade hit rate later.
    if result.get("verdict"):
        _append_verdict_log({
            "date": date.today().isoformat(),
            "stock_id": stock_id,
            "company": name,
            "price": (price_stats or {}).get("current_price") or company.get("price"),
            "verdict": result.get("verdict"),
            "conviction": result.get("conviction"),
            "regime_tag": regime.get("tag"),
            "expected_return_pct": valuation_math.get("expected_return_pct"),
            "fair_value_base": (valuation_math.get("scenarios") or {}).get("base", {}).get("fair_value"),
            "model": settings.ollama_model,
            "revised": (result.get("_critique") or {}).get("revised", False),
        })

    return result


async def generate_stock_analyses(stock_ids: list[str]) -> dict:
    """Generate structured stock analyses independently from macro.

    Per-stock work runs concurrently (bounded by the Ollama semaphore so the
    local GPU isn't saturated). Returns
    {stocks: [...], regime, portfolio_risk, error, model, date}.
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

    # Web research, macro brief, regime tag, principles, quant scores: parallel
    company_names = [c.get("name", "") for c in selected if c.get("name")]
    research_task = research_companies(company_names) if company_names else None
    macro_brief_task = _build_macro_context_brief()
    regime_task = _build_regime_tag()

    research_results: dict[str, dict] = {}
    try:
        results, macro_context, regime = await asyncio.gather(
            research_task if research_task else _noop_list(),
            macro_brief_task,
            regime_task,
        )
        if results:
            for r in results:
                research_results[r["company"]] = r
    except Exception as e:
        logger.warning("Pre-stock setup failed: %s", e)
        macro_context = "Macro data unavailable."
        regime = {"tag": "UNKNOWN", "tilts": [], "summary": ""}

    principles = _load_investment_principles()
    quant_scores_map = get_scores_for_stocks(stock_ids)
    portfolio_risk = compute_portfolio_risk(stock_ids) if len(stock_ids) > 1 else None

    # Run per-stock pipelines concurrently. The Ollama semaphore inside
    # _ollama_call_bounded keeps GPU pressure manageable.
    tasks = [
        _process_one_stock(
            c, research_results, macro_context, regime, principles, quant_scores_map,
        )
        for c in selected
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    stock_results = [r for r in results if isinstance(r, dict)]
    for r in results:
        if isinstance(r, Exception):
            logger.error("Per-stock pipeline crashed: %s", r)

    output = {
        "stocks": stock_results,
        "regime": regime,
        "portfolio_risk": portfolio_risk,
        "error": None,
        "model": settings.ollama_model,
        "date": date.today().isoformat(),
    }
    _cache[cache_key] = output
    return output


async def _noop_list() -> list:
    return []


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
        ("peer_relative", "Peer Comparison"),
        ("economic_profit", "Economic Profit (Mauboussin)"),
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
