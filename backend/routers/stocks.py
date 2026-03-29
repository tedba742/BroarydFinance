from fastapi import APIRouter, Query
from pydantic import BaseModel
from services.borsdata_service import get_all_companies

router = APIRouter()


class StockSummary(BaseModel):
    id: str
    name: str
    price: float | None = None
    market_cap_bn: float | None = None
    pe_ratio: float | None = None
    pe_3y_avg: float | None = None
    peg_ratio: float | None = None
    dividend_yield: float | None = None
    profit_margin: float | None = None
    earnings_growth_1y: float | None = None
    price_change_3m: float | None = None
    price_change_1y: float | None = None
    share_change_3y: float | None = None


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
    div_min: float | None = Query(None),
    margin_min: float | None = Query(None),
    market_cap_min: float | None = Query(None, description="Min market cap in billions"),
    peg_min: float | None = Query(None),
    share_change_max: float | None = Query(None, description="Max share count change 3Y %"),
    pe_below_3y_avg: bool = Query(False, description="Only companies with P/E below 3Y avg P/E"),
    sort_by: str = Query("market_cap_bn", description="Sort field"),
    sort_dir: str = Query("desc", description="asc or desc"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    companies = get_all_companies()

    # Filter
    filtered = []
    search_lower = search.lower().strip()
    for c in companies:
        if search_lower and search_lower not in c.get("name", "").lower():
            continue
        if pe_min is not None and (c.get("pe_ratio") is None or c["pe_ratio"] < pe_min):
            continue
        if pe_max is not None and (c.get("pe_ratio") is None or c["pe_ratio"] > pe_max):
            continue
        if peg_max is not None and (c.get("peg_ratio") is None or c["peg_ratio"] > peg_max):
            continue
        if div_min is not None and (c.get("dividend_yield") is None or c["dividend_yield"] < div_min):
            continue
        if margin_min is not None and (c.get("profit_margin") is None or c["profit_margin"] < margin_min):
            continue
        if market_cap_min is not None and (c.get("market_cap_bn") is None or c["market_cap_bn"] < market_cap_min):
            continue
        if peg_min is not None and (c.get("peg_ratio") is None or c["peg_ratio"] < peg_min):
            continue
        if share_change_max is not None and (c.get("share_change_3y") is None or c["share_change_3y"] > share_change_max):
            continue
        if pe_below_3y_avg and (c.get("pe_ratio") is None or c.get("pe_3y_avg") is None or c["pe_ratio"] >= c["pe_3y_avg"]):
            continue
        filtered.append(c)

    # Sort
    valid_sort_fields = {
        "name", "price", "market_cap_bn", "pe_ratio", "pe_3y_avg",
        "peg_ratio", "dividend_yield", "profit_margin",
        "earnings_growth_1y", "price_change_3m", "price_change_1y",
        "share_change_3y",
    }
    if sort_by not in valid_sort_fields:
        sort_by = "market_cap_bn"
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
            market_cap_bn=c.get("market_cap_bn"),
            pe_ratio=c.get("pe_ratio"),
            pe_3y_avg=c.get("pe_3y_avg"),
            peg_ratio=c.get("peg_ratio"),
            dividend_yield=c.get("dividend_yield"),
            profit_margin=c.get("profit_margin"),
            earnings_growth_1y=c.get("earnings_growth_1y"),
            price_change_3m=c.get("price_change_3m"),
            price_change_1y=c.get("price_change_1y"),
            share_change_3y=c.get("share_change_3y"),
        )
        for c in page_items
    ]

    return StocksResponse(stocks=stocks, total=total, page=page, per_page=per_page)
