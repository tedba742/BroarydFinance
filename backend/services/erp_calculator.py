"""
Equity Risk Premium calculator.
ERP = Earnings Yield (100/P/E) - 10Y Government Bond Yield
Historical average ERPs from Damodaran (Jan 2025).
"""
from datetime import date
from typing import Literal

from models.erp import ERPDataPoint, ERPResponse
from services.bond_aggregator import get_bond_yield_10y
from services.stooq_service import get_all_indices

HISTORICAL_AVG_ERP: dict[str, float] = {
    "US": 3.5, "DE": 4.2, "UK": 4.0, "SE": 4.5, "FR": 3.8, "CA": 4.0,
}

INDEX_TO_BOND_COUNTRY = {
    "S&P 500":          "US",
    "NASDAQ 100":       "US",
    "DAX":              "DE",
    "FTSE 100":         "UK",
    "CAC 40":           "FR",
    "OMX Stockholm 30": "SE",
    "TSX Composite":    "CA",
}


def _signal(erp: float | None, avg: float) -> Literal["GREEN", "LIGHT_GREEN", "AMBER", "RED", "UNKNOWN"]:
    if erp is None:
        return "UNKNOWN"
    if erp > avg + 1.0:
        return "GREEN"
    if erp > avg:
        return "LIGHT_GREEN"
    if erp > 0:
        return "AMBER"
    return "RED"


async def calculate_all_erp() -> ERPResponse:
    import asyncio

    indices = await get_all_indices()

    # Fetch all needed bond yields concurrently
    countries = [INDEX_TO_BOND_COUNTRY.get(idx["name"], "US") for idx in indices]
    unique_countries = list(set(countries))
    yields = await asyncio.gather(*[get_bond_yield_10y(c) for c in unique_countries])
    bond_yield_map = dict(zip(unique_countries, yields))

    data_points = []
    for idx, country in zip(indices, countries):
        avg_erp = HISTORICAL_AVG_ERP.get(country, 3.5)
        pe = idx.get("pe_ratio")
        bond_yield = bond_yield_map.get(country)

        earnings_yield = round(100.0 / pe, 2) if pe and pe > 0 else None
        erp = round(earnings_yield - bond_yield, 2) if (earnings_yield is not None and bond_yield is not None) else None

        data_points.append(ERPDataPoint(
            country=country,
            index_name=idx["name"],
            pe_ratio=pe,
            earnings_yield=earnings_yield,
            bond_yield_10y=bond_yield,
            erp=erp,
            historical_avg_erp=avg_erp,
            signal=_signal(erp, avg_erp),
            tina_active=bond_yield is not None and bond_yield < 2.0,
            duration_warning=(pe is not None and pe > 25) and (bond_yield is not None and bond_yield > 4.0),
        ))

    return ERPResponse(erp_data=data_points, as_of=str(date.today()))
