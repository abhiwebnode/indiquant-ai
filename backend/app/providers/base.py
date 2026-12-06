"""Data provider protocols, provenance models, and strict data-quality validation gates."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any
import pandas as pd

from ..config import IST


class DataQualityStatus(str, Enum):
    VALID_LIVE = "VALID_LIVE"
    DELAYED_INTRADAY = "DELAYED_INTRADAY"
    VALID_EOD = "VALID_EOD"
    CSV_SNAPSHOT = "CSV_SNAPSHOT"
    STALE = "STALE"
    INCOMPLETE = "INCOMPLETE"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass
class DataProvenance:
    source: str
    fetched_at: str
    market_timestamp: str | None
    delay_minutes: int
    quality: DataQualityStatus
    missing_fields: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "fetched_at": self.fetched_at,
            "market_timestamp": self.market_timestamp,
            "delay_minutes": self.delay_minutes,
            "quality": self.quality.value,
            "missing_fields": self.missing_fields,
            "notes": self.notes,
        }


@dataclass
class OHLCVResult:
    symbol: str
    timeframe: str
    df: pd.DataFrame
    provenance: DataProvenance


@dataclass
class FundamentalResult:
    symbol: str
    metrics: dict[str, Any]
    provenance: DataProvenance


def validate_ohlcv_df(
    df: pd.DataFrame,
    timeframe: str,
    source: str,
    fetched_at: str,
    delay_minutes: int,
    min_bars: int = 30,
) -> DataProvenance:
    """Validate OHLCV dataframe completeness and trading-calendar freshness."""
    if df is None or df.empty:
        return DataProvenance(
            source=source,
            fetched_at=fetched_at,
            market_timestamp=None,
            delay_minutes=delay_minutes,
            quality=DataQualityStatus.UNAVAILABLE,
            missing_fields=["ohlcv_bars"],
            notes="No price bars returned by provider.",
        )

    required_cols = {"Open", "High", "Low", "Close", "Volume"}
    missing_cols = sorted(list(required_cols - set(df.columns)))
    if missing_cols:
        return DataProvenance(
            source=source,
            fetched_at=fetched_at,
            market_timestamp=None,
            delay_minutes=delay_minutes,
            quality=DataQualityStatus.INCOMPLETE,
            missing_fields=missing_cols,
            notes="Missing required OHLCV columns.",
        )

    last_ts = pd.Timestamp(df.index[-1])
    if last_ts.tzinfo is None:
        last_ts = last_ts.tz_localize(IST)
    else:
        last_ts = last_ts.tz_convert(IST)

    now_ist = datetime.now(IST)
    age = now_ist - last_ts.to_pydatetime()

    if len(df) < min_bars or df["Close"].isna().all() or (df["Close"].iloc[-1] <= 0):
        return DataProvenance(
            source=source,
            fetched_at=fetched_at,
            market_timestamp=last_ts.isoformat(),
            delay_minutes=delay_minutes,
            quality=DataQualityStatus.INCOMPLETE,
            missing_fields=["sufficient_bars"] if len(df) < min_bars else ["valid_close"],
            notes=f"Insufficient or invalid bars ({len(df)} bars available, need >= {min_bars}).",
        )

    is_intraday = timeframe in {"5m", "15m", "30m", "1h"}
    # Allow up to 4 days gap for weekends/market holidays before flagging STALE
    max_eod_age = timedelta(days=5)
    max_intraday_age = timedelta(days=4)

    if is_intraday:
        if age > max_intraday_age:
            quality = DataQualityStatus.STALE
            notes = "Intraday series older than recent trading sessions."
        elif delay_minutes > 0:
            quality = DataQualityStatus.DELAYED_INTRADAY
            notes = f"Free feed intraday data (~{delay_minutes}m delayed). Not suitable for real-time execution."
        else:
            quality = DataQualityStatus.VALID_LIVE
            notes = "Live intraday data."
    else:
        if age > max_eod_age:
            quality = DataQualityStatus.STALE
            notes = f"Latest bar is {age.days} days old."
        else:
            quality = DataQualityStatus.VALID_EOD
            notes = "Validated end-of-day / delayed historical bars."

    return DataProvenance(
        source=source,
        fetched_at=fetched_at,
        market_timestamp=last_ts.isoformat(),
        delay_minutes=delay_minutes,
        quality=quality,
        missing_fields=[],
        notes=notes,
    )
