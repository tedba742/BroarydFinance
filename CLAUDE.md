# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

```bash
# Backend (FastAPI)
cd backend && source .venv/bin/activate && uvicorn main:app --reload  # runs on :8000

# Frontend (React + Vite)
cd frontend && npm run dev        # runs on :5173, proxies /api → :8000
cd frontend && npm run build      # tsc + vite build
cd frontend && npm run typecheck  # tsc --noEmit
```

No test framework, linter, or CI/CD is configured.

## Architecture

Investment analysis dashboard: React+TS frontend consumed by a FastAPI backend that aggregates free financial data from external APIs.

### Backend (Python FastAPI)

**Request flow:** Router → Service → External API (cached with `cachetools.TTLCache`)

- `main.py` — app entry, CORS (localhost:5173), mounts 6 routers under `/api`, pre-warms Riksbank cache on startup
- `config.py` — `Settings(BaseSettings)` with cache TTLs (quotes: 15min, fundamentals: 4h)
- `routers/` — thin HTTP layer: bonds, indices, erp, stocks, yield_curve, macro
- `services/` — 23 modules that fetch/calculate data. Each service owns its own TTLCache instance
- `models/` — Pydantic response schemas (bond, erp, index, stock)

**Key service patterns:**
- `bond_aggregator.py` orchestrates `riksbank_service` + `fred_service` and calculates period changes
- `erp_calculator.py` combines index P/E from `stooq_service` with bond yields to compute equity risk premium signals
- `regime_service.py` combines VIX + HY spread + yield curve into a market regime classification
- Services use `asyncio.gather()` for parallel external fetches
- No database — all data from external APIs or Börsdata CSV import

**Börsdata CSV:** User-provided export (`backend/Borsdata_*.csv`, gitignored). Parsed by `borsdata_service.py` for stock fundamentals (~17K companies).

### Frontend (React 18 + TypeScript + Vite)

**Data flow:** Page → React Query hook (`api/`) → `apiFetch()` → Vite proxy → backend `/api/*`

- `api/queryClient.ts` — shared React Query client (15-min staleTime, 2 retries), `apiFetch<T>()` wrapper
- `api/{domain}.ts` — one file per domain with custom hooks (e.g., `useBonds()`, `useStocks(filters)`)
- `types/` — TypeScript interfaces mirroring backend Pydantic models
- `pages/` — Dashboard, Bonds, ERP, Stock (screener), Macro (12 indicator panels), Analysis (Ollama AI)
- `components/` — organized by feature domain (bonds/, erp/, indices/, macro/, stocks/, shared/)
- Path alias: `@/*` → `src/*`

### Routes

| Path | Page | Data hooks |
|------|------|------------|
| `/dashboard` | Indices + top bonds | `useIndices`, `useBonds` |
| `/bonds` | Bond yields + yield curves | `useBonds`, `useYieldCurve` |
| `/erp` | Equity risk premium signals | `useERP` |
| `/stocks` | Filterable stock screener | `useStocks` |
| `/macro` | 12 macro indicator panels | `useBuffett`, `useRegime`, `useCape`, etc. |
| `/analysis` | AI investment outlook | POST `/api/analysis` (requires Ollama) |

## External Data Sources

All free, no API keys required (except Ollama for AI analysis):
- **Yahoo Finance chart API** — indices, commodities, currencies, VIX, DXY (needs User-Agent header)
- **FRED CSV** (`fredgraph.csv`) — M2, Fed Funds, margin debt, sentiment, credit, HY spread (cache 12h+ to avoid rate limits)
- **Riksbank SWEA API** — bond yields for US/EU/SE/JP/UK/NO/DK/FI (disk cache at `backend/.cache/riksbank.json`)
- **ECB SDMX-JSON** — EU yield curves (custom parser in `ecb_service.py`)
- **US Treasury CSV** — 2Y/30Y yields (XML endpoint returns 403, use CSV)
- **multpl.com** — Shiller CAPE ratio (HTML scraping)

## Known Constraints

- **No yfinance** — `curl_cffi` BoringSSL broken on Linux 6.17
- **No pandas_datareader** — broken on Python 3.12+ (no `distutils`)
- **Stooq dead for stocks** — returns empty responses; Yahoo Finance chart API used instead
- **FRED rate limits** — cache aggressively (12h+)
- **Börsdata CSV is paid data** — gitignored, must be manually placed in `backend/`
