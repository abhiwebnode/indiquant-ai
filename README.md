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

## Deployment (all free tier)

- **Frontend** (`frontend/`): Cloudflare Pages or Vercel. Build `npm run build`, output `dist`, env `VITE_API_BASE_URL=<backend URL>`.
- **Backend** (`backend/`): Render (see `render.yaml`).
- **Database**: user data (watchlist, portfolio, alerts, settings, recommendations, backtests, F&O imports) is stored in
  [Turso](https://turso.tech) when `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are set, so it survives Render restarts.
  Price/fundamental/scan caches stay in local SQLite (regenerated automatically). Without those env vars everything uses
  local SQLite, which is what local dev and the tests use.
- Set `INDIQUANT_CORS_ORIGINS` to the frontend URL once it is live.
