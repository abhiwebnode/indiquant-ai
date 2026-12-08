"""Automated Stock Scanning Engine across Indian NSE/BSE universe."""

from __future__ import annotations

import json
from typing import Any

from ..db import get_conn, rows_to_dicts, utc_now_iso
from ..markets.registry import INDIAN_STOCK_UNIVERSE, get_stock_meta
from ..providers.yfinance_provider import YFinanceFreeProvider
from .fundamental import analyze_fundamentals
from .monitor import create_alert, persist_new_recommendation
from .recommendation import build_horizon_recommendation
from .technical import analyze_technicals


def scan_single_stock(
    symbol: str,
    provider: YFinanceFreeProvider,
    nifty_df=None,
    sentiment_label: str = "NEUTRAL",
    include_series: bool = False,
) -> dict[str, Any]:
    """Run full multi-timeframe technical, fundamental, and multi-horizon AI analysis on one stock."""
    meta = get_stock_meta(symbol)
    daily_res = provider.fetch_ohlcv(meta.symbol, "1d")
    weekly_res = provider.fetch_ohlcv(meta.symbol, "1wk")
    intraday_res = provider.fetch_ohlcv(meta.symbol, "15m")
    monthly_res = provider.fetch_ohlcv(meta.symbol, "1mo")

    fund_res = provider.fetch_fundamentals(meta.symbol)
    fund_analysis = analyze_fundamentals(fund_res.metrics, meta.sector)

    daily_tech = analyze_technicals(daily_res.df, benchmark_df=nifty_df, include_series=include_series)
    weekly_tech = analyze_technicals(weekly_res.df)
    intraday_tech = analyze_technicals(intraday_res.df)
    monthly_tech = analyze_technicals(monthly_res.df)

    weekly_trend = weekly_tech.get("trend") if weekly_tech.get("valid") else None
    daily_trend = daily_tech.get("trend") if daily_tech.get("valid") else None

    recs = {
        "INTRADAY": build_horizon_recommendation(
            meta.symbol, "INTRADAY", intraday_tech, intraday_res.provenance, fund_analysis, sentiment_label, daily_trend
        ),
        "SWING": build_horizon_recommendation(
            meta.symbol, "SWING", daily_tech, daily_res.provenance, fund_analysis, sentiment_label, weekly_trend
        ),
        "POSITIONAL": build_horizon_recommendation(
            meta.symbol, "POSITIONAL", weekly_tech, weekly_res.provenance, fund_analysis, sentiment_label, monthly_tech.get("trend")
        ),
        "LONG_TERM": build_horizon_recommendation(
            meta.symbol,
            "LONG_TERM",
            monthly_tech if monthly_tech.get("valid") else weekly_tech,
            monthly_res.provenance if monthly_tech.get("valid") else weekly_res.provenance,
            fund_analysis,
            sentiment_label,
        ),
    }

    # Emit breakout / volume spike alerts when detected on daily bars
    if daily_tech.get("valid"):
        bk = daily_tech.get("breakout_status", "NONE")
        if "BREAKOUT" in bk or "BREAKDOWN" in bk:
            create_alert(
                "BREAKOUT",
                meta.symbol,
                "HIGH" if "VOLUME" in bk else "INFO",
                f"{bk.replace('_', ' ')}: {meta.symbol}",
                f"Close ₹{daily_tech['last_close']} | Vol {daily_tech['indicators']['volume_ratio']}x avg",
            )
        elif daily_tech["indicators"]["volume_ratio"] >= 2.2:
            create_alert(
                "VOLUME_SPIKE",
                meta.symbol,
                "INFO",
                f"Volume Spike ({daily_tech['indicators']['volume_ratio']}x): {meta.symbol}",
                f"Unusual volume expansion at ₹{daily_tech['last_close']}",
            )

    return {
        "meta": {
            "symbol": meta.symbol,
            "name": meta.name,
            "exchange": meta.exchange,
            "sector": meta.sector,
            "cap_tier": meta.cap_tier,
            "indices": list(meta.indices),
            "fo_eligible": meta.fo_eligible,
            "lot_size": meta.lot_size,
        },
        "daily_technicals": daily_tech,
        "multi_timeframe": {
            "15m": {"valid": intraday_tech.get("valid"), "trend": intraday_tech.get("trend"), "score": intraday_tech.get("technical_score"), "rsi": (intraday_tech.get("indicators") or {}).get("rsi_14"), "quality": intraday_res.provenance.quality.value},
            "1d": {"valid": daily_tech.get("valid"), "trend": daily_tech.get("trend"), "score": daily_tech.get("technical_score"), "rsi": (daily_tech.get("indicators") or {}).get("rsi_14"), "quality": daily_res.provenance.quality.value},
            "1wk": {"valid": weekly_tech.get("valid"), "trend": weekly_tech.get("trend"), "score": weekly_tech.get("technical_score"), "rsi": (weekly_tech.get("indicators") or {}).get("rsi_14"), "quality": weekly_res.provenance.quality.value},
            "1mo": {"valid": monthly_tech.get("valid"), "trend": monthly_tech.get("trend"), "score": monthly_tech.get("technical_score"), "rsi": (monthly_tech.get("indicators") or {}).get("rsi_14"), "quality": monthly_res.provenance.quality.value},
        },
        "fundamentals": fund_analysis,
        "recommendations": recs,
        "provenance": daily_res.provenance.to_dict(),
    }


def run_universe_scan(
    provider: YFinanceFreeProvider,
    limit: int = 18,
    sentiment_label: str = "NEUTRAL",
    persist_recs: bool = True,
    symbols: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Scan curated Indian universe, rank by signal strength, R:R & data quality, and cache in SQLite."""
    nifty_res = provider.fetch_ohlcv("^NSEI", "1d")
    nifty_df = nifty_res.df if not nifty_res.df.empty else None
    now = utc_now_iso()
    rows_out: list[dict[str, Any]] = []

    targets = [get_stock_meta(x) for x in symbols] if symbols else INDIAN_STOCK_UNIVERSE
    for meta in targets[:limit]:
        analysis = scan_single_stock(meta.symbol, provider, nifty_df=nifty_df, sentiment_label=sentiment_label)
        daily_tech = analysis["daily_technicals"]
        if not daily_tech.get("valid"):
            continue

        for horizon, rec in analysis["recommendations"].items():
            summary = {
                "symbol": meta.symbol,
                "name": meta.name,
                "sector": meta.sector,
                "cap_tier": meta.cap_tier,
                "fo_eligible": meta.fo_eligible,
                "horizon": horizon,
                "timeframe": rec["timeframe"],
                "action": rec["action"],
                "last_close": daily_tech["last_close"],
                "change_pct": daily_tech["change_pct"],
                "technical_score": daily_tech["technical_score"],
                "fundamental_score": analysis["fundamentals"].get("fundamental_score"),
                "rsi_14": daily_tech["indicators"]["rsi_14"],
                "volume_ratio": daily_tech["indicators"]["volume_ratio"],
                "breakout_status": daily_tech["breakout_status"],
                "entry_low": rec["entry_low"],
                "entry_high": rec["entry_high"],
                "target_1": rec["target_1"],
                "target_2": rec["target_2"],
                "stop_loss": rec["stop_loss"],
                "risk_reward": rec["risk_reward"],
                "confidence": rec["confidence"],
                "signal_strength": rec["signal_strength"],
                "data_quality": rec["provenance"]["quality"],
                "data_source": rec["provenance"]["source"],
                "market_timestamp": rec["provenance"]["market_timestamp"],
                "recommendation": rec,
            }
            if horizon == "SWING":
                rows_out.append(summary)

            with get_conn(cache=True) as conn:
                conn.execute(
                    """
                    INSERT INTO scan_results
                    (symbol, horizon, timeframe, scanned_at, action, confidence, signal_strength, risk_reward, data_quality, data_source, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol, horizon) DO UPDATE SET
                      timeframe=excluded.timeframe,
                      scanned_at=excluded.scanned_at,
                      action=excluded.action,
                      confidence=excluded.confidence,
                      signal_strength=excluded.signal_strength,
                      risk_reward=excluded.risk_reward,
                      data_quality=excluded.data_quality,
                      data_source=excluded.data_source,
                      payload_json=excluded.payload_json
                    """,
                    (
                        meta.symbol,
                        horizon,
                        rec["timeframe"],
                        now,
                        rec["action"],
                        rec["confidence"],
                        rec["signal_strength"],
                        rec["risk_reward"],
                        rec["provenance"]["quality"],
                        rec["provenance"]["source"],
                        json.dumps(summary),
                    ),
                )

            if persist_recs and horizon in {"SWING", "POSITIONAL", "LONG_TERM"} and rec["confidence"] >= 65:
                persist_new_recommendation(rec)

    rows_out.sort(key=lambda r: (r["confidence"], r["signal_strength"], r["risk_reward"] or 0), reverse=True)
    return rows_out


def get_cached_scan_results(horizon: str | None = None) -> list[dict[str, Any]]:
    with get_conn(cache=True) as conn:
        if horizon:
            rows = rows_to_dicts(
                conn.execute(
                    "SELECT payload_json FROM scan_results WHERE horizon=? ORDER BY confidence DESC, signal_strength DESC",
                    (horizon.upper(),),
                ).fetchall()
            )
        else:
            rows = rows_to_dicts(
                conn.execute(
                    "SELECT payload_json FROM scan_results ORDER BY confidence DESC, signal_strength DESC"
                ).fetchall()
            )
    return [json.loads(r["payload_json"]) for r in rows]
