"""Catalog of pluggable authorized/paid data providers (disabled until explicitly approved)."""

from __future__ import annotations

from typing import Any


PAID_PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "id": "yfinance_free",
        "name": "Yahoo Finance Free (Delayed/EOD)",
        "tier": "FREE_ACTIVE",
        "cost_estimate": "₹0 / month",
        "capabilities": ["Daily/Weekly/Monthly OHLCV", "60d Delayed Intraday", "Basic Fundamentals", "Indices"],
        "limitations": ["~15m delayed intraday", "No live NSE Option Chain OI", "No promoter pledging or delivery %"],
        "requires_approval": False,
        "configured": True,
    },
    {
        "id": "nse_bhavcopy_csv",
        "name": "NSE Bhavcopy & Option Chain CSV Snapshot",
        "tier": "FREE_ACTIVE",
        "cost_estimate": "₹0 / month",
        "capabilities": ["Official EOD Futures OI & Basis", "Option Chain CE/PE Snapshots", "Delivery % (via CSV)"],
        "limitations": ["Manual or scheduled EOD file import; not real-time tick streaming"],
        "requires_approval": False,
        "configured": True,
    },
    {
        "id": "zerodha_kite",
        "name": "Zerodha Kite Connect",
        "tier": "PAID_BROKER_API",
        "cost_estimate": "₹2,000 / month",
        "capabilities": ["Real-time WebSocket ticks", "Live F&O quotes", "Historical 1m/5m/15m candles"],
        "limitations": ["Personal account use; commercial redistribution requires Exchange Vendor License"],
        "requires_approval": True,
        "configured": False,
    },
    {
        "id": "truedata",
        "name": "TrueData Real-Time NSE Feed",
        "tier": "PAID_MARKET_FEED",
        "cost_estimate": "₹3,000 – ₹15,000+ / month",
        "capabilities": ["Real-time Cash + F&O ticks", "Live Option Chain OI & Greeks", "Futures Rollover"],
        "limitations": ["Requires paid subscription & exchange authorization for multi-user display"],
        "requires_approval": True,
        "configured": False,
    },
    {
        "id": "cmots_trendlyne",
        "name": "CMOTS / Trendlyne Fundamental Feed",
        "tier": "PAID_FUNDAMENTALS",
        "cost_estimate": "₹15,000 – ₹1,00,000+ / year",
        "capabilities": ["Audited Quarterly Results", "Promoter Pledging %", "FII/DII Holding History", "Corporate Filings"],
        "limitations": ["Enterprise subscription required"],
        "requires_approval": True,
        "configured": False,
    },
    {
        "id": "nse_dotex",
        "name": "NSE Authorized Data Feed (DotEx)",
        "tier": "EXCHANGE_LICENSED",
        "cost_estimate": "₹50,000 – ₹5,00,000+ / year",
        "capabilities": ["Commercial Redistribution Rights", "Full Market Depth", "Authorized Derivatives Feed"],
        "limitations": ["Mandatory before public or commercial distribution"],
        "requires_approval": True,
        "configured": False,
    },
]
