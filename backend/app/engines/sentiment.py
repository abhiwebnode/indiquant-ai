"""AI Market Sentiment Engine combining index trend, breadth, volatility, sector rotation, and news."""

from __future__ import annotations

from typing import Any

from ..db import utc_now_iso
from ..markets.registry import INDIAN_INDICES
from ..providers.yfinance_provider import YFinanceFreeProvider
from .technical import analyze_technicals

POSITIVE_KEYWORDS = {
    "rally", "surge", "gain", "beats", "profit", "upgrade", "growth", "record",
    "bullish", "expansion", "strong", "dividend", "order win", "outperform",
}
NEGATIVE_KEYWORDS = {
    "fall", "drop", "slump", "loss", "miss", "downgrade", "cut", "bearish",
    "probe", "penalty", "weak", "inflation", "default", "selloff", "decline",
}


def score_headlines(headlines: list[dict[str, Any]]) -> dict[str, Any]:
    if not headlines:
        return {"score": 50.0, "label": "NEUTRAL", "analyzed_count": 0, "highlights": []}

    pos = 0
    neg = 0
    for h in headlines:
        title = h.get("title", "").lower()
        if any(w in title for w in POSITIVE_KEYWORDS):
            pos += 1
        if any(w in title for w in NEGATIVE_KEYWORDS):
            neg += 1

    total = len(headlines)
    net = (pos - neg) / max(total, 1)
    score = max(15.0, min(85.0, 50.0 + net * 35.0))
    label = "BULLISH" if score >= 58 else "BEARISH" if score <= 42 else "NEUTRAL"
    return {
        "score": round(score, 1),
        "label": label,
        "analyzed_count": total,
        "positive_hits": pos,
        "negative_hits": neg,
        "highlights": headlines[:5],
    }


def compute_market_sentiment(
    provider: YFinanceFreeProvider,
    scan_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute overall Indian market sentiment (BULLISH / BEARISH / NEUTRAL) with evidence & timestamps."""
    now = utc_now_iso()
    evidence: list[str] = []
    sectors: list[dict[str, Any]] = []
    index_cards: list[dict[str, Any]] = []

    nifty_res = provider.fetch_ohlcv("^NSEI", "1d")
    nifty_tech = analyze_technicals(nifty_res.df) if not nifty_res.df.empty else {"valid": False}
    nifty_score = float(nifty_tech.get("technical_score", 50.0)) if nifty_tech.get("valid") else 50.0

    if nifty_tech.get("valid"):
        evidence.append(
            f"Nifty 50 at {nifty_tech['last_close']:,.2f} ({nifty_tech['change_pct']:+.2f}%) — Technical score {nifty_score:.0f}/100 ({nifty_tech['trend']})."
        )

    # India VIX
    vix_res = provider.fetch_ohlcv("^INDIAVIX", "1d")
    vix_val = float(vix_res.df["Close"].iloc[-1]) if not vix_res.df.empty else None
    vix_score = 50.0
    if vix_val is not None:
        if vix_val < 13.5:
            vix_score = 68.0
            evidence.append(f"India VIX low at {vix_val:.2f} (calm risk-on volatility regime).")
        elif vix_val <= 18.0:
            vix_score = 54.0
            evidence.append(f"India VIX moderate at {vix_val:.2f}.")
        else:
            vix_score = 32.0
            evidence.append(f"India VIX elevated at {vix_val:.2f} (caution / hedging demand).")

    # Benchmark & Sectoral Indices performance
    for idx in INDIAN_INDICES:
        if idx.symbol == "^INDIAVIX":
            continue
        res = provider.fetch_ohlcv(idx.symbol, "1d")
        if res.df.empty or len(res.df) < 2:
            continue
        last_c = float(res.df["Close"].iloc[-1])
        prev_c = float(res.df["Close"].iloc[-2])
        chg_1d = (last_c / prev_c - 1.0) * 100.0
        chg_5d = (
            (last_c / float(res.df["Close"].iloc[-6]) - 1.0) * 100.0
            if len(res.df) >= 6
            else chg_1d
        )
        card = {
            "symbol": idx.symbol,
            "name": idx.name,
            "category": idx.category,
            "close": round(last_c, 2),
            "change_1d_pct": round(chg_1d, 2),
            "change_5d_pct": round(chg_5d, 2),
            "market_timestamp": res.provenance.market_timestamp,
            "data_quality": res.provenance.quality.value,
        }
        if idx.category == "BENCHMARK":
            index_cards.append(card)
        else:
            sectors.append(card)

    if vix_val is not None:
        index_cards.append(
            {
                "symbol": "^INDIAVIX",
                "name": "India VIX",
                "category": "VOLATILITY",
                "close": round(vix_val, 2),
                "change_1d_pct": round(
                    (float(vix_res.df["Close"].iloc[-1]) / float(vix_res.df["Close"].iloc[-2]) - 1.0) * 100.0,
                    2,
                )
                if len(vix_res.df) >= 2
                else 0.0,
                "change_5d_pct": 0.0,
                "market_timestamp": vix_res.provenance.market_timestamp,
                "data_quality": vix_res.provenance.quality.value,
            }
        )

    # Sector breadth
    pos_sectors = sum(1 for s in sectors if s["change_5d_pct"] > 0)
    sector_score = (pos_sectors / max(len(sectors), 1)) * 100.0 if sectors else 50.0
    if sectors:
        best_sec = max(sectors, key=lambda x: x["change_5d_pct"])
        worst_sec = min(sectors, key=lambda x: x["change_5d_pct"])
        evidence.append(
            f"Sector breadth: {pos_sectors}/{len(sectors)} sectors positive over 5 sessions. Leader: {best_sec['name']} ({best_sec['change_5d_pct']:+.2f}%), Laggard: {worst_sec['name']} ({worst_sec['change_5d_pct']:+.2f}%)."
        )

    # Universe breadth from recent scan rows if available
    breadth_score = 50.0
    if scan_rows:
        buys = sum(1 for r in scan_rows if r.get("action") == "BUY")
        sells = sum(1 for r in scan_rows if r.get("action") == "SELL")
        total = max(len(scan_rows), 1)
        breadth_score = max(15.0, min(85.0, 50.0 + ((buys - sells) / total) * 60.0))
        evidence.append(f"Scanner breadth: {buys} BUY setups vs {sells} SELL setups across {len(scan_rows)} scanned stocks.")

    # Headlines for Nifty / Reliance / HDFC Bank
    news = provider.fetch_news("^NSEI") + provider.fetch_news("RELIANCE.NS")[:4]
    news_sentiment = score_headlines(news)
    if news_sentiment["analyzed_count"] > 0:
        evidence.append(
            f"Headline sentiment: {news_sentiment['label']} across {news_sentiment['analyzed_count']} recent market headlines."
        )
    evidence.append(
        "FII/DII institutional net flow: Not connected to automated NSE institutional feed (free tier)."
    )

    composite = (
        nifty_score * 0.40
        + sector_score * 0.20
        + vix_score * 0.15
        + breadth_score * 0.15
        + news_sentiment["score"] * 0.10
    )
    overall = "BULLISH" if composite >= 58 else "BEARISH" if composite <= 42 else "NEUTRAL"

    return {
        "sentiment": overall,
        "score": round(composite, 1),
        "timestamp": now,
        "market_timestamp": nifty_res.provenance.market_timestamp,
        "data_source": provider.name,
        "evidence": evidence,
        "indices": index_cards,
        "sectors": sorted(sectors, key=lambda x: x["change_5d_pct"], reverse=True),
        "news_sentiment": news_sentiment,
    }
