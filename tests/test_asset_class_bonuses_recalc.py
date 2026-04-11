"""Regression tests for _load_asset_class_bonuses_from_rollup().

Covers:
  1. Missing rollup file → returns fallback dict
  2. Empty rollup file (rows=[]) → returns fallback dict
  3. Profitable class (pf=1.6, wr=0.58, n=100) → bonus = +5
  4. Borderline class (pf=1.1, wr=0.48, n=25) → bonus = 0
  5. Active drain (pf=0.7, wr=0.40, n=80) → bonus = -8
  6. Insufficient data (pf=2.0, n=10) → bonus = 0 (low n, can't trust)
  7. CI assertion: pf=0.5 n=60 must receive bonus <= 0
"""
from __future__ import annotations

import json
import os
import importlib
import sys
import types
import pytest


# ---------------------------------------------------------------------------
# Helpers to patch _ROLLUP_JSON_PATH in quality_gates and reload the helper
# ---------------------------------------------------------------------------

def _make_rollup_json(tmp_path, rows):
    """Write a rollup JSON file and return its path."""
    p = tmp_path / "strategy_stats_rollup.json"
    payload = {"generated_at": "2026-04-11T00:00:00+00:00", "rows": rows}
    p.write_text(json.dumps(payload), encoding="utf-8")
    return str(p)


def _call_helper(monkeypatch, rollup_path):
    """
    Patch _ROLLUP_JSON_PATH in the already-imported quality_gates module and
    call _load_asset_class_bonuses_from_rollup() directly.

    We do NOT reload the whole module (that would re-trigger the module-level
    call with the real rollup file). Instead we temporarily swap the path and
    call the helper.
    """
    import audit_trail.quality_gates as qg
    monkeypatch.setattr(qg, "_ROLLUP_JSON_PATH", rollup_path)
    return qg._load_asset_class_bonuses_from_rollup()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestMissingRollup:
    def test_missing_file_returns_fallback(self, monkeypatch, tmp_path):
        """Missing rollup JSON → helper returns _ASSET_CLASS_BONUSES_FALLBACK."""
        nonexistent = str(tmp_path / "does_not_exist.json")
        result = _call_helper(monkeypatch, nonexistent)

        import audit_trail.quality_gates as qg
        assert result == qg._ASSET_CLASS_BONUSES_FALLBACK, (
            "Expected fallback dict when rollup file is missing"
        )

    def test_empty_rows_returns_fallback(self, monkeypatch, tmp_path):
        """Rollup with rows=[] → helper returns _ASSET_CLASS_BONUSES_FALLBACK."""
        path = _make_rollup_json(tmp_path, rows=[])
        result = _call_helper(monkeypatch, path)

        import audit_trail.quality_gates as qg
        assert result == qg._ASSET_CLASS_BONUSES_FALLBACK, (
            "Expected fallback dict when rollup rows list is empty"
        )


class TestProfitableClass:
    def test_high_pf_wr_large_n_gets_plus5(self, monkeypatch, tmp_path):
        """pf=1.6, wr=0.58, n=100 (two strategies together) → bonus = +5."""
        rows = [
            {
                "asset_class": "TESTCLASS",
                "strategy": "strat_a",
                "fwd_trades": 50,
                "fwd_wr": 0.58,
                "fwd_pf": 1.6,
            },
            {
                "asset_class": "TESTCLASS",
                "strategy": "strat_b",
                "fwd_trades": 50,
                "fwd_wr": 0.58,
                "fwd_pf": 1.6,
            },
        ]
        path = _make_rollup_json(tmp_path, rows)
        result = _call_helper(monkeypatch, path)
        assert result.get("TESTCLASS") == 5, (
            f"Expected +5 for pf=1.6 wr=0.58 n=100, got {result.get('TESTCLASS')}"
        )


class TestBorderlineClass:
    def test_moderate_pf_wr_gets_zero(self, monkeypatch, tmp_path):
        """pf=1.1, wr=0.48, n=25 → bonus = 0 (below +2 thresholds, above 0-tier floor)."""
        rows = [
            {
                "asset_class": "BORDERCLASS",
                "strategy": "strat_a",
                "fwd_trades": 25,
                "fwd_wr": 0.48,
                "fwd_pf": 1.1,
            },
        ]
        path = _make_rollup_json(tmp_path, rows)
        result = _call_helper(monkeypatch, path)
        assert result.get("BORDERCLASS") == 0, (
            f"Expected 0 for pf=1.1 wr=0.48 n=25, got {result.get('BORDERCLASS')}"
        )


class TestActiveDrain:
    def test_low_pf_large_n_gets_minus8(self, monkeypatch, tmp_path):
        """pf=0.7, wr=0.40, n=80 → bonus = -8 (active drain)."""
        rows = [
            {
                "asset_class": "DRAINCLASS",
                "strategy": "strat_a",
                "fwd_trades": 80,
                "fwd_wr": 0.40,
                "fwd_pf": 0.7,
            },
        ]
        path = _make_rollup_json(tmp_path, rows)
        result = _call_helper(monkeypatch, path)
        assert result.get("DRAINCLASS") == -8, (
            f"Expected -8 for pf=0.7 wr=0.40 n=80, got {result.get('DRAINCLASS')}"
        )


class TestInsufficientData:
    def test_low_n_gets_zero_regardless_of_pf(self, monkeypatch, tmp_path):
        """pf=2.0, n=10 → bonus = 0 (n < 20, can't trust the signal)."""
        rows = [
            {
                "asset_class": "LOWDATACLASS",
                "strategy": "strat_a",
                "fwd_trades": 10,
                "fwd_wr": 0.80,
                "fwd_pf": 2.0,
            },
        ]
        path = _make_rollup_json(tmp_path, rows)
        result = _call_helper(monkeypatch, path)
        assert result.get("LOWDATACLASS") == 0, (
            f"Expected 0 for pf=2.0 n=10 (insufficient data), got {result.get('LOWDATACLASS')}"
        )


class TestCIAssertion:
    def test_drain_class_pf05_n60_must_be_nonpositive(self, monkeypatch, tmp_path):
        """CI assertion: pf=0.5 n=60 must always receive bonus <= 0.

        This test verifies the hard guarantee that no asset class with
        pf < 1.0 and n >= 50 can ever receive a positive bonus — even if
        the helper's rule logic were mistakenly changed.
        """
        rows = [
            {
                "asset_class": "CICLASS",
                "strategy": "drain_strat",
                "fwd_trades": 60,
                "fwd_wr": 0.30,
                "fwd_pf": 0.5,
            },
        ]
        path = _make_rollup_json(tmp_path, rows)
        result = _call_helper(monkeypatch, path)
        bonus = result.get("CICLASS")
        assert bonus is not None, "CICLASS must appear in result"
        assert bonus <= 0, (
            f"CI violation: CICLASS pf=0.5 n=60 received bonus={bonus}, must be <= 0"
        )
        # Also confirm it's exactly -8 (the drain tier)
        assert bonus == -8, (
            f"Expected exactly -8 for drain class pf=0.5 n=60, got {bonus}"
        )
