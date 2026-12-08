"""Free market data provider using yfinance + SQLite caching and strict data validation."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import yfinance as yf

from ..config import (
    FUNDAMENTALS_CACHE_TTL_SEC,
    OHLCV_CACHE_TTL_DAILY_SEC,
    OHLCV_CACHE_TTL_INTRADAY_SEC,
)
from ..db import get_conn, utc_now_iso
from . import upstox_client
from .base import (
    DataProvenance,
    DataQualityStatus,
    FundamentalResult,
    OHLCVResult,
    validate_ohlcv_df,
)

TIMEFRAME_DEFAULTS = {
    "5m": ("5d", 15, 25),
    "15m": ("1mo", 15, 25),
    "30m": ("1mo", 15, 25),
    "1h": ("3mo", 15, 30),
    "1d": ("2y", 15, 50),
    "1wk": ("5y", 15, 30),
    "1mo": ("10y", 15, 20),
}

_yf_lock = threading.Lock()


def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
    clean = df[cols].copy()
    clean = clean.dropna(subset=["Open", "High", "Low", "Close"])
    clean.index = pd.to_datetime(clean.index)
    return clean


def _df_to_json(df: pd.DataFrame) -> str:
    records = []
    for idx, row in df.iterrows():
        records.append(
            {
                "t": pd.Timestamp(idx).isoformat(),
                "o": round(float(row["Open"]), 4),
                "h": round(float(row["High"]), 4),
                "l": round(float(row["Low"]), 4),
                "c": round(float(row["Close"]), 4),
                "v": int(row["Volume"]) if pd.notna(row.get("Volume")) else 0,
            }
        )
    return json.dumps(records)


def _json_to_df(raw: str) -> pd.DataFrame:
    records = json.loads(raw)
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    df = df.rename(
        columns={"t": "Date", "o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"}
    )
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date")
    return df[["Open", "High", "Low", "Close", "Volume"]]


class YFinanceFreeProvider:
    """Free delayed/EOD Indian market data adapter powered by Yahoo Finance + SQLite cache."""

    name = "Yahoo Finance Free (Delayed/EOD)"

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1d",
        period: str | None = None,
        force_refresh: bool = False,
    ) -> OHLCVResult:
        tf = timeframe if timeframe in TIMEFRAME_DEFAULTS else "1d"
        default_period, delay_minutes, min_bars = TIMEFRAME_DEFAULTS[tf]
        use_period = period or default_period
        ttl = (
            OHLCV_CACHE_TTL_INTRADAY_SEC
            if tf in {"5m", "15m", "30m", "1h"}
            else OHLCV_CACHE_TTL_DAILY_SEC
        )

        if not force_refresh:
            with get_conn(cache=True) as conn:
                row = conn.execute(
                    "SELECT * FROM ohlcv_cache WHERE symbol=? AND timeframe=? AND period=?",
                    (symbol, tf, use_period),
                ).fetchone()
                if row:
                    fetched_dt = datetime.fromisoformat(row["fetched_at"])
                    age_sec = (datetime.now(timezone.utc) - fetched_dt).total_seconds()
                    if age_sec <= ttl:
                        df = _json_to_df(row["bars_json"])
                        prov = validate_ohlcv_df(
                            df, tf, row["data_source"], row["fetched_at"], row["delay_minutes"], min_bars
                        )
                        return OHLCVResult(symbol=symbol, timeframe=tf, df=df, provenance=prov)

        now_iso = utc_now_iso()
        source_name = self.name
        try:
            up_df = upstox_client.fetch_ohlcv(symbol, tf) if upstox_client.ENABLED else None
            if up_df is not None and len(up_df) >= min_bars:
                df = _normalize_df(up_df)
                source_name = "Upstox API (free, near real-time)"
                delay_minutes = 0
            else:
                with _yf_lock:
                    ticker = yf.Ticker(symbol)
                    raw_df = ticker.history(period=use_period, interval=tf, auto_adjust=True)
                df = _normalize_df(raw_df)
        except Exception as exc:
            return OHLCVResult(
                symbol=symbol,
                timeframe=tf,
                df=pd.DataFrame(),
                provenance=DataProvenance(
                    source=self.name,
                    fetched_at=now_iso,
                    market_timestamp=None,
                    delay_minutes=delay_minutes,
                    quality=DataQualityStatus.UNAVAILABLE,
                    missing_fields=["ohlcv_bars"],
                    notes=f"Provider fetch error: {exc}",
                ),
            )

        prov = validate_ohlcv_df(df, tf, source_name, now_iso, delay_minutes, min_bars)
        if not df.empty:
            with get_conn(cache=True) as conn:
                conn.execute(
                    """
                    INSERT INTO ohlcv_cache
                    (symbol, timeframe, period, fetched_at, market_timestamp, data_source, quality, delay_minutes, bars_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol, timeframe, period) DO UPDATE SET
                      fetched_at=excluded.fetched_at,
                      market_timestamp=excluded.market_timestamp,
                      data_source=excluded.data_source,
                      quality=excluded.quality,
                      delay_minutes=excluded.delay_minutes,
                      bars_json=excluded.bars_json
                    """,
                    (
                        symbol,
                        tf,
                        use_period,
                        now_iso,
                        prov.market_timestamp,
                        source_name,
                        prov.quality.value,
                        delay_minutes,
                        _df_to_json(df),
                    ),
                )
        return OHLCVResult(symbol=symbol, timeframe=tf, df=df, provenance=prov)

    def fetch_fundamentals(self, symbol: str, force_refresh: bool = False) -> FundamentalResult:
        if not force_refresh:
            with get_conn(cache=True) as conn:
                row = conn.execute(
                    "SELECT * FROM fundamentals_cache WHERE symbol=?", (symbol,)
                ).fetchone()
                if row:
                    fetched_dt = datetime.fromisoformat(row["fetched_at"])
                    age_sec = (datetime.now(timezone.utc) - fetched_dt).total_seconds()
                    if age_sec <= FUNDAMENTALS_CACHE_TTL_SEC:
                        payload = json.loads(row["payload_json"])
                        prov = DataProvenance(
                            source=row["data_source"],
                            fetched_at=row["fetched_at"],
                            market_timestamp=payload.get("last_fiscal_year_end"),
                            delay_minutes=0,
                            quality=DataQualityStatus(row["quality"]),
                            missing_fields=payload.get("_missing_fields", []),
                            notes=payload.get("_notes", ""),
                        )
                        return FundamentalResult(symbol=symbol, metrics=payload, provenance=prov)

        now_iso = utc_now_iso()
        try:
            with _yf_lock:
                ticker = yf.Ticker(symbol)
                info = ticker.info or {}
                fin = ticker.financials
                bs = ticker.balance_sheet
                cf = ticker.cashflow
        except Exception as exc:
            return FundamentalResult(
                symbol=symbol,
                metrics={},
                provenance=DataProvenance(
                    source=self.name,
                    fetched_at=now_iso,
                    market_timestamp=None,
                    delay_minutes=0,
                    quality=DataQualityStatus.UNAVAILABLE,
                    missing_fields=["all_fundamentals"],
                    notes=f"Fundamentals fetch error: {exc}",
                ),
            )

        # Extract authentic values only; keep unavailable NSE fields explicitly None
        roce_est = None
        try:
            if fin is not None and not fin.empty and bs is not None and not bs.empty:
                ebit = fin.loc["EBIT"].iloc[0] if "EBIT" in fin.index else None
                total_assets = bs.loc["Total Assets"].iloc[0] if "Total Assets" in bs.index else None
                curr_liab = (
                    bs.loc["Current Liabilities"].iloc[0]
                    if "Current Liabilities" in bs.index
                    else None
                )
                if ebit and total_assets and curr_liab and (total_assets - curr_liab) > 0:
                    roce_est = round(float(ebit) / float(total_assets - curr_liab) * 100, 2)
        except Exception:
            roce_est = None

        ocf = info.get("operatingCashflow")
        if ocf is None and cf is not None and not cf.empty and "Operating Cash Flow" in cf.index:
            try:
                ocf = float(cf.loc["Operating Cash Flow"].iloc[0])
            except Exception:
                ocf = None

        fcf = info.get("freeCashflow")
        de_ratio = info.get("debtToEquity")
        if de_ratio is not None:
            # Yahoo reports debtToEquity in percentage (e.g. 42.5 means 0.425x)
            de_ratio = round(float(de_ratio) / 100.0, 2)

        roe = info.get("returnOnEquity")
        roe_pct = round(float(roe) * 100, 2) if roe is not None else None

        rev_growth = info.get("revenueGrowth")
        rev_growth_pct = round(float(rev_growth) * 100, 2) if rev_growth is not None else None

        earn_growth = info.get("earningsGrowth")
        earn_growth_pct = round(float(earn_growth) * 100, 2) if earn_growth is not None else None

        div_yield = info.get("dividendYield")
        # yfinance returns dividendYield either as percentage (e.g. 1.25) or fraction depending on version
        if div_yield is not None:
            div_yield = float(div_yield)
            div_yield_pct = round(div_yield if div_yield > 0.25 else div_yield * 100, 2)
        else:
            div_yield_pct = None

        promoter_holding_pct = (
            round(float(info["heldPercentInsiders"]) * 100, 2)
            if info.get("heldPercentInsiders") is not None
            else None
        )

        metrics: dict[str, Any] = {
            "market_cap": info.get("marketCap"),
            "pe_ratio": round(float(info["trailingPE"]), 2) if info.get("trailingPE") else None,
            "forward_pe": round(float(info["forwardPE"]), 2) if info.get("forwardPE") else None,
            "pb_ratio": round(float(info["priceToBook"]), 2) if info.get("priceToBook") else None,
            "eps": round(float(info["trailingEps"]), 2) if info.get("trailingEps") else None,
            "roe_pct": roe_pct,
            "roce_pct": roce_est,
            "debt_to_equity": de_ratio,
            "revenue_growth_pct": rev_growth_pct,
            "profit_growth_pct": earn_growth_pct,
            "profit_margin_pct": (
                round(float(info["profitMargins"]) * 100, 2)
                if info.get("profitMargins") is not None
                else None
            ),
            "operating_cash_flow": ocf,
            "free_cash_flow": fcf,
            "dividend_yield_pct": div_yield_pct,
            "promoter_holding_pct": promoter_holding_pct,
            "promoter_pledging_pct": None,  # Requires BSE/NSE shareholding filing provider
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
            "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
        }

        core_keys = [
            "pe_ratio",
            "pb_ratio",
            "eps",
            "roe_pct",
            "debt_to_equity",
            "revenue_growth_pct",
            "profit_growth_pct",
        ]
        missing = [k for k in core_keys if metrics.get(k) is None]
        missing.append("promoter_pledging_pct")  # Always explicit until authorized India fundamental provider connected

        quality = (
            DataQualityStatus.VALID_EOD
            if len([k for k in core_keys if metrics.get(k) is not None]) >= 4
            else DataQualityStatus.INCOMPLETE
        )
        notes = (
            "Free Yahoo Finance fundamentals; promoter pledging & audited quarterly delivery require authorized Indian filing feed."
        )
        metrics["_missing_fields"] = missing
        metrics["_notes"] = notes

        with get_conn(cache=True) as conn:
            conn.execute(
                """
                INSERT INTO fundamentals_cache (symbol, fetched_at, data_source, quality, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                  fetched_at=excluded.fetched_at,
                  data_source=excluded.data_source,
                  quality=excluded.quality,
                  payload_json=excluded.payload_json
                """,
                (symbol, now_iso, self.name, quality.value, json.dumps(metrics)),
            )

        prov = DataProvenance(
            source=self.name,
            fetched_at=now_iso,
            market_timestamp=None,
            delay_minutes=0,
            quality=quality,
            missing_fields=missing,
            notes=notes,
        )
        return FundamentalResult(symbol=symbol, metrics=metrics, provenance=prov)

    def fetch_news(self, symbol: str) -> list[dict[str, Any]]:
        try:
            with _yf_lock:
                raw_news = yf.Ticker(symbol).news or []
        except Exception:
            return []

        items: list[dict[str, Any]] = []
        for item in raw_news[:8]:
            content = item.get("content", item)
            title = content.get("title") or item.get("title")
            if not title:
                continue
            pub = content.get("pubDate") or item.get("providerPublishTime")
            provider = (
                (content.get("provider") or {}).get("displayName")
                or item.get("publisher")
                or "Yahoo Finance"
            )
            url = (
                (content.get("canonicalUrl") or {}).get("url")
                or item.get("link")
                or ""
            )
            items.append(
                {
                    "title": title,
                    "publisher": provider,
                    "published_at": str(pub or ""),
                    "url": url,
                }
            )
        return items
