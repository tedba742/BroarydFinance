from fastapi import APIRouter
from models.erp import ERPResponse
from services.erp_calculator import calculate_all_erp

router = APIRouter()


@router.get("/erp", response_model=ERPResponse)
async def get_erp():
    return await calculate_all_erp()
