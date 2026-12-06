"""Futures & Options Analysis Engine: Black-Scholes Greeks, OI Matrix, Max Pain, and Defined-Risk Strategies."""

from __future__ import annotations

import json
import math
from typing import Any

from scipy.optimize import brentq
from scipy.stats import norm

from ..db import get_conn


def black_scholes_greeks(
    spot: float,
    strike: float,
    time_years: float,
    rate: float,
    vol: float,
    option_type: str,
) -> dict[str, float]:
    """Compute theoretical option price and Greeks (Delta, Gamma, Theta/day, Vega/1% IV)."""
    t = max(time_years, 1.0 / 365.0)
    sigma = max(vol, 0.01)
    s = max(spot, 0.01)
    k = max(strike, 0.01)
    r = rate

    sqrt_t = math.sqrt(t)
    d1 = (math.log(s / k) + (r + 0.5 * sigma * sigma) * t) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t

    pdf_d1 = norm.pdf(d1)
    is_call = option_type.upper() == "CE"

    if is_call:
        price = s * norm.cdf(d1) - k * math.exp(-r * t) * norm.cdf(d2)
        delta = norm.cdf(d1)
        theta_annual = (
            -(s * pdf_d1 * sigma) / (2.0 * sqrt_t) - r * k * math.exp(-r * t) * norm.cdf(d2)
        )
    else:
        price = k * math.exp(-r * t) * norm.cdf(-d2) - s * norm.cdf(-d1)
        delta = norm.cdf(d1) - 1.0
        theta_annual = (
            -(s * pdf_d1 * sigma) / (2.0 * sqrt_t) + r * k * math.exp(-r * t) * norm.cdf(-d2)
        )

    gamma = pdf_d1 / (s * sigma * sqrt_t)
    vega = s * pdf_d1 * sqrt_t / 100.0  # per 1% IV change
    theta_day = theta_annual / 365.0

    return {
        "theoretical_price": round(float(price), 2),
        "delta": round(float(delta), 4),
        "gamma": round(float(gamma), 6),
        "theta": round(float(theta_day), 2),
        "vega": round(float(vega), 2),
    }


def implied_volatility(
    market_price: float,
    spot: float,
    strike: float,
    time_years: float,
    rate: float,
    option_type: str,
) -> float | None:
    """Solve Black-Scholes Implied Volatility via Brent's method."""
    t = max(time_years, 1.0 / 365.0)
    intrinsic = (
        max(0.0, spot - strike * math.exp(-rate * t))
        if option_type.upper() == "CE"
        else max(0.0, strike * math.exp(-rate * t) - spot)
    )
    if market_price <= intrinsic + 0.05:
        return None
    try:
        iv = brentq(
            lambda v: black_scholes_greeks(spot, strike, t, rate, v, option_type)["theoretical_price"]
            - market_price,
            0.01,
            3.0,
            maxiter=60,
        )
        return round(float(iv) * 100.0, 2)
    except Exception:
        return None


def analyze_futures_snapshots() -> dict[str, Any]:
    """Analyze latest imported NSE F&O Bhavcopy futures snapshots. Never fabricates OI."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM fo_snapshots
            WHERE snapshot_type = 'FUTURES_BHAVCOPY'
            ORDER BY id DESC LIMIT 100
            """
        ).fetchall()

    if not rows:
        return {
            "status": "PROVIDER_REQUIRED",
            "data_source": None,
            "message": (
                "No live F&O futures OI feed or Bhavcopy CSV snapshot loaded. "
                "Upload an NSE F&O Bhavcopy CSV in Settings/Futures or connect an authorized broker/exchange feed (Kite/TrueData/DotEx)."
            ),
            "contracts": [],
        }

    seen_syms: set[str] = set()
    analyzed: list[dict[str, Any]] = []
    for row in rows:
        sym = row["underlying"]
        if sym in seen_syms:
            continue
        seen_syms.add(sym)
        items = json.loads(row["payload_json"])
        if not items:
            continue
        # Sort by expiry string/near month first
        near = items[0]
        next_exp = items[1] if len(items) > 1 else None
        fut = float(near["futures_price"])
        prev_fut = float(near["prev_futures_price"]) if near.get("prev_futures_price") else fut
        spot = float(near["spot_price"]) if near.get("spot_price") else fut
        oi = float(near.get("open_interest") or 0.0)
        chg_oi = float(near.get("change_in_oi") or 0.0)
        vol = float(near.get("volume") or 0.0)

        price_chg = fut - prev_fut
        price_chg_pct = (price_chg / prev_fut * 100.0) if prev_fut else 0.0
        basis = round(fut - spot, 2)
        basis_pct = round((basis / spot * 100.0) if spot else 0.0, 2)

        if price_chg > 0 and chg_oi > 0:
            buildup = "LONG_BUILDUP"
            action = "LONG"
        elif price_chg < 0 and chg_oi > 0:
            buildup = "SHORT_BUILDUP"
            action = "SHORT"
        elif price_chg > 0 and chg_oi < 0:
            buildup = "SHORT_COVERING"
            action = "HOLD"
        elif price_chg < 0 and chg_oi < 0:
            buildup = "LONG_UNWINDING"
            action = "AVOID"
        else:
            buildup = "NEUTRAL"
            action = "HOLD"

        total_oi = sum(float(x.get("open_interest") or 0.0) for x in items)
        rollover_pct = (
            round(float(next_exp.get("open_interest") or 0.0) / total_oi * 100.0, 2)
            if next_exp and total_oi > 0
            else 0.0
        )

        atr_proxy = max(fut * 0.015, 1.0)
        if action == "LONG":
            entry = round(fut, 2)
            sl = round(fut - 1.2 * atr_proxy, 2)
            t1 = round(fut + 1.5 * atr_proxy, 2)
            t2 = round(fut + 2.5 * atr_proxy, 2)
            rr = round((t2 - entry) / max(entry - sl, 0.01), 2)
        elif action == "SHORT":
            entry = round(fut, 2)
            sl = round(fut + 1.2 * atr_proxy, 2)
            t1 = round(fut - 1.5 * atr_proxy, 2)
            t2 = round(fut - 2.5 * atr_proxy, 2)
            rr = round((entry - t2) / max(sl - entry, 0.01), 2)
        else:
            entry, sl, t1, t2, rr = fut, None, None, None, None

        analyzed.append(
            {
                "symbol": sym,
                "expiry": near.get("expiry"),
                "spot_price": round(spot, 2),
                "futures_price": round(fut, 2),
                "basis": basis,
                "basis_pct": basis_pct,
                "price_change_pct": round(price_chg_pct, 2),
                "open_interest": int(oi),
                "change_in_oi": int(chg_oi),
                "volume": int(vol),
                "rollover_pct": rollover_pct,
                "buildup_type": buildup,
                "recommendation": action,
                "entry": entry,
                "target_1": t1,
                "target_2": t2,
                "stop_loss": sl,
                "risk_reward": rr,
                "liquidity_status": "HIGH" if vol >= 5000 else "MODERATE" if vol >= 500 else "LOW_LIQUIDITY",
                "data_source": row["source_name"],
                "market_timestamp": row["market_timestamp"],
            }
        )

    return {
        "status": "CSV_SNAPSHOT",
        "data_source": rows[0]["source_name"],
        "market_timestamp": rows[0]["market_timestamp"],
        "contracts": analyzed,
    }


def analyze_option_chain_snapshot(underlying: str | None = None, dte_days: int = 7) -> dict[str, Any]:
    """Analyze latest imported Option Chain snapshot (PCR, Max Pain, OI walls, Greeks, CE/PE ideas)."""
    with get_conn() as conn:
        if underlying:
            row = conn.execute(
                """
                SELECT * FROM fo_snapshots
                WHERE snapshot_type = 'OPTION_CHAIN' AND underlying = ?
                ORDER BY id DESC LIMIT 1
                """,
                (underlying.upper(),),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT * FROM fo_snapshots
                WHERE snapshot_type = 'OPTION_CHAIN'
                ORDER BY id DESC LIMIT 1
                """
            ).fetchone()

    if not row:
        return {
            "status": "PROVIDER_REQUIRED",
            "data_source": None,
            "message": (
                "No live NSE Option Chain feed or CSV snapshot loaded. "
                "Free Yahoo Finance does not provide Indian NSE Option Chain OI. Upload an Option Chain CSV snapshot or configure an authorized derivatives feed."
            ),
            "chain": [],
            "opportunities": [],
        }

    payload = json.loads(row["payload_json"])
    spot = float(payload["spot_price"])
    expiry = payload["expiry"]
    contracts = payload["rows"]
    t_years = max(dte_days, 1) / 365.0
    rf = 0.068  # India 91-day T-bill proxy

    by_strike: dict[float, dict[str, Any]] = {}
    total_ce_oi = 0.0
    total_pe_oi = 0.0
    total_ce_vol = 0.0
    total_pe_vol = 0.0

    for c in contracts:
        k = float(c["strike"])
        opt_type = c["option_type"]
        ltp = float(c["ltp"])
        oi = float(c["oi"])
        chg_oi = float(c["change_in_oi"])
        iv_pct = float(c["iv"]) if c.get("iv") else None
        if not iv_pct and ltp > 0:
            iv_pct = implied_volatility(ltp, spot, k, t_years, rf, opt_type)
        vol_dec = (iv_pct / 100.0) if iv_pct else 0.16
        greeks = black_scholes_greeks(spot, k, t_years, rf, vol_dec, opt_type)

        entry = by_strike.setdefault(k, {"strike": k, "CE": None, "PE": None})
        entry[opt_type] = {
            "ltp": ltp,
            "oi": int(oi),
            "change_in_oi": int(chg_oi),
            "iv": round(iv_pct, 2) if iv_pct else None,
            "volume": int(c["volume"]),
            "greeks": greeks,
        }
        if opt_type == "CE":
            total_ce_oi += oi
            total_ce_vol += float(c["volume"])
        else:
            total_pe_oi += oi
            total_pe_vol += float(c["volume"])

    strikes_sorted = sorted(by_strike.keys())
    pcr_oi = round(total_pe_oi / total_ce_oi, 2) if total_ce_oi > 0 else None
    pcr_vol = round(total_pe_vol / total_ce_vol, 2) if total_ce_vol > 0 else None

    # Max Pain calculation
    max_pain_strike = None
    min_payout = float("inf")
    for test_k in strikes_sorted:
        payout = 0.0
        for s_k, pair in by_strike.items():
            if pair["CE"]:
                payout += max(0.0, test_k - s_k) * pair["CE"]["oi"]
            if pair["PE"]:
                payout += max(0.0, s_k - test_k) * pair["PE"]["oi"]
        if payout < min_payout:
            min_payout = payout
            max_pain_strike = test_k

    # Key OI Walls
    ce_wall = max(
        (s for s in strikes_sorted if by_strike[s]["CE"]),
        key=lambda s: by_strike[s]["CE"]["oi"],
        default=None,
    )
    pe_wall = max(
        (s for s in strikes_sorted if by_strike[s]["PE"]),
        key=lambda s: by_strike[s]["PE"]["oi"],
        default=None,
    )

    # ATM IV & Expected Move
    atm_strike = min(strikes_sorted, key=lambda s: abs(s - spot)) if strikes_sorted else spot
    atm_pair = by_strike.get(atm_strike, {})
    atm_iv = (
        (atm_pair.get("CE") or {}).get("iv")
        or (atm_pair.get("PE") or {}).get("iv")
        or 15.0
    )
    expected_move = round(spot * (atm_iv / 100.0) * math.sqrt(t_years), 2)

    # Directional Options Opportunities based on PCR + OI Walls + Greeks
    opportunities: list[dict[str, Any]] = []
    if pcr_oi is not None and atm_pair:
        bias = "BULLISH" if pcr_oi >= 1.15 else "BEARISH" if pcr_oi <= 0.8 else "NEUTRAL"
        if bias == "BULLISH" and atm_pair.get("CE") and atm_pair["CE"]["ltp"] > 0:
            prem = atm_pair["CE"]["ltp"]
            sl = round(prem * 0.65, 2)
            t1 = round(prem * 1.4, 2)
            t2 = round(prem * 1.85, 2)
            opportunities.append(
                {
                    "underlying": payload["underlying"],
                    "option_type": "CE",
                    "strike": atm_strike,
                    "expiry": expiry,
                    "entry_premium": prem,
                    "target_premiums": [t1, t2],
                    "stop_loss_premium": sl,
                    "max_potential_loss_per_unit": prem,
                    "estimated_margin_note": "Option Buyer: max loss capped at premium paid x lot size (theta decay applies).",
                    "risk_reward": round((t2 - prem) / max(prem - sl, 0.01), 2),
                    "confidence": 64,
                    "reason": f"PCR OI at {pcr_oi} with Put OI support wall at {pe_wall} favors upside CE momentum.",
                }
            )
        elif bias == "BEARISH" and atm_pair.get("PE") and atm_pair["PE"]["ltp"] > 0:
            prem = atm_pair["PE"]["ltp"]
            sl = round(prem * 0.65, 2)
            t1 = round(prem * 1.4, 2)
            t2 = round(prem * 1.85, 2)
            opportunities.append(
                {
                    "underlying": payload["underlying"],
                    "option_type": "PE",
                    "strike": atm_strike,
                    "expiry": expiry,
                    "entry_premium": prem,
                    "target_premiums": [t1, t2],
                    "stop_loss_premium": sl,
                    "max_potential_loss_per_unit": prem,
                    "estimated_margin_note": "Option Buyer: max loss capped at premium paid x lot size (theta decay applies).",
                    "risk_reward": round((t2 - prem) / max(prem - sl, 0.01), 2),
                    "confidence": 64,
                    "reason": f"PCR OI at {pcr_oi} with Call OI resistance wall at {ce_wall} favors downside PE setup.",
                }
            )

    return {
        "status": "CSV_SNAPSHOT",
        "underlying": payload["underlying"],
        "spot_price": spot,
        "expiry": expiry,
        "data_source": row["source_name"],
        "market_timestamp": row["market_timestamp"],
        "pcr_oi": pcr_oi,
        "pcr_volume": pcr_vol,
        "max_pain": max_pain_strike,
        "call_oi_resistance": ce_wall,
        "put_oi_support": pe_wall,
        "atm_strike": atm_strike,
        "atm_iv_pct": atm_iv,
        "expected_1sd_move": expected_move,
        "chain": [by_strike[s] for s in strikes_sorted],
        "opportunities": opportunities,
    }


def build_defined_risk_strategy(
    underlying: str,
    spot: float,
    strategy_type: str,
    dte_days: int = 14,
    iv_pct: float = 15.0,
    lot_size: int = 75,
    strike_step: float | None = None,
) -> dict[str, Any]:
    """Construct defined-risk option spreads using Black-Scholes pricing, showing Max Loss & Max Profit upfront."""
    step = strike_step or (50.0 if spot > 10000 else 100.0 if spot > 2000 else 20.0 if spot > 400 else 10.0)
    atm = round(spot / step) * step
    t_years = max(dte_days, 1) / 365.0
    vol = max(iv_pct, 5.0) / 100.0
    rf = 0.068

    def leg(side: str, opt: str, k: float) -> dict[str, Any]:
        g = black_scholes_greeks(spot, k, t_years, rf, vol, opt)
        return {
            "side": side,  # BUY | SELL
            "option_type": opt,
            "strike": k,
            "premium": g["theoretical_price"],
            "delta": g["delta"] * (1 if side == "BUY" else -1),
            "theta": g["theta"] * (1 if side == "BUY" else -1),
            "vega": g["vega"] * (1 if side == "BUY" else -1),
        }

    stype = strategy_type.upper()
    if stype == "BULL_CALL_SPREAD":
        legs = [leg("BUY", "CE", atm), leg("SELL", "CE", atm + 2 * step)]
        view = "Moderately Bullish"
        rationale = "Defined-risk debit spread capping downside at net premium while reducing theta decay vs naked CE."
    elif stype == "BEAR_PUT_SPREAD":
        legs = [leg("BUY", "PE", atm), leg("SELL", "PE", atm - 2 * step)]
        view = "Moderately Bearish"
        rationale = "Defined-risk debit spread profiting from downward move up to short put strike."
    elif stype == "BULL_PUT_SPREAD":
        legs = [leg("SELL", "PE", atm - step), leg("BUY", "PE", atm - 3 * step)]
        view = "Neutral to Bullish"
        rationale = "Defined-risk credit spread benefiting from time decay (positive Theta) above short strike."
    elif stype == "BEAR_CALL_SPREAD":
        legs = [leg("SELL", "CE", atm + step), leg("BUY", "CE", atm + 3 * step)]
        view = "Neutral to Bearish"
        rationale = "Defined-risk credit spread collecting premium if price stays below short Call strike."
    else:  # IRON_CONDOR
        stype = "IRON_CONDOR"
        legs = [
            leg("BUY", "PE", atm - 4 * step),
            leg("SELL", "PE", atm - 2 * step),
            leg("SELL", "CE", atm + 2 * step),
            leg("BUY", "CE", atm + 4 * step),
        ]
        view = "Range-Bound / Low Volatility"
        rationale = "4-leg defined-risk Iron Condor collecting premium inside expected 1-SD range with strict wing protection."

    # Compute exact payoff curve across [spot * 0.88, spot * 1.12]
    low_px = round(spot * 0.90, 2)
    high_px = round(spot * 1.10, 2)
    grid = [round(low_px + (high_px - low_px) * i / 40.0, 2) for i in range(41)]

    net_debit_per_unit = sum(
        (l["premium"] if l["side"] == "BUY" else -l["premium"]) for l in legs
    )

    payoff_curve = []
    for px in grid:
        exp_val = 0.0
        for l in legs:
            intrinsic = (
                max(0.0, px - l["strike"])
                if l["option_type"] == "CE"
                else max(0.0, l["strike"] - px)
            )
            pnl_unit = (intrinsic - l["premium"]) if l["side"] == "BUY" else (l["premium"] - intrinsic)
            exp_val += pnl_unit
        payoff_curve.append(
            {
                "spot_at_expiry": px,
                "pnl_per_unit": round(exp_val, 2),
                "pnl_per_lot": round(exp_val * lot_size, 2),
            }
        )

    # Evaluate extremes accurately using wide range
    wide_grid = [spot * (0.5 + i * 0.01) for i in range(101)]
    wide_pnls = []
    for px in wide_grid:
        v = 0.0
        for l in legs:
            intr = max(0.0, px - l["strike"]) if l["option_type"] == "CE" else max(0.0, l["strike"] - px)
            v += (intr - l["premium"]) if l["side"] == "BUY" else (l["premium"] - intr)
        wide_pnls.append(v)

    max_profit_unit = round(max(wide_pnls), 2)
    max_loss_unit = round(abs(min(wide_pnls)), 2)
    max_profit_lot = round(max_profit_unit * lot_size, 2)
    max_loss_lot = round(max_loss_unit * lot_size, 2)

    # Breakevens (sign transitions)
    breakevens = []
    for i in range(1, len(payoff_curve)):
        y0 = payoff_curve[i - 1]["pnl_per_unit"]
        y1 = payoff_curve[i]["pnl_per_unit"]
        if (y0 <= 0 <= y1) or (y1 <= 0 <= y0):
            if abs(y1 - y0) > 1e-6:
                x0 = payoff_curve[i - 1]["spot_at_expiry"]
                x1 = payoff_curve[i]["spot_at_expiry"]
                be = x0 + (0 - y0) * (x1 - x0) / (y1 - y0)
                breakevens.append(round(be, 2))

    rr = round(max_profit_unit / max(max_loss_unit, 0.01), 2)
    net_theta_lot = round(sum(l["theta"] for l in legs) * lot_size, 2)
    net_delta = round(sum(l["delta"] for l in legs), 3)
    net_vega_lot = round(sum(l["vega"] for l in legs) * lot_size, 2)

    return {
        "underlying": underlying,
        "spot_price": round(spot, 2),
        "strategy_type": stype,
        "market_view": view,
        "defined_risk": True,
        "dte_days": dte_days,
        "iv_pct": iv_pct,
        "lot_size": lot_size,
        # Upfront risk/reward disclosure before legs
        "risk_summary": {
            "max_loss_per_lot": max_loss_lot,
            "max_profit_per_lot": max_profit_lot,
            "max_loss_per_unit": max_profit_unit if False else max_loss_unit,
            "max_profit_per_unit": max_profit_unit,
            "risk_reward_ratio": rr,
            "net_credit_or_debit": "NET_DEBIT" if net_debit_per_unit > 0 else "NET_CREDIT",
            "net_premium_per_unit": round(abs(net_debit_per_unit), 2),
            "estimated_capital_risk": round(max_loss_lot + abs(net_debit_per_unit) * lot_size * 0.15, 2),
            "breakevens": sorted(set(breakevens)),
        },
        "net_greeks": {
            "delta": net_delta,
            "theta_per_day_lot": net_theta_lot,
            "vega_per_1pct_iv_lot": net_vega_lot,
        },
        "legs": legs,
        "rationale": rationale,
        "pricing_note": "Theoretical Black-Scholes premiums (6.8% risk-free rate); verify live bid-ask spreads & NSE margin before trading.",
        "payoff_curve": payoff_curve,
    }
