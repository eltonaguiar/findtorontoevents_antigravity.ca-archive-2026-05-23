"""Ensure repo root is on sys.path and neutralize the Phase 1 opt-in gates
across the test session.

Pre-existing tests in test_quality_gates.py, test_audit_pick_sanity_gate.py,
etc. were written before the Phase 1 confidence (≥0.80) + time-of-day
(08–11 UTC block) + deadzone (0.65-0.75) gates landed. Those fixtures set
confidence=0.7 / 0.68 and use entry_times that happen to fall in the blocked
window because they weren't testing Phase 1 behaviour. Enabling the gates
by default would make those unrelated tests fail.

Phase-1-specific tests in tests/test_phase1_active_gates.py manage their own
env via a `_ClearPhase1Env` context manager, so removing these keys inside
their setUp lets the gate's internal default ("1") kick back in for that
specific module.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# setdefault — do NOT overwrite if the outer environment explicitly sets
# these (e.g. CI experimenting with live-gate runs).
os.environ.setdefault("PHASE1_CONF_GATE_ENABLED", "0")
os.environ.setdefault("PHASE1_CONF_DEADZONE_ENABLED", "0")
os.environ.setdefault("PHASE1_TOD_GATE_ENABLED", "0")
