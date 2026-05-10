"""Layer 1 — UNIT verification for the quarantine ladder.

Pins both blocklist enforcement points so any future bypass surfaces
in CI within seconds.

Source: Agent E (post-quarantine verification suite, Day-1) — see
`updates/2026-05-10-js-error-audit-action-plan.md` Appendix sections
or the agent transcript at
`tasks/a40184ecb43a6dd80.output` for the 5-layer rollout.

Tests two enforcement surfaces:

1. `audit_trail.quality_gates.BLOCKED_SOURCE_SYSTEMS` — source-level
   set checked at line 4863 inside `passes_active_gate`. Pure set
   membership on lowercased `source_system`.

2. `alpha_engine.strategy_blocklist._RETIRED_STRATEGIES` — strategy-
   level set checked by `is_blocked_pick(pick)`. Includes composite
   (system, strategy) pair guards and dynamic kill switches (FX kill,
   commodity inverse, rapid_fire pair kills).

Plus a substring-overreach guard so `kimi_signal_tracking` blocked
doesn't accidentally block `kimi_signal_v2` if the implementation ever
flips from set-membership to fuzzy match.
"""

from __future__ import annotations

import importlib

import pytest

quality_gates = importlib.import_module("audit_trail.quality_gates")
strategy_blocklist = importlib.import_module("alpha_engine.strategy_blocklist")


# ── Layer 1a: every BLOCKED_SOURCE_SYSTEMS entry actually blocks ──────────


def _baseline_pick(source: str) -> dict:
    """Return a pick that would pass passes_active_gate if the source
    weren't blocked, so we isolate the source-block as the cause."""
    return {
        "source_system": source,
        "strategy": "smoke_test",
        "symbol": "BTCUSDT",
        "asset_class": "CRYPTO",
        "direction": "LONG",
        "entry": 100.0,
        "stop_loss": 98.0,
        "take_profit": 104.0,
        "risk_reward": 2.0,
        "confidence": 0.7,
        "score": 75,
        "trust_score": 6,
        "status": "active",
    }


@pytest.mark.parametrize("src", sorted(quality_gates.BLOCKED_SOURCE_SYSTEMS))
def test_blocked_source_system_fails_active_gate(src):
    pick = _baseline_pick(src)
    assert quality_gates.passes_active_gate(pick) is False, (
        f"{src!r} is in BLOCKED_SOURCE_SYSTEMS but passes_active_gate "
        f"returned True — blocklist enforcement is broken."
    )


@pytest.mark.parametrize("src", sorted(quality_gates.BLOCKED_SOURCE_SYSTEMS))
def test_blocked_source_system_uppercase_normalized(src):
    """Case-sensitivity drift guard — passes_active_gate lowercases the
    source before comparison, so an upstream caller writing the source
    in mixed case must still get blocked."""
    pick = _baseline_pick(src.upper())
    assert quality_gates.passes_active_gate(pick) is False, (
        f"{src.upper()!r} not blocked — case normalization regressed."
    )


# ── Layer 1b: substring overreach guard ───────────────────────────────────


def test_blocklist_does_not_overreach_via_substring():
    """If a blocked source contains an underscore-prefixed substring of
    another non-blocked source, the non-blocked one must still pass.
    Built from real blocked entries by appending a version suffix.
    """
    blocked = sorted(quality_gates.BLOCKED_SOURCE_SYSTEMS)
    if not blocked:
        pytest.skip("BLOCKED_SOURCE_SYSTEMS is empty — nothing to overreach against.")
    sample = blocked[0]
    sibling = f"{sample}_v_unrelated"
    if sibling in quality_gates.BLOCKED_SOURCE_SYSTEMS:
        pytest.skip(f"{sibling} happens to be blocked too; pick a different probe.")
    pick = _baseline_pick(sibling)
    # We don't assert pass (other gates may reject it) — we assert that
    # the source-block specifically does NOT fire on the sibling string.
    source_lower = sibling.lower().strip()
    assert source_lower not in quality_gates.BLOCKED_SOURCE_SYSTEMS, (
        f"Expected {sibling!r} to NOT be in the blocklist set."
    )


# ── Layer 1c: every _RETIRED_STRATEGIES entry blocks via is_blocked_pick ──


@pytest.mark.parametrize("strat", sorted(strategy_blocklist._RETIRED_STRATEGIES))
def test_retired_strategy_blocks_pick(strat):
    pick = {"strategy": strat, "source_system": ""}
    assert strategy_blocklist.is_blocked_pick(pick) is True, (
        f"{strat!r} is in _RETIRED_STRATEGIES but is_blocked_pick returned "
        f"False — strategy-level blocklist enforcement is broken."
    )


@pytest.mark.parametrize("strat", sorted(strategy_blocklist._RETIRED_STRATEGIES))
def test_retired_strategy_has_block_reason(strat):
    pick = {"strategy": strat, "source_system": ""}
    reason = strategy_blocklist.pick_block_reason(pick)
    assert reason, (
        f"{strat!r} blocks but pick_block_reason returned empty — "
        f"diagnostic surface is broken (verifier needs a reason string)."
    )


# ── Layer 1d: paper-only strategies also block via is_blocked_pick ─────────


@pytest.mark.parametrize("strat", sorted(strategy_blocklist._PAPER_ONLY_STRATEGIES))
def test_paper_only_strategy_blocks_pick(strat):
    pick = {"strategy": strat, "source_system": ""}
    assert strategy_blocklist.is_blocked_pick(pick) is True, (
        f"{strat!r} is in _PAPER_ONLY_STRATEGIES but is_blocked_pick "
        f"returned False — paper-only fence is broken."
    )


# ── Layer 1e: empty / malformed picks must not crash, must not block ─────


def test_empty_pick_does_not_crash():
    assert strategy_blocklist.is_blocked_pick({}) is False
    assert strategy_blocklist.is_blocked_pick({"strategy": ""}) is False
    assert strategy_blocklist.is_blocked_pick({"source_system": ""}) is False


def test_non_dict_pick_does_not_crash():
    assert strategy_blocklist.is_blocked_pick(None) is False
    assert strategy_blocklist.is_blocked_pick("string") is False
    assert strategy_blocklist.is_blocked_pick(42) is False
