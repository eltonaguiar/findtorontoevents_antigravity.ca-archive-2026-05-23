"""Tests for tools/rebuild_hc_recent_proven.py."""
from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

# Make tools/ importable
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import rebuild_hc_recent_proven as rhrp  # noqa: E402


def _make_row(strategy, health="healthy", fwd_wr=80.0, fwd_pf=4.0,
              fwd_last10_wr=70.0, fwd_trades=20):
    return {
        "strategy": strategy,
        "health": health,
        "fwd_wr": fwd_wr,
        "fwd_pf": fwd_pf,
        "fwd_last10_wr": fwd_last10_wr,
        "fwd_trades": fwd_trades,
    }


def test_rebuild_filters_and_sorts(tmp_path):
    # 3 passing strategies with distinct decay-aware scores
    # score = fwd_pf * fwd_last10_wr / 100
    #   alpha:  5.0 * 90/100 = 4.5  (rank 1)
    #   bravo:  4.0 * 80/100 = 3.2  (rank 2)
    #   charlie: 3.5 * 60/100 = 2.1 (rank 3)
    passing = [
        _make_row("alpha", fwd_wr=85.0, fwd_pf=5.0, fwd_last10_wr=90.0, fwd_trades=40),
        _make_row("bravo", fwd_wr=75.0, fwd_pf=4.0, fwd_last10_wr=80.0, fwd_trades=25),
        _make_row("charlie", fwd_wr=72.0, fwd_pf=3.5, fwd_last10_wr=60.0, fwd_trades=15),
    ]
    # 2 failing strategies:
    #   delta: health unhealthy (should fail)
    #   echo:  fwd_trades too low (should fail)
    failing = [
        _make_row("delta", health="decaying", fwd_wr=85.0, fwd_pf=5.0,
                  fwd_last10_wr=90.0, fwd_trades=50),
        _make_row("echo", fwd_wr=85.0, fwd_pf=5.0, fwd_last10_wr=90.0, fwd_trades=5),
    ]

    dash = {"leaderboard": passing + failing}
    dash_path = tmp_path / "dashboard_data.json"
    dash_path.write_text(json.dumps(dash), encoding="utf-8")

    cfg = {
        "recentProvenMinLast10Wr": 60,
        "recentProvenMinPf": 3,
        "recentProvenMinTrades": 10,
        "recentProvenStrategies": [],
    }
    cfg_path = tmp_path / "hc_gate_params.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = rhrp.main(["--input", str(dash_path), "--config", str(cfg_path)])
    assert rc == 0

    updated = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert updated["recentProvenStrategies"] == ["alpha", "bravo", "charlie"]
    # Other keys preserved
    assert updated["recentProvenMinLast10Wr"] == 60
    assert updated["recentProvenMinPf"] == 3
    assert updated["recentProvenMinTrades"] == 10

    stdout = buf.getvalue()
    assert "Added 3 strategies, removed 0 strategies, kept 0" in stdout


def test_rebuild_dry_run_does_not_write(tmp_path):
    dash = {"leaderboard": [
        _make_row("alpha", fwd_wr=85.0, fwd_pf=5.0, fwd_last10_wr=90.0, fwd_trades=40),
    ]}
    dash_path = tmp_path / "dashboard_data.json"
    dash_path.write_text(json.dumps(dash), encoding="utf-8")

    cfg = {"recentProvenStrategies": ["preserved"]}
    cfg_path = tmp_path / "hc_gate_params.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = rhrp.main(["--input", str(dash_path), "--config", str(cfg_path), "--dry-run"])
    assert rc == 0
    on_disk = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert on_disk["recentProvenStrategies"] == ["preserved"]
    assert "[dry-run] config not written" in buf.getvalue()


def test_rebuild_excludes_unknown_and_empty(tmp_path):
    dash = {"leaderboard": [
        _make_row("", fwd_wr=85.0, fwd_pf=5.0, fwd_last10_wr=90.0, fwd_trades=40),
        _make_row("unknown", fwd_wr=85.0, fwd_pf=5.0, fwd_last10_wr=90.0, fwd_trades=40),
        _make_row("realone", fwd_wr=85.0, fwd_pf=5.0, fwd_last10_wr=90.0, fwd_trades=40),
    ]}
    dash_path = tmp_path / "dashboard_data.json"
    dash_path.write_text(json.dumps(dash), encoding="utf-8")
    cfg_path = tmp_path / "hc_gate_params.json"
    cfg_path.write_text(json.dumps({"recentProvenStrategies": []}), encoding="utf-8")

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = rhrp.main(["--input", str(dash_path), "--config", str(cfg_path)])
    assert rc == 0
    updated = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert updated["recentProvenStrategies"] == ["realone"]
