"""Tests for _compute_ac_timeframe_grid (B2 — Asset-Class × Timeframe grid panel)."""

import pytest
from audit_trail.dashboard_generator import _compute_ac_timeframe_grid


def _pick(asset_class, trade_timeframe=None, **extra):
    p = {"asset_class": asset_class, "trade_timeframe": trade_timeframe}
    p.update(extra)
    return p


class TestComputeACTimeframeGrid:
    def test_empty_list_returns_empty_grid(self):
        result = _compute_ac_timeframe_grid([])
        assert result["asset_classes"] == []
        assert result["cells"] == {}
        assert result["totals_by_ac"] == {}
        assert result["timeframes"] == ["SCALP", "INTRADAY", "SWING", "POSITION", "UNKNOWN"]

    def test_single_pick_populates_correct_cell(self):
        picks = [_pick("CRYPTO", "SWING")]
        result = _compute_ac_timeframe_grid(picks)
        assert result["cells"]["CRYPTO"]["SWING"] == 1
        assert result["cells"]["CRYPTO"]["SCALP"] == 0
        assert result["totals_by_ac"]["CRYPTO"] == 1
        assert result["totals_by_tf"]["SWING"] == 1

    def test_unknown_timeframe_bucketed_correctly(self):
        picks = [_pick("EQUITY", None), _pick("EQUITY", "MYSTERY")]
        result = _compute_ac_timeframe_grid(picks)
        assert result["cells"]["EQUITY"]["UNKNOWN"] == 2

    def test_multi_asset_class_rows(self):
        picks = [
            _pick("CRYPTO", "SWING"),
            _pick("CRYPTO", "INTRADAY"),
            _pick("EQUITY", "POSITION"),
            _pick("FOREX", "SWING"),
        ]
        result = _compute_ac_timeframe_grid(picks)
        assert set(result["asset_classes"]) == {"CRYPTO", "EQUITY", "FOREX"}
        assert result["cells"]["CRYPTO"]["SWING"] == 1
        assert result["cells"]["CRYPTO"]["INTRADAY"] == 1
        assert result["cells"]["EQUITY"]["POSITION"] == 1
        assert result["cells"]["FOREX"]["SWING"] == 1

    def test_asset_classes_sorted_by_total_desc(self):
        picks = [
            _pick("FOREX", "SWING"),
            _pick("CRYPTO", "SWING"),
            _pick("CRYPTO", "INTRADAY"),
            _pick("CRYPTO", "POSITION"),
        ]
        result = _compute_ac_timeframe_grid(picks)
        assert result["asset_classes"][0] == "CRYPTO"  # 3 picks
        assert result["asset_classes"][1] == "FOREX"   # 1 pick

    def test_timeframe_field_fallbacks(self):
        """trade_timeframe missing — should fall back to timeframe then time_horizon."""
        p1 = {"asset_class": "EQUITY", "timeframe": "SWING"}
        p2 = {"asset_class": "EQUITY", "time_horizon": "POSITION"}
        p3 = {"asset_class": "EQUITY", "pick_type": "INTRADAY"}
        result = _compute_ac_timeframe_grid([p1, p2, p3])
        assert result["cells"]["EQUITY"]["SWING"] == 1
        assert result["cells"]["EQUITY"]["POSITION"] == 1
        assert result["cells"]["EQUITY"]["INTRADAY"] == 1

    def test_totals_by_tf_sums_across_asset_classes(self):
        picks = [
            _pick("CRYPTO", "SWING"),
            _pick("EQUITY", "SWING"),
            _pick("FOREX", "INTRADAY"),
        ]
        result = _compute_ac_timeframe_grid(picks)
        assert result["totals_by_tf"]["SWING"] == 2
        assert result["totals_by_tf"]["INTRADAY"] == 1
        assert result["totals_by_tf"]["SCALP"] == 0

    def test_all_canonical_timeframe_keys_present_for_each_ac(self):
        picks = [_pick("BOND", "SCALP")]
        result = _compute_ac_timeframe_grid(picks)
        assert set(result["cells"]["BOND"].keys()) == {"SCALP", "INTRADAY", "SWING", "POSITION", "UNKNOWN"}

    def test_case_insensitive_timeframe(self):
        picks = [_pick("CRYPTO", "swing"), _pick("EQUITY", "Intraday")]
        result = _compute_ac_timeframe_grid(picks)
        assert result["cells"]["CRYPTO"]["SWING"] == 1
        assert result["cells"]["EQUITY"]["INTRADAY"] == 1

    def test_missing_asset_class_uses_unknown(self):
        picks = [{"trade_timeframe": "SWING"}]  # no asset_class key
        result = _compute_ac_timeframe_grid(picks)
        assert "UNKNOWN" in result["asset_classes"]
        assert result["cells"]["UNKNOWN"]["SWING"] == 1
