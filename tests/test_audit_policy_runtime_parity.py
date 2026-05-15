"""Mercury2 P0.2 — gate-policy runtime parity test.

Three independent sources defined trading gates as of 2026-05-14:

  1. config/hf_quality_gates.json (v2) — loaded by alpha_engine/hf_quality_gate.py
  2. config/per_asset_thresholds.json (v2.1) — ORPHAN, zero Python readers
  3. audit_trail/quality_gates.py — hardcoded `SMART_PICKS_*` constants

3/3 swarm consensus 2026-05-15T03:13Z (swarm_runs/canonical-config-*) picked
Option A: keep hf_quality_gates.json as canonical, deprecate per_asset_thresholds.json,
add runtime-parity test.

This test pins the contract:
  - hf_quality_gates.json loads and exposes documented fields
  - alpha_engine.hf_quality_gate.load_hf_quality_gates() yields those exact values
  - audit_trail/quality_gates.py SMART_PICKS_MIN_RR / MAX_RR / MIN_ML_SCORE
    are recorded in a known-divergence registry below; surface (xfail) when
    they drift from canonical without an explicit waiver entry

A future PR (Mercury2 P0.2 follow-up) should replace the runtime hardcoded
constants with a call to load_hf_quality_gates() so the test asserts EQUAL
instead of in-registry.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CANONICAL = REPO_ROOT / "config" / "hf_quality_gates.json"
RUNTIME_FILE = REPO_ROOT / "audit_trail" / "quality_gates.py"
ORPHAN_FILE = REPO_ROOT / "config" / "per_asset_thresholds.json"


# Documented runtime divergence from canonical. Each entry has a one-line
# rationale + the action that closes the drift. Adding rows here is the
# explicit signal that runtime is intentionally not loading canonical yet.
KNOWN_RUNTIME_DRIFT = {
    "SMART_PICKS_MIN_RR": {
        "runtime": 1.5,
        "canonical": 1.25,
        "rationale": "Hardcoded floor predates per-asset config; raising matches v2.1 but cuts pick volume on n=1244 measured PF 1.258 band.",
        "action": "Mercury2 P0.2 follow-up: load from canonical config + re-benchmark on fresh 30d closed picks.",
    },
    "SMART_PICKS_MAX_RR": {
        "runtime": 3.5,
        "canonical": 3.0,
        "rationale": "Hardcoded ceiling matches neither config (v2=3.0, v2.1=2.0). Removing would reject high-R:R picks; lowering needs empirical re-test.",
        "action": "Mercury2 P0.2 follow-up: load from canonical config.",
    },
    "SMART_PICKS_MIN_ML_SCORE": {
        "runtime": 0.0,
        "canonical": 0.82,
        "rationale": "Intentional shadow-disable per comment 'ml_score not reliably populated upstream'. Raising to canonical 0.82 would yield n=0 picks until ml_score backfill lands.",
        "action": "Mercury2 P0.2 follow-up: gate by `ml_score_present` flag, then enforce floor only when present.",
    },
}


def _load_canonical() -> dict:
    return json.loads(CANONICAL.read_text(encoding="utf-8"))


def test_canonical_config_exists_and_parses():
    """hf_quality_gates.json is the canonical contract."""
    assert CANONICAL.is_file(), f"Canonical config missing at {CANONICAL}"
    cfg = _load_canonical()
    assert isinstance(cfg, dict) and cfg, "Canonical config must be a non-empty dict"
    for key in ("min_risk_reward", "max_risk_reward"):
        assert key in cfg, f"Canonical missing required field: {key}"


def test_canonical_loader_yields_documented_values():
    """alpha_engine.hf_quality_gate.load_hf_quality_gates() exposes canonical values."""
    from alpha_engine.hf_quality_gate import load_hf_quality_gates

    cfg = load_hf_quality_gates()
    canonical = _load_canonical()
    for key in ("min_risk_reward", "max_risk_reward"):
        if key in canonical:
            assert cfg[key] == canonical[key], (
                f"Loader value diverges from canonical for {key}: "
                f"loader={cfg[key]} canonical={canonical[key]}. "
                f"Fix: re-run loader OR re-sync hf_quality_gates.json."
            )


def test_runtime_drift_is_registered():
    """Any hardcoded gate constant in audit_trail/quality_gates.py that differs
    from canonical MUST appear in KNOWN_RUNTIME_DRIFT with a rationale + action.

    Forces a code-review-visible record whenever runtime intentionally
    diverges from config.
    """
    src = RUNTIME_FILE.read_text(encoding="utf-8")
    canonical = _load_canonical()
    canonical_map = {
        "SMART_PICKS_MIN_RR": canonical.get("min_risk_reward"),
        "SMART_PICKS_MAX_RR": canonical.get("max_risk_reward"),
        "SMART_PICKS_MIN_ML_SCORE": canonical.get("min_ml_score") or canonical.get("min_elite_score"),
    }
    import re as _re

    for var, canon_val in canonical_map.items():
        m = _re.search(rf"^{var}\s*=\s*([\d.]+)", src, _re.MULTILINE)
        if m is None or canon_val is None:
            continue
        runtime_val = float(m.group(1))
        if abs(runtime_val - float(canon_val)) < 1e-9:
            continue
        # Drift detected — must be in the registry.
        assert var in KNOWN_RUNTIME_DRIFT, (
            f"{var} diverges from canonical ({runtime_val} != {canon_val}) "
            f"but is NOT in KNOWN_RUNTIME_DRIFT. "
            f"Either match canonical OR add a registry entry with rationale + action."
        )
        entry = KNOWN_RUNTIME_DRIFT[var]
        assert abs(entry["runtime"] - runtime_val) < 1e-9, (
            f"{var} runtime drifted from registered value: "
            f"actual={runtime_val} registered={entry['runtime']}. "
            f"Update registry or revert runtime."
        )


def test_per_asset_thresholds_orphan_status_matches_reality():
    """per_asset_thresholds.json had zero Python readers as of 2026-05-15
    (investigator-confirmed via repo-wide grep). The 3/3 swarm consensus
    (Option A) chose hf_quality_gates.json as canonical, so this file is
    expected to stay orphan until/unless someone explicitly wires it.

    Test scans all .py files in the repo for the filename string. If new
    Python readers appear without being added to KNOWN_READER_WAIVER, the
    test fails so the PR author re-confirms the canonical-config choice.
    """
    if not ORPHAN_FILE.is_file():
        pytest.skip("per_asset_thresholds.json absent — orphan-removed")
    needle = "per_asset_thresholds"
    readers = []
    skip_parts = (".worktrees", ".claude", "node_modules", "site-packages",
                  "__pycache__", ".git", "venv", ".venv")
    for py in REPO_ROOT.rglob("*.py"):
        if any(p in py.parts for p in skip_parts):
            continue
        if py.name == "test_audit_policy_runtime_parity.py":
            continue
        # Skip transient `tmp_*.py` scripts — one-shot peer text-revision
        # helpers that mention config file names without actually loading
        # them as Python config.
        if py.name.startswith("tmp_"):
            continue
        try:
            txt = py.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if needle in txt:
            readers.append(py.relative_to(REPO_ROOT).as_posix())

    # When a wiring PR lands, add the new reader path to KNOWN_READER_WAIVER.
    KNOWN_READER_WAIVER: set[str] = set()

    unwaived = [r for r in readers if r not in KNOWN_READER_WAIVER]
    assert not unwaived, (
        f"per_asset_thresholds.json has new Python readers not in waiver: {unwaived}. "
        f"If you wired the file: (1) add the new reader paths to KNOWN_READER_WAIVER, "
        f"(2) confirm canonical thresholds in hf_quality_gates.json are still enforced "
        f"where appropriate, (3) update KNOWN_RUNTIME_DRIFT entries above if runtime "
        f"now matches the v2.1 numbers."
    )
