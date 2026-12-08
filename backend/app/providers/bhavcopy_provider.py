"""Zero-cost CSV/JSON snapshot importers for NSE Equity Bhavcopy, F&O Bhavcopy, and Option Chains."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from ..db import get_conn, utc_now_iso


def ingest_futures_csv(csv_text: str, source_name: str = "NSE F&O Bhavcopy CSV") -> dict[str, Any]:
    """Parse NSE F&O Bhavcopy-style CSV rows into structured futures snapshots."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    grouped: dict[str, list[dict[str, Any]]] = {}
    count = 0
    for row in reader:
        norm = {k.strip().upper(): (v.strip() if v else "") for k, v in row.items() if k}
        inst = norm.get("INSTRUMENT") or norm.get("FININSTRMTP") or "FUTSTK"
        if "FUT" not in inst and norm.get("OPTION_TYP", "XX") not in ("XX", ""):
            continue
        symbol = norm.get("SYMBOL") or norm.get("TCKRSYMB") or ""
        if not symbol:
            continue
        expiry = norm.get("EXPIRY_DT") or norm.get("XPRYDT") or ""
        close = _to_float(norm.get("CLOSE") or norm.get("CLSPRIC") or norm.get("SETTLE_PR"))
        spot = _to_float(norm.get("SPOT") or norm.get("UNDRLYGPRIC"))
        oi = _to_float(norm.get("OPEN_INT") or norm.get("OPNINTRST"))
        chg_oi = _to_float(norm.get("CHG_IN_OI") or norm.get("CHNGINOPNINTRST"))
        volume = _to_float(norm.get("CONTRACTS") or norm.get("TTLTTRADGVOL") or norm.get("VOLUME"))
        prev_close = _to_float(norm.get("PREV_CLS") or norm.get("PRVSCLSGPRIC"))
        if close is None:
            continue
        record = {
            "symbol": symbol,
            "instrument": inst,
            "expiry": expiry,
            "futures_price": close,
            "prev_futures_price": prev_close,
            "spot_price": spot,
            "open_interest": oi or 0.0,
            "change_in_oi": chg_oi or 0.0,
            "volume": volume or 0.0,
        }
        grouped.setdefault(symbol, []).append(record)
        count += 1

    now = utc_now_iso()
    with get_conn() as conn:
        for sym, items in grouped.items():
            conn.execute(
                """
                INSERT INTO fo_snapshots
                (snapshot_type, underlying, expiry, source_name, market_timestamp, uploaded_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                ("FUTURES_BHAVCOPY", sym, items[0].get("expiry", ""), source_name, now, now, json.dumps(items)),
            )
    return {"imported_rows": count, "underlyings": len(grouped), "source": source_name}


def ingest_option_chain_csv(
    csv_text: str,
    underlying: str,
    spot_price: float,
    expiry: str,
    source_name: str = "Option Chain CSV Snapshot",
) -> dict[str, Any]:
    """Parse CE/PE option chain CSV snapshot (Strike, OptionType, LTP, OI, ChgOI, IV, Volume)."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    strikes: list[dict[str, Any]] = []
    for row in reader:
        norm = {k.strip().upper(): (v.strip() if v else "") for k, v in row.items() if k}
        strike = _to_float(norm.get("STRIKE") or norm.get("STRIKE_PR") or norm.get("STRKPRIC"))
        opt_type = (norm.get("TYPE") or norm.get("OPTION_TYP") or norm.get("OPTNTP") or "").upper()
        if strike is None or opt_type not in {"CE", "PE"}:
            continue
        strikes.append(
            {
                "strike": strike,
                "option_type": opt_type,
                "ltp": _to_float(norm.get("LTP") or norm.get("CLOSE") or norm.get("PREMIUM")) or 0.0,
                "oi": _to_float(norm.get("OI") or norm.get("OPEN_INT") or norm.get("OPNINTRST")) or 0.0,
                "change_in_oi": _to_float(norm.get("CHG_OI") or norm.get("CHG_IN_OI") or norm.get("CHNGINOPNINTRST")) or 0.0,
                "iv": _to_float(norm.get("IV") or norm.get("IMPLIED_VOL")) or 0.0,
                "volume": _to_float(norm.get("VOLUME") or norm.get("CONTRACTS")) or 0.0,
            }
        )

    now = utc_now_iso()
    payload = {
        "underlying": underlying.upper(),
        "spot_price": spot_price,
        "expiry": expiry,
        "rows": strikes,
    }
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO fo_snapshots
            (snapshot_type, underlying, expiry, source_name, market_timestamp, uploaded_at, payload_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("OPTION_CHAIN", underlying.upper(), expiry, source_name, now, now, json.dumps(payload)),
        )
    return {"imported_contracts": len(strikes), "underlying": underlying.upper(), "expiry": expiry}


def save_option_chain_snapshot(payload: dict[str, Any], source_name: str) -> int:
    """Store an already-parsed option chain (same shape the CSV importer writes)."""
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO fo_snapshots
            (snapshot_type, underlying, expiry, source_name, market_timestamp, uploaded_at, payload_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("OPTION_CHAIN", payload["underlying"], payload["expiry"], source_name, now, now, json.dumps(payload)),
        )
    return len(payload["rows"])


def _to_float(val: str | None) -> float | None:
    if val is None or val == "" or val == "-":
        return None
    try:
        return float(val.replace(",", ""))
    except ValueError:
        return None
