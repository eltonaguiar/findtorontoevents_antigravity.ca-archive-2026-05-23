"""Quick tests for tools/verify_runtime_gates.py smoke test."""

from __future__ import annotations

import os
import sys

import pytest

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from audit_trail.quality_gates import (  # noqa: E402
    BLOCKED_SOURCE_SYSTEMS,
    passes_active_gate,
)
from tools.verify_runtime_gates import _make_synthetic_pick, main  # noqa: E402


def test_smoke_test_runs_without_error():
    """Running the smoke test with --limit 5 should complete.

    Exit code may be 0 (all kills fire) or 1 (leaks detected); either is a
    valid completion — what we're asserting here is that the script runs
    end-to-end without raising.
    """
    rc = main(["--limit", "5", "--quiet"])
    assert rc in (0, 1)


def test_blocked_source_system_is_rejected():
    """A pick with a blocked source_system must be rejected.

    BLOCKED_SOURCE_SYSTEMS is enforced as a hard reject inside
    passes_active_gate, so this is a known-good smoke.
    """
    # Pick any entry deterministically.
    blocked = sorted(BLOCKED_SOURCE_SYSTEMS)[0]
    pick = _make_synthetic_pick(source_system=blocked)
    assert passes_active_gate(pick) is False


def test_synthetic_safe_pick_is_accepted():
    """The default synthetic pick (safe values) must pass the gate.

    This confirms our baseline isn't accidentally rejected for some other
    reason, which would invalidate every category test.
    """
    pick = _make_synthetic_pick()
    assert passes_active_gate(pick) is True
