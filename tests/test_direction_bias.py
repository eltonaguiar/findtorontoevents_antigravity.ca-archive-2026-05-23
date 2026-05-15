"""Tests for direction_bias module."""
import pytest
from alpha_engine.direction_bias import (
    get_direction_multiplier,
    get_direction_score_adjustment,
    apply_direction_bias,
    get_direction_bias_summary,
)


class TestDirectionMultiplier:
    def test_crypto_short_boosted(self):
        assert get_direction_multiplier("crypto", "SHORT") == 1.25

    def test_crypto_long_reduced(self):
        assert get_direction_multiplier("crypto", "LONG") == 0.75

    def test_equity_neutral(self):
        assert get_direction_multiplier("equity", "SHORT") == 1.0
        assert get_direction_multiplier("equity", "LONG") == 1.0

    def test_unknown_class_neutral(self):
        assert get_direction_multiplier("unknown", "SHORT") == 1.0

    def test_case_insensitive(self):
        assert get_direction_multiplier("CRYPTO", "short") == 1.25

    def test_futures_short_slight_boost(self):
        assert get_direction_multiplier("futures", "SHORT") == 1.10


class TestScoreAdjustment:
    def test_crypto_short_bonus(self):
        assert get_direction_score_adjustment("crypto", "SHORT") == 10

    def test_crypto_long_penalty(self):
        assert get_direction_score_adjustment("crypto", "LONG") == -5

    def test_other_class_no_adjustment(self):
        assert get_direction_score_adjustment("equity", "SHORT") == 0


class TestApplyDirectionBias:
    def test_crypto_short_applied(self):
        pick = {"asset_class": "crypto", "direction": "SHORT", "symbol": "BTCUSDT"}
        result = apply_direction_bias(pick, 1000.0)
        assert result["adjusted_position_size"] == 1250.0
        assert result["direction_multiplier"] == 1.25
        assert result["direction_bias_applied"] is True

    def test_crypto_long_applied(self):
        pick = {"asset_class": "crypto", "direction": "LONG", "symbol": "ETHUSDT"}
        result = apply_direction_bias(pick, 1000.0)
        assert result["adjusted_position_size"] == 750.0
        assert result["direction_bias_applied"] is True

    def test_equity_no_change(self):
        pick = {"asset_class": "equity", "direction": "LONG", "symbol": "AAPL"}
        result = apply_direction_bias(pick, 1000.0)
        assert result["adjusted_position_size"] == 1000.0
        assert result["direction_bias_applied"] is False

    def test_preserves_original_pick_data(self):
        pick = {"asset_class": "crypto", "direction": "SHORT", "symbol": "BTCUSDT", "score": 75}
        result = apply_direction_bias(pick, 1000.0)
        assert result["symbol"] == "BTCUSDT"
        assert result["score"] == 75
        assert result["base_position_size"] == 1000.0


class TestSummary:
    def test_summary_has_biases(self):
        summary = get_direction_bias_summary()
        assert summary["total_biases"] > 0
        assert len(summary["active_biases"]) > 0

    def test_summary_crypto_short_listed(self):
        summary = get_direction_bias_summary()
        crypto_biases = [b for b in summary["active_biases"] if b["asset_class"] == "crypto"]
        assert len(crypto_biases) == 2  # SHORT boosted, LONG reduced
