"""Fundamental Analysis & Valuation Scoring Engine."""

from __future__ import annotations

from typing import Any

# Indicative Indian sector median P/E & P/B benchmarks for relative valuation
SECTOR_BENCHMARKS: dict[str, dict[str, float]] = {
    "IT": {"pe": 28.0, "pb": 7.0},
    "Banking": {"pe": 15.0, "pb": 2.2},
    "Financials": {"pe": 22.0, "pb": 3.5},
    "FMCG": {"pe": 45.0, "pb": 11.0},
    "Pharma": {"pe": 32.0, "pb": 4.8},
    "Auto": {"pe": 25.0, "pb": 4.5},
    "Energy": {"pe": 15.0, "pb": 2.0},
    "Power": {"pe": 22.0, "pb": 2.8},
    "Metals": {"pe": 14.0, "pb": 1.8},
    "Telecom": {"pe": 40.0, "pb": 5.5},
    "Infrastructure": {"pe": 28.0, "pb": 4.0},
    "Defence": {"pe": 38.0, "pb": 7.5},
    "Consumer": {"pe": 42.0, "pb": 8.0},
    "Realty": {"pe": 35.0, "pb": 4.5},
}


def analyze_fundamentals(metrics: dict[str, Any], sector: str = "Unknown") -> dict[str, Any]:
    """Score company fundamentals (0-100), valuation status, and red flags without fabricating missing fields."""
    if not metrics:
        return {
            "fundamental_score": None,
            "valuation_status": "DATA_UNAVAILABLE",
            "financial_health": "UNKNOWN",
            "completeness_pct": 0,
            "strengths": [],
            "red_flags": ["Fundamental data unavailable from provider."],
            "metrics": {},
        }

    bench = SECTOR_BENCHMARKS.get(sector, {"pe": 25.0, "pb": 4.0})
    tracked = [
        "pe_ratio",
        "pb_ratio",
        "eps",
        "roe_pct",
        "roce_pct",
        "debt_to_equity",
        "revenue_growth_pct",
        "profit_growth_pct",
        "operating_cash_flow",
    ]
    available = [k for k in tracked if metrics.get(k) is not None]
    completeness_pct = round(len(available) / len(tracked) * 100)

    score = 50.0
    strengths: list[str] = []
    red_flags: list[str] = []

    roe = metrics.get("roe_pct")
    if roe is not None:
        if roe >= 18:
            score += 12
            strengths.append(f"Strong ROE of {roe}% (>= 18%)")
        elif roe >= 12:
            score += 5
        elif roe < 8:
            score -= 10
            red_flags.append(f"Low ROE of {roe}% (< 8%)")

    roce = metrics.get("roce_pct")
    if roce is not None:
        if roce >= 16:
            score += 8
            strengths.append(f"Healthy estimated ROCE of {roce}%")
        elif roce < 9:
            score -= 6
            red_flags.append(f"Sub-par capital efficiency (ROCE {roce}%)")

    de = metrics.get("debt_to_equity")
    if de is not None and sector not in {"Banking", "Financials"}:
        if de <= 0.4:
            score += 10
            strengths.append(f"Conservative leverage (D/E {de}x)")
        elif de > 1.5:
            score -= 14
            red_flags.append(f"Elevated Debt-to-Equity ratio ({de}x)")

    rev_g = metrics.get("revenue_growth_pct")
    if rev_g is not None:
        if rev_g >= 15:
            score += 9
            strengths.append(f"Strong revenue growth ({rev_g}% YoY)")
        elif rev_g < 0:
            score -= 10
            red_flags.append(f"Contracting revenue ({rev_g}% YoY)")

    prof_g = metrics.get("profit_growth_pct")
    if prof_g is not None:
        if prof_g >= 15:
            score += 9
            strengths.append(f"Strong earnings growth ({prof_g}% YoY)")
        elif prof_g < -10:
            score -= 12
            red_flags.append(f"Sharp earnings contraction ({prof_g}% YoY)")

    ocf = metrics.get("operating_cash_flow")
    if ocf is not None:
        if ocf > 0:
            score += 6
            strengths.append("Positive operating cash flow")
        else:
            score -= 12
            red_flags.append("Negative operating cash flow")

    pe = metrics.get("pe_ratio")
    pb = metrics.get("pb_ratio")
    valuation_status = "FAIR"
    if pe is not None:
        pe_ratio_vs_sector = pe / bench["pe"]
        if pe <= 0:
            score -= 15
            valuation_status = "LOSS_MAKING"
            red_flags.append("Negative trailing earnings (P/E <= 0)")
        elif pe_ratio_vs_sector < 0.85:
            score += 6
            valuation_status = "ATTRACTIVE"
            strengths.append(f"P/E ({pe}x) at discount to {sector} benchmark (~{bench['pe']}x)")
        elif pe_ratio_vs_sector > 1.5:
            score -= 8
            valuation_status = "OVERVALUED"
            red_flags.append(f"Stretched P/E ({pe}x) vs {sector} benchmark (~{bench['pe']}x)")
        elif pe_ratio_vs_sector > 1.2:
            valuation_status = "EXPENSIVE"

    if metrics.get("promoter_pledging_pct") is None:
        red_flags.append("Promoter pledging % unavailable in free feed (verify BSE/NSE shareholding)")

    score = max(0, min(100, round(score)))
    health = "STRONG" if score >= 70 else "MODERATE" if score >= 45 else "WEAK"

    return {
        "fundamental_score": score,
        "valuation_status": valuation_status,
        "financial_health": health,
        "sector_benchmark": bench,
        "completeness_pct": completeness_pct,
        "strengths": strengths,
        "red_flags": red_flags,
        "metrics": metrics,
    }
