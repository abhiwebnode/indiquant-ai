"""AI Recommendation & Invalidation Engine across Intraday, Swing, Positional, and Long-Term horizons."""

from __future__ import annotations

from typing import Any

from ..providers.base import DataProvenance, DataQualityStatus

CONFIDENCE_DISCLAIMER = (
    "Confidence score (0-100) reflects multi-factor model alignment only; it is NOT a guaranteed probability of profit."
)

HORIZON_CONFIG = {
    "INTRADAY": {
        "timeframe": "15m",
        "holding_period": "Same trading day (exit before 15:15 IST)",
        "sl_atr_mult": 1.2,
        "t_mults": (1.2, 2.0, 2.8),
        "tech_weight": 0.90,
        "fund_weight": 0.10,
    },
    "SWING": {
        "timeframe": "1d",
        "holding_period": "5 to 15 trading sessions",
        "sl_atr_mult": 1.5,
        "t_mults": (1.5, 2.5, 3.8),
        "tech_weight": 0.70,
        "fund_weight": 0.30,
    },
    "POSITIONAL": {
        "timeframe": "1wk",
        "holding_period": "1 to 3 months",
        "sl_atr_mult": 2.0,
        "t_mults": (2.0, 3.5, 5.0),
        "tech_weight": 0.55,
        "fund_weight": 0.45,
    },
    "LONG_TERM": {
        "timeframe": "1mo",
        "holding_period": "6 to 24+ months",
        "sl_atr_mult": 2.5,
        "t_mults": (3.0, 5.0, 7.5),
        "tech_weight": 0.30,
        "fund_weight": 0.70,
    },
}


def build_horizon_recommendation(
    symbol: str,
    horizon: str,
    tech: dict[str, Any],
    prov: DataProvenance,
    fund: dict[str, Any] | None = None,
    sentiment_label: str = "NEUTRAL",
    higher_tf_trend: str | None = None,
) -> dict[str, Any]:
    """Generate structured, transparent recommendation with strict data-quality gating."""
    cfg = HORIZON_CONFIG[horizon]

    # Strict Data Quality Gate: Never generate BUY/SELL on unavailable, stale, or incomplete data
    blocked_qualities = {
        DataQualityStatus.UNAVAILABLE,
        DataQualityStatus.STALE,
        DataQualityStatus.INCOMPLETE,
    }
    if prov.quality in blocked_qualities or not tech.get("valid"):
        return {
            "symbol": symbol,
            "horizon": horizon,
            "timeframe": cfg["timeframe"],
            "action": "AVOID",
            "status": "BLOCKED_DATA_QUALITY",
            "entry_low": None,
            "entry_high": None,
            "target_1": None,
            "target_2": None,
            "target_3": None,
            "stop_loss": None,
            "risk_reward": None,
            "holding_period": cfg["holding_period"],
            "confidence": 0,
            "confidence_note": CONFIDENCE_DISCLAIMER,
            "signal_strength": 0.0,
            "technical_reasons": [],
            "fundamental_reasons": [],
            "supporting_indicators": {},
            "invalidation_conditions": [
                f"Recommendation withheld: data quality is {prov.quality.value}. {prov.notes}"
            ],
            "risk_flags": ["Incomplete or stale market data — no trade signal issued."],
            "provenance": prov.to_dict(),
        }

    tech_score = float(tech["technical_score"])
    fund_score = float(fund["fundamental_score"]) if fund and fund.get("fundamental_score") is not None else 50.0
    combined = tech_score * cfg["tech_weight"] + fund_score * cfg["fund_weight"]

    # Adjust slightly for market sentiment and higher-timeframe alignment
    if sentiment_label == "BULLISH":
        combined += 3.0
    elif sentiment_label == "BEARISH":
        combined -= 3.0

    if higher_tf_trend in {"BULLISH", "STRONG_BULLISH"}:
        combined += 4.0
    elif higher_tf_trend in {"BEARISH", "STRONG_BEARISH"}:
        combined -= 4.0

    combined = max(0.0, min(100.0, combined))
    last_close = float(tech["last_close"])
    atr = max(float(tech["indicators"]["atr_14"]), last_close * 0.006)

    risk_flags: list[str] = []
    if horizon == "INTRADAY" and prov.quality == DataQualityStatus.DELAYED_INTRADAY:
        risk_flags.append(
            f"FREE DELAYED DATA (~{prov.delay_minutes}m lag): Research preview only; do not use for live intraday order execution."
        )
    atr_pct = float(tech["indicators"]["atr_pct"])
    if atr_pct >= 3.5:
        risk_flags.append(f"High volatility / speculative profile (ATR {atr_pct:.1f}%).")
    if float(tech["indicators"]["volume_ratio"]) < 0.6:
        risk_flags.append("Below-average liquidity/volume; higher slippage risk.")
    risk_flags.append("Account for STT, brokerage, exchange fees, stamp duty, and 18% GST.")

    # Determine BUY / SELL / HOLD / AVOID
    if horizon == "LONG_TERM" and fund and fund.get("financial_health") == "WEAK":
        action = "AVOID"
    elif combined >= 64:
        action = "BUY"
    elif combined <= 36:
        action = "SELL" if horizon in {"INTRADAY", "SWING"} else "AVOID"
    elif 45 <= combined <= 56:
        action = "HOLD"
    else:
        action = "HOLD" if tech_score >= 48 else "AVOID"

    # Price levels
    sl_dist = atr * cfg["sl_atr_mult"]
    m1, m2, m3 = cfg["t_mults"]
    sr = tech["support_resistance"]

    if action == "BUY":
        entry_low = round(last_close - 0.25 * atr, 2)
        entry_high = round(last_close + 0.15 * atr, 2)
        stop_loss = round(last_close - sl_dist, 2)
        target_1 = round(last_close + atr * m1, 2)
        target_2 = round(last_close + atr * m2, 2)
        target_3 = round(last_close + atr * m3, 2)
        risk = max(last_close - stop_loss, 0.01)
        reward = max(target_2 - last_close, 0.01)
        rr = round(reward / risk, 2)
        invalidation = [
            f"Close below Stop-Loss ₹{stop_loss:.2f}",
            f"Break below key support ₹{sr['supports'][0]:.2f}" if sr.get("supports") else "Loss of Supertrend support",
            "Shift in broader market sentiment to strongly BEARISH with volume expansion",
        ]
    elif action == "SELL":
        entry_low = round(last_close - 0.15 * atr, 2)
        entry_high = round(last_close + 0.25 * atr, 2)
        stop_loss = round(last_close + sl_dist, 2)
        target_1 = round(last_close - atr * m1, 2)
        target_2 = round(last_close - atr * m2, 2)
        target_3 = round(last_close - atr * m3, 2)
        risk = max(stop_loss - last_close, 0.01)
        reward = max(last_close - target_2, 0.01)
        rr = round(reward / risk, 2)
        invalidation = [
            f"Close above Stop-Loss ₹{stop_loss:.2f}",
            f"Breakout above resistance ₹{sr['resistances'][0]:.2f}" if sr.get("resistances") else "Reclaim of EMA20 on high volume",
        ]
    else:
        entry_low = round(last_close * 0.985, 2)
        entry_high = round(last_close * 1.015, 2)
        stop_loss = round(last_close - sl_dist, 2)
        target_1 = round(last_close + atr * m1, 2)
        target_2 = round(last_close + atr * m2, 2)
        target_3 = None
        rr = round((target_1 - last_close) / max(last_close - stop_loss, 0.01), 2)
        invalidation = [
            "Wait for confirmed breakout above resistance or breakdown below support with volume >= 1.2x."
        ]

    # Confidence calculation (penalize delayed intraday & missing fundamentals)
    raw_conf = abs(combined - 50.0) * 1.65 + 22.0
    if horizon == "INTRADAY" and prov.quality == DataQualityStatus.DELAYED_INTRADAY:
        raw_conf = min(raw_conf, 62.0)
    if fund and fund.get("completeness_pct", 100) < 50 and horizon in {"POSITIONAL", "LONG_TERM"}:
        raw_conf -= 15.0
    confidence = int(max(15, min(92, round(raw_conf))))

    return {
        "symbol": symbol,
        "horizon": horizon,
        "timeframe": cfg["timeframe"],
        "action": action,
        "status": "ACTIVE" if action in {"BUY", "SELL"} else "WATCH",
        "last_close": last_close,
        "entry_low": entry_low,
        "entry_high": entry_high,
        "target_1": target_1,
        "target_2": target_2,
        "target_3": target_3,
        "stop_loss": stop_loss,
        "risk_reward": rr,
        "holding_period": cfg["holding_period"],
        "confidence": confidence,
        "confidence_note": CONFIDENCE_DISCLAIMER,
        "signal_strength": round(abs(combined - 50.0) * 2.0, 1),
        "technical_reasons": tech.get("reasons", [])[:5],
        "fundamental_reasons": (
            (fund.get("strengths", [])[:3] + fund.get("red_flags", [])[:2])
            if fund
            else []
        ),
        "supporting_indicators": {
            "rsi_14": tech["indicators"]["rsi_14"],
            "macd_hist": tech["indicators"]["macd_hist"],
            "adx_14": tech["indicators"]["adx_14"],
            "supertrend_dir": tech["indicators"]["supertrend_dir"],
            "volume_ratio": tech["indicators"]["volume_ratio"],
            "higher_tf_trend": higher_tf_trend,
            "market_sentiment": sentiment_label,
        },
        "invalidation_conditions": invalidation,
        "risk_flags": risk_flags,
        "provenance": prov.to_dict(),
    }
