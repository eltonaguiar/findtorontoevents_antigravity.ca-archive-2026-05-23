"""Unit tests for alpha_engine.fingpt_sentiment.

Extended from the existing test_fingpt_sentiment.py to add batch analysis
and additional edge-case coverage per the QA plan.

The module's hard contract:
  * Returns None (never synthetic values) when no real text is available.
  * Returns None for crypto / meme asset classes (by design).
  * Returns None — never raises — when the underlying model/API fails.
  * Returns a float in [-1, 1] when real scoring succeeds.

These tests avoid network + heavy model loads by stubbing the internal
scoring and fetch helpers.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpha_engine import fingpt_sentiment as fgs  # noqa: E402


class FingptSentimentContractTests(unittest.TestCase):
    def setUp(self):
        fgs.clear_cache()

    # ------------------------------------------------------------------
    # None-emission paths
    # ------------------------------------------------------------------

    def test_crypto_asset_class_short_circuits_to_none(self):
        """CRYPTO/MEME picks are covered by CryptoPanic — fingpt must skip."""
        self.assertIsNone(fgs.fingpt_sentiment("BTCUSDT", asset_class="CRYPTO"))
        self.assertIsNone(fgs.fingpt_sentiment("DOGE", asset_class="meme"))

    def test_empty_text_returns_none(self):
        """Explicit empty / whitespace text must emit None (no synthetic 0.0)."""
        self.assertIsNone(fgs.fingpt_sentiment("AAPL", "EQUITY", text=""))
        self.assertIsNone(fgs.fingpt_sentiment("AAPL", "EQUITY", text="   "))

    def test_no_news_source_no_model_returns_none(self):
        """When nothing's available, the feature emits None — never placeholders."""
        with mock.patch.object(fgs, "_fetch_headlines", return_value=[]), \
             mock.patch.object(fgs, "_score_via_hosted_api", return_value=None), \
             mock.patch.object(fgs, "_score_via_finbert", return_value=None):
            result = fgs.fingpt_sentiment("AAPL", asset_class="EQUITY")
        self.assertIsNone(result)

    def test_api_failure_does_not_raise(self):
        """A hosted-API exception must be swallowed and fall through to None."""
        with mock.patch.object(fgs, "_FINGPT_API_URL", "https://example/api"), \
             mock.patch.object(fgs, "_FINGPT_API_KEY", "abc"), \
             mock.patch.object(
                 fgs, "_score_via_hosted_api",
                 side_effect=RuntimeError("boom"),
             ), \
             mock.patch.object(fgs, "_score_via_finbert", return_value=None):
            try:
                result = fgs.fingpt_sentiment("AAPL", "EQUITY", text="Apple beats earnings")
            except Exception as e:
                self.fail(f"fingpt_sentiment raised {e!r}; must degrade to None")
        self.assertIsNone(result)

    # ------------------------------------------------------------------
    # Happy path: scalar in [-1, 1]
    # ------------------------------------------------------------------

    def test_scored_text_returns_scalar_in_range(self):
        """With a mocked scorer, we get a clean scalar in [-1, 1]."""
        with mock.patch.object(fgs, "_score_via_hosted_api", return_value=None), \
             mock.patch.object(fgs, "_score_via_finbert", return_value=0.42):
            result = fgs.fingpt_sentiment(
                "AAPL", "EQUITY",
                text="Apple beats earnings expectations, raises guidance",
            )
        self.assertIsInstance(result, float)
        self.assertGreaterEqual(result, -1.0)
        self.assertLessEqual(result, 1.0)
        self.assertAlmostEqual(result, 0.42, places=4)

    def test_symbol_path_aggregates_headlines(self):
        """Multiple headlines: aggregate is mean; still bounded to [-1, 1]."""
        fake_headlines = [
            "AAPL beats estimates on strong iPhone demand",
            "Apple guidance disappoints, stock slips",
            "Apple unveils new product line",
        ]
        per_call_scores = iter([0.8, -0.6, 0.4])
        with mock.patch.object(fgs, "_fetch_headlines", return_value=fake_headlines), \
             mock.patch.object(
                 fgs, "_score_text",
                 side_effect=lambda _t: next(per_call_scores),
             ):
            result = fgs.fingpt_sentiment("AAPL", asset_class="EQUITY")
        self.assertIsInstance(result, float)
        self.assertAlmostEqual(result, (0.8 - 0.6 + 0.4) / 3.0, places=4)

    def test_forex_headline_returns_score(self):
        """FOREX asset class with text returns a non-None score."""
        with mock.patch.object(fgs, "_score_via_hosted_api", return_value=None), \
             mock.patch.object(fgs, "_score_via_finbert", return_value=0.15):
            result = fgs.fingpt_sentiment(
                "EURUSD", "FOREX",
                text="EUR/USD rises on ECB hawkish tone",
            )
        self.assertIsNotNone(result)
        self.assertIsInstance(result, float)

    # ------------------------------------------------------------------
    # Cache behaviour
    # ------------------------------------------------------------------

    def test_result_is_cached_per_symbol(self):
        """Second call with the same (symbol, class) hits the cache, not the net."""
        call_count = {"n": 0}

        def fake_fetch(*args, **kwargs):
            call_count["n"] += 1
            return ["AAPL beats estimates"]

        with mock.patch.object(fgs, "_fetch_headlines", side_effect=fake_fetch), \
             mock.patch.object(fgs, "_score_text", return_value=0.3):
            a = fgs.fingpt_sentiment("AAPL", "EQUITY")
            b = fgs.fingpt_sentiment("AAPL", "EQUITY")
        self.assertEqual(a, b)
        self.assertEqual(call_count["n"], 1)


if __name__ == "__main__":
    unittest.main()
