"""Tests for alpha_engine/risk/regime_filter.py (B13)."""
import json
import os
from unittest import mock

import pytest

from alpha_engine.risk.regime_filter import passes_regime_filter


def _pick(asset_class="CRYPTO", direction="LONG", symbol="BTCUSDT"):
    return {
        "asset_class": asset_class,
        "direction": direction,
        "symbol": symbol,
        "strategy": "test_strategy",
    }


def _env(**kwargs):
    """Return an env-var patch dict with defaults for all flags OFF."""
    defaults = {
        "REGIME_FILTER_ENABLED": "0",
        "REGIME_FILTER_LOG_ONLY": "1",
        "REGIME_FILTER_CRYPTO_ENABLED": "1",
    }
    defaults.update(kwargs)
    return defaults


def _patch_regime(regime: str):
    return mock.patch(
        "alpha_engine.risk.regime_filter._read_regime",
        return_value=regime,
    )


class TestDefaultOff:
    def test_default_off_no_block(self):
        with mock.patch.dict(os.environ, _env(REGIME_FILTER_ENABLED="0")):
            assert passes_regime_filter(_pick()) is None

    def test_class_flag_off_no_block(self):
        """Master ON but CRYPTO class flag OFF → no block."""
        with mock.patch.dict(
            os.environ,
            _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_CRYPTO_ENABLED="0"),
        ), _patch_regime("BULL"):
            assert passes_regime_filter(_pick(direction="SHORT")) is None


class TestLogOnly:
    def test_log_only_no_block(self):
        """LOG_ONLY=1 → shadow logs the block but returns None."""
        with mock.patch.dict(
            os.environ,
            _env(
                REGIME_FILTER_ENABLED="1",
                REGIME_FILTER_LOG_ONLY="1",
                REGIME_FILTER_CRYPTO_ENABLED="1",
            ),
        ), _patch_regime("BULL"):
            result = passes_regime_filter(_pick(direction="SHORT"))
            assert result is None  # shadow mode: not blocked


class TestCryptoMatrix:
    def test_crypto_short_blocked_in_bull(self):
        """BULL regime + CRYPTO SHORT → blocked when LOG_ONLY=0."""
        with mock.patch.dict(
            os.environ,
            _env(
                REGIME_FILTER_ENABLED="1",
                REGIME_FILTER_LOG_ONLY="0",
                REGIME_FILTER_CRYPTO_ENABLED="1",
            ),
        ), _patch_regime("BULL"):
            result = passes_regime_filter(_pick(direction="SHORT"))
            assert result is not None
            assert "CRYPTO SHORT blocked in BULL" in result

    def test_crypto_long_allowed_in_bull(self):
        """BULL regime + CRYPTO LONG → passes."""
        with mock.patch.dict(
            os.environ,
            _env(
                REGIME_FILTER_ENABLED="1",
                REGIME_FILTER_LOG_ONLY="0",
                REGIME_FILTER_CRYPTO_ENABLED="1",
            ),
        ), _patch_regime("BULL"):
            assert passes_regime_filter(_pick(direction="LONG")) is None

    def test_crypto_short_allowed_in_bear(self):
        """BEAR regime + CRYPTO SHORT → passes."""
        with mock.patch.dict(
            os.environ,
            _env(
                REGIME_FILTER_ENABLED="1",
                REGIME_FILTER_LOG_ONLY="0",
                REGIME_FILTER_CRYPTO_ENABLED="1",
            ),
        ), _patch_regime("BEAR"):
            assert passes_regime_filter(_pick(direction="SHORT")) is None

    def test_crypto_long_blocked_in_bear(self):
        """BEAR regime + CRYPTO LONG → blocked."""
        with mock.patch.dict(
            os.environ,
            _env(
                REGIME_FILTER_ENABLED="1",
                REGIME_FILTER_LOG_ONLY="0",
                REGIME_FILTER_CRYPTO_ENABLED="1",
            ),
        ), _patch_regime("BEAR"):
            result = passes_regime_filter(_pick(direction="LONG"))
            assert result is not None
            assert "CRYPTO LONG blocked in BEAR" in result

    def test_choppy_allows_both_directions(self):
        """CHOPPY regime → both LONG and SHORT pass for CRYPTO."""
        env = _env(
            REGIME_FILTER_ENABLED="1",
            REGIME_FILTER_LOG_ONLY="0",
            REGIME_FILTER_CRYPTO_ENABLED="1",
        )
        with mock.patch.dict(os.environ, env), _patch_regime("CHOPPY"):
            assert passes_regime_filter(_pick(direction="LONG")) is None
            assert passes_regime_filter(_pick(direction="SHORT")) is None

    def test_sell_normalized_to_short(self):
        """SELL direction is normalized to SHORT for matrix lookup."""
        env = _env(
            REGIME_FILTER_ENABLED="1",
            REGIME_FILTER_LOG_ONLY="0",
            REGIME_FILTER_CRYPTO_ENABLED="1",
        )
        pick = {"asset_class": "CRYPTO", "signal_type": "SELL", "symbol": "BTCUSDT"}
        with mock.patch.dict(os.environ, env), _patch_regime("BULL"):
            result = passes_regime_filter(pick)
            assert result is not None


class TestMissingData:
    def test_missing_regime_report_defaults_choppy(self):
        """If regime_report.json is unreadable, CHOPPY default → both directions pass."""
        env = _env(
            REGIME_FILTER_ENABLED="1",
            REGIME_FILTER_LOG_ONLY="0",
            REGIME_FILTER_CRYPTO_ENABLED="1",
        )
        with mock.patch.dict(os.environ, env), mock.patch(
            "alpha_engine.risk.regime_filter._read_regime", side_effect=Exception("IO error")
        ):
            # Exception in _read_regime propagates to passes_regime_filter's outer try
            # which catches it and returns None (permissive).
            assert passes_regime_filter(_pick(direction="SHORT")) is None
            assert passes_regime_filter(_pick(direction="LONG")) is None

    def test_read_regime_returns_choppy_on_bad_file(self, tmp_path, monkeypatch):
        """_read_regime returns CHOPPY when file is absent."""
        import alpha_engine.risk.regime_filter as rf
        monkeypatch.setattr(rf, "_REGIME_REPORT_PATH", tmp_path / "absent.json")
        result = rf._read_regime()
        assert result == "CHOPPY"


class TestPermissiveClasses:
    def test_forex_always_passes(self):
        """FOREX is permissive even when master is ON and LOG_ONLY=0."""
        env = _env(
            REGIME_FILTER_ENABLED="1",
            REGIME_FILTER_LOG_ONLY="0",
            REGIME_FILTER_FOREX_ENABLED="1",
        )
        with mock.patch.dict(os.environ, env), _patch_regime("BEAR"):
            assert passes_regime_filter(_pick(asset_class="FOREX", direction="LONG")) is None
            assert passes_regime_filter(_pick(asset_class="FOREX", direction="SHORT")) is None

    def test_equity_always_passes(self):
        """EQUITY is permissive stub — BEAR + LONG still passes."""
        env = _env(
            REGIME_FILTER_ENABLED="1",
            REGIME_FILTER_LOG_ONLY="0",
            REGIME_FILTER_EQUITY_ENABLED="1",
        )
        with mock.patch.dict(os.environ, env), _patch_regime("BEAR"):
            assert passes_regime_filter(_pick(asset_class="EQUITY", direction="LONG")) is None

    def test_unknown_asset_class_passes(self):
        """Unknown asset class → permissive (returns None)."""
        env = _env(REGIME_FILTER_ENABLED="1", REGIME_FILTER_LOG_ONLY="0")
        with mock.patch.dict(os.environ, env), _patch_regime("BEAR"):
            pick = {"asset_class": "UNKNOWN_CLASS", "direction": "LONG"}
            assert passes_regime_filter(pick) is None
