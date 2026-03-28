import asyncio

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.riksbank_service import fetch_latest, SERIES_MAP

router = APIRouter()

ECB_YC_BASE = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM"

US_TENORS  = [("3M", "US_3M", 3), ("6M", "US_6M", 6), ("5Y", "US_5Y", 60), ("10Y", "US_10Y", 120)]
ECB_TENORS = [("2Y", "SR_2Y", 24), ("5Y", "SR_5Y", 60), ("10Y", "SR_10Y", 120), ("30Y", "SR_30Y", 360)]
SE_TENORS  = [("2Y", "SE_2Y", 24), ("5Y", "SE_5Y", 60), ("10Y", "SE_10Y", 120)]


class YieldCurveResponse(BaseModel):
    country: str
    curve: list[dict]
    spread_2y_10y: float | None


async def _ecb_spot(tenor_code: str) -> float | None:
    url = f"{ECB_YC_BASE}.{tenor_code}?format=jsondata&lastNObservations=1"
    try:
        async with httpx.AsyncClient(timeout=10.0) as c:
            r = await c.get(url)
        if r.status_code != 200:
            return None
        data = r.json()
        series = data.get("dataSets", [{}])[0].get("series", {})
        obs = next(iter(series.values()), {}).get("observations", {})
        val = next(iter(obs.values()), [None])[0]
        return round(float(val), 3) if val is not None else None
    except Exception:
        return None


@router.get("/yield-curve/{country}", response_model=YieldCurveResponse)
async def get_yield_curve(country: str):
    country = country.upper()

    try:
        if country == "US":
            async with httpx.AsyncClient() as c:
                vals = await asyncio.gather(*[fetch_latest(SERIES_MAP[k][0], c) for _, k, _ in US_TENORS])
            curve = [{"tenor": t, "tenor_months": m, "yield": v} for (t, _, m), v in zip(US_TENORS, vals)]

        elif country in ("EU", "DE", "FR"):
            vals = await asyncio.gather(*[_ecb_spot(code) for _, code, _ in ECB_TENORS])
            curve = [{"tenor": t, "tenor_months": m, "yield": v} for (t, _, m), v in zip(ECB_TENORS, vals)]
            country = "EU"

        elif country == "SE":
            async with httpx.AsyncClient() as c:
                vals = await asyncio.gather(*[fetch_latest(SERIES_MAP[k][0], c) for _, k, _ in SE_TENORS])
            curve = [{"tenor": t, "tenor_months": m, "yield": v} for (t, _, m), v in zip(SE_TENORS, vals)]

        else:
            raise HTTPException(status_code=400, detail="Supported: US, EU, SE")
    except HTTPException:
        raise
    except Exception:
        curve = []

    y_short = next((p["yield"] for p in curve if p["yield"] is not None), None)
    y10 = next((p["yield"] for p in curve if p["tenor"] == "10Y" and p["yield"] is not None), None)
    spread = round(y10 - y_short, 3) if (y_short and y10) else None

    return YieldCurveResponse(country=country, curve=curve, spread_2y_10y=spread)
