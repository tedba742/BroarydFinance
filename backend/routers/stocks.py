from fastapi import APIRouter, Query
from pydantic import BaseModel
from services.borsdata_service import get_all_companies
from services.economic_profit_service import compute_metrics as _ep_metrics

router = APIRouter()


class StockSummary(BaseModel):
    id: str
    name: str
    price: float | None = None
    ma_200d: float | None = None
    pe_ratio: float | None = None
    pe_3y_avg: float | None = None
    peg_ratio: float | None = None
    dividend_yield: float | None = None
    profit_margin: float | None = None
    roic: float | None = None
    roic_5y_avg: float | None = None
    roe: float | None = None
    roc_3y_avg: float | None = None
    equity_growth_1y: float | None = None
    equity_growth_3y: float | None = None
    ebit_growth_yoy: float | None = None
    earnings_growth_3y: float | None = None
    fcf_per_share_growth_1y: float | None = None
    cash_per_share: float | None = None
    net_debt_ebitda: float | None = None
    share_change_3y: float | None = None
    # Mauboussin Economic Profit framework
    ep_spread_5y: float | None = None       # roic_5y_avg - WACC (through-cycle)
    ep_spread_current: float | None = None  # roic - WACC
    ep_sustainability: float | None = None  # roic / roic_5y_avg
    ep_quadrant: str | None = None          # compounder/cash_cow/value_destroyer/dead_money/neutral/unknown


class StocksResponse(BaseModel):
    stocks: list[StockSummary]
    total: int
    page: int
    per_page: int


def _safe(val, default=None):
    """Return val if not None, else default."""
    return val if val is not None else default


@router.get("/stocks", response_model=StocksResponse)
async def list_stocks(
    search: str = Query("", description="Search company name"),
    pe_min: float | None = Query(None),
    pe_max: float | None = Query(None),
    peg_max: float | None = Query(None),
    peg_min: float | None = Query(None),
    div_min: float | None = Query(None),
    margin_min: float | None = Query(None),
    roic_min: float | None = Query(None, description="Min ROIC %"),
    roe_min: float | None = Query(None, description="Min ROE %"),
    net_debt_ebitda_max: float | None = Query(None, description="Max net debt / EBITDA"),
    share_change_max: float | None = Query(None, description="Max share count change 3Y %"),
    pe_below_3y_avg: bool = Query(False, description="Only companies with P/E below 3Y avg P/E"),
    ep_spread_min: float | None = Query(None, description="Min 5Y ROIC-WACC spread (pp)"),
    value_creators_only: bool = Query(False, description="Only compounders + cash cows"),
    ep_quadrant: str | None = Query(None, description="Filter by EP quadrant"),
    sort_by: str = Query("ep_spread_5y", description="Sort field"),
    sort_dir: str = Query("desc", description="asc or desc"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    companies = get_all_companies()

    # Enrich each company with EP metrics so sort/filter/response all see them
    enriched_companies = []
    for c in companies:
        m = _ep_metrics(c)
        ec = dict(c)
        ec["ep_spread_5y"] = m.ep_spread_5y
        ec["ep_spread_current"] = m.ep_spread_current
        ec["ep_sustainability"] = m.ep_sustainability
        ec["ep_quadrant"] = m.quadrant
        enriched_companies.append(ec)

    value_creator_quadrants = {"compounder", "cash_cow"}

    # Filter
    filtered = []
    search_lower = search.lower().strip()
    for c in enriched_companies:
        if search_lower and search_lower not in c.get("name", "").lower():
            continue
        if pe_min is not None and (c.get("pe_ratio") is None or c["pe_ratio"] < pe_min):
            continue
        if pe_max is not None and (c.get("pe_ratio") is None or c["pe_ratio"] > pe_max):
            continue
        if peg_max is not None and (c.get("peg_ratio") is None or c["peg_ratio"] > peg_max):
            continue
        if peg_min is not None and (c.get("peg_ratio") is None or c["peg_ratio"] < peg_min):
            continue
        if div_min is not None and (c.get("dividend_yield") is None or c["dividend_yield"] < div_min):
            continue
        if margin_min is not None and (c.get("profit_margin") is None or c["profit_margin"] < margin_min):
            continue
        if roic_min is not None and (c.get("roic") is None or c["roic"] < roic_min):
            continue
        if roe_min is not None and (c.get("roe") is None or c["roe"] < roe_min):
            continue
        if net_debt_ebitda_max is not None and (c.get("net_debt_ebitda") is None or c["net_debt_ebitda"] > net_debt_ebitda_max):
            continue
        if share_change_max is not None and (c.get("share_change_3y") is None or c["share_change_3y"] > share_change_max):
            continue
        if pe_below_3y_avg and (c.get("pe_ratio") is None or c.get("pe_3y_avg") is None or c["pe_ratio"] >= c["pe_3y_avg"]):
            continue
        if ep_spread_min is not None and (c.get("ep_spread_5y") is None or c["ep_spread_5y"] < ep_spread_min):
            continue
        if value_creators_only and c.get("ep_quadrant") not in value_creator_quadrants:
            continue
        if ep_quadrant is not None and c.get("ep_quadrant") != ep_quadrant:
            continue
        filtered.append(c)

    # Sort
    valid_sort_fields = {
        "name", "price", "ma_200d", "pe_ratio", "pe_3y_avg",
        "peg_ratio", "dividend_yield", "profit_margin",
        "roic", "roic_5y_avg", "roe", "roc_3y_avg",
        "equity_growth_1y", "equity_growth_3y", "ebit_growth_yoy",
        "earnings_growth_3y", "fcf_per_share_growth_1y",
        "cash_per_share", "net_debt_ebitda", "share_change_3y",
        "ep_spread_5y", "ep_spread_current", "ep_sustainability",
    }
    if sort_by not in valid_sort_fields:
        sort_by = "ep_spread_5y"
    reverse = sort_dir != "asc"
    filtered.sort(key=lambda x: (_safe(x.get(sort_by), float("-inf")),), reverse=reverse)

    # Paginate
    total = len(filtered)
    start = (page - 1) * per_page
    page_items = filtered[start:start + per_page]

    stocks = [
        StockSummary(
            id=c.get("id", ""),
            name=c.get("name", ""),
            price=c.get("price"),
            ma_200d=c.get("ma_200d"),
            pe_ratio=c.get("pe_ratio"),
            pe_3y_avg=c.get("pe_3y_avg"),
            peg_ratio=c.get("peg_ratio"),
            dividend_yield=c.get("dividend_yield"),
            profit_margin=c.get("profit_margin"),
            roic=c.get("roic"),
            roic_5y_avg=c.get("roic_5y_avg"),
            roe=c.get("roe"),
            roc_3y_avg=c.get("roc_3y_avg"),
            equity_growth_1y=c.get("equity_growth_1y"),
            equity_growth_3y=c.get("equity_growth_3y"),
            ebit_growth_yoy=c.get("ebit_growth_yoy"),
            earnings_growth_3y=c.get("earnings_growth_3y"),
            fcf_per_share_growth_1y=c.get("fcf_per_share_growth_1y"),
            cash_per_share=c.get("cash_per_share"),
            net_debt_ebitda=c.get("net_debt_ebitda"),
            share_change_3y=c.get("share_change_3y"),
            ep_spread_5y=c.get("ep_spread_5y"),
            ep_spread_current=c.get("ep_spread_current"),
            ep_sustainability=c.get("ep_sustainability"),
            ep_quadrant=c.get("ep_quadrant"),
        )
        for c in page_items
    ]

    return StocksResponse(stocks=stocks, total=total, page=page, per_page=per_page)
