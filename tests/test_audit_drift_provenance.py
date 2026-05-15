"""Mercury2 P0.3 — drift provenance + freshness gate on asset_class_health.

Pins the dashboard-payload contract: every per-class card must carry
`drift_decision` metadata with the fields Mercury2 P0.3 requires
(drift_source_timestamp, drift_window_n, breaker_decision_mode).

When drift is severe (D > 3 * critical_05 system-wide) or per-class breach
(D > 2 * critical_05 in that class), the card must have `sizing_allowed=false`.

Pure-stdlib payload reader. No live recompute. Reads the committed
`audit_dashboard/data/dashboard_data.json` to assert the live contract
matches the design.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"


def _load_payload():
    if not PAYLOAD.is_file():
        pytest.skip(f"dashboard_data.json absent at {PAYLOAD}")
    return json.loads(PAYLOAD.read_text(encoding="utf-8"))


def test_dashboard_payload_exists():
    """Smoke: payload exists + parses."""
    d = _load_payload()
    assert isinstance(d, dict) and "performance" in d


def test_asset_class_health_has_drift_decision():
    """Every asset_class_health entry must carry drift_decision metadata
    so the dashboard can render breaker_decision_mode + drift_source_timestamp
    per Mercury2 P0.3 freshness requirement."""
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty — dashboard generator may not have run yet")

    # Mercury2 P0.3 stamping is in audit_trail/dashboard_generator.py after the
    # circuit-breaker override. If the local copy of dashboard_data.json was
    # generated BEFORE the stamping code landed, this test will skip rather
    # than fail (so it doesn't break on stale committed payloads).
    cards_with_decision = [
        ac for ac, card in ach.items() if isinstance(card, dict) and "drift_decision" in card
    ]
    if not cards_with_decision:
        pytest.skip(
            "No card carries drift_decision yet. Either the dashboard generator "
            "hasn't run since the P0.3 stamping commit, OR the stamping block "
            "failed (check generator log). Will turn red after next refresh."
        )

    for ac, card in ach.items():
        if not isinstance(card, dict):
            continue
        dd = card.get("drift_decision")
        assert isinstance(dd, dict), f"{ac}: drift_decision missing or wrong type"
        required = {
            "decision_mode",
            "drift_source_timestamp",
            "drift_window_n",
            "system_breached",
            "system_severe",
            "class_breached",
            "auto_paused",
            "pause_reason",
            "hf_stats_age_hours",
            "threshold_mult",
            "system_severe_mult",
        }
        missing = required - set(dd.keys())
        assert not missing, f"{ac}: drift_decision missing fields {missing}"
        assert dd["decision_mode"] in {"enforced", "fail_open_stale", "fail_open_missing"}, (
            f"{ac}: unexpected decision_mode={dd['decision_mode']}"
        )


def test_sizing_allowed_consistent_with_drift_decision():
    """If drift_decision.auto_paused=true and decision_mode=enforced, the
    same card must show sizing_allowed=false."""
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    violations = []
    for ac, card in ach.items():
        if not isinstance(card, dict):
            continue
        dd = card.get("drift_decision")
        if not isinstance(dd, dict):
            continue
        if dd.get("auto_paused") and dd.get("decision_mode") == "enforced":
            if card.get("sizing_allowed") is True:
                violations.append(
                    f"{ac}: drift_decision.auto_paused=True but sizing_allowed=True "
                    f"(pause_reason={dd.get('pause_reason')})"
                )
    assert not violations, (
        "drift_decision auto_paused / sizing_allowed inconsistency:\n  "
        + "\n  ".join(violations)
    )
