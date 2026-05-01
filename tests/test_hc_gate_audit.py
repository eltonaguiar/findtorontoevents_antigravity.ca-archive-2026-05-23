"""
tests/test_hc_gate_audit.py — B17

Regression snapshot: for each currently-active pick, records HC pass/fail
so a future gate change can't silently alter the set without a test failure.

The HC pass set is computed against the CURRENT dashboard_data.json.
If the set changes (picks added/removed, gate params changed), this test
fails with a diff so the operator can review before merging.

The snapshot is stored as tests/data/hc_gate_snapshot.json.
If the file doesn't exist, it is generated on first run (no assertion).
Run with REGEN_HC_SNAPSHOT=1 to force regeneration.
"""
import json
import os
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO))

SNAPSHOT_PATH = REPO / "tests" / "data" / "hc_gate_snapshot.json"
DASHBOARD_DATA = REPO / "audit_dashboard" / "data" / "dashboard_data.json"


def _load_active_picks():
    try:
        d = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
        return d.get("picks", {}).get("active", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _run_hc_gate(picks):
    from tools.hc_gates_python import passes_high_conviction_pick
    results = {}
    for p in picks:
        pid = p.get("id") or f"{p.get('symbol')}-{p.get('strategy')}"
        results[pid] = passes_high_conviction_pick(p)
    return results


class TestHcGateAudit(unittest.TestCase):

    def test_snapshot_consistent(self):
        active = _load_active_picks()
        if not active:
            self.skipTest("No active picks in dashboard_data.json")

        current = _run_hc_gate(active)
        n_pass = sum(1 for v in current.values() if v)
        n_total = len(current)

        regen = os.environ.get("REGEN_HC_SNAPSHOT", "0") == "1"

        if not SNAPSHOT_PATH.exists() or regen:
            SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
            snap = {
                "generated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
                "n_active": n_total,
                "n_hc_pass": n_pass,
                "results": current,
            }
            SNAPSHOT_PATH.write_text(json.dumps(snap, indent=2), encoding="utf-8")
            self.skipTest(f"Snapshot generated: {n_pass}/{n_total} picks pass HC gate")

        snap = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        prev = snap.get("results", {})

        # Find changed picks
        flipped_on = [k for k, v in current.items() if v and not prev.get(k, False)]
        flipped_off = [k for k, v in current.items() if not v and prev.get(k, True)]

        # New picks not in snapshot are allowed (gate is correct by construction)
        new_picks = [k for k in current if k not in prev]
        removed_picks = [k for k in prev if k not in current]

        if flipped_on or flipped_off:
            self.fail(
                f"HC gate pass/fail changed for {len(flipped_on)+len(flipped_off)} picks.\n"
                f"  Flipped ON (now pass HC, previously failed): {flipped_on[:10]}\n"
                f"  Flipped OFF (now fail HC, previously passed): {flipped_off[:10]}\n"
                f"  New picks (not in snapshot): {len(new_picks)}\n"
                f"  Removed picks: {len(removed_picks)}\n"
                "Run REGEN_HC_SNAPSHOT=1 python -m pytest tests/test_hc_gate_audit.py "
                "to accept the new gate set."
            )

    def test_at_least_one_pick_passes_hc(self):
        """Sanity check: HC gate is not misconfigured to reject everything."""
        active = _load_active_picks()
        if not active:
            self.skipTest("No active picks in dashboard_data.json")
        current = _run_hc_gate(active)
        n_pass = sum(1 for v in current.values() if v)
        self.assertGreater(n_pass, 0, "HC gate is rejecting ALL active picks — check gate params")

    def test_after_cost_fields_present_on_active_picks(self):
        """After B17 enrichment, active picks should carry after_cost_net_per_trade + wilson_lb_wr."""
        active = _load_active_picks()
        if not active:
            self.skipTest("No active picks in dashboard_data.json")
        # Fields are present if dashboard was rebuilt after B17 merged.
        # Before rebuild they'll be absent — skip rather than fail.
        has_ac = any("after_cost_net_per_trade" in p for p in active)
        has_wlb = any("wilson_lb_wr" in p for p in active)
        if not has_ac:
            self.skipTest("after_cost_net_per_trade not yet in payload (needs dashboard rebuild)")
        # Once present, all picks should have it
        missing_ac = [p.get("id","?") for p in active if "after_cost_net_per_trade" not in p]
        self.assertEqual(missing_ac, [], f"after_cost_net_per_trade missing on picks: {missing_ac[:5]}")
        if has_wlb:
            missing_wlb = [p.get("id","?") for p in active if "wilson_lb_wr" not in p]
            self.assertEqual(missing_wlb, [], f"wilson_lb_wr missing on picks: {missing_wlb[:5]}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
