from fastapi import APIRouter
from pydantic import BaseModel
from services.buffett_service import get_buffett_indicator
from services.currency_service import get_all_currencies
from services.regime_service import get_regime
from services.cape_service import get_cape
from services.margin_debt_service import get_margin_debt
from services.fed_funds_service import get_fed_funds
from services.central_bank_service import get_central_banks
from services.commodity_service import get_commodities
from services.m2_service import get_m2
from services.dxy_service import get_dxy
from services.sentiment_service import get_sentiment
from services.credit_health_service import get_credit_health
from services.inflation_service import get_inflation
from services.labor_service import get_labor
from services.ai_analysis_service import (
    generate_analysis,
    generate_macro_analysis,
    generate_stock_analyses,
    summarize_company_filings,
    save_edgar_analysis,
    list_saved_edgar_analyses,
    load_edgar_analysis,
    delete_edgar_analysis,
    generate_macro_aligned_analysis,
)
from services.web_research_service import research_company
from services.leading_indicators_service import get_leading_indicators
from services.correlation_service import get_correlation_matrix
from services.capital_flow_service import get_capital_flows
from services.cycle_service import get_cycle_analysis
from services.quality_spread_service import get_quality_spread
from services.net_liquidity_service import get_net_liquidity
from services.recession_watch_service import get_recession_watch
from services.quant_scoring_service import (
    get_scores_for_stocks,
    compute_portfolio_risk,
)

router = APIRouter()


@router.get("/buffett")
async def buffett():
    return await get_buffett_indicator()


@router.get("/currencies")
async def currencies():
    data = await get_all_currencies()
    return {"currencies": data}


@router.get("/regime")
async def regime():
    return await get_regime()


@router.get("/cape")
async def cape():
    return await get_cape()


@router.get("/margin-debt")
async def margin_debt():
    return await get_margin_debt()


@router.get("/fed-funds")
async def fed_funds():
    return await get_fed_funds()


@router.get("/central-banks")
async def central_banks():
    return await get_central_banks()


@router.get("/commodities")
async def commodities():
    return await get_commodities()


@router.get("/m2")
async def m2():
    return await get_m2()


@router.get("/dxy")
async def dxy():
    return await get_dxy()


@router.get("/sentiment")
async def sentiment():
    return await get_sentiment()


@router.get("/credit-health")
async def credit_health():
    return await get_credit_health()


@router.get("/inflation")
async def inflation():
    return await get_inflation()


@router.get("/labor")
async def labor():
    return await get_labor()


@router.get("/leading-indicators")
async def leading_indicators():
    return await get_leading_indicators()


@router.get("/correlations")
async def correlations():
    return await get_correlation_matrix()


@router.get("/capital-flows")
async def capital_flows():
    return await get_capital_flows()


@router.get("/cycles")
async def cycles():
    return await get_cycle_analysis()


@router.get("/quality-spread")
async def quality_spread():
    return await get_quality_spread()


@router.get("/net-liquidity")
async def net_liquidity():
    return await get_net_liquidity()


@router.get("/recession-watch")
async def recession_watch():
    return await get_recession_watch()


class AnalysisRequest(BaseModel):
    stock_ids: list[str] = []


class StockAnalysisRequest(BaseModel):
    stock_ids: list[str]


class ResearchRequest(BaseModel):
    company: str


@router.post("/research")
async def research(body: ResearchRequest):
    return await research_company(body.company)


class EdgarRequest(BaseModel):
    company: str


@router.post("/edgar/analyze")
async def edgar_analyze(body: EdgarRequest):
    """Deep SEC EDGAR analysis: fetch last 4 10-Qs + annual 10-K, summarize each, synthesize trends."""
    return await summarize_company_filings(body.company)


@router.post("/edgar/save")
async def edgar_save(body: EdgarRequest):
    """Run EDGAR analysis and save to disk for later cross-reference."""
    result = await summarize_company_filings(body.company)
    if result.get("error"):
        return result
    save_result = save_edgar_analysis(result)
    return {**result, **save_result}


@router.get("/edgar/saved")
async def edgar_saved():
    """List all saved EDGAR analyses."""
    return {"analyses": list_saved_edgar_analyses()}


@router.get("/edgar/saved/{company}")
async def edgar_saved_detail(company: str):
    """Load a specific saved EDGAR analysis."""
    data = load_edgar_analysis(company)
    if not data:
        return {"error": f"No saved analysis found for '{company}'."}
    return data


@router.delete("/edgar/saved/{company}")
async def edgar_saved_delete(company: str):
    """Delete a saved EDGAR analysis."""
    deleted = delete_edgar_analysis(company)
    return {"deleted": deleted, "company": company}


class MacroAlignedRequest(BaseModel):
    companies: list[str] | None = None


@router.post("/analysis/macro-aligned")
async def macro_aligned(body: MacroAlignedRequest = MacroAlignedRequest()):
    """Cross-reference saved SEC analyses with current macro environment."""
    return await generate_macro_aligned_analysis(body.companies)


# Split endpoints
@router.post("/analysis/macro")
async def analysis_macro():
    """Macro-only analysis (no stocks)."""
    return await generate_macro_analysis()


@router.post("/analysis/stocks")
async def analysis_stocks(body: StockAnalysisRequest):
    """Stock-only structured analysis (independent from macro)."""
    return await generate_stock_analyses(stock_ids=body.stock_ids)


# Quant factor scores
@router.post("/quant/scores")
async def quant_scores(body: StockAnalysisRequest):
    """Multi-factor scores for selected stocks (cross-sectional ranking)."""
    return get_scores_for_stocks(body.stock_ids)


@router.post("/quant/portfolio")
async def quant_portfolio(body: StockAnalysisRequest):
    """Portfolio-level risk analysis: factor exposures, concentration, tilts."""
    return compute_portfolio_risk(body.stock_ids)


# Combined (backward compatible)
@router.post("/analysis")
async def analysis(body: AnalysisRequest = AnalysisRequest()):
    return await generate_analysis(stock_ids=body.stock_ids)
