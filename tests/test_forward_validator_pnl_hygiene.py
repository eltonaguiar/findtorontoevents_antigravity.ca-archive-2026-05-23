"""Smoke test for alpha_engine/forward_validator.py pnl_pct hygiene fix.

Regression guard for the backwards `|v|>=1 -> /100` heuristic at
forward_validator.py:734 which contaminated closed_picks.json. The fix
delegates to audit_trail.closed_picks_hygiene.normalize_pnl_units (per-source
median detection). See docs/PNL_PCT_CONSUMER_AUDIT_2026-04-11.md.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest


def _write_fixture(path: Path, picks: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(picks), encoding="utf-8")


def test_load_closed_picks_normalizes_percent_form_in_zero_one_band(tmp_path, monkeypatch):
    """Percent-form rows in the [0,1] band must be divided by 100 (not
    left alone as the old backwards heuristic did)."""
    # Point forward_validator at an isolated closed_picks.json
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    closed_path = data_dir / "closed_picks.json"

    # All rows from a single source with percent-form pnl_pct in the dense
    # [0,1] band. Median(|v|) = 0.48 -> > 0.3 -> percent form -> /100.
    fixture = [
        {"id": "a", "source_system": "demo_src", "symbol": "BTCUSDT", "pnl_pct": 0.50,  "closed_at": "2026-04-10T00:00:00Z"},
        {"id": "b", "source_system": "demo_src", "symbol": "ETHUSDT", "pnl_pct": -0.48, "closed_at": "2026-04-10T00:00:00Z"},
        {"id": "c", "source_system": "demo_src", "symbol": "SOLUSDT", "pnl_pct": 0.46,  "closed_at": "2026-04-10T00:00:00Z"},
        {"id": "d", "source_system": "demo_src", "symbol": "XRPUSDT", "pnl_pct": -0.52, "closed_at": "2026-04-10T00:00:00Z"},
        {"id": "e", "source_system": "demo_src", "symbol": "ADAUSDT", "pnl_pct": 0.40,  "closed_at": "2026-04-10T00:00:00Z"},
    ]
    _write_fixture(closed_path, fixture)

    import alpha_engine.forward_validator as fv
    monkeypatch.setattr(fv, "CLOSED_PICKS_PATH", closed_path)
    monkeypatch.setattr(fv, "DATA_DIR", data_dir)

    picks = fv.load_closed_picks()
    assert len(picks) == 5

    # Percent-form rows should now be in fraction form (~1/100th of original).
    for p in picks:
        assert "pnl_pct_raw" in p, f"raw value not preserved: {p}"
        assert abs(p["pnl_pct"]) < 0.01, (
            f"expected fraction form after normalization, got {p['pnl_pct']}"
        )
        assert abs(p["pnl_pct_raw"]) > 0.3, (
            f"pnl_pct_raw should retain the original percent-form value, got {p['pnl_pct_raw']}"
        )


def test_load_closed_picks_leaves_fraction_form_alone(tmp_path, monkeypatch):
    """Fraction-form rows (median |v| <= 0.3) must pass through unchanged."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    closed_path = data_dir / "closed_picks.json"

    fixture = [
        {"id": "a", "source_system": "frac_src", "symbol": "BTCUSDT", "pnl_pct": 0.021,  "closed_at": "2026-04-10T00:00:00Z"},
        {"id": "b", "source_system": "frac_src", "symbol": "ETHUSDT", "pnl_pct": -0.015, "closed_at": "2026-04-10T00:00:00Z"},
        {"id": "c", "source_system": "frac_src", "symbol": "SOLUSDT", "pnl_pct": 0.008,  "closed_at": "2026-04-10T00:00:00Z"},
    ]
    _write_fixture(closed_path, fixture)

    import alpha_engine.forward_validator as fv
    monkeypatch.setattr(fv, "CLOSED_PICKS_PATH", closed_path)
    monkeypatch.setattr(fv, "DATA_DIR", data_dir)

    picks = fv.load_closed_picks()
    assert len(picks) == 3
    for p, original in zip(picks, fixture):
        assert p["pnl_pct"] == original["pnl_pct"], (
            f"fraction-form row mutated: {p['pnl_pct']} != {original['pnl_pct']}"
        )
        assert "pnl_pct_raw" not in p  # untouched
