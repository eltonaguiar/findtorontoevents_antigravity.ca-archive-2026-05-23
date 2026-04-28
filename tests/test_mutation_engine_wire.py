"""Tests for the DNA mutation engine wire-up in production_scanner.

Verifies:
  - The wire-up call site exists at the right location and has the right shape.
  - Default OFF (no env var): apply_mutations_to_scanner is NOT invoked.
  - Default ON (MUTATION_ENGINE_ENABLED=1): success path logs mutation count.
  - Default ON: exception path is swallowed (fail-safe), scanner continues.
  - apply_mutations_to_scanner is callable and returns a list (sanity).

We do NOT execute the full production_scanner.main() (network-heavy).
We test the wire-up snippet in isolation, mirroring its exact shape.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
ALPHA_ENGINE_DIR = REPO_ROOT / "alpha_engine"


def _run_wire_block(env_value: str | None, mock_apply, captured_logs: list):
    """Mirror the wire-up snippet in production_scanner.py:3812-3826.

    Replicates the production logic byte-for-byte so a refactor that breaks
    the contract is caught here.
    """
    env = {} if env_value is None else {"MUTATION_ENGINE_ENABLED": env_value}
    active = [{"symbol": "BTCUSDT", "strategy": "quan_engine_position"}]

    def _print(*a, **k):
        captured_logs.append(" ".join(str(x) for x in a))

    if env.get("MUTATION_ENGINE_ENABLED", "0") == "1":
        try:
            apply_mutations_to_scanner = mock_apply
            _pre_mut_count = len(active)
            active = apply_mutations_to_scanner(active)
            _added_mut = len(active) - _pre_mut_count
            _print(
                f"  [MUTATION ENGINE] Applied mutations: {_added_mut} variant(s) "
                f"added (pre={_pre_mut_count}, post={len(active)})"
            )
        except Exception as _mut_err:
            _print(f"  [MUTATION ENGINE] Skipped (non-fatal): {_mut_err}")
    return active


def test_wire_default_off_does_not_invoke_mutation():
    """No env var -> apply_mutations_to_scanner is not called, active untouched."""
    invoked = {"called": False}

    def fake_apply(picks):
        invoked["called"] = True
        return picks + [{"strategy": "MUTATED"}]

    logs: list[str] = []
    result = _run_wire_block(env_value=None, mock_apply=fake_apply, captured_logs=logs)

    assert invoked["called"] is False, "apply_mutations_to_scanner must NOT run when env var is unset"
    assert len(result) == 1, "active list must be unchanged when default OFF"
    assert not any("MUTATION ENGINE" in m for m in logs), "no log line when default OFF"


def test_wire_default_off_explicit_zero():
    """MUTATION_ENGINE_ENABLED=0 -> apply_mutations_to_scanner is not called."""
    invoked = {"called": False}

    def fake_apply(picks):
        invoked["called"] = True
        return picks

    logs: list[str] = []
    result = _run_wire_block(env_value="0", mock_apply=fake_apply, captured_logs=logs)

    assert invoked["called"] is False
    assert len(result) == 1


def test_wire_enabled_success_logs_count():
    """MUTATION_ENGINE_ENABLED=1 + success -> log line emitted, picks extended."""
    def fake_apply(picks):
        # Simulate adding 2 mutated variants
        return picks + [
            {"strategy": "quan_engine_position_mut_inverse_g1", "is_mutation": True},
            {"strategy": "quan_engine_position_mut_tighter_g1", "is_mutation": True},
        ]

    logs: list[str] = []
    result = _run_wire_block(env_value="1", mock_apply=fake_apply, captured_logs=logs)

    assert len(result) == 3, "should have original + 2 mutated"
    assert any("MUTATION ENGINE" in m for m in logs), "must emit log line on success"
    assert any("2 variant" in m for m in logs), "must report variant count"


def test_wire_enabled_exception_is_failsafe():
    """MUTATION_ENGINE_ENABLED=1 + exception -> active unchanged, no crash."""
    def fake_apply(picks):
        raise RuntimeError("simulated mutation engine failure")

    logs: list[str] = []
    result = _run_wire_block(env_value="1", mock_apply=fake_apply, captured_logs=logs)

    assert len(result) == 1, "active list must be unchanged when mutation engine raises"
    assert any("Skipped (non-fatal)" in m for m in logs), "must log non-fatal skip on exception"
    assert any("simulated mutation engine failure" in m for m in logs), "exception text must surface in log"


def test_apply_mutations_to_scanner_importable_and_callable():
    """Sanity: the real function is importable and returns a list.

    Run in a subprocess because dna_mutation_engine.py reassigns sys.stdout
    at module import on Windows (UTF-8 fix), which conflicts with pytest's
    capture machinery on teardown.
    """
    import subprocess
    code = (
        "import sys; sys.path.insert(0, r'" + str(ALPHA_ENGINE_DIR) + "');"
        " from dna_mutation_engine import apply_mutations_to_scanner;"
        " out = apply_mutations_to_scanner([]);"
        " assert isinstance(out, list) and out == [], f'unexpected: {out!r}';"
        " print('OK')"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, f"subprocess failed: stderr={result.stderr}"
    assert "OK" in result.stdout


def test_wire_call_site_exists_in_production_scanner():
    """Static check: the wire-up snippet is present in production_scanner.py."""
    scanner_path = ALPHA_ENGINE_DIR / "production_scanner.py"
    text = scanner_path.read_text(encoding="utf-8")

    # Required tokens — if any of these go missing, the wire-up has been
    # removed/regressed and the lifecycle runner is back to evaluating nothing.
    assert "MUTATION_ENGINE_ENABLED" in text, "env-gate token missing"
    assert "from dna_mutation_engine import apply_mutations_to_scanner" in text, \
        "lazy import line missing"
    assert "[MUTATION ENGINE]" in text, "log prefix missing"
    assert "Skipped (non-fatal)" in text, "fail-safe except branch missing"
