"""Vectorized Technical Analysis engine across multiple timeframes."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    # Pure upside (avg_loss == 0 and avg_gain > 0) => RSI = 100.0; flat => 50.0
    rsi = rsi.where(avg_loss > 0, np.where(avg_gain > 0, 100.0, 50.0))
    return rsi.fillna(50.0)


def compute_macd(
    close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False, min_periods=period).mean()


def compute_adx(df: pd.DataFrame, period: int = 14) -> tuple[pd.Series, pd.Series, pd.Series]:
    high = df["High"]
    low = df["Low"]
    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    atr = compute_atr(df, period).replace(0.0, np.nan)
    plus_di = 100.0 * pd.Series(plus_dm, index=df.index).ewm(
        alpha=1.0 / period, adjust=False
    ).mean() / atr
    minus_di = 100.0 * pd.Series(minus_dm, index=df.index).ewm(
        alpha=1.0 / period, adjust=False
    ).mean() / atr

    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)
    adx = dx.ewm(alpha=1.0 / period, adjust=False).mean()
    return adx.fillna(0.0), plus_di.fillna(0.0), minus_di.fillna(0.0)


def compute_supertrend(
    df: pd.DataFrame, period: int = 10, multiplier: float = 3.0
) -> tuple[pd.Series, pd.Series]:
    atr = compute_atr(df, period).bfill()
    hl2 = (df["High"] + df["Low"]) / 2.0
    upper_basic = hl2 + multiplier * atr
    lower_basic = hl2 - multiplier * atr

    n = len(df)
    final_upper = upper_basic.to_numpy(dtype=float).copy()
    final_lower = lower_basic.to_numpy(dtype=float).copy()
    close = df["Close"].to_numpy(dtype=float)
    st = np.zeros(n, dtype=float)
    direction = np.ones(n, dtype=int)  # 1 = bullish, -1 = bearish

    for i in range(1, n):
        if upper_basic.iloc[i] < final_upper[i - 1] or close[i - 1] > final_upper[i - 1]:
            final_upper[i] = upper_basic.iloc[i]
        else:
            final_upper[i] = final_upper[i - 1]

        if lower_basic.iloc[i] > final_lower[i - 1] or close[i - 1] < final_lower[i - 1]:
            final_lower[i] = lower_basic.iloc[i]
        else:
            final_lower[i] = final_lower[i - 1]

        prev_dir = direction[i - 1]
        if prev_dir == 1:
            if close[i] < final_lower[i]:
                direction[i] = -1
                st[i] = final_upper[i]
            else:
                direction[i] = 1
                st[i] = final_lower[i]
        else:
            if close[i] > final_upper[i]:
                direction[i] = 1
                st[i] = final_lower[i]
            else:
                direction[i] = -1
                st[i] = final_upper[i]

    st[0] = final_lower[0]
    return pd.Series(st, index=df.index), pd.Series(direction, index=df.index)


def compute_vwap(df: pd.DataFrame, window: int = 20) -> pd.Series:
    tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
    vol = df["Volume"].replace(0, np.nan)
    pv = tp * vol
    # Rolling VWAP over recent session/bars for universal timeframe applicability
    vwap = pv.rolling(window=window, min_periods=1).sum() / vol.rolling(window=window, min_periods=1).sum()
    return vwap.fillna(df["Close"])


def detect_candlestick_patterns(df: pd.DataFrame) -> list[str]:
    if len(df) < 3:
        return []
    patterns: list[str] = []
    c0 = df.iloc[-1]
    c1 = df.iloc[-2]
    c2 = df.iloc[-3]

    body0 = abs(c0["Close"] - c0["Open"])
    range0 = max(c0["High"] - c0["Low"], 1e-6)
    upper_wick0 = c0["High"] - max(c0["Open"], c0["Close"])
    lower_wick0 = min(c0["Open"], c0["Close"]) - c0["Low"]

    body1 = abs(c1["Close"] - c1["Open"])

    # Doji
    if body0 / range0 < 0.12:
        patterns.append("Doji (Indecision)")

    # Hammer (bullish reversal candle)
    if lower_wick0 >= 2.0 * max(body0, range0 * 0.05) and upper_wick0 <= body0 * 0.5 and c0["Close"] >= c0["Open"]:
        patterns.append("Hammer (Bullish Reversal)")

    # Shooting Star (bearish rejection candle)
    if upper_wick0 >= 2.0 * max(body0, range0 * 0.05) and lower_wick0 <= body0 * 0.5 and c0["Close"] <= c0["Open"]:
        patterns.append("Shooting Star (Bearish Rejection)")

    # Bullish Engulfing
    if (
        c1["Close"] < c1["Open"]
        and c0["Close"] > c0["Open"]
        and c0["Open"] <= c1["Close"]
        and c0["Close"] >= c1["Open"]
        and body0 > body1
    ):
        patterns.append("Bullish Engulfing")

    # Bearish Engulfing
    if (
        c1["Close"] > c1["Open"]
        and c0["Close"] < c0["Open"]
        and c0["Open"] >= c1["Close"]
        and c0["Close"] <= c1["Open"]
        and body0 > body1
    ):
        patterns.append("Bearish Engulfing")

    # Morning Star
    if (
        c2["Close"] < c2["Open"]
        and abs(c1["Close"] - c1["Open"]) < abs(c2["Close"] - c2["Open"]) * 0.4
        and c0["Close"] > c0["Open"]
        and c0["Close"] > (c2["Open"] + c2["Close"]) / 2.0
    ):
        patterns.append("Morning Star")

    # Evening Star
    if (
        c2["Close"] > c2["Open"]
        and abs(c1["Close"] - c1["Open"]) < abs(c2["Close"] - c2["Open"]) * 0.4
        and c0["Close"] < c0["Open"]
        and c0["Close"] < (c2["Open"] + c2["Close"]) / 2.0
    ):
        patterns.append("Evening Star")

    return patterns


def find_support_resistance(df: pd.DataFrame, lookback: int = 90) -> dict[str, list[float]]:
    sub = df.tail(lookback)
    if len(sub) < 10:
        last = float(df["Close"].iloc[-1])
        return {"supports": [round(last * 0.97, 2)], "resistances": [round(last * 1.03, 2)]}

    last_close = float(sub["Close"].iloc[-1])
    highs = sub["High"].to_numpy()
    lows = sub["Low"].to_numpy()

    pivot_highs: list[float] = []
    pivot_lows: list[float] = []
    for i in range(2, len(sub) - 2):
        if highs[i] > highs[i - 1] and highs[i] > highs[i - 2] and highs[i] >= highs[i + 1] and highs[i] >= highs[i + 2]:
            pivot_highs.append(float(highs[i]))
        if lows[i] < lows[i - 1] and lows[i] < lows[i - 2] and lows[i] <= lows[i + 1] and lows[i] <= lows[i + 2]:
            pivot_lows.append(float(lows[i]))

    supports = sorted({round(p, 2) for p in pivot_lows if p < last_close}, reverse=True)[:3]
    resistances = sorted({round(p, 2) for p in pivot_highs if p > last_close})[:3]

    if not supports:
        supports = [round(float(sub["Low"].min()), 2)]
    if not resistances:
        resistances = [round(float(sub["High"].max()), 2)]

    return {"supports": supports, "resistances": resistances}


def analyze_technicals(
    df: pd.DataFrame,
    benchmark_df: pd.DataFrame | None = None,
    include_series: bool = False,
) -> dict[str, Any]:
    """Compute comprehensive technical indicators, signals, patterns, and 0-100 strength score."""
    if df is None or len(df) < 15:
        return {"valid": False, "error": "Insufficient OHLCV bars for technical analysis."}

    work = df.copy()
    close = work["Close"]
    last_close = float(close.iloc[-1])
    prev_close = float(close.iloc[-2]) if len(close) >= 2 else last_close
    change_pct = ((last_close - prev_close) / prev_close * 100.0) if prev_close else 0.0

    rsi = compute_rsi(close, 14)
    macd_line, macd_signal, macd_hist = compute_macd(close)
    ema9 = close.ewm(span=9, adjust=False).mean()
    ema20 = close.ewm(span=20, adjust=False).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    ema200 = close.ewm(span=200, adjust=False).mean()
    sma20 = close.rolling(20, min_periods=1).mean()
    sma50 = close.rolling(50, min_periods=1).mean()
    sma200 = close.rolling(200, min_periods=1).mean()
    vwap = compute_vwap(work, window=20)

    bb_mid = sma20
    bb_std = close.rolling(20, min_periods=1).std().fillna(0.0)
    bb_upper = bb_mid + 2.0 * bb_std
    bb_lower = bb_mid - 2.0 * bb_std
    bb_width_pct = ((bb_upper - bb_lower) / bb_mid.replace(0, np.nan) * 100.0).fillna(0.0)

    atr = compute_atr(work, 14)
    adx, plus_di, minus_di = compute_adx(work, 14)
    supertrend, st_dir = compute_supertrend(work, 10, 3.0)

    vol = work["Volume"]
    vol_sma20 = vol.rolling(20, min_periods=1).mean().replace(0, np.nan)
    vol_ratio = float((vol.iloc[-1] / vol_sma20.iloc[-1])) if pd.notna(vol_sma20.iloc[-1]) else 1.0

    # OBV
    obv_dir = np.sign(close.diff()).fillna(0.0)
    obv = (obv_dir * vol).cumsum()
    obv_trend = "UP" if len(obv) >= 10 and obv.iloc[-1] > obv.iloc[-10] else "DOWN"

    # Fibonacci levels from 60-bar range
    fib_slice = work.tail(60)
    swing_high = float(fib_slice["High"].max())
    swing_low = float(fib_slice["Low"].min())
    fib_diff = swing_high - swing_low
    fibonacci = {
        "swing_high": round(swing_high, 2),
        "swing_low": round(swing_low, 2),
        "fib_236": round(swing_high - 0.236 * fib_diff, 2),
        "fib_382": round(swing_high - 0.382 * fib_diff, 2),
        "fib_500": round(swing_high - 0.500 * fib_diff, 2),
        "fib_618": round(swing_high - 0.618 * fib_diff, 2),
        "fib_786": round(swing_high - 0.786 * fib_diff, 2),
    }

    sr = find_support_resistance(work)
    patterns = detect_candlestick_patterns(work)

    # Breakout / Breakdown vs previous 20-bar Donchian channel
    prior20 = work.iloc[-21:-1] if len(work) >= 21 else work.iloc[:-1]
    prior_high = float(prior20["High"].max()) if len(prior20) > 0 else last_close
    prior_low = float(prior20["Low"].min()) if len(prior20) > 0 else last_close
    breakout_status = "NONE"
    if last_close > prior_high and vol_ratio >= 1.2:
        breakout_status = "VOLUME_CONFIRMED_BREAKOUT"
    elif last_close > prior_high:
        breakout_status = "BREAKOUT"
    elif last_close < prior_low and vol_ratio >= 1.2:
        breakout_status = "VOLUME_CONFIRMED_BREAKDOWN"
    elif last_close < prior_low:
        breakout_status = "BREAKDOWN"

    # Relative Strength vs Nifty 50 (20-bar return spread)
    rel_strength_pct = None
    if benchmark_df is not None and len(benchmark_df) >= 21 and len(work) >= 21:
        sym_ret = (last_close / float(close.iloc[-21]) - 1.0) * 100.0
        bench_ret = (
            float(benchmark_df["Close"].iloc[-1]) / float(benchmark_df["Close"].iloc[-21]) - 1.0
        ) * 100.0
        rel_strength_pct = round(sym_ret - bench_ret, 2)

    # Composite Bullish Technical Score (0 to 100, neutral = 50)
    score = 50.0
    reasons: list[str] = []

    rsi_val = float(rsi.iloc[-1])
    if 52 <= rsi_val <= 70:
        score += 10
        reasons.append(f"RSI(14) at {rsi_val:.1f} indicates healthy bullish momentum")
    elif rsi_val > 75:
        score -= 6
        reasons.append(f"RSI(14) overbought at {rsi_val:.1f} (pullback risk)")
    elif 30 <= rsi_val < 45:
        score -= 8
        reasons.append(f"RSI(14) weak at {rsi_val:.1f}")
    elif rsi_val < 30:
        score += 4
        reasons.append(f"RSI(14) oversold at {rsi_val:.1f} (mean-reversion watch)")

    if float(macd_line.iloc[-1]) > float(macd_signal.iloc[-1]) and float(macd_hist.iloc[-1]) > 0:
        score += 10
        reasons.append("MACD above signal line with positive histogram")
    elif float(macd_line.iloc[-1]) < float(macd_signal.iloc[-1]):
        score -= 10
        reasons.append("MACD below signal line (bearish momentum)")

    if last_close > float(ema20.iloc[-1]) > float(ema50.iloc[-1]):
        score += 12
        reasons.append("Price trading above EMA20 and EMA50 (short/medium uptrend)")
    elif last_close < float(ema20.iloc[-1]) < float(ema50.iloc[-1]):
        score -= 12
        reasons.append("Price below EMA20 and EMA50 (downtrend structure)")

    if len(work) >= 120:
        if last_close > float(ema200.iloc[-1]):
            score += 8
            reasons.append("Above 200-EMA long-term trend support")
        else:
            score -= 8
            reasons.append("Below 200-EMA long-term trend resistance")

    if int(st_dir.iloc[-1]) == 1:
        score += 8
        reasons.append("Supertrend(10,3) is BULLISH")
    else:
        score -= 8
        reasons.append("Supertrend(10,3) is BEARISH")

    adx_val = float(adx.iloc[-1])
    if adx_val >= 22:
        if float(plus_di.iloc[-1]) > float(minus_di.iloc[-1]):
            score += 7
            reasons.append(f"ADX {adx_val:.1f} confirms strong upward trend (+DI > -DI)")
        else:
            score -= 7
            reasons.append(f"ADX {adx_val:.1f} confirms strong downward trend (-DI > +DI)")

    if last_close > float(vwap.iloc[-1]):
        score += 4
    else:
        score -= 4

    if breakout_status == "VOLUME_CONFIRMED_BREAKOUT":
        score += 10
        reasons.append(f"20-bar breakout confirmed by {vol_ratio:.1f}x average volume")
    elif breakout_status == "VOLUME_CONFIRMED_BREAKDOWN":
        score -= 10
        reasons.append(f"20-bar breakdown on {vol_ratio:.1f}x volume")

    if rel_strength_pct is not None:
        if rel_strength_pct > 2.0:
            score += 5
            reasons.append(f"Outperforming Nifty 50 by +{rel_strength_pct:.1f}% over 20 bars")
        elif rel_strength_pct < -2.0:
            score -= 5
            reasons.append(f"Underperforming Nifty 50 by {rel_strength_pct:.1f}% over 20 bars")

    score = max(0.0, min(100.0, round(score, 1)))
    trend_label = (
        "STRONG_BULLISH"
        if score >= 70
        else "BULLISH"
        if score >= 58
        else "NEUTRAL"
        if score >= 42
        else "BEARISH"
        if score >= 30
        else "STRONG_BEARISH"
    )

    result: dict[str, Any] = {
        "valid": True,
        "last_close": round(last_close, 2),
        "prev_close": round(prev_close, 2),
        "change_pct": round(change_pct, 2),
        "technical_score": score,
        "trend": trend_label,
        "indicators": {
            "rsi_14": round(rsi_val, 2),
            "macd": round(float(macd_line.iloc[-1]), 2),
            "macd_signal": round(float(macd_signal.iloc[-1]), 2),
            "macd_hist": round(float(macd_hist.iloc[-1]), 2),
            "ema_9": round(float(ema9.iloc[-1]), 2),
            "ema_20": round(float(ema20.iloc[-1]), 2),
            "ema_50": round(float(ema50.iloc[-1]), 2),
            "ema_200": round(float(ema200.iloc[-1]), 2),
            "sma_20": round(float(sma20.iloc[-1]), 2),
            "sma_50": round(float(sma50.iloc[-1]), 2),
            "sma_200": round(float(sma200.iloc[-1]), 2),
            "vwap": round(float(vwap.iloc[-1]), 2),
            "bb_upper": round(float(bb_upper.iloc[-1]), 2),
            "bb_middle": round(float(bb_mid.iloc[-1]), 2),
            "bb_lower": round(float(bb_lower.iloc[-1]), 2),
            "bb_width_pct": round(float(bb_width_pct.iloc[-1]), 2),
            "atr_14": round(float(atr.iloc[-1]), 2),
            "atr_pct": round(float(atr.iloc[-1]) / last_close * 100.0, 2) if last_close else 0.0,
            "adx_14": round(adx_val, 2),
            "plus_di": round(float(plus_di.iloc[-1]), 2),
            "minus_di": round(float(minus_di.iloc[-1]), 2),
            "supertrend": round(float(supertrend.iloc[-1]), 2),
            "supertrend_dir": "BULLISH" if int(st_dir.iloc[-1]) == 1 else "BEARISH",
            "volume_ratio": round(vol_ratio, 2),
            "obv_trend": obv_trend,
        },
        "fibonacci": fibonacci,
        "support_resistance": sr,
        "candlestick_patterns": patterns,
        "breakout_status": breakout_status,
        "relative_strength_vs_nifty_pct": rel_strength_pct,
        "reasons": reasons,
    }

    if include_series:
        tail_n = min(140, len(work))
        sub = work.tail(tail_n)
        series = []
        for idx in sub.index:
            series.append(
                {
                    "date": pd.Timestamp(idx).strftime("%Y-%m-%d %H:%M")
                    if pd.Timestamp(idx).hour != 0 or pd.Timestamp(idx).minute != 0
                    else pd.Timestamp(idx).strftime("%Y-%m-%d"),
                    "open": round(float(sub.loc[idx, "Open"]), 2),
                    "high": round(float(sub.loc[idx, "High"]), 2),
                    "low": round(float(sub.loc[idx, "Low"]), 2),
                    "close": round(float(sub.loc[idx, "Close"]), 2),
                    "volume": int(sub.loc[idx, "Volume"]),
                    "ema20": round(float(ema20.loc[idx]), 2),
                    "ema50": round(float(ema50.loc[idx]), 2),
                    "vwap": round(float(vwap.loc[idx]), 2),
                    "bb_upper": round(float(bb_upper.loc[idx]), 2),
                    "bb_lower": round(float(bb_lower.loc[idx]), 2),
                    "supertrend": round(float(supertrend.loc[idx]), 2),
                    "rsi": round(float(rsi.loc[idx]), 2),
                    "macd": round(float(macd_line.loc[idx]), 2),
                    "macd_signal": round(float(macd_signal.loc[idx]), 2),
                }
            )
        result["series"] = series

    return result
