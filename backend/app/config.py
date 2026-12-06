"""Application configuration, market-hours awareness, and security defaults."""

from __future__ import annotations

import os
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("INDIQUANT_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = Path(os.getenv("INDIQUANT_DB_PATH", DATA_DIR / "indiquant.db"))

# Market hours for NSE/BSE (IST)
NSE_OPEN_TIME = time(9, 15)
NSE_CLOSE_TIME = time(15, 30)

# Data freshness & rate-limit settings
OHLCV_CACHE_TTL_INTRADAY_SEC = 180
OHLCV_CACHE_TTL_DAILY_SEC = 1800
FUNDAMENTALS_CACHE_TTL_SEC = 86400
MAX_SCAN_CONCURRENCY = 4
SCAN_INTERVAL_MINUTES = 15

# Indian Transaction Cost Defaults (Equity Delivery / Intraday / F&O research model)
INDIAN_COST_MODEL = {
    "delivery": {
        "brokerage_pct": 0.0,  # Zero-brokerage discount broker equity delivery default
        "brokerage_cap": 0.0,
        "stt_pct": 0.001,  # 0.1% both sides
        "exchange_txn_pct": 0.0000322,  # NSE 0.00322%
        "sebi_fee_pct": 0.000001,  # Rs 10/crore
        "stamp_duty_buy_pct": 0.00015,  # 0.015% buy side
        "gst_pct": 0.18,  # 18% on brokerage + exchange + sebi
    },
    "intraday": {
        "brokerage_pct": 0.0003,  # 0.03% or Rs 20 per order
        "brokerage_cap": 20.0,
        "stt_pct_sell": 0.00025,  # 0.025% sell side
        "exchange_txn_pct": 0.0000322,
        "sebi_fee_pct": 0.000001,
        "stamp_duty_buy_pct": 0.00003,
        "gst_pct": 0.18,
    },
    "futures": {
        "brokerage_flat": 20.0,
        "stt_pct_sell": 0.0002,
        "exchange_txn_pct": 0.0000188,
        "sebi_fee_pct": 0.000001,
        "stamp_duty_buy_pct": 0.00002,
        "gst_pct": 0.18,
    },
    "options": {
        "brokerage_flat": 20.0,
        "stt_pct_sell_premium": 0.001,
        "exchange_txn_pct_premium": 0.0003503,
        "sebi_fee_pct": 0.000001,
        "stamp_duty_buy_pct": 0.00003,
        "gst_pct": 0.18,
    },
}


def get_market_clock_status(now: datetime | None = None) -> dict:
    """Return current IST time and NSE/BSE market session status."""
    current = (now or datetime.now(IST)).astimezone(IST)
    weekday = current.weekday()  # 0=Mon .. 6=Sun
    t = current.time()
    is_weekend = weekday >= 5
    is_open = (not is_weekend) and (NSE_OPEN_TIME <= t <= NSE_CLOSE_TIME)
    if is_weekend:
        session = "WEEKEND_CLOSED"
    elif t < time(9, 0):
        session = "PRE_MARKET_CLOSED"
    elif t < NSE_OPEN_TIME:
        session = "PRE_OPEN"
    elif t <= NSE_CLOSE_TIME:
        session = "MARKET_OPEN"
    else:
        session = "POST_MARKET_CLOSED"

    return {
        "timezone": "Asia/Kolkata",
        "current_time_ist": current.isoformat(),
        "is_market_open": is_open,
        "session": session,
        "open_time": "09:15 IST",
        "close_time": "15:30 IST",
    }
