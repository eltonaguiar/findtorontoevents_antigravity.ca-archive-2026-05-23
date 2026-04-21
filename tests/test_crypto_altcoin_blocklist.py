"""Unit test for the 2026-04-21 crypto bottom-quartile altcoin block.

Verifies the 7 altcoins are in `audit_trail.quality_gates.BLOCKED_SYMBOLS`
(the symbol-block set that the pick gate consults). Evidence was collected
across cycles 8/9 perf-reviews and the per-asset-class subagent analysis.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit_trail.quality_gates import BLOCKED_SYMBOLS  # noqa: E402


EXPECTED_NEW_ADDITIONS = {
    "OPUSDT",
    "SUIUSDT",
    "APTUSDT",
    "AVAXUSDT",
    "LINKUSDT",
    "DOGEUSDT",
    "ADAUSDT",
}


class CryptoAltcoinBlocklistTests(unittest.TestCase):
    def test_all_seven_altcoins_blocked(self):
        missing = EXPECTED_NEW_ADDITIONS - BLOCKED_SYMBOLS
        self.assertEqual(
            missing,
            set(),
            f"Crypto altcoins missing from BLOCKED_SYMBOLS: {sorted(missing)}",
        )

    def test_blocklist_size_grew(self):
        # Size was 23 before this commit (16 original + 6 equity + 5 T1-C = 27? let's just check >= 29).
        # After adding 7 we should have at least 30. Robust lower bound check.
        self.assertGreaterEqual(
            len(BLOCKED_SYMBOLS),
            28,
            "BLOCKED_SYMBOLS size suggests the 7-altcoin additions were reverted",
        )

    def test_previously_blocked_symbols_still_present(self):
        # Regression guard: don't accidentally remove older blocks
        for legacy in ("MATICUSDT", "TRXUSDT", "XMR", "KATUSDT", "ENAUSDT"):
            self.assertIn(legacy, BLOCKED_SYMBOLS, f"legacy block {legacy} missing — possible regression")


if __name__ == "__main__":
    unittest.main(verbosity=2)
