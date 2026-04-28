#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bar-replay regression tests for outcome_resolver (v2.1, 2026-04-28).

This file pins the eight required test cases for the
``fix/outcome-resolver-bar-replay-2026-04-28`` PR:

  1. TP touched at bar HIGH  (LONG)
  2. SL touched at bar LOW   (LONG)
  3. Gap-DOWN fills at bar OPEN (LONG SL gap)
  4. TP touched at bar LOW   (SHORT)
  5. SL touched at bar HIGH  (SHORT)
  6. Gap-UP fills at bar OPEN  (SHORT SL gap)
  7. WIN threshold rejects sub-10bp PnL on non-crypto (regression)
  8. Time-stop after N bars closes at last bar's CLOSE
  9. Crypto picks DO NOT flow through bar-replay (no regression to fwdval)
 10. Public API resolve_outcomes still works with no ohlc supplied (callers
     unchanged)

Reference: ``alpha_engine/outcome_resolver.py:_scan_ohlc_for_touch``
Memory:    ``feedback_noncrypto_resolver_live_close_bug.md``
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from alpha_engine import outcome_resolver as orv  # noqa: E402


def _bar(date: str, open_: float, high: float, low: float, close: float) -> dict:
    """Build an OHLC bar dict in the shape ``_scan_ohlc_for_touch`` expects."""
    return {"date": date, "open": open_, "high": high, "low": low, "close": close}


class TestBarReplayLong(unittest.TestCase):
    """LONG: TP via day_high, SL via day_low, and gap-DOWN OPEN fill."""

    def test_1_tp_touched_at_bar_high_long(self):
        # entry 100, TP 105, SL 95, bar HIGH=106 -> TP hit at 105 (intra-bar).
        bars = [_bar("2026-04-25", open_=101, high=106, low=99, close=104)]
        hit = orv._scan_ohlc_for_touch(
            bars, "LONG", tp=105.0, sl=95.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "TP_HIT_REPLAY")
        self.assertEqual(hit["price"], 105.0)
        self.assertFalse(hit["is_gap_fill"])

    def test_2_sl_touched_at_bar_low_long(self):
        # entry 100, TP 110, SL 95, bar LOW=94 -> SL hit at 95 (intra-bar).
        bars = [_bar("2026-04-25", open_=99, high=101, low=94, close=96)]
        hit = orv._scan_ohlc_for_touch(
            bars, "LONG", tp=110.0, sl=95.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "SL_HIT_REPLAY")
        self.assertEqual(hit["price"], 95.0)
        self.assertFalse(hit["is_gap_fill"])

    def test_3_gap_down_fills_at_bar_open_long(self):
        # entry 100, SL 95, but next bar OPENS at 92 (gap below SL).
        # Fill should be at OPEN=92 (worse than SL=95), is_gap_fill=True.
        bars = [_bar("2026-04-25", open_=92, high=93, low=88, close=91)]
        hit = orv._scan_ohlc_for_touch(
            bars, "LONG", tp=110.0, sl=95.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "SL_HIT_REPLAY")
        self.assertEqual(hit["price"], 92.0)
        self.assertTrue(hit["is_gap_fill"])

    def test_3b_gap_up_fills_at_bar_open_long_tp(self):
        # Bonus: gap UP through TP for a LONG. entry 100, TP 105,
        # bar OPENS at 108 (above TP) -> fill at OPEN=108, not TP=105.
        bars = [_bar("2026-04-25", open_=108, high=110, low=107, close=109)]
        hit = orv._scan_ohlc_for_touch(
            bars, "LONG", tp=105.0, sl=95.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "TP_HIT_REPLAY")
        self.assertEqual(hit["price"], 108.0)
        self.assertTrue(hit["is_gap_fill"])


class TestBarReplayShort(unittest.TestCase):
    """SHORT: TP via day_low, SL via day_high, and gap-UP OPEN fill."""

    def test_4_tp_touched_at_bar_low_short(self):
        # SHORT entry 100, TP 95, SL 105. Bar LOW=94 -> TP hit at 95.
        bars = [_bar("2026-04-25", open_=99, high=101, low=94, close=96)]
        hit = orv._scan_ohlc_for_touch(
            bars, "SHORT", tp=95.0, sl=105.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "TP_HIT_REPLAY")
        self.assertEqual(hit["price"], 95.0)
        self.assertFalse(hit["is_gap_fill"])

    def test_5_sl_touched_at_bar_high_short(self):
        # SHORT entry 100, TP 90, SL 105. Bar HIGH=106 -> SL hit at 105.
        bars = [_bar("2026-04-25", open_=101, high=106, low=99, close=104)]
        hit = orv._scan_ohlc_for_touch(
            bars, "SHORT", tp=90.0, sl=105.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "SL_HIT_REPLAY")
        self.assertEqual(hit["price"], 105.0)
        self.assertFalse(hit["is_gap_fill"])

    def test_6_gap_up_fills_at_bar_open_short(self):
        # SHORT entry 100, SL 105, bar OPENS at 108 (gap above SL).
        # Fill at OPEN=108 (worse than SL=105), is_gap_fill=True.
        bars = [_bar("2026-04-25", open_=108, high=110, low=107, close=109)]
        hit = orv._scan_ohlc_for_touch(
            bars, "SHORT", tp=90.0, sl=105.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "SL_HIT_REPLAY")
        self.assertEqual(hit["price"], 108.0)
        self.assertTrue(hit["is_gap_fill"])

    def test_6b_gap_down_fills_at_bar_open_short_tp(self):
        # Bonus: SHORT TP gap. entry 100, TP 95, bar OPENS at 92 (below TP).
        # Fill at OPEN=92 (better than TP=95), is_gap_fill=True.
        bars = [_bar("2026-04-25", open_=92, high=93, low=88, close=91)]
        hit = orv._scan_ohlc_for_touch(
            bars, "SHORT", tp=95.0, sl=105.0, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "TP_HIT_REPLAY")
        self.assertEqual(hit["price"], 92.0)
        self.assertTrue(hit["is_gap_fill"])


class TestNoiseThreshold10bp(unittest.TestCase):
    """Test 7: WIN threshold rejects sub-10bp PnL on non-crypto."""

    def test_7_sub_10bp_pnl_classifies_as_flat_for_forex(self):
        # Audit measured 63%/67% of FOREX/COMMODITY 'wins' were sub-10bp
        # resolver flicker. v2.1 must classify these as FLAT, not WON.
        for pnl in (0.00009, 0.0003, 0.0005, 0.0009):
            self.assertEqual(
                orv.classify_outcome(pnl, asset_class="FOREX"),
                "FLAT",
                f"FOREX {pnl*10000:.1f}bp must classify FLAT under 10bp floor",
            )
            self.assertEqual(
                orv.classify_outcome(pnl, asset_class="COMMODITY"),
                "FLAT",
                f"COMMODITY {pnl*10000:.1f}bp must classify FLAT under 10bp floor",
            )

    def test_7b_above_10bp_pnl_classifies_as_won(self):
        # Just above the floor (15bp) must still register as a real WIN.
        self.assertEqual(
            orv.classify_outcome(0.0015, asset_class="FOREX"), "WON",
        )
        # And LOSS for the negative side.
        self.assertEqual(
            orv.classify_outcome(-0.0015, asset_class="FOREX"), "LOST",
        )

    def test_7c_threshold_raised_from_v2_to_v2_1(self):
        # Pin the v2.1 raise: 5bp ('half floor') is now also FLAT.
        # Under v2 this would have been WON.
        self.assertEqual(
            orv.classify_outcome(0.0005, asset_class="FOREX"), "FLAT",
        )


class TestTimeStop(unittest.TestCase):
    """Test 8: time-stop after N bars closes at last bar's CLOSE."""

    def test_8_time_stop_after_n_bars_closes_at_last_close(self):
        # entry 100, TP 200, SL 50 (so neither will ever fire).
        # 5 bars, time_stop_bars=5 -> TIME_STOP_REPLAY at bar5 close=104.
        bars = [
            _bar("2026-04-21", 100, 102, 99, 101),
            _bar("2026-04-22", 101, 103, 100, 102),
            _bar("2026-04-23", 102, 104, 101, 103),
            _bar("2026-04-24", 103, 105, 102, 104),
            _bar("2026-04-25", 104, 106, 103, 104),
        ]
        hit = orv._scan_ohlc_for_touch(
            bars, "LONG", tp=200.0, sl=50.0,
            time_stop_bars=5, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "TIME_STOP_REPLAY")
        self.assertEqual(hit["price"], 104.0)
        self.assertEqual(hit["bar_date"], "2026-04-25")
        self.assertFalse(hit["is_gap_fill"])

    def test_8b_no_time_stop_returns_none_when_no_touch(self):
        # Without time_stop_bars, the legacy v2 behavior is preserved:
        # walk forever, return None if neither TP nor SL is touched.
        bars = [
            _bar("2026-04-21", 100, 102, 99, 101),
            _bar("2026-04-22", 101, 103, 100, 102),
        ]
        hit = orv._scan_ohlc_for_touch(
            bars, "LONG", tp=200.0, sl=50.0, entry_price=100.0,
        )
        self.assertIsNone(hit)

    def test_8c_time_stop_does_not_fire_when_tp_touched_first(self):
        # First bar already hits TP -> TP_HIT_REPLAY, time_stop never matters.
        bars = [
            _bar("2026-04-21", 100, 110, 99, 108),
            _bar("2026-04-22", 108, 109, 107, 108),
        ]
        hit = orv._scan_ohlc_for_touch(
            bars, "LONG", tp=105.0, sl=95.0,
            time_stop_bars=2, entry_price=100.0,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["reason"], "TP_HIT_REPLAY")
        self.assertEqual(hit["price"], 105.0)


class TestCryptoNotRoutedThroughBarReplay(unittest.TestCase):
    """Test 9: CRYPTO picks DO NOT flow through bar-replay.

    Crypto continues to use the legacy live-price branch in
    ``resolve_single_pick`` (ultimately routing to forward_validator's path
    in production). Bar-replay is non-crypto-only.
    """

    def test_9_crypto_pick_uses_live_price_path_when_no_ohlc(self):
        pick = {
            "symbol": "BTCUSDT",
            "asset_class": "CRYPTO",
            "direction": "LONG",
            "entry_price": 50000.0,
            "take_profit": 51000.0,
            "stop_loss":   49000.0,
        }
        # No ohlc_window provided. Crypto path should accept live_price and
        # close the pick — non-crypto would have refused (the bug fix).
        out = orv.resolve_single_pick(
            pick.copy(), live_price=51500.0, ohlc_window=None,
        )
        self.assertEqual(out["status"], "WON")
        self.assertEqual(out["exit_reason"], "TP_HIT_RESOLVED")
        self.assertAlmostEqual(out["exit_price"], 51000.0, places=2)
        self.assertNotIn("_resolver_v2_no_ohlc", out)
        self.assertNotIn("_resolver_v2_no_touch", out)

    def test_9b_crypto_pick_does_not_set_replay_flags(self):
        # Even if a CRYPTO pick somehow gets ohlc_window passed, the path
        # gating on _is_non_crypto/asset_class must keep crypto on live-price.
        pick = {
            "symbol": "ETHUSDT",
            "asset_class": "CRYPTO",
            "direction": "LONG",
            "entry_price": 3000.0,
            "take_profit": 3100.0,
            "stop_loss":   2900.0,
        }
        bars = [_bar("2026-04-25", open_=3050, high=3120, low=3040, close=3110)]
        out = orv.resolve_single_pick(
            pick.copy(), live_price=3120.0, ohlc_window=bars,
        )
        # Crypto path picks: live_price=3120 >= TP=3100 -> TP_HIT_RESOLVED at 3100.
        # Crucially, exit_reason must be TP_HIT_RESOLVED (live-price flavor),
        # NOT TP_HIT_REPLAY (bar-replay flavor).
        self.assertEqual(out["exit_reason"], "TP_HIT_RESOLVED")
        self.assertNotIn("_replay_bar_date", out)
        self.assertNotIn("_replay_is_gap_fill", out)


class TestExistingCallersUnchanged(unittest.TestCase):
    """Test 10: existing public-API callers (resolve_outcomes) still work.

    The production caller is ``alpha_engine/production_scanner.py`` calling
    ``run_outcome_resolver()``. It does NOT pass ohlc_window — that's fetched
    inside ``resolve_outcomes``. Verify the public API still accepts the
    legacy shape with no extra arguments.
    """

    def test_10_resolve_outcomes_accepts_legacy_call_shape(self):
        # No bars required — non-crypto path will flag retry, crypto goes to
        # live-price; both are valid resolved-shape outcomes.
        picks = [
            {
                "symbol": "EURUSD=X",
                "asset_class": "FOREX",
                "direction": "LONG",
                "entry_price": 1.10,
                "take_profit": 1.105,
                "stop_loss": 1.095,
                "exit_price": 1.10,   # exit==entry -> unresolved
                "pnl_pct": 0.0,
                "status": "CLOSED",
            },
        ]
        # fetch_prices=False so we don't make any network calls in unit tests.
        resolved = orv.resolve_outcomes(picks, fetch_prices=False, dry_run=False)
        self.assertIsInstance(resolved, list)
        # The pick may or may not be in resolved depending on retry-flag logic;
        # what matters is that the call did not raise.

    def test_10b_resolve_single_pick_legacy_shape_no_args(self):
        # Calling resolve_single_pick with NO live_price and NO ohlc_window
        # must not crash — non-crypto with neither input falls into the
        # RESOLVE_FAILED_BREAKEVEN path.
        pick = {
            "symbol": "EURUSD=X",
            "asset_class": "FOREX",
            "direction": "LONG",
            "entry_price": 1.10,
            "take_profit": 1.105,
            "stop_loss": 1.095,
            "status": "CLOSED",
        }
        out = orv.resolve_single_pick(pick.copy())
        # Either returns the breakeven-fallback shape (resolve_failed) or the
        # retry-flag shape; both are acceptable. The important assertion is
        # that the function did not raise and did not write a noise PnL.
        self.assertIsInstance(out, dict)
        # Status must NOT be WON — the bug we are fixing was bogus WON labels.
        self.assertNotEqual(out.get("status", ""), "WON")


if __name__ == "__main__":
    unittest.main(verbosity=2)
