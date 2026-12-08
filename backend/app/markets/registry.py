"""Expandable multi-market registry with curated Indian NSE/BSE equity, F&O, and sectoral universes."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StockMeta:
    symbol: str
    name: str
    exchange: str  # NSE | BSE
    sector: str
    cap_tier: str  # LARGE_CAP | MID_CAP | SMALL_CAP
    indices: tuple[str, ...]
    fo_eligible: bool = False
    lot_size: int = 1
    bse_symbol: str | None = None


@dataclass(frozen=True)
class IndexMeta:
    symbol: str
    name: str
    category: str  # BENCHMARK | SECTORAL | VOLATILITY
    fo_eligible: bool = False
    lot_size: int = 0


@dataclass(frozen=True)
class MarketDefinition:
    market_id: str
    name: str
    currency: str
    currency_symbol: str
    timezone: str
    open_time: str
    close_time: str
    default_suffix: str


MARKETS: dict[str, MarketDefinition] = {
    "INDIA_NSE": MarketDefinition(
        market_id="INDIA_NSE",
        name="India (NSE / BSE)",
        currency="INR",
        currency_symbol="₹",
        timezone="Asia/Kolkata",
        open_time="09:15",
        close_time="15:30",
        default_suffix=".NS",
    ),
    # Expandable architecture slot for future international markets:
    "US_EQUITIES": MarketDefinition(
        market_id="US_EQUITIES",
        name="United States (NASDAQ / NYSE) [Expansion Slot]",
        currency="USD",
        currency_symbol="$",
        timezone="America/New_York",
        open_time="09:30",
        close_time="16:00",
        default_suffix="",
    ),
}

INDIAN_INDICES: list[IndexMeta] = [
    IndexMeta("^NSEI", "Nifty 50", "BENCHMARK", fo_eligible=True, lot_size=75),
    IndexMeta("^NSEBANK", "Nifty Bank", "BENCHMARK", fo_eligible=True, lot_size=30),
    IndexMeta("^CNXFIN", "Nifty Financial Services", "SECTORAL", fo_eligible=True, lot_size=65),
    IndexMeta("^CNXIT", "Nifty IT", "SECTORAL", fo_eligible=False, lot_size=0),
    IndexMeta("^CNXAUTO", "Nifty Auto", "SECTORAL", fo_eligible=False, lot_size=0),
    IndexMeta("^CNXPHARMA", "Nifty Pharma", "SECTORAL", fo_eligible=False, lot_size=0),
    IndexMeta("^CNXFMCG", "Nifty FMCG", "SECTORAL", fo_eligible=False, lot_size=0),
    IndexMeta("^CNXMETAL", "Nifty Metal", "SECTORAL", fo_eligible=False, lot_size=0),
    IndexMeta("^CNXENERGY", "Nifty Energy", "SECTORAL", fo_eligible=False, lot_size=0),
    IndexMeta("^CNXREALTY", "Nifty Realty", "SECTORAL", fo_eligible=False, lot_size=0),
    IndexMeta("^INDIAVIX", "India VIX", "VOLATILITY", fo_eligible=False, lot_size=0),
]

# Curated core universe spanning Nifty 50, Nifty Next 50, Midcap, Smallcap & F&O stocks.
# Users can also add any valid .NS or .BO ticker dynamically via search/scan.
INDIAN_STOCK_UNIVERSE: list[StockMeta] = [
    # Nifty 50 Heavyweights & Sector Leaders
    StockMeta("RELIANCE.NS", "Reliance Industries", "NSE", "Energy", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 250, "RELIANCE.BO"),
    StockMeta("TCS.NS", "Tata Consultancy Services", "NSE", "IT", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 175, "TCS.BO"),
    StockMeta("HDFCBANK.NS", "HDFC Bank", "NSE", "Banking", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 550, "HDFCBANK.BO"),
    StockMeta("ICICIBANK.NS", "ICICI Bank", "NSE", "Banking", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 700, "ICICIBANK.BO"),
    StockMeta("INFY.NS", "Infosys", "NSE", "IT", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 400, "INFY.BO"),
    StockMeta("SBIN.NS", "State Bank of India", "NSE", "Banking", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 750, "SBIN.BO"),
    StockMeta("BHARTIARTL.NS", "Bharti Airtel", "NSE", "Telecom", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 475, "BHARTIARTL.BO"),
    StockMeta("ITC.NS", "ITC Ltd", "NSE", "FMCG", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 1600, "ITC.BO"),
    StockMeta("LT.NS", "Larsen & Toubro", "NSE", "Infrastructure", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 150, "LT.BO"),
    StockMeta("HINDUNILVR.NS", "Hindustan Unilever", "NSE", "FMCG", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 300, "HINDUNILVR.BO"),
    StockMeta("AXISBANK.NS", "Axis Bank", "NSE", "Banking", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 625, "AXISBANK.BO"),
    StockMeta("KOTAKBANK.NS", "Kotak Mahindra Bank", "NSE", "Banking", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 400, "KOTAKBANK.BO"),
    StockMeta("SUNPHARMA.NS", "Sun Pharmaceutical", "NSE", "Pharma", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 350, "SUNPHARMA.BO"),
    StockMeta("MARUTI.NS", "Maruti Suzuki India", "NSE", "Auto", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 50, "MARUTI.BO"),
    StockMeta("TATAMOTORS.NS", "Tata Motors", "NSE", "Auto", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 550, "TATAMOTORS.BO"),
    StockMeta("M&M.NS", "Mahindra & Mahindra", "NSE", "Auto", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 175, "M&M.BO"),
    StockMeta("TATASTEEL.NS", "Tata Steel", "NSE", "Metals", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 5500, "TATASTEEL.BO"),
    StockMeta("JSWSTEEL.NS", "JSW Steel", "NSE", "Metals", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 675, "JSWSTEEL.BO"),
    StockMeta("NTPC.NS", "NTPC Ltd", "NSE", "Power", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 1500, "NTPC.BO"),
    StockMeta("POWERGRID.NS", "Power Grid Corp", "NSE", "Power", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 1800, "POWERGRID.BO"),
    StockMeta("BAJFINANCE.NS", "Bajaj Finance", "NSE", "Financials", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 125, "BAJFINANCE.BO"),
    StockMeta("HCLTECH.NS", "HCL Technologies", "NSE", "IT", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 350, "HCLTECH.BO"),
    StockMeta("WIPRO.NS", "Wipro Ltd", "NSE", "IT", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 1500, "WIPRO.BO"),
    StockMeta("TITAN.NS", "Titan Company", "NSE", "Consumer", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 175, "TITAN.BO"),
    StockMeta("ASIANPAINT.NS", "Asian Paints", "NSE", "Consumer", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 200, "ASIANPAINT.BO"),
    StockMeta("COALINDIA.NS", "Coal India", "NSE", "Energy", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 1050, "COALINDIA.BO"),
    StockMeta("ONGC.NS", "ONGC", "NSE", "Energy", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 1925, "ONGC.BO"),
    StockMeta("DRREDDY.NS", "Dr. Reddy's Labs", "NSE", "Pharma", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 625, "DRREDDY.BO"),
    StockMeta("CIPLA.NS", "Cipla Ltd", "NSE", "Pharma", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 325, "CIPLA.BO"),
    StockMeta("BEL.NS", "Bharat Electronics", "NSE", "Defence", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 1425, "BEL.BO"),
    StockMeta("TRENT.NS", "Trent Ltd", "NSE", "Retail", "LARGE_CAP", ("NIFTY50", "NIFTY500"), True, 100, "TRENT.BO"),

    # Nifty Next 50 & Mid-Cap F&O Leaders
    StockMeta("HAL.NS", "Hindustan Aeronautics", "NSE", "Defence", "LARGE_CAP", ("NIFTY_NEXT50", "NIFTY500"), True, 150, "HAL.BO"),
    StockMeta("DLF.NS", "DLF Ltd", "NSE", "Realty", "LARGE_CAP", ("NIFTY_NEXT50", "NIFTY500"), True, 825, "DLF.BO"),
    StockMeta("BANKBARODA.NS", "Bank of Baroda", "NSE", "Banking", "LARGE_CAP", ("NIFTY_NEXT50", "NIFTY500"), True, 2925, "BANKBARODA.BO"),
    StockMeta("ZOMATO.NS", "Eternal (Zomato)", "NSE", "Consumer Tech", "LARGE_CAP", ("NIFTY_NEXT50", "NIFTY500"), True, 2000, "ZOMATO.BO"),
    StockMeta("INDIGO.NS", "InterGlobe Aviation", "NSE", "Aviation", "LARGE_CAP", ("NIFTY_NEXT50", "NIFTY500"), True, 150, "INDIGO.BO"),
    StockMeta("PERSISTENT.NS", "Persistent Systems", "NSE", "IT", "MID_CAP", ("NIFTY500",), True, 100, "PERSISTENT.BO"),
    StockMeta("COFORGE.NS", "Coforge Ltd", "NSE", "IT", "MID_CAP", ("NIFTY500",), True, 150, "COFORGE.BO"),
    StockMeta("POLYCAB.NS", "Polycab India", "NSE", "Industrials", "MID_CAP", ("NIFTY500",), True, 125, "POLYCAB.BO"),
    StockMeta("DIXON.NS", "Dixon Technologies", "NSE", "Electronics", "MID_CAP", ("NIFTY500",), True, 50, "DIXON.BO"),
    StockMeta("KPITTECH.NS", "KPIT Technologies", "NSE", "IT", "MID_CAP", ("NIFTY500",), True, 400, "KPITTECH.BO"),
    StockMeta("BHEL.NS", "Bharat Heavy Electricals", "NSE", "Industrials", "MID_CAP", ("NIFTY500",), True, 2625, "BHEL.BO"),
    StockMeta("IRCTC.NS", "IRCTC Ltd", "NSE", "Travel Tech", "MID_CAP", ("NIFTY500",), True, 875, "IRCTC.BO"),

    # Small-Cap High-Growth / High-Beta Watchlist
    StockMeta("CDSL.NS", "CDSL India", "NSE", "Financials", "MID_CAP", ("NIFTY500",), True, 350, "CDSL.BO"),
    StockMeta("MCX.NS", "Multi Commodity Exchange", "NSE", "Financials", "MID_CAP", ("NIFTY500",), True, 125, "MCX.BO"),
    StockMeta("AFFLE.NS", "Affle India", "NSE", "Consumer Tech", "SMALL_CAP", ("NIFTY500",), False, 1, "AFFLE.BO"),
    StockMeta("KPIL.NS", "Kalpataru Projects", "NSE", "Infrastructure", "SMALL_CAP", ("NIFTY500",), False, 1, "KPIL.BO"),
    StockMeta("TANLA.NS", "Tanla Platforms", "NSE", "IT", "SMALL_CAP", ("NIFTY500",), False, 1, "TANLA.BO"),
    StockMeta("TEJASNET.NS", "Tejas Networks", "NSE", "Telecom", "SMALL_CAP", ("NIFTY500",), False, 1, "TEJASNET.BO"),
]

STOCK_MAP: dict[str, StockMeta] = {s.symbol: s for s in INDIAN_STOCK_UNIVERSE}


def normalize_indian_symbol(raw: str, default_exchange: str = "NSE") -> str:
    s = raw.strip().upper()
    if s.startswith("^") or s.endswith(".NS") or s.endswith(".BO"):
        return s
    suffix = ".BO" if default_exchange.upper() == "BSE" else ".NS"
    return f"{s}{suffix}"


def get_stock_meta(symbol: str) -> StockMeta:
    norm = normalize_indian_symbol(symbol)
    if norm in STOCK_MAP:
        return STOCK_MAP[norm]
    exchange = "BSE" if norm.endswith(".BO") else "NSE"
    clean_name = norm.replace(".NS", "").replace(".BO", "")
    return StockMeta(
        symbol=norm,
        name=clean_name,
        exchange=exchange,
        sector="Unknown",
        cap_tier="CUSTOM",
        indices=("CUSTOM",),
        fo_eligible=False,
        lot_size=1,
    )


# ---- Index membership (dropdown in the Scanner) ----
# backend/app/markets/indices.json is refreshed weekly from NSE's official constituent files
# (scripts/sync_indices.py, GitHub Actions). Without it, only indices tagged on the built-in list exist.
import json as _json
from pathlib import Path as _Path

INDEX_LABELS = {
    "NIFTY50": "Nifty 50",
    "NIFTYNEXT50": "Nifty Next 50",
    "NIFTY100": "Nifty 100",
    "NIFTY200": "Nifty 200",
    "NIFTYMIDCAP100": "Nifty Midcap 100",
    "NIFTYSMALLCAP100": "Nifty Smallcap 100",
    "NIFTYBANK": "Nifty Bank",
    "NIFTYIT": "Nifty IT",
    "NIFTYAUTO": "Nifty Auto",
    "NIFTYPHARMA": "Nifty Pharma",
    "NIFTYFMCG": "Nifty FMCG",
    "NIFTYMETAL": "Nifty Metal",
    "NIFTYENERGY": "Nifty Energy",
    "NIFTYREALTY": "Nifty Realty",
    "NIFTY500": "Nifty 500 (built-in list)",
}


def index_members() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    f = _Path(__file__).with_name("indices.json")
    if f.exists():
        try:
            for k, syms in _json.loads(f.read_text()).items():
                out[k] = [normalize_indian_symbol(x) for x in syms]
        except Exception:
            pass
    for st in INDIAN_STOCK_UNIVERSE:  # fallback / built-in tags
        for tag in st.indices:
            if tag not in out:
                out.setdefault("_builtin_" + tag, []).append(st.symbol)
    for k in [k for k in out if k.startswith("_builtin_")]:
        out[k[9:]] = out.pop(k)
    return out
