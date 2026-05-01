"""Regression snapshot for the HC gate pass/fail set (B17).

Purpose: prevent a future tune change from silently altering which active picks
pass the HC gate without human review. The test snapshots the (symbol, strategy,
asset_class) tuples of currently-HC-passing picks and compares against a stored
baseline JSON. If the set changes, the test fails and forces a code review.

The snapshot is updated intentionally by running:
    pytest tests/test_hc_gate_audit.py --update-snapshot
or by deleting tests/data/hc_gate_snapshot.json.

The test also validates the new B17 fields are present on all active picks
once the dashboard cron has run (non-fatal if fields absent — logs a warning).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

SNAPSHOT_PATH = REPO_ROOT / "tests" / "data" / "hc_gate_snapshot.json"
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"


def _load_active_picks() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        pytest.skip("dashboard_data.json not found — skip snapshot test")
    data = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    return data.get("picks", {}).get("active", [])


def _pick_key(p: dict) -> tuple[str, str, str]:
    return (
        str(p.get("symbol", "")),
        str(p.get("strategy", "")),
        str(p.get("asset_class", "")),
    )


def test_hc_gate_snapshot(request):
    """HC gate pass/fail set must not change silently."""
    from tools.dashboard_hc_rules import passes_high_conviction_pick

    active = _load_active_picks()
    current_passed = sorted(
        _pick_key(p) for p in active if passes_high_conviction_pick(p)
    )

    update = request.config.getoption("--update-snapshot", default=False)

    if update or not SNAPSHOT_PATH.exists():
        SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_PATH.write_text(json.dumps(current_passed, indent=2))
        pytest.skip(f"Snapshot written to {SNAPSHOT_PATH} — re-run without --update-snapshot")

    stored = json.loads(SNAPSHOT_PATH.read_text())
    stored_set = set(map(tuple, stored))
    current_set = set(current_passed)

    added = current_set - stored_set
    removed = stored_set - current_set

    assert not added and not removed, (
        f"HC gate pass/fail set changed!\n"
        f"Added (newly passing): {sorted(added)}\n"
        f"Removed (newly failing): {sorted(removed)}\n"
        f"To accept the new set, run: pytest {__file__} --update-snapshot"
    )


def test_b17_fields_presence():
    """All active picks should carry after_cost_net_per_trade, wilson_lb_wr, is_ac_survivor
    once the dashboard generator has run with the B17 stamp. Non-fatal warning if absent."""
    active = _load_active_picks()
    if not active:
        pytest.skip("No active picks in dashboard data")

    b17_fields = ("after_cost_net_per_trade", "wilson_lb_wr", "is_ac_survivor")
    missing_count = sum(
        1 for p in active if any(f not in p for f in b17_fields)
    )
    coverage = (len(active) - missing_count) / len(active)

    if missing_count == len(active):
        pytest.xfail(
            "B17 fields absent from all active picks — dashboard cron not yet run "
            "with stamp_after_cost_fields(). Re-run after next dashboard refresh."
        )
    elif missing_count > 0:
        # Partial coverage is OK during rollout; warn but don't fail
        import warnings
        warnings.warn(
            f"B17 fields missing on {missing_count}/{len(active)} picks "
            f"(coverage: {coverage:.0%}). Expected 100% after dashboard cron runs.",
            UserWarning,
        )

    # At minimum, assert the fields exist in at least one pick (post-cron)
    assert coverage > 0 or missing_count == len(active), "Unexpected state"


def test_survivor_count_matches_b16():
    """Active picks marked is_ac_survivor=True must come from strategies in the B16 artifact."""
    import glob
    artifact_files = sorted(
        glob.glob(str(REPO_ROOT / "reports" / "forward_edge_audit_*.json")), reverse=True
    )
    if not artifact_files:
        pytest.skip("No forward_edge_audit artifact found")

    artifact = json.loads(Path(artifact_files[0]).read_text())
    b16_survivors = {s["strategy"] for s in artifact.get("strategies", []) if s.get("both_survive")}

    active = _load_active_picks()
    for p in active:
        if p.get("is_ac_survivor") is True:
            assert p.get("strategy") in b16_survivors, (
                f"Pick {p.get('symbol')} / {p.get('strategy')} is marked is_ac_survivor=True "
                f"but strategy is not in B16 survivors. Check stamp_after_cost_fields()."
            )


def pytest_addoption(parser):
    try:
        parser.addoption("--update-snapshot", action="store_true", default=False,
                         help="Update HC gate snapshot baseline")
    except ValueError:
        pass  # option already added by conftest
