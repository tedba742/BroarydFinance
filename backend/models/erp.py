from typing import Literal
from pydantic import BaseModel


class ERPDataPoint(BaseModel):
    country: str
    index_name: str
    pe_ratio: float | None
    earnings_yield: float | None
    bond_yield_10y: float | None
    erp: float | None
    historical_avg_erp: float
    signal: Literal["GREEN", "LIGHT_GREEN", "AMBER", "RED", "UNKNOWN"]
    tina_active: bool
    duration_warning: bool


class ERPResponse(BaseModel):
    erp_data: list[ERPDataPoint]
    as_of: str
