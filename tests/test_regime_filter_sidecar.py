"""Tests for B13: audit_trail/regime_filter.py + quality_gates hook.

Design constraints:
- Pure stdlib + unittest.mock (no external deps)
- No sys.modules poisoning (caused flaky 3.11/3.12 divergence in prior PRs)
- All env-var overrides via patch.dict(os.environ, ...)
- All file reads via patch("builtins.open", ...)
- Compatible with Python 3.11 and 3.12
"""
from __future__ import annotations

import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch


def _fresh_regime(regime: str = "CHOPPY") -> str:
    """Return a JSON-serialised regime_report for a non-stale timestamp."""
    ts = datetime.now(tz=timezone.utc).isoformat()
    return json.dumps({"regime": regime, "regime_last_checked": ts})


def _stale_regime(regime: str = "BULL") -> str:
    ts = (datetime.now(tz=timezone.utc) - timedelta(hours=48)).isoformat()
    return json.dumps({"regime": regime, "regime_last_checked": ts})


CRYPTO_LONG = {"asset_class": "CRYPTO", "direction": "LONG",  "id": "c1"}
CRYPTO_SHORT = {"asset_class": "CRYPTO", "direction": "SHORT", "id": "c2"}
EQUITY_LONG  = {"asset_class": "EQUITY", "direction": "LONG",  "id": "e1"}


class TestRegimeFilterDisabledByDefault(unittest.TestCase):
    """Default env (no REGIME_FILTER_ENABLED) → always permissive."""

    def setUp(self):
        # Ensure flags are off
        for key in ("REGIME_FILTER_ENABLED", "REGIME_FILTER_CRYPTO_ENABLED", "REGIME_FILTER_LOG_ONLY"):
            os.environ.pop(key, None)

    def test_disabled_returns_none_for_crypto_long(self):
        from audit_trail.regime_filter import passes_regime_filter
        self.assertIsNone(passes_regime_filter(CRYPTO_LONG))

    def test_disabled_returns_none_for_crypto_short(self):
        from audit_trail.regime_filter import passes_regime_filter
        self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))

    def test_disabled_returns_none_for_equity(self):
        from audit_trail.regime_filter import passes_regime_filter
        self.assertIsNone(passes_regime_filter(EQUITY_LONG))


class TestRegimeFilterLogOnlyMode(unittest.TestCase):
    """REGIME_FILTER_ENABLED=1 + LOG_ONLY=1 → logs but never blocks."""

    def _env(self, extra=None):
        base = {
            "REGIME_FILTER_ENABLED": "1",
            "REGIME_FILTER_CRYPTO_ENABLED": "1",
            "REGIME_FILTER_LOG_ONLY": "1",
        }
        if extra:
            base.update(extra)
        return base

    def test_log_only_bull_short_returns_none(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("BULL"))):
                result = passes_regime_filter(CRYPTO_SHORT)
        self.assertIsNone(result)

    def test_log_only_bear_long_returns_none(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("BEAR"))):
                result = passes_regime_filter(CRYPTO_LONG)
        self.assertIsNone(result)


class TestRegimeFilterEnforceMode(unittest.TestCase):
    """REGIME_FILTER_ENABLED=1 + LOG_ONLY=0 → hard blocks wrong-side picks."""

    def _env(self, extra=None):
        base = {
            "REGIME_FILTER_ENABLED": "1",
            "REGIME_FILTER_CRYPTO_ENABLED": "1",
            "REGIME_FILTER_LOG_ONLY": "0",
        }
        if extra:
            base.update(extra)
        return base

    def test_bull_blocks_crypto_short(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("BULL"))):
                reason = passes_regime_filter(CRYPTO_SHORT)
        self.assertIsNotNone(reason)
        self.assertIn("BULL", reason)
        self.assertIn("SHORT", reason)

    def test_bull_allows_crypto_long(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("BULL"))):
                self.assertIsNone(passes_regime_filter(CRYPTO_LONG))

    def test_bear_blocks_crypto_long(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("BEAR"))):
                reason = passes_regime_filter(CRYPTO_LONG)
        self.assertIsNotNone(reason)
        self.assertIn("BEAR", reason)

    def test_bear_allows_crypto_short(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("BEAR"))):
                self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))

    def test_choppy_allows_both_directions(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("CHOPPY"))):
                self.assertIsNone(passes_regime_filter(CRYPTO_LONG))
                self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))

    def test_ranging_allows_both_directions(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._env()):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("RANGING"))):
                self.assertIsNone(passes_regime_filter(CRYPTO_LONG))
                self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))


class TestRegimeFilterPermissiveFallbacks(unittest.TestCase):
    """Missing or stale data → always permissive."""

    def _enforce_env(self):
        return {
            "REGIME_FILTER_ENABLED": "1",
            "REGIME_FILTER_CRYPTO_ENABLED": "1",
            "REGIME_FILTER_LOG_ONLY": "0",
        }

    def test_missing_file_is_permissive(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._enforce_env()):
            with patch("builtins.open", side_effect=OSError("not found")):
                self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))

    def test_stale_regime_report_is_permissive(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._enforce_env()):
            with patch("builtins.open", mock_open(read_data=_stale_regime("BULL"))):
                self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))

    def test_malformed_json_is_permissive(self):
        from audit_trail.regime_filter import passes_regime_filter
        with patch.dict(os.environ, self._enforce_env()):
            with patch("builtins.open", mock_open(read_data="{not valid json")):
                self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))


class TestRegimeFilterNonCryptoPermissive(unittest.TestCase):
    """Non-CRYPTO asset classes are always allowed (permissive stubs)."""

    def _enforce_env(self):
        return {
            "REGIME_FILTER_ENABLED": "1",
            "REGIME_FILTER_CRYPTO_ENABLED": "1",
            "REGIME_FILTER_LOG_ONLY": "0",
        }

    @patch("builtins.open", mock_open(read_data=_fresh_regime("BULL")))
    def _assert_permissive(self, asset_class: str):
        from audit_trail.regime_filter import passes_regime_filter
        pick = {"asset_class": asset_class, "direction": "SHORT", "id": "x"}
        with patch.dict(os.environ, self._enforce_env()):
            self.assertIsNone(passes_regime_filter(pick))

    def test_equity_permissive(self):    self._assert_permissive("EQUITY")
    def test_forex_permissive(self):     self._assert_permissive("FOREX")
    def test_commodity_permissive(self): self._assert_permissive("COMMODITY")
    def test_bond_permissive(self):      self._assert_permissive("BOND")
    def test_etf_permissive(self):       self._assert_permissive("ETF")
    def test_futures_permissive(self):   self._assert_permissive("FUTURES")


class TestRegimeFilterCryptoGateDisabled(unittest.TestCase):
    """Master ON but CRYPTO sub-gate OFF → crypto picks pass through."""

    def test_master_on_crypto_gate_off(self):
        from audit_trail.regime_filter import passes_regime_filter
        env = {
            "REGIME_FILTER_ENABLED": "1",
            "REGIME_FILTER_CRYPTO_ENABLED": "0",
            "REGIME_FILTER_LOG_ONLY": "0",
        }
        with patch.dict(os.environ, env):
            with patch("builtins.open", mock_open(read_data=_fresh_regime("BULL"))):
                self.assertIsNone(passes_regime_filter(CRYPTO_SHORT))


class TestB13QualityGatesHookRegression(unittest.TestCase):
    """Regression tests: B13 hook in passes_active_gate is graceful."""

    def _minimal_passing_pick(self) -> dict:
        """Return a pick dict that passes all existing gates on main."""
        return {
            "symbol": "BTCUSDT",
            "asset_class": "CRYPTO",
            "direction": "LONG",
            "side": "LONG",
            "strategy": "test_strategy",
            "source_system": "test",
            "score": 70,
            "id": "test_reg1",
            "timestamp": "2026-05-10T00:00:00Z",
            "trade_timeframe": "SCALP",
            "pick_type": "standard",
        }

    def test_hook_does_not_crash_when_feature_disabled(self):
        """With REGIME_FILTER_ENABLED unset, passes_active_gate must not raise."""
        from audit_trail.quality_gates import passes_active_gate
        os.environ.pop("REGIME_FILTER_ENABLED", None)
        pick = self._minimal_passing_pick()
        # Should not raise — just returns bool
        try:
            passes_active_gate(pick)
        except Exception as exc:
            self.fail(f"passes_active_gate raised unexpectedly: {exc}")

    def test_hook_exception_is_caught_gracefully(self):
        """If regime_filter raises any exception, the pick continues (permissive)."""
        from audit_trail import regime_filter as rf
        os.environ.pop("REGIME_FILTER_ENABLED", None)
        # Even if we enable the filter and it raises, passes_active_gate must not fail
        env = {
            "REGIME_FILTER_ENABLED": "1",
            "REGIME_FILTER_CRYPTO_ENABLED": "1",
            "REGIME_FILTER_LOG_ONLY": "0",
        }
        with patch.dict(os.environ, env):
            with patch.object(rf, "passes_regime_filter", side_effect=RuntimeError("boom")):
                from audit_trail.quality_gates import passes_active_gate
                try:
                    passes_active_gate(self._minimal_passing_pick())
                except Exception as exc:
                    self.fail(f"passes_active_gate raised unexpectedly: {exc}")


if __name__ == "__main__":
    unittest.main()
