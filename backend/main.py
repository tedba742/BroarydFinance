import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import bonds, indices, erp, stocks, yield_curve, macro, insurance
from services.riksbank_service import warm_cache


@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.create_task(warm_cache())  # Pre-fetch bond data in background
    yield


app = FastAPI(title="BroarydFinance API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(bonds.router, prefix="/api")
app.include_router(indices.router, prefix="/api")
app.include_router(erp.router, prefix="/api")
app.include_router(stocks.router, prefix="/api")
app.include_router(yield_curve.router, prefix="/api")
app.include_router(macro.router, prefix="/api")
app.include_router(insurance.router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok"}
