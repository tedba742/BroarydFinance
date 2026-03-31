# BroarydFinance

Investment analysis dashboard with macro indicators, stock screening, bond yields, and AI-powered analysis. Built for personal use — no API keys required.

## Features

- **Dashboard** — overview of key market metrics
- **Bond Yields** — US, EU, JP, UK yields with 1D/1W/1M/3M change tracking
- **ERP Signals** — equity risk premium analysis with TINA and duration warnings
- **Stocks** — 17K+ companies from Börsdata with filtering, sorting, and pagination
- **Macro** — 12 indicator panels:
  - Market Regime (VIX, HY spread, yield curve)
  - Shiller CAPE ratio
  - Buffett Indicator
  - Fed Funds Rate with sparkline
  - Central Bank Balance Sheets (Fed + ECB) with full history
  - M2 Money Supply
  - DXY Dollar Index
  - Margin Debt
  - Consumer Sentiment + Industrial Production
  - Credit Health (corporate + household debt)
  - Commodities (Copper/Gold ratio, WTI, Brent)
  - Major currency pairs
- **AI Analysis** — local Ollama LLM generates investment outlook from all macro + stock data

## Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | React 18, TypeScript, Vite, React Query v5, Recharts, lightweight-charts |
| Backend | Python, FastAPI, httpx, lxml, cachetools, pydantic |
| AI (optional) | Ollama with gemma2:9b |

## Data Sources

All free, no API keys needed:

| Data | Source |
|------|--------|
| US bond yields | US Treasury XML API |
| EU bond yields (DE, FR, SE) | ECB Data Warehouse API |
| Macro indicators (M2, Fed Funds, margin debt, etc.) | FRED CSV API |
| Shiller CAPE | multpl.com |
| Commodities, DXY, currencies | Yahoo Finance chart API |
| Stock prices & indices | Stooq |
| Stock fundamentals (17K companies) | Börsdata CSV export (user-provided) |

## Prerequisites

- Python 3.11+
- Node.js 18+
- (Optional) [Ollama](https://ollama.ai) for AI analysis

## Setup

### 1. Clone

```bash
git clone https://github.com/YOUR_USER/BroarydFinance.git
cd BroarydFinance
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Frontend

```bash
cd frontend
npm install
np, run
```

### 4. Börsdata (optional)

Export your Börsdata data as CSV and place it in the backend directory:

```
backend/Borsdata_YYYY-MM-DD.csv
```

The service auto-detects the most recent file. Without it, the Stocks page will be empty but everything else works.

### 5. Ollama (optional)

Install [Ollama](https://ollama.ai), then:

```bash
ollama pull gemma2:9b
```
Can also be used: gemma3:12b-it-qat
## Running

Start both in separate terminals:

```bash
# Backend (port 8000)
cd backend
source .venv/bin/activate
uvicorn main:app --reload

# Frontend (port 5173)
cd frontend
npm run dev
```

Open http://localhost:5173

## Privacy & Security

- **No API keys** — nothing to leak
- **No external accounts** — all data sources are free public APIs
- **Börsdata CSVs are gitignored** — your paid data exports won't be committed
- **AI runs locally** — Ollama processes everything on your machine, nothing sent to cloud
- **`.env` is gitignored** — only `.env.example` is tracked

## License

Private / personal use.
