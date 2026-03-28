from pydantic import BaseModel


class IndexData(BaseModel):
    name: str
    ticker: str
    region: str
    price: float | None
    change_pct: float | None
    change_1w: float | None = None
    change_1m: float | None = None
    change_ytd: float | None = None
    pe_ratio: float | None
    currency: str


class IndicesResponse(BaseModel):
    indices: list[IndexData]
    as_of: str
