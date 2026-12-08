"""IndiQuant AI FastAPI Backend — Modular Indian Stock Market Analysis & Research Platform."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import SCAN_INTERVAL_MINUTES, get_market_clock_status
from .db import get_conn, init_db, rows_to_dicts, utc_now_iso
from .engines.backtest import run_backtest
from .engines.futures_options import (
    analyze_futures_snapshots,
    analyze_option_chain_snapshot,
    build_defined_risk_strategy,
)
from .engines.monitor import monitor_active_recommendations
from .engines.scanner import (
    get_cached_scan_results,
    run_universe_scan,
    scan_single_stock,
)
from .engines.sentiment import compute_market_sentiment
from .engines.technical import analyze_technicals
from .markets.registry import (
    INDIAN_INDICES,
    INDIAN_STOCK_UNIVERSE,
    MARKETS,
    get_stock_meta,
    normalize_indian_symbol,
)
from .providers.bhavcopy_provider import ingest_futures_csv, ingest_option_chain_csv, save_option_chain_snapshot
from .providers.paid_stubs import PAID_PROVIDER_CATALOG
from .providers.yfinance_provider import YFinanceFreeProvider

log = logging.getLogger(__name__)
provider = YFinanceFreeProvider()
_bg_task: asyncio.Task | None = None

# --- Dashboard snapshot (stale-while-revalidate) -------------------------------------------
# The last computed dashboard (sentiment + top opportunities) is stored in the persistent DB so a
# cold-started instance can answer instantly, then refresh in the background.
SNAPSHOT_KEY = "dashboard"
SNAPSHOT_FRESH_SEC = SCAN_INTERVAL_MINUTES * 60
_refresh_lock = threading.Lock()
_refreshing = False


def _save_snapshot(sentiment: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    payload = {"sentiment": sentiment, "top_opportunities": rows[:10]}
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO snapshots (key, payload_json, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET payload_json = excluded.payload_json, updated_at = excluded.updated_at",
            (SNAPSHOT_KEY, json.dumps(payload, default=str), utc_now_iso()),
        )


def _load_snapshot() -> tuple[dict[str, Any], str] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT payload_json, updated_at FROM snapshots WHERE key = ?", (SNAPSHOT_KEY,)).fetchone()
    if not row:
        return None
    try:
        return json.loads(row["payload_json"]), row["updated_at"]
    except Exception:
        return None


def refresh_dashboard_snapshot(limit: int = 10) -> bool:
    """Recompute sentiment + quick scan and store it. Single-flight: returns False if one is already running."""
    global _refreshing
    with _refresh_lock:
        if _refreshing:
            return False
        _refreshing = True
    try:
        preview = compute_market_sentiment(provider)
        rows = run_universe_scan(provider, limit=limit, sentiment_label=preview["sentiment"])
        sentiment = compute_market_sentiment(provider, scan_rows=rows)
        _save_snapshot(sentiment, rows)
        return True
    except Exception:
        log.exception("dashboard snapshot refresh failed")
        return False
    finally:
        with _refresh_lock:
            _refreshing = False


def _kick_refresh() -> None:
    if not _refreshing:
        threading.Thread(target=refresh_dashboard_snapshot, daemon=True, name="dashboard-refresh").start()


def refresh_upstox_option_chains() -> dict:
    """Pull NIFTY/BANKNIFTY option chains from Upstox (free) during market hours. No-op without a token."""
    from .providers import upstox_client as up
    out: dict = {}
    if not up.ENABLED:
        return out
    for und in ("NIFTY", "BANKNIFTY"):
        snap = up.fetch_option_chain(und)
        out[und] = save_option_chain_snapshot(snap, "Upstox Option Chain API") if snap else 0
    return out


def _age_seconds(iso: str) -> float:
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds()
    except Exception:
        return float("inf")


async def _background_scanner_loop() -> None:
    """Periodic background scan & recommendation lifecycle monitor."""
    await asyncio.sleep(2)
    while True:
        try:
            # Non-blocking execution in threadpool. Pre-warm happens here on the first pass, so the
            # dashboard snapshot is usually ready before (or soon after) the first visitor arrives.
            await asyncio.to_thread(refresh_dashboard_snapshot)
            await asyncio.to_thread(monitor_active_recommendations, provider)
            if get_market_clock_status().get("is_market_open"):
                await asyncio.to_thread(refresh_upstox_option_chains)
        except Exception:
            log.exception("background scan loop error")
        await asyncio.sleep(SCAN_INTERVAL_MINUTES * 60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    global _bg_task
    _bg_task = asyncio.create_task(_background_scanner_loop())
    try:
        yield
    finally:
        if _bg_task:
            _bg_task.cancel()


app = FastAPI(
    title="IndiQuant AI — Stock Market Research & Recommendation Platform",
    version="1.0.0",
    lifespan=lifespan,
)

_cors_raw = os.getenv("INDIQUANT_CORS_ORIGINS", "*")
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()] if _cors_raw != "*" else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=_cors_raw != "*",
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------------------- Request Models --------------------

class WatchlistAddRequest(BaseModel):
    symbol: str
    notes: str = ""


class PortfolioAddRequest(BaseModel):
    symbol: str
    horizon: str = "SWING"
    quantity: int = Field(..., gt=0)
    avg_buy_price: float = Field(..., gt=0)
    stop_loss: float | None = None
    target_price: float | None = None
    notes: str = ""


class StrategyRequest(BaseModel):
    underlying: str = "^NSEI"
    strategy_type: str = "BULL_CALL_SPREAD"
    dte_days: int = Field(14, ge=1, le=180)
    iv_pct: float = Field(14.5, ge=3.0, le=120.0)
    lot_size: int | None = None
    custom_spot: float | None = None


class BacktestRequest(BaseModel):
    symbol: str = "RELIANCE.NS"
    strategy: str = "EMA_RSI_TREND"
    timeframe: str = "1d"
    period: str = "2y"
    segment: str = "delivery"
    initial_capital: float = Field(100000.0, ge=10000.0)
    slippage_pct: float = Field(0.05, ge=0.0, le=1.0)


class FuturesCSVRequest(BaseModel):
    csv_text: str
    source_name: str = "NSE F&O Bhavcopy CSV"


class OptionChainCSVRequest(BaseModel):
    csv_text: str
    underlying: str = "NIFTY"
    spot_price: float = Field(..., gt=0)
    expiry: str
    source_name: str = "NSE Option Chain CSV"


class AlertPreferencesUpdate(BaseModel):
    new_buy_sell: bool = True
    entry_reached: bool = True
    target_achieved: bool = True
    stop_loss_triggered: bool = True
    breakout_breakdown: bool = True
    volume_oi_spike: bool = True
    corporate_announcements: bool = True
    sentiment_shift: bool = True
    min_confidence: int = Field(65, ge=0, le=100)


class SettingsUpdateRequest(BaseModel):
    default_universe_limit: int = Field(18, ge=5, le=50)
    research_only_mode: bool = True
    active_market: str = "INDIA_NSE"
    broker_api_key_hint: str = ""


# -------------------- Routes --------------------

@app.get("/api/data-source")
def data_source():
    """Shows whether the free Upstox feed is active (no secrets exposed)."""
    from .providers import upstox_client as up
    info = {"upstox_enabled": up.ENABLED, "last_error": up.last_error}
    if up.ENABLED:
        df = up.fetch_ohlcv("RELIANCE.NS", "5m")
        info["test_symbol"] = "RELIANCE.NS"
        info["bars"] = 0 if df is None else len(df)
        info["last_bar"] = None if df is None or df.empty else str(df.index[-1])
        info["last_error"] = up.last_error
    return info


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "clock": get_market_clock_status(),
        "research_only": True,
        "auto_execution": False,
        "active_free_provider": provider.name,
    }


@app.get("/api/universe")
def get_universe():
    return {
        "markets": [vars(m) for m in MARKETS.values()],
        "indices": [vars(i) for i in INDIAN_INDICES],
        "stocks": [vars(s) for s in INDIAN_STOCK_UNIVERSE],
    }


@app.get("/api/dashboard")
def get_dashboard():
    """Returns instantly: cached snapshot if present (flagged stale when old), else a `warming` placeholder."""
    snap = _load_snapshot()
    warming = False
    snapshot_at = None
    stale = False
    if snap:
        payload, snapshot_at = snap
        sentiment = payload.get("sentiment")
        scan_rows = payload.get("top_opportunities", [])
        stale = _age_seconds(snapshot_at) > SNAPSHOT_FRESH_SEC
        if stale:
            _kick_refresh()
    else:
        sentiment, scan_rows = None, []
        warming = True
        _kick_refresh()

    with get_conn() as conn:
        active_recs = rows_to_dicts(
            conn.execute(
                "SELECT * FROM recommendations WHERE status IN ('ACTIVE','ENTRY_TRIGGERED','T1_ACHIEVED','T2_ACHIEVED') ORDER BY id DESC LIMIT 12"
            ).fetchall()
        )
        unread_alerts = conn.execute("SELECT COUNT(*) FROM alerts WHERE is_read = 0").fetchone()[0]

    for r in active_recs:
        r["reasoning"] = json.loads(r.pop("reasoning_json", "{}"))
        r["invalidation"] = json.loads(r.pop("invalidation_json", "[]"))

    return {
        "clock": get_market_clock_status(),
        "sentiment": sentiment,
        "top_opportunities": scan_rows[:10],
        "active_recommendations": active_recs,
        "unread_alerts": unread_alerts,
        "warming": warming,
        "refreshing": _refreshing,
        "stale": stale,
        "snapshot_at": snapshot_at,
        "data_disclaimer": (
            "Research & decision-support only (SEBI RA/IA registration required for public advice). "
            "Free Yahoo Finance feed provides EOD & ~15m delayed intraday bars; no automated trading."
        ),
    }


@app.get("/api/indices")
def list_indices():
    from .markets.registry import INDEX_LABELS, index_members
    return {"indices": [
        {"id": k, "label": INDEX_LABELS.get(k, k), "count": len(v)}
        for k, v in sorted(index_members().items(), key=lambda kv: list(INDEX_LABELS).index(kv[0]) if kv[0] in INDEX_LABELS else 99)
    ]}


@app.post("/api/scanner/run")
def trigger_scan(limit: int = Query(18, ge=5, le=50), index: str | None = None):
    from .markets.registry import index_members
    symbols = None
    if index:
        symbols = index_members().get(index.upper())
        if not symbols:
            raise HTTPException(status_code=404, detail=f"Unknown index {index}")
    sentiment = compute_market_sentiment(provider)
    results = run_universe_scan(provider, limit=limit, sentiment_label=sentiment["sentiment"], symbols=symbols)
    try:
        if index:
            raise RuntimeError("dashboard snapshot is only saved for the default scan")
        _save_snapshot(compute_market_sentiment(provider, scan_rows=results), results)
    except RuntimeError:
        pass
    except Exception:
        log.exception("could not save dashboard snapshot after manual scan")
    monitor_res = monitor_active_recommendations(provider)
    return {
        "scanned_stocks": len(results),
        "market_sentiment": sentiment["sentiment"],
        "monitor_updates": monitor_res,
        "results": results,
    }


@app.get("/api/scanner/results")
def list_scan_results(
    horizon: str = Query("SWING"),
    sector: str | None = None,
    cap_tier: str | None = None,
    action: str | None = None,
    index: str | None = None,
):
    rows = get_cached_scan_results(horizon)
    if index:
        from .markets.registry import index_members
        members = set(index_members().get(index.upper(), []))
        rows = [r for r in rows if r.get("symbol") in members]
    if sector:
        rows = [r for r in rows if r.get("sector", "").lower() == sector.lower()]
    if cap_tier:
        rows = [r for r in rows if r.get("cap_tier", "").upper() == cap_tier.upper()]
    if action:
        rows = [r for r in rows if r.get("action", "").upper() == action.upper()]
    return {"horizon": horizon.upper(), "count": len(rows), "results": rows}


@app.get("/api/stocks/{symbol}")
def get_stock_detail(symbol: str):
    norm = normalize_indian_symbol(symbol)
    nifty_res = provider.fetch_ohlcv("^NSEI", "1d")
    sentiment = compute_market_sentiment(provider)
    analysis = scan_single_stock(
        norm,
        provider,
        nifty_df=nifty_res.df if not nifty_res.df.empty else None,
        sentiment_label=sentiment["sentiment"],
        include_series=True,
    )
    analysis["news"] = provider.fetch_news(norm)
    return analysis


@app.get("/api/stocks/{symbol}/chart")
def get_stock_chart(symbol: str, timeframe: str = "1d"):
    norm = normalize_indian_symbol(symbol)
    res = provider.fetch_ohlcv(norm, timeframe)
    tech = analyze_technicals(res.df, include_series=True)
    return {
        "symbol": norm,
        "timeframe": timeframe,
        "provenance": res.provenance.to_dict(),
        "technicals": tech,
    }


@app.get("/api/recommendations")
def list_recommendations(horizon: str | None = None, status: str | None = None):
    query = "SELECT * FROM recommendations WHERE 1=1"
    params: list[Any] = []
    if horizon:
        query += " AND horizon = ?"
        params.append(horizon.upper())
    if status:
        query += " AND status = ?"
        params.append(status.upper())
    query += " ORDER BY id DESC LIMIT 100"

    with get_conn() as conn:
        recs = rows_to_dicts(conn.execute(query, params).fetchall())
        events = rows_to_dicts(
            conn.execute("SELECT * FROM recommendation_events ORDER BY id DESC LIMIT 200").fetchall()
        )

    events_by_rec: dict[int, list[dict[str, Any]]] = {}
    for ev in events:
        events_by_rec.setdefault(ev["recommendation_id"], []).append(ev)

    for r in recs:
        r["reasoning"] = json.loads(r.pop("reasoning_json", "{}"))
        r["invalidation"] = json.loads(r.pop("invalidation_json", "[]"))
        r["events"] = events_by_rec.get(r["id"], [])

    closed_statuses = {"T1_ACHIEVED", "T2_ACHIEVED", "T3_ACHIEVED", "SL_TRIGGERED", "EXPIRED"}
    closed = [r for r in recs if r["status"] in closed_statuses]
    wins = [r for r in closed if "T" in r["status"] and "ACHIEVED" in r["status"]]
    return {
        "mode": "LIVE_RECOMMENDATION_TRACKING",
        "count": len(recs),
        "summary": {
            "total_tracked": len(recs),
            "active_count": sum(1 for r in recs if r["status"] in {"ACTIVE", "ENTRY_TRIGGERED", "T1_ACHIEVED", "T2_ACHIEVED"}),
            "closed_count": len(closed),
            "live_win_rate_pct": round(len(wins) / len(closed) * 100, 2) if closed else None,
        },
        "recommendations": recs,
    }


@app.post("/api/recommendations/monitor")
def run_monitor_now():
    return monitor_active_recommendations(provider)


@app.get("/api/futures")
def get_futures_analysis():
    return analyze_futures_snapshots()


@app.post("/api/futures/import-csv")
def import_futures_csv(req: FuturesCSVRequest):
    if not req.csv_text.strip():
        raise HTTPException(status_code=400, detail="CSV text cannot be empty.")
    return ingest_futures_csv(req.csv_text, source_name=req.source_name)


@app.get("/api/options/chain")
def get_option_chain(underlying: str | None = None, dte: int = Query(7, ge=1, le=90)):
    return analyze_option_chain_snapshot(underlying=underlying, dte_days=dte)


@app.post("/api/options/refresh-upstox")
def refresh_options_from_upstox():
    from .providers import upstox_client as up
    if not up.ENABLED:
        raise HTTPException(status_code=400, detail="UPSTOX_ANALYTICS_TOKEN is not configured.")
    res = refresh_upstox_option_chains()
    return {"saved_contracts": res, "last_error": up.last_error}


@app.post("/api/options/import-csv")
def import_option_chain(req: OptionChainCSVRequest):
    if not req.csv_text.strip():
        raise HTTPException(status_code=400, detail="CSV text cannot be empty.")
    return ingest_option_chain_csv(
        req.csv_text,
        underlying=req.underlying,
        spot_price=req.spot_price,
        expiry=req.expiry,
        source_name=req.source_name,
    )


@app.post("/api/options/strategy")
def simulate_option_strategy(req: StrategyRequest):
    sym = req.underlying.strip().upper()
    if sym in {"NIFTY", "NIFTY50", "^NSEI"}:
        yf_sym, default_lot = "^NSEI", 75
    elif sym in {"BANKNIFTY", "NIFTYBANK", "^NSEBANK"}:
        yf_sym, default_lot = "^NSEBANK", 30
    else:
        yf_sym = normalize_indian_symbol(sym)
        default_lot = get_stock_meta(yf_sym).lot_size or 1

    spot = req.custom_spot
    spot_source = "User Custom Spot"
    market_ts = None
    if not spot:
        res = provider.fetch_ohlcv(yf_sym, "1d")
        if res.df.empty:
            raise HTTPException(status_code=400, detail=f"Could not fetch spot price for {yf_sym}; provide custom_spot.")
        spot = float(res.df["Close"].iloc[-1])
        spot_source = res.provenance.source
        market_ts = res.provenance.market_timestamp

    lot = req.lot_size or max(default_lot, 1)
    result = build_defined_risk_strategy(
        underlying=yf_sym,
        spot=spot,
        strategy_type=req.strategy_type,
        dte_days=req.dte_days,
        iv_pct=req.iv_pct,
        lot_size=lot,
    )
    result["spot_source"] = spot_source
    result["market_timestamp"] = market_ts
    return result


@app.get("/api/watchlist")
def get_watchlist():
    with get_conn() as conn:
        items = rows_to_dicts(conn.execute("SELECT * FROM watchlist ORDER BY id DESC").fetchall())
        scan_map = {
            r["symbol"]: r
            for r in get_cached_scan_results("SWING")
        }

    enriched = []
    for item in items:
        sym = item["symbol"]
        scan = scan_map.get(sym)
        if not scan:
            res = provider.fetch_ohlcv(sym, "1d")
            last_close = round(float(res.df["Close"].iloc[-1]), 2) if not res.df.empty else None
            prev_close = round(float(res.df["Close"].iloc[-2]), 2) if len(res.df) >= 2 else last_close
            chg = round(((last_close - prev_close) / prev_close * 100.0), 2) if last_close and prev_close else None
            enriched.append({**item, "last_close": last_close, "change_pct": chg, "action": "UNSCANNED"})
        else:
            enriched.append(
                {
                    **item,
                    "name": scan.get("name"),
                    "last_close": scan.get("last_close"),
                    "change_pct": scan.get("change_pct"),
                    "action": scan.get("action"),
                    "confidence": scan.get("confidence"),
                    "rsi_14": scan.get("rsi_14"),
                }
            )
    return {"items": enriched}


@app.post("/api/watchlist")
def add_watchlist(req: WatchlistAddRequest):
    sym = normalize_indian_symbol(req.symbol)
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO watchlist (symbol, notes, added_at) VALUES (?, ?, ?)",
            (sym, req.notes, utc_now_iso()),
        )
    return {"status": "added", "symbol": sym}


@app.delete("/api/watchlist/{symbol}")
def remove_watchlist(symbol: str):
    sym = normalize_indian_symbol(symbol)
    with get_conn() as conn:
        conn.execute("DELETE FROM watchlist WHERE symbol = ?", (sym,))
    return {"status": "deleted", "symbol": sym}


@app.get("/api/portfolio")
def get_portfolio():
    with get_conn() as conn:
        positions = rows_to_dicts(conn.execute("SELECT * FROM portfolio_positions ORDER BY id DESC").fetchall())

    total_invested = 0.0
    total_current = 0.0
    enriched = []
    for p in positions:
        res = provider.fetch_ohlcv(p["symbol"], "1d")
        ltp = round(float(res.df["Close"].iloc[-1]), 2) if not res.df.empty else p["avg_buy_price"]
        invested = p["quantity"] * p["avg_buy_price"]
        current = p["quantity"] * ltp
        pnl = current - invested
        pnl_pct = (pnl / invested * 100.0) if invested else 0.0
        total_invested += invested
        total_current += current
        enriched.append(
            {
                **p,
                "ltp": ltp,
                "invested_value": round(invested, 2),
                "current_value": round(current, 2),
                "pnl": round(pnl, 2),
                "pnl_pct": round(pnl_pct, 2),
                "data_source": res.provenance.source,
                "market_timestamp": res.provenance.market_timestamp,
            }
        )

    total_pnl = total_current - total_invested
    return {
        "summary": {
            "total_invested": round(total_invested, 2),
            "current_value": round(total_current, 2),
            "total_pnl": round(total_pnl, 2),
            "total_pnl_pct": round((total_pnl / total_invested * 100.0), 2) if total_invested else 0.0,
        },
        "positions": enriched,
    }


@app.post("/api/portfolio")
def add_portfolio_position(req: PortfolioAddRequest):
    sym = normalize_indian_symbol(req.symbol)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO portfolio_positions (symbol, horizon, quantity, avg_buy_price, stop_loss, target_price, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sym, req.horizon.upper(), req.quantity, req.avg_buy_price, req.stop_loss, req.target_price, req.notes, utc_now_iso()),
        )
    return {"id": cur.lastrowid, "symbol": sym}


@app.delete("/api/portfolio/{pos_id}")
def delete_portfolio_position(pos_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM portfolio_positions WHERE id = ?", (pos_id,))
    return {"status": "deleted", "id": pos_id}


@app.get("/api/alerts")
def get_alerts():
    with get_conn() as conn:
        alerts = rows_to_dicts(conn.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 100").fetchall())
        pref_row = conn.execute("SELECT prefs_json FROM alert_preferences WHERE id = 1").fetchone()
    prefs = json.loads(pref_row["prefs_json"]) if pref_row else {}
    return {"alerts": alerts, "preferences": prefs}


@app.post("/api/alerts/{alert_id}/read")
def mark_alert_read(alert_id: int):
    with get_conn() as conn:
        conn.execute("UPDATE alerts SET is_read = 1 WHERE id = ?", (alert_id,))
    return {"status": "read"}


@app.put("/api/alerts/preferences")
def update_alert_prefs(prefs: AlertPreferencesUpdate):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO alert_preferences (id, prefs_json, updated_at) VALUES (1, ?, ?) ON CONFLICT(id) DO UPDATE SET prefs_json=excluded.prefs_json, updated_at=excluded.updated_at",
            (json.dumps(prefs.model_dump()), utc_now_iso()),
        )
    return {"status": "updated", "preferences": prefs.model_dump()}


@app.post("/api/backtest")
def execute_backtest(req: BacktestRequest):
    sym = normalize_indian_symbol(req.symbol)
    res = provider.fetch_ohlcv(sym, req.timeframe, period=req.period)
    if res.df.empty:
        raise HTTPException(status_code=400, detail=f"No historical bars available for {sym} ({req.timeframe}).")
    bt = run_backtest(
        res.df,
        symbol=sym,
        strategy=req.strategy,
        timeframe=req.timeframe,
        segment=req.segment,
        initial_capital=req.initial_capital,
        slippage_pct=req.slippage_pct,
        persist=True,
    )
    if not bt.get("valid"):
        raise HTTPException(status_code=400, detail=bt.get("error", "Backtest failed."))
    bt["data_source"] = res.provenance.source
    return bt


@app.get("/api/backtest/history")
def list_backtests():
    with get_conn() as conn:
        rows = rows_to_dicts(
            conn.execute(
                "SELECT id, symbol, strategy, timeframe, segment, total_trades, win_rate, net_return_pct, max_drawdown_pct, created_at FROM backtest_runs ORDER BY id DESC LIMIT 30"
            ).fetchall()
        )
    return {"runs": rows}


@app.get("/api/settings")
def get_settings():
    with get_conn() as conn:
        rows = rows_to_dicts(conn.execute("SELECT key, value_json FROM app_settings").fetchall())
    stored = {r["key"]: json.loads(r["value_json"]) for r in rows}
    return {
        "providers": PAID_PROVIDER_CATALOG,
        "settings": {
            "default_universe_limit": stored.get("default_universe_limit", 18),
            "research_only_mode": True,
            "auto_execution": False,
            "active_market": stored.get("active_market", "INDIA_NSE"),
            "broker_api_key_hint": stored.get("broker_api_key_hint", ""),
        },
        "compliance": {
            "sebi_ra_notice": "SEBI (Research Analysts) Regulations, 2014 registration required before publishing public or commercial recommendations.",
            "sebi_ia_notice": "SEBI (Investment Advisers) Regulations, 2013 registration required for personalized investment advice.",
            "exchange_data_notice": "NSE/BSE prohibit commercial redistribution of free/retail data feeds without Exchange Data Vendor licensing.",
        },
    }


@app.put("/api/settings")
def update_settings(req: SettingsUpdateRequest):
    now = utc_now_iso()
    hint = f"****{req.broker_api_key_hint[-4:]}" if len(req.broker_api_key_hint) >= 4 else ""
    pairs = {
        "default_universe_limit": req.default_universe_limit,
        "active_market": req.active_market,
        "broker_api_key_hint": hint,
    }
    with get_conn() as conn:
        for k, v in pairs.items():
            conn.execute(
                "INSERT INTO app_settings (key, value_json, updated_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at",
                (k, json.dumps(v), now),
            )
    return {"status": "updated"}
