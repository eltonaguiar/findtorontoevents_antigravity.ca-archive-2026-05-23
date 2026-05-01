"""Tests for _compute_asset_class_tf_grid (B2 — Asset-Class × TF grid)."""
import pytest
from audit_trail.dashboard_generator import _compute_asset_class_tf_grid

TF_ORDER = ["SCALP", "INTRADAY", "SWING", "POSITION", "UNKNOWN"]


def _pick(asset_class, trade_timeframe=None):
    return {"asset_class": asset_class, "trade_timeframe": trade_timeframe}


class TestComputeAssetClassTFGrid:
    def test_empty_input(self):
        g = _compute_asset_class_tf_grid([])
        assert g["rows"] == []
        assert g["timeframe_order"] == TF_ORDER
        assert g["totals"] == {tf: 0 for tf in TF_ORDER}

    def test_none_input(self):
        g = _compute_asset_class_tf_grid(None)
        assert g["rows"] == []

    def test_single_pick_known_tf(self):
        g = _compute_asset_class_tf_grid([_pick("CRYPTO", "SWING")])
        assert len(g["rows"]) == 1
        row = g["rows"][0]
        assert row["asset_class"] == "CRYPTO"
        assert row["cells"]["SWING"] == 1
        assert row["cells"]["SCALP"] == 0
        assert row["cells"]["UNKNOWN"] == 0
        assert g["totals"]["SWING"] == 1

    def test_unknown_timeframe_bucketed(self):
        picks = [_pick("EQUITY", None), _pick("EQUITY", "GARBAGE_TF")]
        g = _compute_asset_class_tf_grid(picks)
        row = g["rows"][0]
        assert row["cells"]["UNKNOWN"] == 2

    def test_multiple_asset_classes_sorted(self):
        picks = [
            _pick("FOREX", "SCALP"),
            _pick("CRYPTO", "INTRADAY"),
            _pick("CRYPTO", "SWING"),
        ]
        g = _compute_asset_class_tf_grid(picks)
        acs = [r["asset_class"] for r in g["rows"]]
        assert acs == sorted(acs)  # rows sorted alphabetically

    def test_totals_row(self):
        picks = [
            _pick("CRYPTO", "SWING"),
            _pick("CRYPTO", "SWING"),
            _pick("EQUITY", "INTRADAY"),
        ]
        g = _compute_asset_class_tf_grid(picks)
        assert g["totals"]["SWING"] == 2
        assert g["totals"]["INTRADAY"] == 1
        assert g["totals"]["SCALP"] == 0

    def test_position_timeframe(self):
        picks = [_pick("CRYPTO", "POSITION")] * 5
        g = _compute_asset_class_tf_grid(picks)
        assert g["rows"][0]["cells"]["POSITION"] == 5

    def test_trade_timeframe_field_priority(self):
        """trade_timeframe takes priority over legacy timeframe field."""
        p = {"asset_class": "EQUITY", "trade_timeframe": "SWING", "timeframe": "SCALP"}
        g = _compute_asset_class_tf_grid([p])
        assert g["rows"][0]["cells"]["SWING"] == 1
        assert g["rows"][0]["cells"]["SCALP"] == 0

    def test_category_fallback_for_asset_class(self):
        p = {"category": "crypto", "trade_timeframe": "SCALP"}
        g = _compute_asset_class_tf_grid([p])
        assert g["rows"][0]["asset_class"] == "CRYPTO"
        assert g["rows"][0]["cells"]["SCALP"] == 1

    def test_skips_non_dict_entries(self):
        picks = [None, "bad", 42, _pick("CRYPTO", "SWING")]
        g = _compute_asset_class_tf_grid(picks)
        assert len(g["rows"]) == 1
        assert g["rows"][0]["cells"]["SWING"] == 1

    def test_all_zero_cells_present(self):
        """Every row must contain all TF keys, even with 0 count."""
        g = _compute_asset_class_tf_grid([_pick("BOND", "SWING")])
        row = g["rows"][0]
        assert set(row["cells"].keys()) == set(TF_ORDER)
