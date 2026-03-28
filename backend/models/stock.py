from pydantic import BaseModel


class OHLCVPoint(BaseModel):
    date: str
    open: float | None
    high: float | None
    low: float | None
    close: float | None
    volume: int | None


class StockData(BaseModel):
    ticker: str
    name: str | None
    price: float | None
    currency: str | None
    change_pct: float | None
    pe_ratio: float | None
    pe_3y_avg: float | None = None
    eps_ttm: float | None
    sector: str | None
    country: str | None
    market_cap_bn: float | None
    dividend_yield: float | None = None
    peg_ratio: float | None = None
    profit_margin: float | None = None
    earnings_growth_1y: float | None = None
    price_change_3m: float | None = None
    price_change_1y: float | None = None
    relevant_bond_yield: float | None
    price_history: list[OHLCVPoint]
