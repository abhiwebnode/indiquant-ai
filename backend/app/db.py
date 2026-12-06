"""SQLite persistence layer for caching, recommendations, watchlist, portfolio, alerts, and backtests."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db(db_path: Path = DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;

            CREATE TABLE IF NOT EXISTS ohlcv_cache (
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                period TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                market_timestamp TEXT,
                data_source TEXT NOT NULL,
                quality TEXT NOT NULL,
                delay_minutes INTEGER NOT NULL DEFAULT 15,
                bars_json TEXT NOT NULL,
                PRIMARY KEY (symbol, timeframe, period)
            );

            CREATE TABLE IF NOT EXISTS fundamentals_cache (
                symbol TEXT PRIMARY KEY,
                fetched_at TEXT NOT NULL,
                data_source TEXT NOT NULL,
                quality TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scan_results (
                symbol TEXT NOT NULL,
                horizon TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                scanned_at TEXT NOT NULL,
                action TEXT NOT NULL,
                confidence INTEGER NOT NULL,
                signal_strength REAL NOT NULL,
                risk_reward REAL,
                data_quality TEXT NOT NULL,
                data_source TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                PRIMARY KEY (symbol, horizon)
            );

            CREATE TABLE IF NOT EXISTS recommendations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                market TEXT NOT NULL DEFAULT 'NSE',
                horizon TEXT NOT NULL,
                action TEXT NOT NULL,
                entry_low REAL,
                entry_high REAL,
                target_1 REAL,
                target_2 REAL,
                target_3 REAL,
                stop_loss REAL,
                risk_reward REAL,
                holding_period TEXT,
                confidence INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                price_at_issue REAL NOT NULL,
                latest_price REAL,
                pnl_pct REAL DEFAULT 0.0,
                data_source TEXT NOT NULL,
                data_timestamp TEXT NOT NULL,
                issued_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                expires_at TEXT,
                reasoning_json TEXT NOT NULL,
                invalidation_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS recommendation_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recommendation_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                price REAL,
                notes TEXT,
                occurred_at TEXT NOT NULL,
                FOREIGN KEY (recommendation_id) REFERENCES recommendations(id)
            );

            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT UNIQUE NOT NULL,
                notes TEXT DEFAULT '',
                added_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS portfolio_positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                horizon TEXT NOT NULL DEFAULT 'SWING',
                quantity INTEGER NOT NULL,
                avg_buy_price REAL NOT NULL,
                stop_loss REAL,
                target_price REAL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_type TEXT NOT NULL,
                symbol TEXT,
                severity TEXT NOT NULL DEFAULT 'INFO',
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alert_preferences (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                prefs_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS fo_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_type TEXT NOT NULL, -- 'FUTURES_BHAVCOPY' | 'OPTION_CHAIN' | 'DELIVERY' | 'FII_DII'
                underlying TEXT NOT NULL,
                expiry TEXT,
                source_name TEXT NOT NULL,
                market_timestamp TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS backtest_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                strategy TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                segment TEXT NOT NULL,
                total_trades INTEGER NOT NULL,
                win_rate REAL NOT NULL,
                net_return_pct REAL NOT NULL,
                max_drawdown_pct REAL NOT NULL,
                created_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )

        # Seed default alert preferences if missing
        row = conn.execute("SELECT id FROM alert_preferences WHERE id = 1").fetchone()
        if not row:
            default_prefs = {
                "new_buy_sell": True,
                "entry_reached": True,
                "target_achieved": True,
                "stop_loss_triggered": True,
                "breakout_breakdown": True,
                "volume_oi_spike": True,
                "corporate_announcements": True,
                "sentiment_shift": True,
                "min_confidence": 65,
            }
            conn.execute(
                "INSERT INTO alert_preferences (id, prefs_json, updated_at) VALUES (1, ?, ?)",
                (json.dumps(default_prefs), utc_now_iso()),
            )

        # Seed default watchlist with core Indian leaders if empty
        wl_count = conn.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0]
        if wl_count == 0:
            now = utc_now_iso()
            for sym, note in [
                ("RELIANCE.NS", "Nifty heavyweight - Energy & Telecom"),
                ("TCS.NS", "IT Services benchmark"),
                ("HDFCBANK.NS", "Private Banking leader"),
                ("INFY.NS", "IT Services & AI transformation"),
                ("ICICIBANK.NS", "Private Banking momentum"),
                ("SBIN.NS", "PSU Banking leader"),
            ]:
                conn.execute(
                    "INSERT OR IGNORE INTO watchlist (symbol, notes, added_at) VALUES (?, ?, ?)",
                    (sym, note, now),
                )
        conn.commit()


@contextmanager
def get_conn(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]
