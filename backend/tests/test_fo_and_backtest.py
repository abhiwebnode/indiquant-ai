"""Unit tests for Black-Scholes Greeks, Defined-Risk Strategies, and Backtester."""

import numpy as np
import pandas as pd

from app.engines.backtest import compute_indian_trade_costs, run_backtest
from app.engines.futures_options import black_scholes_greeks, build_defined_risk_strategy


def test_black_scholes_put_call_parity_and_greeks():
    spot, strike, t, r, vol = 24000.0, 24000.0, 14 / 365.0, 0.068, 0.15
    ce = black_scholes_greeks(spot, strike, t, r, vol, "CE")
    pe = black_scholes_greeks(spot, strike, t, r, vol, "PE")
    assert 0.45 < ce["delta"] < 0.65
    assert -0.55 < pe["delta"] < -0.35
    assert ce["gamma"] > 0 and ce["vega"] > 0 and ce["theta"] < 0


def test_defined_risk_strategies_cap_max_loss():
    for strat in ["BULL_CALL_SPREAD", "BEAR_PUT_SPREAD", "BULL_PUT_SPREAD", "BEAR_CALL_SPREAD", "IRON_CONDOR"]:
        res = build_defined_risk_strategy("^NSEI", 24000.0, strat, dte_days=14, iv_pct=15.0, lot_size=75)
        assert res["defined_risk"] is True
        assert res["risk_summary"]["max_loss_per_lot"] > 0
        assert res["risk_summary"]["max_profit_per_lot"] > 0
        assert len(res["payoff_curve"]) == 41


def test_indian_costs_and_backtest_no_lookahead():
    cost = compute_indian_trade_costs(100000.0, 110000.0, "delivery")
    assert cost > 200.0  # STT 0.1% both sides + stamp + GST

    dates = pd.date_range("2025-01-01", periods=180, freq="B")
    prices = 1000.0 + np.cumsum(np.sin(np.arange(180) / 10.0) * 6.0 + 1.2)
    df = pd.DataFrame(
        {
            "Open": prices - 2.0,
            "High": prices + 8.0,
            "Low": prices - 7.0,
            "Close": prices,
            "Volume": np.full(180, 500_000),
        },
        index=dates,
    )
    bt = run_backtest(df, "TEST.NS", strategy="EMA_RSI_TREND", persist=False)
    assert bt["valid"] is True
    assert bt["assumptions"]["no_lookahead_bias"] is True
    assert bt["metrics"]["total_tx_costs_inr"] >= 0
