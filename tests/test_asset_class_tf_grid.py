"""Tests for `_build_asset_class_tf_grid` in `audit_trail/dashboard_generator.py`.

Covers:
- Basic counts across known asset-class/timeframe combos
- Empty-lane detection
- Picks outside the 4×4 matrix go to other_count
- Empty input returns all-zero grid
"""

from __future__ import annotations

import pytest

from audit_trail.dashboard_generator import _build_asset_class_tf_grid


def _pick(asset_class: str, timeframe: str) -> dict:
    return {"asset_class": asset_class, "timeframe": timeframe, "symbol": "TEST"}


class TestBuildAssetClassTFGrid:
    def test_empty_input(self):
        result = _build_asset_class_tf_grid([])
        assert result["total_active"] == 0
        assert result["covered_count"] == 0
        assert result["other_count"] == 0
        assert result["empty_lane_count"] == 4 * 4  # all 16 lanes empty

    def test_single_pick_counted(self):
        picks = [_pick("CRYPTO", "SCALP")]
        result = _build_asset_class_tf_grid(picks)
        assert result["grid"]["CRYPTO"]["SCALP"] == 1
        assert result["grid"]["CRYPTO"]["INTRADAY"] == 0
        assert result["covered_count"] == 1
        assert result["other_count"] == 0
        assert result["empty_lane_count"] == 15

    def test_multiple_picks_same_cell(self):
        picks = [_pick("EQUITY", "SWING")] * 3
        result = _build_asset_class_tf_grid(picks)
        assert result["grid"]["EQUITY"]["SWING"] == 3
        assert result["covered_count"] == 3

    def test_all_four_classes_populated(self):
        picks = [
            _pick("CRYPTO", "SCALP"),
            _pick("EQUITY", "INTRADAY"),
            _pick("FOREX", "SWING"),
            _pick("BOND", "POSITION"),
        ]
        result = _build_asset_class_tf_grid(picks)
        assert result["grid"]["CRYPTO"]["SCALP"] == 1
        assert result["grid"]["EQUITY"]["INTRADAY"] == 1
        assert result["grid"]["FOREX"]["SWING"] == 1
        assert result["grid"]["BOND"]["POSITION"] == 1
        assert result["covered_count"] == 4
        # 16 total cells minus 4 filled = 12 empty
        assert result["empty_lane_count"] == 12

    def test_etf_goes_to_other_count(self):
        picks = [_pick("ETF", "SWING"), _pick("COMMODITY", "SCALP")]
        result = _build_asset_class_tf_grid(picks)
        assert result["other_count"] == 2
        assert result["covered_count"] == 0

    def test_unknown_timeframe_goes_to_other_count(self):
        picks = [_pick("CRYPTO", "UNKNOWN_TF")]
        result = _build_asset_class_tf_grid(picks)
        assert result["other_count"] == 1
        assert result["covered_count"] == 0

    def test_case_insensitive(self):
        picks = [_pick("crypto", "scalp"), _pick("Equity", "Swing")]
        result = _build_asset_class_tf_grid(picks)
        assert result["grid"]["CRYPTO"]["SCALP"] == 1
        assert result["grid"]["EQUITY"]["SWING"] == 1

    def test_empty_lanes_list_matches_count(self):
        picks = [_pick("CRYPTO", "SCALP")]
        result = _build_asset_class_tf_grid(picks)
        assert len(result["empty_lanes"]) == result["empty_lane_count"]
        # CRYPTO×SCALP is filled, so not in empty_lanes
        assert not any(
            lane["asset_class"] == "CRYPTO" and lane["timeframe"] == "SCALP"
            for lane in result["empty_lanes"]
        )

    def test_result_schema(self):
        result = _build_asset_class_tf_grid([])
        assert "grid" in result
        assert "asset_classes" in result
        assert "timeframes" in result
        assert "empty_lanes" in result
        assert "empty_lane_count" in result
        assert "other_count" in result
        assert "covered_count" in result
        assert "total_active" in result
        assert result["asset_classes"] == ["CRYPTO", "EQUITY", "FOREX", "BOND"]
        assert result["timeframes"] == ["SCALP", "INTRADAY", "SWING", "POSITION"]

    def test_none_fields_handled(self):
        picks = [{"asset_class": None, "timeframe": None}, {"asset_class": "CRYPTO", "timeframe": None}]
        result = _build_asset_class_tf_grid(picks)
        assert result["other_count"] == 2
        assert result["covered_count"] == 0
