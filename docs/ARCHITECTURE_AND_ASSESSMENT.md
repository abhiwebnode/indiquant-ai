# IndiQuant AI — Architecture, Data-Source & Cost Assessment, and Implementation Plan

> [!IMPORTANT]
> **Research & Educational Platform Only — Not SEBI-Registered Investment Advice**
> This system is designed strictly as a research, analytics, and decision-support platform. Automated trade execution is disabled. Any public or commercial distribution of stock/derivatives recommendations in India requires compliance with **SEBI (Research Analysts) Regulations, 2014**, **SEBI (Investment Advisers) Regulations, 2013**, and **NSE/BSE data redistribution licensing**.

---

## 1. System Architecture (Modular & Multi-Market Expandable)

The platform follows a **hexagonal (ports-and-adapters) architecture** so Indian equity/F&O providers can be swapped or supplemented with international markets (US, UK, APAC) without rewriting core analytics or UI code.

```mermaid
flowchart TB
    UI["React + TypeScript Dashboard (12 Modules)"] --> API["FastAPI REST + Web/Polling API"]
    API --> Reg["Market & Universe Registry (NSE/BSE, Extensible to US/Global)"]
    API --> Scanner["Automated Scanner & Scheduler"]
    API --> Monitor["Recommendation Lifecycle Monitor & Alerts"]
    Scanner --> Gate["Data Quality & Freshness Gate"]
    Gate --> TA["Technical Engine (Multi-Timeframe TA)"]
    Gate --> FA["Fundamental Engine (Ratios & Scoring)"]
    Gate --> FO["Futures & Options Engine (OI, Greeks, Spreads)"]
    Gate --> Sent["AI Market Sentiment Engine"]
    TA --> Rec["AI Recommendation & Invalidation Engine"]
    FA --> Rec
    Sent --> Rec
    Rec --> DB[("SQLite / PostgreSQL Store")]
    BT["Historical Backtesting Engine (No Look-Ahead + Indian Tax/Slippage)"] --> DB
    Gate --> Providers["Pluggable Data Provider Ports"]
    Providers --> FreeYF["Free Adapter: yfinance (.NS / .BO / Indices)"]
    Providers --> BhavCSV["Free Adapter: NSE EOD Equity & F&O Bhavcopy / Option Chain CSV"]
    Providers --> PaidSlot["Future Paid Adapters (Disabled Until Approved): Kite / TrueData / NSE Feed"]
```

### Core Architectural Layers
1. **Market Registry (`backend/app/markets/`)**: Encapsulates exchange calendars, market hours (`09:15–15:30 IST`), holiday schedules, ticker normalization (`.NS`, `.BO`, `^NSEI`, `^NSEBANK`), lot sizes, and Indian tax/brokerage rules. Adding `US_NASDAQ` only requires registering a new `MarketDefinition`.
2. **Data Provider Ports & Quality Gate (`backend/app/providers/`)**:
   - Every response carries `DataProvenance`: `source`, `fetched_at`, `market_timestamp`, `delay_minutes`, `quality` (`VALID_EOD`, `DELAYED_INTRADAY`, `STALE`, `INCOMPLETE`, `UNAVAILABLE`), and `missing_fields`.
   - **Zero-Fabrication Rule**: If data is `STALE`, `INCOMPLETE`, or `UNAVAILABLE` (for example, live NSE Option Chain or FII/DII flows when no authorized provider is configured), the engine refuses to generate live BUY/SELL signals and surfaces the exact data gap.
3. **Quantitative & AI Engines (`backend/app/engines/`)**:
   - **Technical Engine**: Multi-timeframe (`5m`, `15m`, `30m`, `1h`, `1d`, `1wk`, `1mo`) calculations for RSI(14), MACD(12,26,9), EMA(9,20,50,200), SMA(20,50,200), VWAP, Bollinger Bands(20,2), ATR(14), ADX(14), Supertrend(10,3), Fibonacci retracements, OBV/Volume Spike, Candlestick patterns, Swing S/R, and Breakout/Breakdown detection.
   - **Fundamental Engine**: Evaluates Revenue Growth, Profit Growth, EPS, P/E, P/B, ROE, ROCE, Debt-to-Equity, Operating/Free Cash Flow, Dividend Yield, Promoter Holding & Pledging (when provider supplies it), and Sector relative valuation. Missing fields lower data completeness rather than silently passing.
   - **AI Recommendation Engine**: Produces separate **Intraday**, **Swing**, **Positional**, and **Long-Term** verdicts (`BUY`, `SELL`, `HOLD`, `AVOID`) with Entry Range, T1/T2/T3, Stop-Loss, Risk/Reward, Expected Holding Period, Confidence Score (`0–100`, explicitly labeled *not a probability guarantee*), Reasoning, and Invalidation Conditions.
   - **Futures & Options Engine**: Spot-vs-Futures basis, Long/Short Buildup & Covering/Unwinding matrix, Black-Scholes-Merton Greeks (`Delta`, `Gamma`, `Theta`, `Vega`), Max Pain, PCR, IV risk, and **Defined-Risk Strategy Analyzer** (Bull Call Spread, Bear Put Spread, Bull Put Spread, Bear Call Spread, Iron Condor) displaying **Max Loss & Max Profit first**.
   - **AI Market Sentiment Engine**: Scores Index Trend, Market Breadth, Volatility (India VIX / ATR regime), Sectoral Performance, and Institutional/Macro inputs with timestamps.
   - **Backtesting Engine**: Bar-by-bar simulation strictly using information available up to bar $t$ (no look-ahead bias), configurable universe (preventing survivorship bias notes), slippage model, and exact Indian equity/intraday/F&O cost deduction (Brokerage, STT, Exchange Txn Charge, SEBI Fee, Stamp Duty, 18% GST).

---

## 2. Data-Source & API Cost Assessment

No paid APIs, SDKs, subscriptions, or paid cloud infrastructure are introduced in this build. Below is the strict boundary between **what works today on free/open resources** and **what requires authorized/paid data**.

| Capability | Free / Existing Source (Used Now) | Cost | Accuracy & Limitations | Paid / Authorized Upgrade Needed For Production |
| :--- | :--- | :--- | :--- | :--- |
| **Daily / Weekly / Monthly OHLCV (NSE/BSE)** | `yfinance` (`.NS`, `.BO`, `^NSEI`, `^NSEBANK`, Sector indices) + Local SQLite cache | **₹0** | Reliable for EOD research, swing/positional/long-term TA, and historical backtesting. Adjusted close supported. Subject to Yahoo rate limits. | NSE Authorized EOD/Historical Vendor or Broker API for guaranteed SLA. |
| **Intraday OHLCV (5m, 15m, 30m, 1h)** | `yfinance` (last 60 days, ~15 min delayed) | **₹0** | **Delayed (~15 min)** and capped at 60 days; unsuitable for live scalping/intraday execution alerts. Engine flags intraday recommendations as `DELAYED_RESEARCH_ONLY` or blocks during market hours if stale. | **Zerodha Kite Connect** (~₹2,000/mo), **Dhan/Upstox/Fyers** (broker account), or **TrueData** (~₹3,000+/mo) for real-time ticks. |
| **Corporate Fundamentals & Ratios** | `yfinance` `info` & financial statements | **₹0** | Covers Market Cap, P/E, P/B, EPS, ROE, D/E, Revenue/Profit growth, Cash Flow, Dividend Yield for most Nifty 500 stocks. **Missing**: Promoter pledging %, audited ROCE nuances, BSE/NSE shareholding pattern history. | **CMOTS / Trendlyne / AceEquity / Screener Enterprise** (₹15,000–₹1,00,000+/yr) for complete promoter pledging, quarterly filings & delivery %. |
| **Delivery Volume %** | NSE Equity Bhavcopy CSV import | **₹0** | Requires daily Bhavcopy CSV upload/import (or automated official NSE archive download where unblocked). Not in Yahoo Finance. | **NSE Bhavcopy / Vendor Feed**. |
| **Futures OI, Basis, Rollover** | NSE F&O Bhavcopy CSV Import / Manual Snapshot | **₹0** | Real EOD OI & futures basis via CSV import; **no live intraday OI** without broker/exchange feed. Live Futures scanner gates to `PROVIDER_REQUIRED` unless a valid snapshot is loaded. | **TrueData / Global Datafeeds / Kite Connect / NSE DotEx**. |
| **Live Options Chain (CE/PE OI, IV, Greeks)** | Black-Scholes Theoretical Calculator + NSE Option Chain JSON/CSV Snapshot Import | **₹0** | Theoretical pricing & defined-risk payoff math run 100% locally with `scipy`. Live NSE Option Chain scraping is unreliable/rate-limited by Akamai; live option recommendations require snapshot import or authorized feed. | **NSE Authorized Derivatives Feed** or **Broker API** (Kite/Dhan/Upstox for personal terminal; Exchange license for multi-user SaaS). |
| **FII / DII Activity & Live News/Announcements** | Manual/CSV entry + Public RSS/Yahoo News | **₹0** | Basic headline sentiment when reachable; NSE FII/DII daily cash/F&O breakdown is EOD only. | **NSE Data Feed / News APIs (StockInsights / Bloomberg / Refinitiv)**. |

### Summary of Estimated Paid Data Costs (For Future Approval Only)
1. **Personal / Single-User Terminal Tier**: ~₹2,000 – ₹5,000/month (e.g., Kite Connect ₹2,000/mo or TrueData Velocity/Real-Time ₹3,000–₹4,500/mo).
2. **Multi-User / Commercial Public Platform Tier**: ₹50,000 – ₹5,00,000+/year for NSE/BSE exchange display & redistribution licenses + per-user exchange fees + commercial fundamental data vendor (CMOTS/AceEquity) + cloud Postgres/Redis hosting.

---

## 3. Feature Readiness Matrix (Free vs. Paid)

- **Works Fully Today (Free Local Data + Real Computation)**:
  - Market Dashboard & Sector Performance (via NSE Index & Nifty 50/Next 50/500 symbols on Yahoo Finance + SQLite cache)
  - Automated Multi-Timeframe Technical Scanner (Daily/Weekly/Monthly + 60d Delayed Intraday)
  - Fundamental Strength Scoring (available ratios + explicit missing-field transparency)
  - Swing, Positional & Long-Term AI Recommendations with full Invalidation & Risk/Reward math
  - Black-Scholes Greeks & Defined-Risk Options Strategy Builder & Payoff Simulator
  - Historical Backtesting Engine with Indian Brokerage/STT/GST/Slippage & Drawdown analytics
  - Recommendation Lifecycle Monitoring (Entry/T1/T2/T3/SL tracking against latest market bars)
  - Watchlist, Portfolio Tracker, Alert Rules & Settings
- **Works via CSV Snapshot Import Today / Requires Paid Feed for Real-Time Automation**:
  - Live Intraday (5m/15m) real-time alerts (free tier is 15-min delayed — clearly badged)
  - Live Futures OI Buildup & Rollover Scanner (supported via EOD F&O Bhavcopy CSV import; blocked for live auto-scan without paid feed)
  - Live Options Chain CE/PE Recommendations (supported via Option Chain CSV/JSON snapshot import; blocked for live auto-scan without paid feed)
  - Delivery % & Promoter Pledging % (marked `UNAVAILABLE` unless imported or paid fundamental provider connected)

---

## 4. SEBI Regulatory & Compliance Checklist (Before Public Deployment)
1. **SEBI (Research Analysts) Regulations, 2014**: Mandatory RA registration, NISM Series XV certification, net-worth/qualification norms, conflict-of-interest disclosures, and record retention before issuing public/paid recommendations.
2. **SEBI (Investment Advisers) Regulations, 2013**: Required if tailoring portfolio allocations to individual risk profiles for a fee.
3. **Exchange Data Redistribution**: NSE/BSE prohibit redistributing scraped or retail-broker API feeds to third-party users without an Exchange Data Vendor agreement.
4. **No Auto-Execution**: Platform operates strictly in **Research & Recommendation** mode.

---

## 5. Phased Implementation Plan

1. **Phase 1 — Market Registry, Data Providers & Scanner**: Modular provider interfaces, `yfinance` + Bhavcopy CSV adapters, SQLite caching, market-hours & freshness gate, automated Nifty universe scanner.
2. **Phase 2 — Technical & Fundamental Engines**: Full TA indicator suite across 7 timeframes, pattern/breakout detection, Fundamental scoring with missing-data penalties.
3. **Phase 3 — AI Recommendation & Lifecycle Engine**: Horizon-specific (Intraday/Swing/Positional/Long-Term) trade plans, invalidation logic, active status tracking (Entry/T1/T2/T3/SL/Expired).
4. **Phase 4 — Futures, Options & Sentiment Engines**: Futures basis/OI matrix, Black-Scholes Greeks, Max Pain, Defined-Risk Options Strategies, AI Market Sentiment module.
5. **Phase 5 — 12-Section Web Dashboard, Watchlist, Portfolio & Alerts**: Professional dark-mode financial terminal UI with interactive charts, payoff curves, and alert configuration.
6. **Phase 6 — Historical Backtesting & Performance Attribution**: Bar-by-bar simulation with Indian tax/slippage model, separated strictly from live recommendation tracking.
7. **Phase 7 — Testing, Data Validation, Security & Deployment Hardening**: Unit/integration tests for indicators, zero-fabrication guards, backtest no-lookahead checks, API key vaulting (`env`/settings UI without secrets in code).
