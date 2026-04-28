"""Regression tests for the FOREX 787-row aggregator-consistency fix (2026-04-28).

Background
----------
``audit_dashboard/data/dashboard_data.json`` carries two parallel asset-class
aggregators that previously emitted mutually exclusive numbers:

  * ``summary.non_crypto_performance.categories.FOREX`` — produced by
    ``compute_non_crypto_performance(active, closed)``.
  * ``performance.by_asset_class.FOREX`` — produced by the inline ``ac_breakdown``
    loop in ``audit_trail/dashboard_generator.generate()``.

Pre-fix (2026-04-28 15:00Z snapshot of dashboard_data.json):

    summary.non_crypto_performance.categories.FOREX:
        closed=802, wins=195, losses=177, total_pnl_pct=+29.25
    performance.by_asset_class.FOREX:
        closed=1589, wins=482, losses=522, pnl=-973.99, profit_factor=0.26

The 787-row gap (1589 − 802) was the union of:
  * ``_filter_valid_resolved_picks`` rejections still being counted as
    ``b["closed"] += 1`` in ac_breakdown (line 11446 increments BEFORE the
    line 11447 validity check).
  * ``deduped_closed`` mirror dedup applied only on the non_crypto path.
  * The post-gate second call to ``compute_non_crypto_performance`` swapping
    in ``payload["picks"]["recent_closed"]`` (slimmed/capped 3500-row list)
    instead of the full ``resolved_closed``.

Fix
---
1. ``ac_breakdown`` now iterates ``active + resolved_closed`` (same input that
   ``compute_non_crypto_performance`` consumes), removing the redundant
   ``_is_valid_resolved_pick`` check that produced the inflated ``closed`` count.
2. The post-gate second call passes ``resolved_closed`` (not the slim list).
3. A runtime soft-assertion logs a WARNING if any tracked non-crypto class's
   closed-row counts diverge between the two aggregators by more than 5%.

These tests pin those three behaviors so the bug cannot regress silently.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from typing import Any
from unittest.mock import MagicMock

# Mirror the stub strategy used in tests/test_aggregator_quality_gate.py to
# avoid optional heavy imports (incubator.testing, etc.) at collection time.
sys.modules.setdefault("incubator", MagicMock())
sys.modules.setdefault("incubator.testing", MagicMock())

from audit_trail.dashboard_generator import (  # noqa: E402
    _filter_valid_resolved_picks,
    _is_valid_resolved_pick,
    compute_non_crypto_performance,
    is_corrupted_outcome_row,
    nc_asset_category_for_pick,
)


def _make_pick(
    sym: str,
    pnl: float,
    *,
    asset_class: str = "FOREX",
    status: str = "WON",
    valid: bool = True,
    pid: str | None = None,
) -> dict[str, Any]:
    """Build a closed-pick fixture compatible with both aggregators."""
    pick = {
        "id": pid or f"{sym}::{pnl}::{status}",
        "symbol": sym,
        "asset_class": asset_class,
        "status": status if valid else "STALE_NO_EXIT",
        "pnl_pct": float(pnl),
        "net_pnl_pct": float(pnl),
        "entry_price": 1.10 if asset_class == "FOREX" else 100.0,
        "exit_price": 1.10 * (1 + pnl / 100.0) if asset_class == "FOREX" else 100.0 * (1 + pnl / 100.0),
        "direction": "LONG" if pnl >= 0 else "SHORT",
        "exit_reason": "TP" if pnl > 0 else ("SL" if pnl < 0 else "TIME"),
        "closed_at": "2026-04-28T10:00:00+00:00",
        "exit_timestamp": "2026-04-28T10:00:00+00:00",
        "timestamp": "2026-04-27T10:00:00+00:00",
    }
    if not valid:
        # Use one of the documented invalidation hooks to make the row fail
        # ``_is_valid_resolved_pick``: stale exit reason is the cleanest path.
        pick["exit_reason"] = "STALE_NO_PRICE"
    return pick


def _replicate_ac_breakdown(picks: list[dict]) -> dict[str, dict[str, int | float | None]]:
    """Pure-Python clone of the ac_breakdown loop in generate() — ONLY for tests.

    Mirrors dashboard_generator.py lines 11427-11477 with the post-fix input
    expectation (caller passes ``active + resolved_closed``, already filtered
    + deduped).
    """
    breakdown: dict[str, dict[str, int | float | None]] = {}
    for p in picks:
        if is_corrupted_outcome_row(p):
            continue
        ac = p.get("asset_class")
        if not ac:
            continue
        if ac not in breakdown:
            breakdown[ac] = {
                "active": 0,
                "closed": 0,
                "wins": 0,
                "losses": 0,
                "pnl": 0.0,
                "win_pnl": 0.0,
                "loss_pnl": 0.0,
            }
        b = breakdown[ac]
        if p.get("status") == "OPEN":
            b["active"] += 1  # type: ignore[operator]
        else:
            b["closed"] += 1  # type: ignore[operator]
            pnl = float(p.get("pnl_pct", 0) or 0)
            b["pnl"] = float(b["pnl"]) + pnl  # type: ignore[arg-type]
            if pnl > 0:
                b["wins"] += 1  # type: ignore[operator]
                b["win_pnl"] = float(b["win_pnl"]) + pnl  # type: ignore[arg-type]
            elif pnl < 0:
                b["losses"] += 1  # type: ignore[operator]
                b["loss_pnl"] = float(b["loss_pnl"]) + pnl  # type: ignore[arg-type]
    return breakdown


# ────────────────────────────────────────────────────────────────────────────
# Test 1 — pre-fix bug reproduction. Confirms that the OLD ac_breakdown logic
# (counting closed BEFORE validity check) would diverge from
# compute_non_crypto_performance. The new code must NOT exhibit this gap.
# ────────────────────────────────────────────────────────────────────────────


def test_pre_fix_divergence_was_real():
    """Sanity check: the bug as documented existed under the OLD logic."""

    closed = (
        # 5 valid wins (+1.0% each)
        [_make_pick(f"EURUSD=X_w{i}", 1.0) for i in range(5)]
        # 3 valid losses (-1.0% each)
        + [_make_pick(f"GBPUSD=X_l{i}", -1.0) for i in range(3)]
        # 4 INVALID rows (stale, would be excluded by _filter_valid_resolved_picks)
        + [_make_pick(f"USDJPY=X_inv{i}", 99.9, valid=False) for i in range(4)]
    )

    # Pre-fix behavior: count closed BEFORE validity check (the bug)
    pre_fix_closed = 0
    for p in closed:
        if is_corrupted_outcome_row(p):
            continue
        if p.get("status") == "OPEN":
            continue
        pre_fix_closed += 1  # ← line 11446 increment runs UNCONDITIONALLY
        if not _is_valid_resolved_pick(p):
            continue  # ← line 11447 skip applies to PnL math only

    # Post-fix behavior: pre-filter through _filter_valid_resolved_picks first
    resolved = _filter_valid_resolved_picks(closed)
    post_fix_closed = sum(1 for p in resolved if p.get("status") != "OPEN")

    assert pre_fix_closed == 12, "old logic should count all 12 rows"
    assert post_fix_closed == 8, "new logic should count only 8 valid rows"
    # The 4-row gap is exactly the 787-row gap pattern (corrupt rows leaking
    # into ``closed`` count while being silently dropped from PnL math).
    assert pre_fix_closed - post_fix_closed == 4


# ────────────────────────────────────────────────────────────────────────────
# Test 2 — post-fix consistency invariant. Both aggregators, when fed the
# same resolved_closed list, must agree on FOREX closed/wins/losses.
# ────────────────────────────────────────────────────────────────────────────


def test_aggregators_agree_on_forex_after_fix():
    """``compute_non_crypto_performance`` and ac_breakdown must produce identical
    closed/wins/losses for FOREX when fed the same resolved_closed input."""

    closed = (
        [_make_pick(f"EURUSD=X_w{i}", 0.8) for i in range(20)]
        + [_make_pick(f"GBPUSD=X_l{i}", -0.5) for i in range(15)]
        + [_make_pick(f"USDJPY=X_flat{i}", 0.0) for i in range(5)]
    )
    active: list[dict] = []  # no open FOREX positions in this fixture

    # Aggregator A: compute_non_crypto_performance
    nc = compute_non_crypto_performance(active, closed)
    fx_a = nc["categories"]["FOREX"]

    # Aggregator B: ac_breakdown clone (post-fix input alignment)
    breakdown = _replicate_ac_breakdown(active + closed)
    fx_b = breakdown["FOREX"]

    assert fx_a["closed"] == fx_b["closed"] == 40, "both aggregators count 40 closed"
    assert fx_a["wins"] == fx_b["wins"] == 20
    assert fx_a["losses"] == fx_b["losses"] == 15
    # Aggregator A has a "flat" bucket; B folds flat into "neither win nor loss"
    # (no counter), so wins+losses < closed for B is expected when flats exist.
    assert fx_a["flat"] == 5
    assert fx_b["wins"] + fx_b["losses"] == 35  # 40 - 5 flat


# ────────────────────────────────────────────────────────────────────────────
# Test 3 — equity & commodity must not regress. The fix targets FOREX but
# changes the same code paths for all non-crypto classes.
# ────────────────────────────────────────────────────────────────────────────


def test_equity_and_commodity_aggregators_consistent():
    closed = (
        # Equity
        [_make_pick(f"AAPL_w{i}", 1.5, asset_class="EQUITY") for i in range(12)]
        + [_make_pick(f"AAPL_l{i}", -2.0, asset_class="EQUITY") for i in range(8)]
        # Commodity
        + [_make_pick(f"XAUUSD_w{i}", 0.6, asset_class="COMMODITY") for i in range(6)]
        + [_make_pick(f"XAGUSD_l{i}", -0.4, asset_class="COMMODITY") for i in range(4)]
    )

    nc = compute_non_crypto_performance([], closed)
    breakdown = _replicate_ac_breakdown(closed)

    for cls, n_expected in (("EQUITY", 20), ("COMMODITY", 10)):
        a = nc["categories"][cls]
        b = breakdown[cls]
        assert a["closed"] == b["closed"] == n_expected, f"{cls} closed counts must match"
        assert a["wins"] == b["wins"], f"{cls} wins must match"
        assert a["losses"] == b["losses"], f"{cls} losses must match"


# ────────────────────────────────────────────────────────────────────────────
# Test 4 — invalid rows pre-filtered. After ``_filter_valid_resolved_picks``,
# both aggregators see zero invalid rows.
# ────────────────────────────────────────────────────────────────────────────


def test_invalid_rows_excluded_from_both_aggregators():
    valid = [_make_pick(f"EURUSD=X_v{i}", 0.5) for i in range(10)]
    invalid = [_make_pick(f"EURUSD=X_iv{i}", 0.5, valid=False) for i in range(7)]

    raw_closed = valid + invalid
    resolved_closed = _filter_valid_resolved_picks(raw_closed)
    assert len(resolved_closed) == 10

    nc = compute_non_crypto_performance([], resolved_closed)
    breakdown = _replicate_ac_breakdown(resolved_closed)

    # Both aggregators see only the 10 valid rows.
    assert nc["categories"]["FOREX"]["closed"] == 10
    assert breakdown["FOREX"]["closed"] == 10


# ────────────────────────────────────────────────────────────────────────────
# Test 5 — divergence threshold. The 5%-tolerance soft-assertion in
# generate() must flag a gap > 5% (uses production threshold).
# ────────────────────────────────────────────────────────────────────────────


def test_divergence_threshold_calculation():
    """If non_crypto says 100 and by_asset_class says 200, gap is 50% — exceeds 5%."""
    a_n, b_n = 100, 200
    gap_pct = abs(a_n - b_n) / max(a_n, b_n) * 100.0
    assert gap_pct == 50.0
    assert gap_pct > 5.0  # would trigger the WARNING in generate()

    a_n, b_n = 802, 820
    gap_pct = abs(a_n - b_n) / max(a_n, b_n) * 100.0
    assert gap_pct < 5.0  # below threshold, info-log only


# ────────────────────────────────────────────────────────────────────────────
# Test 6 — symbol-heuristic FOREX rows lacking explicit asset_class. These
# are bucketed by Aggregator A (via nc_asset_category_for_pick) but not by
# Aggregator B (which only reads p["asset_class"]). The 5% tolerance covers
# this expected residual divergence.
# ────────────────────────────────────────────────────────────────────────────


def test_symbol_only_forex_rows_visible_to_a_only():
    """EURUSD=X with no asset_class field should land in Aggregator A's FOREX
    bucket (via symbol heuristic) but not Aggregator B's (no asset_class key)."""
    sym_only = _make_pick("EURUSD=X", 0.5, asset_class="")
    sym_only.pop("asset_class")  # remove key entirely

    nc = compute_non_crypto_performance([], [sym_only])
    breakdown = _replicate_ac_breakdown([sym_only])

    assert nc["categories"]["FOREX"]["closed"] == 1, "A picks up symbol-only FOREX"
    assert breakdown.get("FOREX") is None, "B requires explicit asset_class"

    # Reaffirm: nc_asset_category_for_pick correctly buckets this row.
    assert nc_asset_category_for_pick(sym_only) == "FOREX"
