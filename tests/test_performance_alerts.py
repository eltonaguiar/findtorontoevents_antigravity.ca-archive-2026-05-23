"""Tests for cross_aggregation.performance_alerts degradation/staleness logic."""

from datetime import datetime, timezone, timedelta

from cross_aggregation.performance_alerts import check_all_alerts, _strategy_degradation


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")


def test_degradation_suppressed_small_recent_sample():
    now = datetime.now(timezone.utc)
    closed = []
    for i in range(20):
        d = now - timedelta(days=14 + i * 0.1)
        closed.append({"strategy": "s1", "pnl_pct": 50.0, "closed_at": _iso(d)})
    for j in range(3):
        d = now - timedelta(days=j * 0.1)
        closed.append({"strategy": "s1", "pnl_pct": -5.0, "closed_at": _iso(d)})
    assert _strategy_degradation([], closed, []) == []


def test_degradation_suppressed_relative_drop_under_20pct():
    """Prior 60%, recent 50%: 10pp drop but relative 16.7% — no alert."""
    now = datetime.now(timezone.utc)
    closed = []
    for i in range(25):
        d = now - timedelta(days=21 + i * 0.03)
        closed.append({"strategy": "z", "pnl_pct": 1.0 if i < 15 else -1.0, "closed_at": _iso(d)})
    for j in range(12):
        d = now - timedelta(days=3 + j * 0.02)
        closed.append({"strategy": "z", "pnl_pct": 1.0 if j < 6 else -1.0, "closed_at": _iso(d)})
    assert _strategy_degradation([], closed, []) == []


def test_degradation_fires_large_drop_sufficient_n():
    now = datetime.now(timezone.utc)
    closed = []
    for i in range(25):
        d = now - timedelta(days=20 + i * 0.05)
        closed.append(
            {"strategy": "heavy", "pnl_pct": 5.0 if i < 20 else -2.0, "closed_at": _iso(d)}
        )
    for j in range(12):
        d = now - timedelta(days=2 + j * 0.02)
        closed.append({"strategy": "heavy", "pnl_pct": -3.0, "closed_at": _iso(d)})
    out = _strategy_degradation([], closed, [])
    assert len(out) == 1
    assert out[0]["severity"] == "HIGH"
    assert out[0]["details"]["strategy"] == "heavy"


def test_staleness_medium_requires_longer_gap():
    now = datetime.now(timezone.utc)
    old = now - timedelta(hours=30)
    active = [
        {
            "source_system": "riseoftheclaw",
            "timestamp": _iso(old),
            "pnl_pct": 0,
        }
    ]
    alerts = check_all_alerts(active, [], [])
    stale = [a for a in alerts if a.get("type") == "DATA_STALE"]
    assert stale == []  # 30h < 56h threshold


def test_degradation_skips_unknown_strategy_bucket():
    now = datetime.now(timezone.utc)
    closed = []
    # Prior strong baseline
    for i in range(25):
        d = now - timedelta(days=20 + i * 0.05)
        closed.append(
            {
                "strategy": "unknown",
                "pnl_pct": 5.0 if i < 20 else -2.0,
                "closed_at": _iso(d),
            }
        )
    # Recent weak window (would normally trigger degradation)
    for j in range(12):
        d = now - timedelta(days=2 + j * 0.02)
        closed.append({"strategy": "unknown", "pnl_pct": -3.0, "closed_at": _iso(d)})

    out = _strategy_degradation([], closed, [])
    assert out == []


def test_no_active_picks_returns_only_staleness():
    now = datetime.now(timezone.utc)
    closed = []
    # Closed history that would trigger degradation if evaluated.
    for i in range(25):
        d = now - timedelta(days=20 + i * 0.05)
        closed.append({"strategy": "heavy", "pnl_pct": 5.0 if i < 20 else -2.0, "closed_at": _iso(d)})
    for j in range(12):
        d = now - timedelta(days=2 + j * 0.02)
        closed.append({"strategy": "heavy", "pnl_pct": -3.0, "closed_at": _iso(d)})

    alerts = check_all_alerts([], closed, [])
    assert len(alerts) == 1
    assert alerts[0]["type"] == "DATA_STALE"
    assert alerts[0]["severity"] == "CRITICAL"
