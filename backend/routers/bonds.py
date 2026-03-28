from datetime import date
from fastapi import APIRouter
from models.bond import BondsResponse
from services.bond_aggregator import get_all_bonds

router = APIRouter()


@router.get("/bonds", response_model=BondsResponse)
async def get_bonds():
    bonds = await get_all_bonds()
    return BondsResponse(bonds=bonds, as_of=str(date.today()))
