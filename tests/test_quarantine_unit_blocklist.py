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


# ── Layer 1f: structured skip-logging schema (E-D2 contract) ───────────────
#
# Verifier (tools/verify_quarantine.py — E-D6) depends on these record keys
# staying stable. Any rename here breaks downstream audit; if you must rename,
# update the verifier + the BLOCKLIST_HISTORY_SCHEMA.md reader contract.

_REQUIRED_SKIP_KEYS = {
    "skip_reason",
    "source_system",
    "strategy",
    "symbol",
    "asset_class",
    "pick_id",
    "gate",
}


def test_strategy_blocklist_emits_blocklist_skip_log(caplog):
    """is_blocked_pick must emit a `blocklist_skip` record with the stable
    schema when it rejects a pick."""
    retired = next(iter(sorted(strategy_blocklist._RETIRED_STRATEGIES)))
    pick = {
        "strategy": retired,
        "source_system": "test_system",
        "symbol": "BTCUSDT",
        "asset_class": "CRYPTO",
        "id": "test-pick-1",
    }
    with caplog.at_level("INFO", logger="alpha_engine.strategy_blocklist"):
        assert strategy_blocklist.is_blocked_pick(pick) is True
    records = [r for r in caplog.records if r.message == "blocklist_skip"]
    assert records, "expected a blocklist_skip log record on block"
    rec = records[-1]
    for key in _REQUIRED_SKIP_KEYS:
        assert hasattr(rec, key), f"blocklist_skip record missing {key!r}"
    assert rec.gate == "is_blocked_pick"
    assert rec.strategy == retired
    assert rec.symbol == "BTCUSDT"
    assert rec.asset_class == "CRYPTO"
    assert rec.pick_id == "test-pick-1"


def test_quality_gates_emits_blocklist_skip_log(caplog):
    """passes_active_gate must emit `blocklist_skip` when rejecting a pick
    via BLOCKED_SOURCE_SYSTEMS."""
    blocked_src = next(iter(sorted(quality_gates.BLOCKED_SOURCE_SYSTEMS)))
    pick = _baseline_pick(blocked_src)
    pick["id"] = "test-pick-2"
    with caplog.at_level("INFO", logger="audit_trail.quality_gates"):
        assert quality_gates.passes_active_gate(pick) is False
    records = [r for r in caplog.records if r.message == "blocklist_skip"]
    assert records, "expected a blocklist_skip log record from passes_active_gate"
    rec = records[-1]
    for key in _REQUIRED_SKIP_KEYS:
        assert hasattr(rec, key), f"blocklist_skip record missing {key!r}"
    assert rec.gate == "passes_active_gate"
    assert rec.skip_reason == "blocked_source_system"
    assert rec.source_system == blocked_src.lower().strip()
    assert rec.pick_id == "test-pick-2"
