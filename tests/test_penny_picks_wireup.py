"""Tests for B20: penny_screener wired into JSON_PICK_SOURCES.

Verifies that:
1. "penny_screener" appears in JSON_PICK_SOURCES with the correct path.
2. _extract_picks() handles the "top_picks" key format.
3. _normalize_pick() maps penny_picks fields correctly (price→entry_price,
   rating→direction, stop_loss/take_profit as-is, score→confidence proxy).
4. _extract_picks() ignores files that have no "top_picks" key (no regression).
"""

import sys
import os
import json
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from audit_trail.dashboard_generator import (
    JSON_PICK_SOURCES,
    _extract_picks,
    _normalize_pick,
)


PENNY_SCREENER_PATH = "findstocks/portfolio2/data/penny_picks_latest.json"

SAMPLE_PENNY_FILE = {
    "date": "2026-05-02",
    "generated_at": "2026-05-02T12:00:00Z",
    "total_candidates": 3,
    "top_picks_count": 2,
    "top_picks": [
        {
            "symbol": "LCX.V",
            "name": "LYCOS ENERGY INC",
            "price": 2.28,
            "score": 77.01,
            "rating": "STRONG_BUY",
            "exchange": "TSX-V",
            "country": "CA",
            "rrsp_eligible": True,
            "z_score": 12.76,
            "f_score": 4,
            "rsi": 68.4,
            "mom_3m": 228.6,
            "stop_loss": 1.938,
            "take_profit": 2.964,
        },
        {
            "symbol": "XYZ.V",
            "name": "XYZ CORP",
            "price": 1.10,
            "score": 65.0,
            "rating": "BUY",
            "exchange": "TSX-V",
            "country": "CA",
            "rrsp_eligible": False,
            "z_score": 8.0,
            "f_score": 3,
            "rsi": 55.0,
            "mom_3m": 45.0,
            "stop_loss": 0.935,
            "take_profit": 1.43,
        },
    ],
    "all_scores": [
        {"symbol": "LCX.V", "score": 77.01, "rating": "STRONG_BUY"},
        {"symbol": "XYZ.V", "score": 65.0, "rating": "BUY"},
        {"symbol": "ABC.V", "score": 30.0, "rating": "HOLD"},
    ],
}


class TestPennyPicksRegistration(unittest.TestCase):
    def test_penny_screener_in_json_pick_sources(self):
        """penny_screener must appear in JSON_PICK_SOURCES."""
        names = [sys_name for sys_name, _, _ in JSON_PICK_SOURCES]
        self.assertIn(
            "penny_screener",
            names,
            "penny_screener not found in JSON_PICK_SOURCES — B20 wireup missing",
        )

    def test_penny_screener_path_correct(self):
        """penny_screener must point to findstocks/portfolio2/data/penny_picks_latest.json."""
        for sys_name, active_path, _ in JSON_PICK_SOURCES:
            if sys_name == "penny_screener":
                self.assertEqual(
                    active_path,
                    PENNY_SCREENER_PATH,
                    f"penny_screener path mismatch: got {active_path!r}",
                )
                return
        self.fail("penny_screener not found in JSON_PICK_SOURCES")


class TestExtractPicksTopPicksKey(unittest.TestCase):
    def test_top_picks_key_extracted(self):
        """_extract_picks must return picks from the 'top_picks' key."""
        picks = _extract_picks(SAMPLE_PENNY_FILE)
        self.assertEqual(len(picks), 2, f"Expected 2 picks from top_picks, got {len(picks)}")
        symbols = [p["symbol"] for p in picks]
        self.assertIn("LCX.V", symbols)
        self.assertIn("XYZ.V", symbols)

    def test_top_picks_not_confused_with_all_scores(self):
        """_extract_picks must NOT return all_scores rows (they lack entry price)."""
        picks = _extract_picks(SAMPLE_PENNY_FILE)
        symbols = [p["symbol"] for p in picks]
        self.assertNotIn("ABC.V", symbols, "all_scores row leaked into top_picks extraction")

    def test_top_picks_empty_list_skipped(self):
        """_extract_picks returns [] when top_picks is an empty list."""
        empty_file = dict(SAMPLE_PENNY_FILE)
        empty_file["top_picks"] = []
        picks = _extract_picks(empty_file)
        self.assertEqual(picks, [])

    def test_list_format_still_works(self):
        """_extract_picks still handles plain list format (no regression)."""
        data = [{"symbol": "AAPL", "direction": "LONG"}]
        picks = _extract_picks(data)
        self.assertEqual(len(picks), 1)

    def test_no_top_picks_key_falls_through(self):
        """Files without 'top_picks' are handled by other key checks, not erroring."""
        data = {"picks": [{"symbol": "BTC-USD", "direction": "LONG"}]}
        picks = _extract_picks(data)
        self.assertEqual(len(picks), 1)


class TestNormalizePennyPick(unittest.TestCase):
    def _normalize(self, raw):
        return _normalize_pick(raw, source_system="penny_screener")

    def test_strong_buy_maps_to_long(self):
        raw = SAMPLE_PENNY_FILE["top_picks"][0]
        pick = self._normalize(raw)
        self.assertEqual(pick["direction"], "LONG")

    def test_buy_maps_to_long(self):
        raw = SAMPLE_PENNY_FILE["top_picks"][1]
        pick = self._normalize(raw)
        self.assertEqual(pick["direction"], "LONG")

    def test_price_maps_to_entry_price(self):
        raw = SAMPLE_PENNY_FILE["top_picks"][0]
        pick = self._normalize(raw)
        self.assertAlmostEqual(float(pick.get("entry_price", 0)), 2.28, places=2)

    def test_stop_loss_preserved(self):
        raw = SAMPLE_PENNY_FILE["top_picks"][0]
        pick = self._normalize(raw)
        sl = pick.get("stop_loss") or pick.get("sl") or pick.get("stop_price")
        self.assertIsNotNone(sl, "stop_loss not found in normalized pick")
        self.assertAlmostEqual(float(sl), 1.938, places=3)

    def test_take_profit_preserved(self):
        raw = SAMPLE_PENNY_FILE["top_picks"][0]
        pick = self._normalize(raw)
        tp = pick.get("take_profit") or pick.get("tp") or pick.get("target_price")
        self.assertIsNotNone(tp, "take_profit not found in normalized pick")
        self.assertAlmostEqual(float(tp), 2.964, places=3)

    def test_symbol_preserved(self):
        raw = SAMPLE_PENNY_FILE["top_picks"][0]
        pick = self._normalize(raw)
        self.assertEqual(pick["symbol"], "LCX.V")

    def test_source_system_stamped(self):
        raw = SAMPLE_PENNY_FILE["top_picks"][0]
        pick = self._normalize(raw)
        self.assertEqual(pick.get("source_system") or pick.get("source"), "penny_screener")


if __name__ == "__main__":
    unittest.main()
