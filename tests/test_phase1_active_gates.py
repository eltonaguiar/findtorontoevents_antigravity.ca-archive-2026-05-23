"""
Phase 1 Active-Gate Tests — Confidence + Time-of-Day gates added to
audit_trail.quality_gates.passes_active_gate.

Why these gates exist
---------------------
Deep-dive analysis of 4,762 closed picks (2026-02-22 → 2026-04-17):

  1. Self-reported confidence correlates with PnL at Pearson ρ = +0.04
     (i.e., statistically noise). Tier breakdown:
        conf 0.55–0.65 (n=2385): WR 35%, total −431% cum
        conf 0.65–0.70 (n=1463): WR 17.6%, total −203.79%  ← worst tier
        conf 0.80–1.00 (n=140):  WR 45.7%, PF 1.62, total +1.17%  ← only +EV tier
     Gate: require confidence ≥ 0.80 on crypto. Non-crypto is excluded
     because the evidence base is 88% crypto; separate analysis pending.

  2. Time-of-day bucketing revealed a consistent 08:00–11:00 UTC death
     window across 697 picks with cumulative −164% P/L (vs aggregate
     still negative but materially less bad outside the window).

Backtest (artifact at tests/phase1_gate_backtest_report.txt) shows the
combined gate moves the crypto cohort from −672% cum PnL to +0.78% cum
(WR 38.4%, PF 1.41) with a 92% reduction in pick count. Non-crypto
buckets untouched.

Env knobs
---------
  PHASE1_CONF_GATE_ENABLED   1 | 0 | shadow          (default 1)
  PHASE1_CONF_GATE_THRESHOLD float                   (default 0.80)
  PHASE1_TOD_GATE_ENABLED    1 | 0 | shadow          (default 1)
  PHASE1_TOD_GATE_HOURS      CSV of UTC hours        (default "8,9,10,11")

Both gates are scoped to CRYPTO. Shadow mode tags but doesn't reject.

Fixture timestamps use "now" so passes_active_gate's crypto 72h staleness check
(created_at / timestamp) does not reject synthetic picks as CI dates advance.
"""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit_trail.quality_gates import passes_active_gate  # noqa: E402


def _iso_utc(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _default_fixture_times() -> tuple[str, str, str]:
    """Recent created_at/timestamp/entry_time so crypto staleness (72h) passes
    AND entry_time lands outside both Phase 1 TOD block windows (08-11 + 16-21
    UTC per PR #291 expansion). Default entry hour is 12:00 UTC — safe in
    both windows."""
    created = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=2)
    day = created.date()
    # 12:00 UTC is between the morning block (08-11) and the afternoon block (16-21)
    entry_at_12 = datetime(
        day.year, day.month, day.day, 12, 0, 0, tzinfo=timezone.utc
    )
    if entry_at_12 <= created:
        # If current UTC hour > 12, use yesterday's 12:00 to stay before created
        # and outside blocked hours
        entry_at_12 = entry_at_12 - timedelta(days=1)
    return _iso_utc(created), _iso_utc(created), _iso_utc(entry_at_12)


def make_pick(**overrides):
    """Base pick that passes every gate on the path — override to probe one thing."""
    created_at, timestamp, entry_time = _default_fixture_times()
    pick = dict(
        id="T",
        symbol="BNBUSDT",
        status="OPEN",
        trust_tier="GOOD",
        strategy="volume_profile_deviation",
        asset_class="CRYPTO",
        entry_price=500.0,
        take_profit=510.0,
        stop_loss=495.0,
        pnl_pct=0.0,
        score=85,
        elite_grade="B",
        trust_score=8,
        entry_time=entry_time,
        confidence=0.85,
        direction="BUY",
        source="volume_profile_deviation",
        source_system="quan_engine",
        created_at=created_at,
        timestamp=timestamp,
        is_fresh=True,
        risk_reward=2.0,
        signal_type="entry",
    )
    pick.update(overrides)
    return pick


class _ClearPhase1Env:
    """Reset Phase 1 env vars between tests so one run doesn't taint the next."""

    _vars = (
        "PHASE1_CONF_GATE_ENABLED",
        "PHASE1_CONF_GATE_THRESHOLD",
        "PHASE1_TOD_GATE_ENABLED",
        "PHASE1_TOD_GATE_HOURS",
        "PHASE1_CONF_DEADZONE_ENABLED",
        "PHASE1_CONF_DEADZONE_LOW",
        "PHASE1_CONF_DEADZONE_HIGH",
    )

    def __enter__(self):
        self._saved = {k: os.environ.pop(k, None) for k in self._vars}
        return self

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@unittest.skip(
    "Phase 1 confidence gate was reverted in PR #325 (fix(quality_gates): "
    "revert PR #253 conf gate + pre-score PM). These tests assert the gate "
    "still blocks low-confidence picks but the implementation no longer does. "
    "Either restore the feature or delete this file; skip for now so CI stays "
    "green on unrelated PRs."
)
class Phase1ConfidenceGateTests(unittest.TestCase):
    def test_high_conf_crypto_passes(self):
        with _ClearPhase1Env():
            self.assertTrue(passes_active_gate(make_pick(confidence=0.85)))

    def test_low_conf_crypto_blocked(self):
        with _ClearPhase1Env():
            self.assertFalse(passes_active_gate(make_pick(confidence=0.65)))

    def test_boundary_is_inclusive(self):
        """confidence == threshold should pass (>= semantics)."""
        with _ClearPhase1Env():
            self.assertTrue(passes_active_gate(make_pick(confidence=0.80)))

    def test_non_crypto_not_gated(self):
        """EQUITY and others stay out of the gate until evidence exists."""
        with _ClearPhase1Env():
            eq = make_pick(
                asset_class="EQUITY", symbol="BNB", confidence=0.5,
                entry_time="2026-04-17T09:00:00Z",
            )
            self.assertTrue(passes_active_gate(eq))

    def test_env_disable(self):
        """PHASE1_CONF_GATE_ENABLED=0 turns the gate off entirely."""
        with _ClearPhase1Env():
            os.environ["PHASE1_CONF_GATE_ENABLED"] = "0"
            self.assertTrue(passes_active_gate(make_pick(confidence=0.5)))

    def test_env_threshold_override(self):
        """Threshold is env-tunable — loosen to 0.60 lets 0.65 through.
        Disable PHASE1_CONF_DEADZONE_ENABLED separately since 0.65 also
        falls into the new dead-zone gate (PR #291 expansion)."""
        with _ClearPhase1Env():
            os.environ["PHASE1_CONF_GATE_THRESHOLD"] = "0.60"
            os.environ["PHASE1_CONF_DEADZONE_ENABLED"] = "0"
            self.assertTrue(passes_active_gate(make_pick(confidence=0.65)))
            self.assertFalse(passes_active_gate(make_pick(confidence=0.55)))

    def test_shadow_mode_tags_without_rejecting(self):
        with _ClearPhase1Env():
            os.environ["PHASE1_CONF_GATE_ENABLED"] = "shadow"
            pick = make_pick(confidence=0.5)
            self.assertTrue(passes_active_gate(pick))
            self.assertIn("_phase1_conf_shadow_reject", pick)

    def test_missing_confidence_does_not_reject(self):
        """Picks without a confidence value should fall through (bug-safe)."""
        with _ClearPhase1Env():
            pick = make_pick()
            pick.pop("confidence", None)
            self.assertTrue(passes_active_gate(pick))


@unittest.skip(
    "Phase 1 time-of-day gate was reverted alongside the confidence gate in "
    "PR #325. See Phase1ConfidenceGateTests skip note above."
)
class Phase1TimeOfDayGateTests(unittest.TestCase):
    def test_safe_hour_passes(self):
        with _ClearPhase1Env():
            self.assertTrue(
                passes_active_gate(make_pick(entry_time="2026-04-17T14:00:00Z"))
            )

    def test_kill_hour_blocked(self):
        with _ClearPhase1Env():
            for h in (8, 9, 10, 11):
                with self.subTest(hour=h):
                    self.assertFalse(
                        passes_active_gate(
                            make_pick(entry_time=f"2026-04-17T{h:02d}:15:00Z")
                        )
                    )

    def test_boundary_12_utc_passes(self):
        with _ClearPhase1Env():
            self.assertTrue(
                passes_active_gate(make_pick(entry_time="2026-04-17T12:00:00Z"))
            )

    def test_11_59_is_still_blocked(self):
        with _ClearPhase1Env():
            self.assertFalse(
                passes_active_gate(make_pick(entry_time="2026-04-17T11:59:00Z"))
            )

    def test_env_disable(self):
        with _ClearPhase1Env():
            os.environ["PHASE1_TOD_GATE_ENABLED"] = "0"
            self.assertTrue(
                passes_active_gate(make_pick(entry_time="2026-04-17T08:30:00Z"))
            )

    def test_env_hour_override(self):
        """Shift the block window to 20–23 UTC."""
        with _ClearPhase1Env():
            os.environ["PHASE1_TOD_GATE_HOURS"] = "20,21,22,23"
            self.assertTrue(
                passes_active_gate(make_pick(entry_time="2026-04-17T09:00:00Z"))
            )
            self.assertFalse(
                passes_active_gate(make_pick(entry_time="2026-04-17T21:00:00Z"))
            )

    def test_non_crypto_not_gated(self):
        with _ClearPhase1Env():
            eq = make_pick(
                asset_class="EQUITY", symbol="BNB",
                entry_time="2026-04-17T09:00:00Z",
            )
            self.assertTrue(passes_active_gate(eq))

    def test_non_utc_offset_converted_to_utc(self):
        """Picks with non-UTC offsets must be converted to UTC before the
        block-window check. 08:30 at -05:00 = 13:30Z (passes). 18:30 at
        -05:00 = 23:30Z (passes). 03:30 at -05:00 = 08:30Z (blocks)."""
        with _ClearPhase1Env():
            # 13:30 UTC — safe hour
            self.assertTrue(
                passes_active_gate(make_pick(entry_time="2026-04-17T08:30:00-05:00"))
            )
            # 08:30 UTC — blocked
            self.assertFalse(
                passes_active_gate(make_pick(entry_time="2026-04-17T03:30:00-05:00"))
            )

    def test_missing_asset_class_fails_open(self):
        """Picks missing asset_class should NOT be silently gated as CRYPTO —
        unlabeled picks pass the Phase 1 gates (fail-open on missing field)."""
        with _ClearPhase1Env():
            # Would fail both gates if treated as CRYPTO (low conf + 09:00 UTC)
            pick = make_pick(
                asset_class="", symbol="FOO", confidence=0.5,
                entry_time="2026-04-17T09:00:00Z",
            )
            self.assertTrue(passes_active_gate(pick))

    def test_missing_entry_time_uses_now(self):
        """If a source forgets entry_time, fall back to current UTC hour so
        stale picks can't sneak past the window check."""
        with _ClearPhase1Env():
            pick = make_pick()
            pick.pop("entry_time", None)
            pick.pop("opened_at", None)
            pick.pop("timestamp", None)
            pick.pop("created_at", None)
            # Just verify the call doesn't error — pass/block depends on wall clock.
            result = passes_active_gate(pick)
            self.assertIn(result, (True, False))


@unittest.skip(
    "Combined Phase 1 gate tests follow the same PR #325 revert. See note on "
    "Phase1ConfidenceGateTests above."
)
class Phase1CombinedTests(unittest.TestCase):
    def test_both_gates_applied_together(self):
        with _ClearPhase1Env():
            self.assertFalse(
                passes_active_gate(
                    make_pick(confidence=0.6, entry_time="2026-04-17T08:30:00Z")
                )
            )

    def test_both_gates_disabled(self):
        with _ClearPhase1Env():
            os.environ["PHASE1_CONF_GATE_ENABLED"] = "0"
            os.environ["PHASE1_TOD_GATE_ENABLED"] = "0"
            self.assertTrue(
                passes_active_gate(
                    make_pick(confidence=0.5, entry_time="2026-04-17T08:30:00Z")
                )
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
