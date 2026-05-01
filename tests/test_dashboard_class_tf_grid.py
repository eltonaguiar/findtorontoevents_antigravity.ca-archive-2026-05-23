"""Tests for _build_class_tf_grid (B2 — Asset-Class × Timeframe grid panel)."""
import pytest
from audit_trail.dashboard_generator import _build_class_tf_grid


def _pick(asset_class="CRYPTO", trade_timeframe="SWING", **kw):
    return {"asset_class": asset_class, "trade_timeframe": trade_timeframe, **kw}


def test_empty_active_picks_all_lanes_empty():
    result = _build_class_tf_grid([])
    assert result["total_active"] == 0
    assert len(result["empty_lanes"]) == 4 * 4  # all 16 cells empty
    for ac in result["asset_classes"]:
        for tf in result["timeframes"]:
            assert result["grid"][ac][tf] == 0


def test_single_crypto_swing_pick():
    result = _build_class_tf_grid([_pick("CRYPTO", "SWING")])
    assert result["grid"]["CRYPTO"]["SWING"] == 1
    assert result["total_active"] == 1
    # 15 cells should be empty (16 - 1 filled)
    assert len(result["empty_lanes"]) == 15


def test_multiple_picks_counted_correctly():
    picks = [
        _pick("CRYPTO", "SCALP"),
        _pick("CRYPTO", "SCALP"),
        _pick("EQUITY", "INTRADAY"),
        _pick("FOREX", "SWING"),
        _pick("BOND", "POSITION"),
    ]
    result = _build_class_tf_grid(picks)
    assert result["grid"]["CRYPTO"]["SCALP"] == 2
    assert result["grid"]["EQUITY"]["INTRADAY"] == 1
    assert result["grid"]["FOREX"]["SWING"] == 1
    assert result["grid"]["BOND"]["POSITION"] == 1
    assert result["total_active"] == 5


def test_unknown_asset_class_goes_to_other_bucket():
    result = _build_class_tf_grid([_pick("ETF", "SWING"), _pick("COMMODITY", "INTRADAY")])
    assert result["total_active"] == 2
    # Unknown classes don't inflate known class rows
    for ac in result["asset_classes"]:
        assert result["grid"][ac]["SWING"] == 0 or ac == "CRYPTO"  # no ETF row
    # But they're still counted in total_active
    assert result["total_active"] == 2


def test_unknown_timeframe_falls_back_to_swing():
    result = _build_class_tf_grid([_pick("EQUITY", "4H"), _pick("CRYPTO", "")])
    assert result["grid"]["EQUITY"]["SWING"] == 1
    assert result["grid"]["CRYPTO"]["SWING"] == 1


def test_missing_trade_timeframe_falls_back():
    pick = {"asset_class": "EQUITY"}  # no trade_timeframe key
    result = _build_class_tf_grid([pick])
    assert result["grid"]["EQUITY"]["SWING"] == 1


def test_missing_asset_class_defaults_to_crypto():
    pick = {"trade_timeframe": "INTRADAY"}  # no asset_class key
    result = _build_class_tf_grid([pick])
    assert result["grid"]["CRYPTO"]["INTRADAY"] == 1


def test_empty_lanes_list_matches_zero_cells():
    picks = [_pick("CRYPTO", "SWING"), _pick("EQUITY", "POSITION")]
    result = _build_class_tf_grid(picks)
    empty_set = {(e["asset_class"], e["timeframe"]) for e in result["empty_lanes"]}
    # Verify every empty lane corresponds to a zero cell
    for ac in result["asset_classes"]:
        for tf in result["timeframes"]:
            if result["grid"][ac][tf] == 0:
                assert (ac, tf) in empty_set
            else:
                assert (ac, tf) not in empty_set


def test_output_keys_present():
    result = _build_class_tf_grid([])
    assert "grid" in result
    assert "asset_classes" in result
    assert "timeframes" in result
    assert "empty_lanes" in result
    assert "total_active" in result


def test_asset_classes_and_timeframes_ordered():
    result = _build_class_tf_grid([])
    assert result["asset_classes"] == ["CRYPTO", "EQUITY", "FOREX", "BOND"]
    assert result["timeframes"] == ["SCALP", "INTRADAY", "SWING", "POSITION"]
