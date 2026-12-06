# IndiQuant AI — Indian Stock Market Analysis & Recommendation Platform

A modular, research-only quantitative stock market analysis, scanner, derivatives payoff, and backtesting platform focused on Indian equities and derivatives (NSE/BSE).

## Project Structure

- `docs/ARCHITECTURE_AND_ASSESSMENT.md` — System architecture, free vs. paid data-source assessment, API cost estimates, SEBI regulatory notes, and 7-phase plan.
- `backend/` — FastAPI + SQLite + `yfinance` + `pandas` + `numpy` + `scipy` quantitative engine.
- `frontend/` — React + TypeScript + Tailwind CSS + Recharts 12-section terminal UI.

## Running Locally

### 1. Start Backend (Port 8000)
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Start Frontend (Port 5173)
```powershell
cd frontend
npm run dev
```

### 3. Run Unit Tests
```powershell
cd backend
python -m pytest -v
```
