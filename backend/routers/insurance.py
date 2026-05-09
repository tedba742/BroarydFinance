from fastapi import APIRouter
from pydantic import BaseModel

from services.insurance_service import (
    analyze_insurance_company,
    get_checklist,
    get_companies,
    get_sector_dashboard,
    get_sector_macro_context,
    refresh_all_metrics,
    refresh_company_metrics,
)

router = APIRouter(prefix="/insurance", tags=["insurance"])


@router.get("/universe")
async def universe():
    """Curated insurance universe (P&C / specialty compounders)."""
    return {"companies": get_companies()}


@router.get("/sector")
async def sector_dashboard():
    """Sector-level aggregates: avg combined ratio, hard/soft signal, leaderboard."""
    return get_sector_dashboard()


@router.get("/macro")
async def sector_macro():
    """Macro signals that hit insurance hardest: rates, HY spread, regime."""
    return await get_sector_macro_context()


@router.get("/checklist")
async def checklist():
    """Educational checklist: how to analyze an insurance stock end-to-end."""
    return get_checklist()


class AnalyzeRequest(BaseModel):
    ticker: str


@router.post("/analyze")
async def analyze(body: AnalyzeRequest):
    """Run an insurance-specific AI analysis on one ticker (must be in universe)."""
    return await analyze_insurance_company(body.ticker)


class RefreshRequest(BaseModel):
    ticker: str


@router.post("/refresh")
async def refresh(body: RefreshRequest):
    """Refresh combined ratio + ROE for one ticker via web research extraction.

    Atomically updates the universe JSON and invalidates the sector cache.
    """
    return await refresh_company_metrics(body.ticker)


@router.post("/refresh-all")
async def refresh_all():
    """Refresh metrics for every company in the universe (parallel, bounded by Ollama semaphore)."""
    return await refresh_all_metrics()
