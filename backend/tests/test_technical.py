"""Unit tests for Technical Analysis indicators and pattern detection."""

import numpy as np
import pandas as pd

from app.engines.technical import analyze_technicals, compute_rsi, compute_supertrend


def _make_trending_df(n: int = 120, slope: float = 1.2) -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=n, freq="B")
    base = 1000.0 + np.arange(n) * slope + np.sin(np.arange(n) / 4.0) * 8.0
    df = pd.DataFrame(
        {
            "Open": base - 3.0,
            "High": base + 10.0,
            "Low": base - 9.0,
            "Close": base,
            "Volume": np.full(n, 1_000_000),
        },
        index=dates,
    )
    df.iloc[-1, df.columns.get_loc("Volume")] = 2_500_000
    return df


def test_rsi_bounds_and_trend():
    df = _make_trending_df(120, slope=2.0)
    rsi = compute_rsi(df["Close"], 14)
    assert (rsi >= 0).all() and (rsi <= 100).all()
    assert rsi.iloc[-1] > 55.0


def test_supertrend_bullish_on_uptrend():
    df = _make_trending_df(120, slope=2.5)
    st, direction = compute_supertrend(df, 10, 3.0)
    assert direction.iloc[-1] == 1
    assert st.iloc[-1] < df["Close"].iloc[-1]


def test_analyze_technicals_complete_payload():
    df = _make_trending_df(140, slope=1.5)
    res = analyze_technicals(df, include_series=True)
    assert res["valid"] is True
    assert 0 <= res["technical_score"] <= 100
    for key in ["rsi_14", "macd", "ema_20", "ema_50", "vwap", "atr_14", "adx_14", "supertrend"]:
        assert key in res["indicators"]
    assert "fib_618" in res["fibonacci"]
    assert len(res["series"]) > 50
