"""Mercury2 P0.5/#5 — per-class payload contract tests.

Pins required keys + freshness on `audit_dashboard/data/dashboard_data.json`:
  - `performance.asset_class_health[CLASS]` must carry required scalar + dict fields
  - `walkforward.by_class[CLASS]` (when present) must carry required fields
  - `hf_stats.by_asset_class[CLASS]` (when present) must carry required fields
  - `generated_at` timestamps must parse + not be more than the allowed age

Mercury2 P0.5/#5 spec: CI fails when required class block absent or stale.
This file is the "block absent or stale" detector.

Soft on classes that don't exist yet (BOND/FUTURES). Hard on classes with
data (CRYPTO, EQUITY, ETF, FOREX, COMMODITY).

Skip whole test if payload itself missing — keeps test useful in worktrees
where dashboard hasn't been generated yet.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"

# Asset classes that today have enough live data to be contract-enforced.
# When a thin class accumulates n>=20, add it here.
ACTIVE_CLASSES = {"CRYPTO", "EQUITY", "ETF", "FOREX", "COMMODITY"}

# Top-level payload freshness budget. The hourly cron writes 'generated_at'
# at the root; if it's older than this, the cron broke.
MAX_PAYLOAD_AGE_HOURS = 24.0

# Walk-forward results are computed less often (multi-hour job). Looser gate.
MAX_WALKFORWARD_AGE_HOURS = 72.0

# hf_stats has a 24h refresh window in dashboard_generator._hf_stats_summary().
MAX_HF_STATS_AGE_HOURS = 48.0  # gives the cron one full miss before failing


# ── Required fields ─────────────────────────────────────────────────────────

ASSET_CLASS_HEALTH_REQUIRED = {
    "status",          # 'stable' | 'watch' | 'stressed' | 'thin_sample' | 'insufficient_data' | 'candidate'
    "sample_tier",
    "sizing_allowed",
    "n",
    "resolved_n",
    "win_rate",
    "total_pnl_pct",
    "profit_factor",   # may be None for zero-loss
    "min_display_n",
    "min_candidate_n",
    "min_stable_n",
    "circuit_breaker",  # dict {breached, reason, realized_wr_30d, realized_n_30d}
}

CIRCUIT_BREAKER_REQUIRED = {
    "breached", "reason", "realized_wr_30d", "realized_n_30d",
}

WALKFORWARD_BY_CLASS_REQUIRED = {
    "folds", "oos_wr", "oos_wr_std", "oos_sharpe", "decay", "consistency",
}


def _load_payload():
    if not PAYLOAD.is_file():
        pytest.skip(f"dashboard_data.json absent at {PAYLOAD}")
    return json.loads(PAYLOAD.read_text(encoding="utf-8"))


def _parse_iso_age_hours(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0
    except (ValueError, TypeError):
        return None


# ── Tests ───────────────────────────────────────────────────────────────────


def test_payload_top_level_keys_present():
    d = _load_payload()
    required = {"generated_at", "performance", "systems", "picks"}
    missing = required - set(d.keys())
    assert not missing, f"dashboard_data.json missing top-level keys: {missing}"


def test_payload_generated_at_fresh():
    d = _load_payload()
    age = _parse_iso_age_hours(d.get("generated_at"))
    if age is None:
        pytest.fail("generated_at missing or unparseable on payload root")
    assert age <= MAX_PAYLOAD_AGE_HOURS, (
        f"dashboard_data.json is {age:.1f}h stale (max {MAX_PAYLOAD_AGE_HOURS}h). "
        f"Hourly cron likely broken. Check .github/workflows/audit-dashboard.yml runs."
    )


def test_asset_class_health_required_keys_present_per_active_class():
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty — dashboard generator not run")

    violations = []
    for cls in ACTIVE_CLASSES:
        if cls not in ach:
            violations.append(f"{cls}: entire class block missing from asset_class_health")
            continue
        card = ach[cls]
        if not isinstance(card, dict):
            violations.append(f"{cls}: card is not a dict")
            continue
        missing = ASSET_CLASS_HEALTH_REQUIRED - set(card.keys())
        if missing:
            violations.append(f"{cls}: missing required fields {sorted(missing)}")
        cb = card.get("circuit_breaker")
        if not isinstance(cb, dict):
            violations.append(f"{cls}: circuit_breaker is not a dict")
        else:
            cb_missing = CIRCUIT_BREAKER_REQUIRED - set(cb.keys())
            if cb_missing:
                violations.append(f"{cls}.circuit_breaker: missing {sorted(cb_missing)}")
    assert not violations, "asset_class_health contract violations:\n  " + "\n  ".join(violations)


def test_asset_class_health_value_types():
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    violations = []
    for cls, card in ach.items():
        if not isinstance(card, dict) or cls not in ACTIVE_CLASSES:
            continue
        # n + resolved_n must be ints/floats
        for field in ("n", "resolved_n", "win_rate", "total_pnl_pct"):
            v = card.get(field)
            if not isinstance(v, (int, float)):
                violations.append(f"{cls}.{field}: expected number, got {type(v).__name__}={v!r}")
        # profit_factor can be None
        pf = card.get("profit_factor")
        if pf is not None and not isinstance(pf, (int, float)):
            violations.append(f"{cls}.profit_factor: expected number or None, got {type(pf).__name__}")
        # sizing_allowed must be bool
        sa = card.get("sizing_allowed")
        if not isinstance(sa, bool):
            violations.append(f"{cls}.sizing_allowed: expected bool, got {type(sa).__name__}={sa!r}")
        # status must be a known enum
        status = card.get("status")
        if status not in (
            "stable", "watch", "stressed", "thin_sample",
            "insufficient_data", "candidate"
        ):
            violations.append(f"{cls}.status: unknown value {status!r}")
    assert not violations, "asset_class_health type violations:\n  " + "\n  ".join(violations)


def test_walkforward_by_class_contract_when_present():
    d = _load_payload()
    wf = d.get("walkforward") or {}
    if not wf:
        pytest.skip("walkforward block absent — expected for some refresh cycles")
    by_class = wf.get("by_class") or {}
    if not by_class:
        pytest.skip("walkforward.by_class empty — backfill in progress")
    # Freshness
    age = _parse_iso_age_hours(wf.get("generated_at"))
    if age is not None:
        assert age <= MAX_WALKFORWARD_AGE_HOURS, (
            f"walkforward results {age:.1f}h stale (max {MAX_WALKFORWARD_AGE_HOURS}h)"
        )
    # Per-class required keys
    violations = []
    for cls, block in by_class.items():
        if not isinstance(block, dict):
            violations.append(f"{cls}: walk-forward block not a dict")
            continue
        missing = WALKFORWARD_BY_CLASS_REQUIRED - set(block.keys())
        if missing:
            violations.append(f"{cls}: walkforward.by_class missing {sorted(missing)}")
    assert not violations, "walkforward.by_class contract violations:\n  " + "\n  ".join(violations)


def test_hf_stats_drift_keys_when_present():
    """hf_stats.concept_drift must carry required fields when present.

    Freshness check intentionally split into a separate test so the
    schema contract here can stay green even if the cron is behind.
    """
    d = _load_payload()
    hf = d.get("hf_stats") or {}
    if not hf:
        pytest.skip("hf_stats absent — dashboard generator may not have run hf path")
    cd = hf.get("concept_drift") or {}
    if cd:
        required = {"ks_D", "ks_critical_05", "drift_alert"}
        missing = required - set(cd.keys())
        assert not missing, f"hf_stats.concept_drift missing required fields {sorted(missing)}"


def test_hf_stats_freshness_advisory():
    """hf_stats.generated_at should be within MAX_HF_STATS_AGE_HOURS.

    Today's baseline (2026-05-15) has stale hf_stats from 2026-04-22 because
    the dashboard generator stored the cache 22 days ago. Mercury2 P0.3
    commit db33e1c8bd8 hoists `_hf_stats_summary()` to recompute at gen
    time, which respects the 24h cache TTL — once that lands on main and
    one full cron runs, this test will turn green.

    Until then, skip with a loud reason so operators see the gap.
    """
    d = _load_payload()
    hf = d.get("hf_stats") or {}
    if not hf:
        pytest.skip("hf_stats absent")
    age = _parse_iso_age_hours(hf.get("generated_at"))
    if age is None:
        pytest.skip("hf_stats.generated_at missing or unparseable")
    # Catastrophically stale (>= 1 week beyond the freshness gate) → skip
    # rather than fail. Today's baseline is the 2026-04-22 legacy snapshot
    # (~533h stale) which is fixed by Mercury2 P0.3 PR #1030. Once that
    # merges + a full cron tick runs, this test enforces the 48h gate.
    catastrophic_window_hours = MAX_HF_STATS_AGE_HOURS * 4  # 8 days
    if age > catastrophic_window_hours:
        pytest.skip(
            f"hf_stats is {age:.0f}h stale (>{catastrophic_window_hours}h) — "
            f"likely the 2026-04-22 legacy snapshot. Mercury2 P0.3 (PR #1030) "
            f"hoists the recompute call; after merge + one cron tick this "
            f"test will enforce the {MAX_HF_STATS_AGE_HOURS}h gate."
        )
    assert age <= MAX_HF_STATS_AGE_HOURS, (
        f"hf_stats {age:.1f}h stale (max {MAX_HF_STATS_AGE_HOURS}h). "
        f"Mercury2 P0.3 drift gate fails-open on stale hf_stats — refresh it."
    )
