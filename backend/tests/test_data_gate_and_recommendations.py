"""Unit tests verifying strict data-quality gating (never issue BUY/SELL on stale/incomplete data)."""

from app.engines.recommendation import build_horizon_recommendation
from app.providers.base import DataProvenance, DataQualityStatus


def test_refuses_recommendation_when_data_incomplete_or_stale():
    stale_prov = DataProvenance(
        source="Test",
        fetched_at="2026-12-06T00:00:00Z",
        market_timestamp="2026-01-01T00:00:00Z",
        delay_minutes=15,
        quality=DataQualityStatus.STALE,
        notes="Too old",
    )
    rec = build_horizon_recommendation("RELIANCE.NS", "SWING", {"valid": True, "technical_score": 85}, stale_prov)
    assert rec["action"] == "AVOID"
    assert rec["status"] == "BLOCKED_DATA_QUALITY"
    assert rec["confidence"] == 0
