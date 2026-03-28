from datetime import date
from fastapi import APIRouter
from models.index import IndicesResponse, IndexData
from services.stooq_service import get_all_indices

router = APIRouter()


@router.get("/indices", response_model=IndicesResponse)
async def get_indices():
    raw = await get_all_indices()
    return IndicesResponse(indices=[IndexData(**i) for i in raw], as_of=str(date.today()))
