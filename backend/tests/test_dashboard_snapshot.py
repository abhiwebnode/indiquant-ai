import time

from fastapi.testclient import TestClient

from app import main


def _fake_refresh(monkeypatch, delay=0.2):
    def fake_sentiment(provider, scan_rows=None):
        return {"sentiment": "BULLISH", "score": 70.0, "market_timestamp": "2026-01-01T00:00:00+00:00"}

    def fake_scan(provider, limit=10, sentiment_label="NEUTRAL"):
        time.sleep(delay)
        return [{"symbol": "TCS.NS", "action": "BUY"}]

    monkeypatch.setattr(main, "compute_market_sentiment", fake_sentiment)
    monkeypatch.setattr(main, "run_universe_scan", fake_scan)
    monkeypatch.setattr(main, "monitor_active_recommendations", lambda p: {})


def test_dashboard_returns_instantly_then_serves_snapshot(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "SNAPSHOT_KEY", f"dashboard-test-{time.time()}")
    _fake_refresh(monkeypatch)
    with TestClient(main.app) as c:
        t0 = time.time()
        first = c.get("/api/dashboard").json()
        assert time.time() - t0 < 1.0  # never blocks on the scan
        assert first["sentiment"] is None or first["snapshot_at"]  # warming placeholder or fresh snapshot
        for _ in range(40):
            d = c.get("/api/dashboard").json()
            if d["sentiment"]:
                break
            time.sleep(0.1)
        assert d["sentiment"]["sentiment"] == "BULLISH"
        assert d["top_opportunities"][0]["symbol"] == "TCS.NS"
        assert d["warming"] is False and d["snapshot_at"]


def test_stale_snapshot_is_served_and_refreshed(monkeypatch):
    monkeypatch.setattr(main, "SNAPSHOT_KEY", f"dashboard-stale-{time.time()}")
    _fake_refresh(monkeypatch, delay=0.0)
    with TestClient(main.app):
        main._save_snapshot({"sentiment": "BEARISH", "score": 30}, [{"symbol": "OLD.NS"}])
        monkeypatch.setattr(main, "SNAPSHOT_FRESH_SEC", -1)  # everything is stale
        d = main.get_dashboard()
        assert d["stale"] is True and d["sentiment"]["sentiment"] == "BEARISH"  # old data served immediately
        for _ in range(40):
            if main.get_dashboard()["sentiment"]["sentiment"] == "BULLISH":
                break
            time.sleep(0.1)
        assert main.get_dashboard()["sentiment"]["sentiment"] == "BULLISH"  # refreshed in background
