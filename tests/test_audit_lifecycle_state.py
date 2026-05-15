"""Mercury2 P1/#6 — class lifecycle state-machine payload contract.

Pins the stamping done in audit_trail/dashboard_generator.py: every
asset_class_health card must carry `lifecycle_state`, `lifecycle_reason`,
`next_gate` fields. State must be one of the allowed enum values. The
state must be consistent with sizing_allowed.

States in transition order: blocked → rehab → candidate → shadow → micro_live → scaled.
micro_live and scaled are RESERVED (operator-opt-in only); auto-stamper
caps at shadow until config/class_lifecycle_state.json exists with explicit
human approval.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"

VALID_STATES = {"blocked", "rehab", "candidate", "shadow", "micro_live", "scaled", "unknown"}
AUTO_STAMPED_STATES = {"blocked", "rehab", "candidate", "shadow", "unknown"}


def _load_payload():
    if not PAYLOAD.is_file():
        pytest.skip(f"dashboard_data.json absent at {PAYLOAD}")
    return json.loads(PAYLOAD.read_text(encoding="utf-8"))


def test_lifecycle_state_present_on_every_card():
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")

    has_lifecycle = [ac for ac, c in ach.items() if isinstance(c, dict) and "lifecycle_state" in c]
    if not has_lifecycle:
        pytest.skip(
            "No card carries lifecycle_state yet. Will populate after the "
            "Mercury2 P1/#6 commit lands + one dashboard refresh runs."
        )

    for ac, card in ach.items():
        if not isinstance(card, dict):
            continue
        for fld in ("lifecycle_state", "lifecycle_reason", "next_gate"):
            assert fld in card, f"{ac}: missing {fld}"
        assert card["lifecycle_state"] in VALID_STATES, (
            f"{ac}: lifecycle_state={card['lifecycle_state']!r} not in {sorted(VALID_STATES)}"
        )


def test_auto_stamper_does_not_promote_to_micro_live_or_scaled():
    """Promotion to micro_live / scaled requires explicit operator opt-in via
    config/class_lifecycle_state.json which doesn't exist yet. Auto-stamper
    must cap at shadow."""
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    if not any("lifecycle_state" in (c if isinstance(c, dict) else {}) for c in ach.values()):
        pytest.skip("lifecycle_state not yet stamped")
    config_path = REPO_ROOT / "config" / "class_lifecycle_state.json"
    if config_path.is_file():
        pytest.skip("operator override config exists — auto-stamper cap rule does not apply")
    for ac, card in ach.items():
        if not isinstance(card, dict) or "lifecycle_state" not in card:
            continue
        assert card["lifecycle_state"] in AUTO_STAMPED_STATES, (
            f"{ac}: lifecycle_state={card['lifecycle_state']!r} requires operator "
            f"opt-in via config/class_lifecycle_state.json, which doesn't exist."
        )


def test_blocked_and_rehab_must_have_sizing_allowed_false():
    """If a card is in blocked or rehab state, sizing_allowed=true is a
    self-contradiction — the gates that drive blocked/rehab also drive
    sizing_allowed=false."""
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    if not any("lifecycle_state" in (c if isinstance(c, dict) else {}) for c in ach.values()):
        pytest.skip("lifecycle_state not yet stamped")
    violations = []
    for ac, card in ach.items():
        if not isinstance(card, dict):
            continue
        state = card.get("lifecycle_state")
        sa = card.get("sizing_allowed")
        if state in {"blocked", "rehab"} and sa is True:
            violations.append(f"{ac}: lifecycle_state={state} but sizing_allowed=True")
    assert not violations, "\n  ".join(violations)
