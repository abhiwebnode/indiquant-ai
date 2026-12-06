"""Recommendation Lifecycle Monitor & Alert Engine."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from ..db import get_conn, rows_to_dicts, utc_now_iso
from ..providers.yfinance_provider import YFinanceFreeProvider

OPEN_STATUSES = ("ACTIVE", "ENTRY_TRIGGERED", "T1_ACHIEVED", "T2_ACHIEVED")


def create_alert(alert_type: str, symbol: str | None, severity: str, title: str, message: str) -> None:
    with get_conn() as conn:
        pref_row = conn.execute("SELECT prefs_json FROM alert_preferences WHERE id = 1").fetchone()
        prefs = json.loads(pref_row["prefs_json"]) if pref_row else {}
        mapping = {
            "NEW_REC": "new_buy_sell",
            "ENTRY_TRIGGERED": "entry_reached",
            "TARGET_ACHIEVED": "target_achieved",
            "SL_TRIGGERED": "stop_loss_triggered",
            "BREAKOUT": "breakout_breakdown",
            "VOLUME_SPIKE": "volume_oi_spike",
            "SENTIMENT_SHIFT": "sentiment_shift",
        }
        pref_key = mapping.get(alert_type)
        if pref_key and not prefs.get(pref_key, True):
            return

        # Deduplicate identical alert in the last 6 hours
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
        dup = conn.execute(
            "SELECT id FROM alerts WHERE alert_type=? AND COALESCE(symbol,'')=COALESCE(?,'') AND title=? AND created_at > ?",
            (alert_type, symbol, title, cutoff),
        ).fetchone()
        if dup:
            return

        conn.execute(
            """
            INSERT INTO alerts (alert_type, symbol, severity, title, message, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (alert_type, symbol, severity, title, message, utc_now_iso()),
        )


def persist_new_recommendation(rec: dict[str, Any]) -> int | None:
    """Persist a BUY/SELL recommendation if not already active for the same symbol+horizon."""
    if rec.get("action") not in {"BUY", "SELL"}:
        return None
    with get_conn() as conn:
        existing = conn.execute(
            f"""
            SELECT id FROM recommendations
            WHERE symbol=? AND horizon=? AND status IN ({','.join('?' for _ in OPEN_STATUSES)})
            """,
            (rec["symbol"], rec["horizon"], *OPEN_STATUSES),
        ).fetchone()
        if existing:
            return int(existing["id"])

        now = utc_now_iso()
        days_exp = 2 if rec["horizon"] == "INTRADAY" else 20 if rec["horizon"] == "SWING" else 90 if rec["horizon"] == "POSITIONAL" else 365
        expires_at = (datetime.now(timezone.utc) + timedelta(days=days_exp)).isoformat()
        cur = conn.execute(
            """
            INSERT INTO recommendations (
                symbol, market, horizon, action, entry_low, entry_high,
                target_1, target_2, target_3, stop_loss, risk_reward,
                holding_period, confidence, status, price_at_issue, latest_price,
                pnl_pct, data_source, data_timestamp, issued_at, updated_at,
                expires_at, reasoning_json, invalidation_json
            ) VALUES (?, 'NSE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?, 0.0, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec["symbol"],
                rec["horizon"],
                rec["action"],
                rec["entry_low"],
                rec["entry_high"],
                rec["target_1"],
                rec["target_2"],
                rec["target_3"],
                rec["stop_loss"],
                rec["risk_reward"],
                rec["holding_period"],
                rec["confidence"],
                rec["last_close"],
                rec["last_close"],
                rec["provenance"]["source"],
                rec["provenance"]["market_timestamp"] or now,
                now,
                now,
                expires_at,
                json.dumps(
                    {
                        "technical": rec.get("technical_reasons", []),
                        "fundamental": rec.get("fundamental_reasons", []),
                        "indicators": rec.get("supporting_indicators", {}),
                        "risk_flags": rec.get("risk_flags", []),
                    }
                ),
                json.dumps(rec.get("invalidation_conditions", [])),
            ),
        )
        rec_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO recommendation_events (recommendation_id, event_type, price, notes, occurred_at) VALUES (?, 'ISSUED', ?, ?, ?)",
            (rec_id, rec["last_close"], f"{rec['action']} ({rec['horizon']}) issued at ₹{rec['last_close']}", now),
        )

    create_alert(
        "NEW_REC",
        rec["symbol"],
        "HIGH" if rec["confidence"] >= 75 else "INFO",
        f"New {rec['action']} ({rec['horizon']}): {rec['symbol']}",
        f"Entry ₹{rec['entry_low']}-{rec['entry_high']} | T1 ₹{rec['target_1']} | SL ₹{rec['stop_loss']} | Conf {rec['confidence']}/100",
    )
    return rec_id


def monitor_active_recommendations(provider: YFinanceFreeProvider) -> dict[str, Any]:
    """Check all active recommendations against latest bars and update lifecycle status."""
    with get_conn() as conn:
        recs = rows_to_dicts(
            conn.execute(
                f"SELECT * FROM recommendations WHERE status IN ({','.join('?' for _ in OPEN_STATUSES)})",
                OPEN_STATUSES,
            ).fetchall()
        )

    updated = 0
    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat()

    for rec in recs:
        res = provider.fetch_ohlcv(rec["symbol"], "1d")
        if res.df.empty:
            continue
        bar = res.df.iloc[-1]
        close = float(bar["Close"])
        high = float(bar["High"])
        low = float(bar["Low"])

        new_status = rec["status"]
        event_notes = None
        is_buy = rec["action"] == "BUY"
        entry_ref = rec["price_at_issue"]

        # Check expiration
        if rec.get("expires_at") and now_dt > datetime.fromisoformat(rec["expires_at"]):
            new_status = "EXPIRED"
            event_notes = f"Holding window elapsed at ₹{close:.2f}"
        elif rec["status"] == "ACTIVE":
            if rec["entry_low"] <= close <= rec["entry_high"] or (low <= rec["entry_high"] and high >= rec["entry_low"]):
                new_status = "ENTRY_TRIGGERED"
                event_notes = f"Entry zone reached around ₹{close:.2f}"
                create_alert("ENTRY_TRIGGERED", rec["symbol"], "INFO", f"Entry Triggered: {rec['symbol']}", event_notes)

        if new_status in ("ACTIVE", "ENTRY_TRIGGERED", "T1_ACHIEVED", "T2_ACHIEVED"):
            if is_buy:
                if rec["stop_loss"] and low <= rec["stop_loss"]:
                    new_status = "SL_TRIGGERED"
                    event_notes = f"Stop-Loss ₹{rec['stop_loss']} hit (bar low ₹{low:.2f})"
                elif rec["target_3"] and high >= rec["target_3"]:
                    new_status = "T3_ACHIEVED"
                    event_notes = f"Target 3 ₹{rec['target_3']} achieved!"
                elif rec["target_2"] and high >= rec["target_2"] and rec["status"] != "T2_ACHIEVED":
                    new_status = "T2_ACHIEVED"
                    event_notes = f"Target 2 ₹{rec['target_2']} achieved!"
                elif rec["target_1"] and high >= rec["target_1"] and rec["status"] in ("ACTIVE", "ENTRY_TRIGGERED"):
                    new_status = "T1_ACHIEVED"
                    event_notes = f"Target 1 ₹{rec['target_1']} achieved!"
            else:
                if rec["stop_loss"] and high >= rec["stop_loss"]:
                    new_status = "SL_TRIGGERED"
                    event_notes = f"Short Stop-Loss ₹{rec['stop_loss']} hit (bar high ₹{high:.2f})"
                elif rec["target_3"] and low <= rec["target_3"]:
                    new_status = "T3_ACHIEVED"
                    event_notes = f"Short Target 3 ₹{rec['target_3']} achieved!"
                elif rec["target_2"] and low <= rec["target_2"] and rec["status"] != "T2_ACHIEVED":
                    new_status = "T2_ACHIEVED"
                    event_notes = f"Short Target 2 ₹{rec['target_2']} achieved!"
                elif rec["target_1"] and low <= rec["target_1"] and rec["status"] in ("ACTIVE", "ENTRY_TRIGGERED"):
                    new_status = "T1_ACHIEVED"
                    event_notes = f"Short Target 1 ₹{rec['target_1']} achieved!"

        pnl_pct = (
            ((close - entry_ref) / entry_ref * 100.0)
            if is_buy
            else ((entry_ref - close) / entry_ref * 100.0)
        )

        with get_conn() as conn:
            conn.execute(
                "UPDATE recommendations SET status=?, latest_price=?, pnl_pct=?, updated_at=? WHERE id=?",
                (new_status, round(close, 2), round(pnl_pct, 2), now, rec["id"]),
            )
            if new_status != rec["status"] and event_notes:
                updated += 1
                conn.execute(
                    "INSERT INTO recommendation_events (recommendation_id, event_type, price, notes, occurred_at) VALUES (?, ?, ?, ?, ?)",
                    (rec["id"], new_status, round(close, 2), event_notes, now),
                )

        if new_status != rec["status"] and event_notes:
            if "T" in new_status and "ACHIEVED" in new_status:
                create_alert("TARGET_ACHIEVED", rec["symbol"], "SUCCESS", f"{new_status}: {rec['symbol']}", event_notes)
            elif new_status == "SL_TRIGGERED":
                create_alert("SL_TRIGGERED", rec["symbol"], "WARNING", f"Stop-Loss Triggered: {rec['symbol']}", event_notes)

    return {"checked": len(recs), "transitions": updated}
