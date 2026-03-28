from typing import Literal
from pydantic import BaseModel


class BondDataPoint(BaseModel):
    date: str
    yield_: float

    class Config:
        populate_by_name = True

    def model_dump(self, **kwargs):
        d = super().model_dump(**kwargs)
        d["yield"] = d.pop("yield_")
        return d


class BondSeries(BaseModel):
    country: str
    tenor: str
    current_yield: float | None
    yield_1y_ago: float | None
    change_1d: float | None = None
    change_1w: float | None = None
    change_1m: float | None = None
    change_3m: float | None = None
    change_1y: float | None = None
    history: list[dict]
    source: Literal["RIKSBANK", "ECB", "FRED", "YFINANCE", "TREASURY", "STATIC"]
    series_id: str
    stale: bool = False


class BondsResponse(BaseModel):
    bonds: list[BondSeries]
    as_of: str
