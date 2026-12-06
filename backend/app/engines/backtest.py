"""Historical Strategy Backtesting Engine with Zero Look-Ahead Bias & Indian Transaction Costs."""

from __future__ import annotations

import json
import math
from typing import Any

import pandas as pd

from ..config import INDIAN_COST_MODEL
from ..db import get_conn, utc_now_iso
from .technical import (
    compute_adx,
    compute_atr,
    compute_rsi,
    compute_supertrend,
)


def compute_indian_trade_costs(
    buy_value: float, sell_value: float, segment: str = "delivery"
) -> float:
    """Calculate realistic Indian Brokerage + STT + Exchange Txn + SEBI + Stamp Duty + 18% GST."""
    seg = segment if segment in INDIAN_COST_MODEL else "delivery"
    cfg = INDIAN_COST_MODEL[seg]
    turnover = buy_value + sell_value

    if seg == "delivery":
        brokerage = 0.0
        stt = round(turnover * cfg["stt_pct"])
        exch = turnover * cfg["exchange_txn_pct"]
        sebi = turnover * cfg["sebi_fee_pct"]
        stamp = round(buy_value * cfg["stamp_duty_buy_pct"])
        gst = (brokerage + exch + sebi) * cfg["gst_pct"]
        return round(brokerage + stt + exch + sebi + stamp + gst, 2)

    # Intraday / Futures
    b_buy = min(cfg.get("brokerage_flat", buy_value * cfg.get("brokerage_pct", 0.0003)), cfg.get("brokerage_cap", 20.0))
    b_sell = min(cfg.get("brokerage_flat", sell_value * cfg.get("brokerage_pct", 0.0003)), cfg.get("brokerage_cap", 20.0))
    brokerage = b_buy + b_sell
    stt = round(sell_value * cfg["stt_pct_sell"])
    exch = turnover * cfg["exchange_txn_pct"]
    sebi = turnover * cfg["sebi_fee_pct"]
    stamp = round(buy_value * cfg["stamp_duty_buy_pct"])
    gst = (brokerage + exch + sebi) * cfg["gst_pct"]
    return round(brokerage + stt + exch + sebi + stamp + gst, 2)


def run_backtest(
    df: pd.DataFrame,
    symbol: str,
    strategy: str = "EMA_RSI_TREND",
    timeframe: str = "1d",
    segment: str = "delivery",
    initial_capital: float = 100000.0,
    slippage_pct: float = 0.05,
    persist: bool = True,
) -> dict[str, Any]:
    """
    Simulate bar-by-bar trading strictly without look-ahead bias:
    Signals generated at bar `i` close are executed at bar `i+1` open + slippage.
    Conservative intra-bar check: Stop-Loss evaluated before Target if both hit in the same bar.
    """
    if df is None or len(df) < 60:
        return {"valid": False, "error": "Need at least 60 historical OHLCV bars for reliable backtesting."}

    work = df.copy()
    close = work["Close"]
    ema20 = close.ewm(span=20, adjust=False).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    ema200 = close.ewm(span=200, adjust=False).mean()
    rsi = compute_rsi(close, 14)
    atr = compute_atr(work, 14).bfill()
    adx, _, _ = compute_adx(work, 14)
    _, st_dir = compute_supertrend(work, 10, 3.0)
    bb_mid = close.rolling(20, min_periods=20).mean()
    bb_std = close.rolling(20, min_periods=20).std()
    bb_upper = bb_mid + 2.0 * bb_std
    vol_sma = work["Volume"].rolling(20, min_periods=20).mean()

    capital = float(initial_capital)
    peak_equity = capital
    max_drawdown_pct = 0.0
    total_costs = 0.0
    trades: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []

    in_trade = False
    entry_px = 0.0
    qty = 0
    sl_px = 0.0
    target_px = 0.0
    entry_date = ""
    pending_entry = False

    strat = strategy.upper()

    for i in range(50, len(work)):
        row = work.iloc[i]
        dt_str = pd.Timestamp(work.index[i]).strftime("%Y-%m-%d")

        # Execute pending entry at current bar Open + slippage (zero look-ahead)
        if pending_entry and not in_trade:
            raw_open = float(row["Open"])
            exec_open = raw_open * (1.0 + slippage_pct / 100.0)
            bar_atr = max(float(atr.iloc[i - 1]), exec_open * 0.01)
            qty = int((capital * 0.95) // exec_open)
            if qty >= 1:
                entry_px = exec_open
                sl_px = entry_px - 1.5 * bar_atr
                target_px = entry_px + 2.6 * bar_atr
                entry_date = dt_str
                in_trade = True
            pending_entry = False

        # Manage open trade conservatively (check SL before Target)
        if in_trade:
            bar_low = float(row["Low"])
            bar_high = float(row["High"])
            bar_close = float(row["Close"])
            exit_px = None
            exit_reason = ""

            if bar_low <= sl_px:
                exit_px = sl_px * (1.0 - slippage_pct / 100.0)
                exit_reason = "STOP_LOSS"
            elif bar_high >= target_px:
                exit_px = target_px * (1.0 - slippage_pct / 100.0)
                exit_reason = "TARGET_ACHIEVED"
            elif strat == "SUPERTREND_ADX" and int(st_dir.iloc[i]) == -1:
                exit_px = bar_close * (1.0 - slippage_pct / 100.0)
                exit_reason = "TREND_REVERSAL"
            elif strat == "EMA_RSI_TREND" and float(ema20.iloc[i]) < float(ema50.iloc[i]):
                exit_px = bar_close * (1.0 - slippage_pct / 100.0)
                exit_reason = "EMA_BEAR_CROSS"

            if exit_px is not None:
                buy_val = entry_px * qty
                sell_val = exit_px * qty
                gross_pnl = sell_val - buy_val
                tx_cost = compute_indian_trade_costs(buy_val, sell_val, segment)
                net_pnl = gross_pnl - tx_cost
                total_costs += tx_cost
                capital += net_pnl
                ret_pct = (net_pnl / buy_val) * 100.0

                trades.append(
                    {
                        "entry_date": entry_date,
                        "exit_date": dt_str,
                        "qty": qty,
                        "entry_price": round(entry_px, 2),
                        "exit_price": round(exit_px, 2),
                        "gross_pnl": round(gross_pnl, 2),
                        "tx_costs": tx_cost,
                        "net_pnl": round(net_pnl, 2),
                        "return_pct": round(ret_pct, 2),
                        "exit_reason": exit_reason,
                    }
                )
                in_trade = False

        # Signal evaluation using bar `i` close (for execution on bar `i+1`)
        if not in_trade and i < len(work) - 1:
            if strat == "EMA_RSI_TREND":
                cond = (
                    float(ema20.iloc[i]) > float(ema50.iloc[i])
                    and 50.0 <= float(rsi.iloc[i]) <= 68.0
                    and float(close.iloc[i]) > float(ema20.iloc[i])
                )
            elif strat == "SUPERTREND_ADX":
                cond = (
                    int(st_dir.iloc[i]) == 1
                    and int(st_dir.iloc[i - 1]) == -1
                    and float(adx.iloc[i]) >= 18.0
                )
            elif strat == "BB_BREAKOUT":
                cond = (
                    pd.notna(bb_upper.iloc[i])
                    and float(close.iloc[i]) > float(bb_upper.iloc[i])
                    and float(work["Volume"].iloc[i]) >= 1.2 * float(vol_sma.iloc[i] or 1.0)
                )
            else:  # RSI_MEAN_REVERSION
                cond = (
                    float(rsi.iloc[i]) < 33.0
                    and float(close.iloc[i]) > float(ema200.iloc[i]) * 0.92
                )
            if cond:
                pending_entry = True

        mark_equity = capital + ((float(row["Close"]) - entry_px) * qty if in_trade else 0.0)
        peak_equity = max(peak_equity, mark_equity)
        dd_pct = ((peak_equity - mark_equity) / peak_equity * 100.0) if peak_equity > 0 else 0.0
        max_drawdown_pct = max(max_drawdown_pct, dd_pct)
        equity_curve.append(
            {
                "date": dt_str,
                "equity": round(mark_equity, 2),
                "drawdown_pct": round(-dd_pct, 2),
            }
        )

    wins = [t for t in trades if t["net_pnl"] > 0]
    losses = [t for t in trades if t["net_pnl"] <= 0]
    total_trades = len(trades)
    win_rate = round((len(wins) / total_trades * 100.0), 2) if total_trades else 0.0
    avg_win = round(sum(t["return_pct"] for t in wins) / len(wins), 2) if wins else 0.0
    avg_loss = round(sum(t["return_pct"] for t in losses) / len(losses), 2) if losses else 0.0
    gross_total = sum(t["gross_pnl"] for t in trades)
    net_return_pct = round(((capital - initial_capital) / initial_capital) * 100.0, 2)
    gross_return_pct = round((gross_total / initial_capital) * 100.0, 2)

    gross_win_sum = sum(t["net_pnl"] for t in wins)
    gross_loss_sum = abs(sum(t["net_pnl"] for t in losses))
    profit_factor = round(gross_win_sum / gross_loss_sum, 2) if gross_loss_sum > 0 else None

    result = {
        "valid": True,
        "mode": "HISTORICAL_BACKTEST_SIMULATION",
        "symbol": symbol,
        "strategy": strat,
        "timeframe": timeframe,
        "segment": segment,
        "date_range": {
            "start": pd.Timestamp(work.index[50]).strftime("%Y-%m-%d"),
            "end": pd.Timestamp(work.index[-1]).strftime("%Y-%m-%d"),
            "bars": len(work),
        },
        "assumptions": {
            "initial_capital": initial_capital,
            "slippage_pct_per_side": slippage_pct,
            "no_lookahead_bias": True,
            "execution_timing": "Next-bar Open + Slippage",
            "survivorship_note": "Single-symbol historical test uses current active listing; index-level survivorship bias noted.",
        },
        "metrics": {
            "total_recommendations": total_trades,
            "winning_trades": len(wins),
            "losing_trades": len(losses),
            "win_rate_pct": win_rate,
            "avg_profit_pct": avg_win,
            "avg_loss_pct": avg_loss,
            "gross_return_pct": gross_return_pct,
            "net_return_pct": net_return_pct,
            "total_tx_costs_inr": round(total_costs, 2),
            "final_capital_inr": round(capital, 2),
            "max_drawdown_pct": round(max_drawdown_pct, 2),
            "profit_factor": profit_factor,
            "avg_risk_reward_realized": round(abs(avg_win / avg_loss), 2) if avg_loss < 0 else None,
        },
        "equity_curve": equity_curve[:: max(1, len(equity_curve) // 120)],
        "trades": trades[-50:],
    }

    if persist:
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO backtest_runs
                (symbol, strategy, timeframe, segment, total_trades, win_rate, net_return_pct, max_drawdown_pct, created_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    symbol,
                    strat,
                    timeframe,
                    segment,
                    total_trades,
                    win_rate,
                    net_return_pct,
                    round(max_drawdown_pct, 2),
                    utc_now_iso(),
                    json.dumps(result),
                ),
            )

    return result
