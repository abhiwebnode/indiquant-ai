"""Optional Upstox market-data adapter (free for Upstox account holders, read-only Analytics Token).

Enabled only when env UPSTOX_ANALYTICS_TOKEN is set. Any failure returns None so the caller
falls back to Yahoo Finance. Never places orders: the token is read-only."""

from __future__ import annotations

import gzip
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

import pandas as pd

log = logging.getLogger("indiquant.upstox")

TOKEN = os.getenv("UPSTOX_ANALYTICS_TOKEN", "").strip()
ENABLED = bool(TOKEN)
BASE = "https://api.upstox.com/v3"
INSTR_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"

# timeframe -> (unit, interval, lookback days for the historical call)
TF_MAP = {
    "5m": ("minutes", 5, 7),
    "15m": ("minutes", 15, 30),
    "30m": ("minutes", 30, 30),
    "1h": ("hours", 1, 90),
    "1d": ("days", 1, 730),
    "1wk": ("weeks", 1, 1825),
    "1mo": ("months", 1, 3650),
}

_lock = threading.Lock()
_instruments: dict[str, str] = {}
_loaded_at = 0.0
last_error: str | None = None


UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def _http_get(url: str, headers: dict | None = None, timeout: int = 30) -> bytes:
    h = {"User-Agent": UA, "Accept": "*/*"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")[:200]
        except Exception:
            pass
        raise RuntimeError(f"HTTP {e.code} from {url.split('?')[0].split('/')[2]}{urllib.parse.urlparse(url).path[:60]}: {body}") from None


def _load_instruments() -> None:
    global _instruments, _loaded_at
    with _lock:
        if _instruments and time.time() - _loaded_at < 86400:
            return
        raw = gzip.decompress(_http_get(INSTR_URL, timeout=60))
        data = json.loads(raw)
        _instruments = {
            str(i["trading_symbol"]).upper(): i["instrument_key"]
            for i in data
            if i.get("segment") == "NSE_EQ" and i.get("instrument_type") == "EQ" and i.get("trading_symbol")
        }
        _loaded_at = time.time()
        log.info("Upstox instruments loaded: %d NSE equities", len(_instruments))


def instrument_key(symbol: str) -> str | None:
    """RELIANCE.NS -> NSE_EQ|INE002A01018. Returns None for indices/unknown symbols."""
    if not symbol.upper().endswith(".NS"):
        return None
    _load_instruments()
    return _instruments.get(symbol[:-3].upper())


def _candles(url: str) -> list:
    body = _http_get(url, {"Authorization": f"Bearer {TOKEN}", "Accept": "application/json"})
    return (json.loads(body).get("data") or {}).get("candles") or []


def fetch_ohlcv(symbol: str, timeframe: str) -> pd.DataFrame | None:
    """Return Open/High/Low/Close/Volume DataFrame (IST index, oldest first) or None."""
    global last_error
    if not ENABLED or timeframe not in TF_MAP:
        return None
    try:
        key = instrument_key(symbol)
        if not key:
            return None
        unit, interval, lookback = TF_MAP[timeframe]
        ek = urllib.parse.quote(key, safe="")
        today = date.today()
        rows: list = []
        # history up to today (for daily/weekly/monthly this includes the latest bar when available)
        rows += _candles(f"{BASE}/historical-candle/{ek}/{unit}/{interval}/{today}/{today - timedelta(days=lookback)}")
        # today's live bars for intraday timeframes
        if unit in ("minutes", "hours"):
            try:
                rows += _candles(f"{BASE}/historical-candle/intraday/{ek}/{unit}/{interval}")
            except Exception as exc:  # outside market hours / no data yet
                log.debug("intraday fetch skipped: %s", exc)
        if not rows:
            last_error = "no candles returned"
            return None
        df = pd.DataFrame([r[:6] for r in rows], columns=["t", "Open", "High", "Low", "Close", "Volume"])
        df["t"] = pd.to_datetime(df["t"])
        df = df.drop_duplicates("t").sort_values("t").set_index("t")
        df = df.astype(float).dropna(subset=["Open", "High", "Low", "Close"])
        last_error = None
        return df
    except Exception as exc:
        last_error = f"{type(exc).__name__}: {exc}"
        log.warning("Upstox fetch failed for %s %s: %s", symbol, timeframe, last_error)
        return None
