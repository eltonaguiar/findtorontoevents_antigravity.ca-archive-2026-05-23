"""Closed-picks data hygiene — shared across analyzer tools.

The alpha_engine/data/closed_picks.json store accumulated duplicate rows
from multiple sources over time. 2026-04-11 scan found:

    MATICUSDT (BUY 0.3794/0.3794 -0.15 time_exit)            x 635
    FETUSDT   (LONG 0.1586/0.2508 +0.5813 tp_hit)            x 10
    BNBUSDT   (LONG 614.04/649.57 +0.0579 tp_hit)            x 10
    other smaller clusters                                    x ~28
    TOTAL dedupe removes 683 of 3652 rows (18.7%)

The MATICUSDT cluster drags aggregate WR down; the FETUSDT and BNBUSDT
clusters *inflate* it by counting a single real trade 10 times each
(they share the same id field and a 2026-03-25T16:26:43 backfill
timestamp — a resolver script that looped over the same pick).

The defensive cure is to deduplicate by fingerprint before computing
any aggregate. `dedupe_picks_by_fingerprint` keeps the first occurrence
of each unique `(symbol, entry, exit, pnl, exit_reason)` tuple.

Every analyzer that reads closed_picks.json should call this on load.
"""
from __future__ import annotations

from typing import Any, Iterable


def _fingerprint(pick: dict) -> tuple | None:
    try:
        return (
            str(pick.get("symbol", "")).strip(),
            float(pick.get("entry_price") or 0),
            float(pick.get("exit_price") or 0),
            float(pick.get("pnl_pct") or pick.get("pnl") or 0),
            str(pick.get("exit_reason", "") or "").strip().lower(),
        )
    except (TypeError, ValueError):
        return None


def dedupe_picks_by_fingerprint(picks: Iterable[dict]) -> tuple[list[dict], int]:
    """Return (deduped_picks, num_dropped).

    Keeps the first occurrence of each unique fingerprint. Picks whose
    fingerprint cannot be computed (bad types) are kept as-is to avoid
    silently dropping exotic rows.
    """
    seen: set = set()
    out: list[dict] = []
    dropped = 0
    for p in picks:
        fp = _fingerprint(p)
        if fp is None:
            out.append(p)
            continue
        if fp in seen:
            dropped += 1
            continue
        seen.add(fp)
        out.append(p)
    return out, dropped


def drop_fixed_exit_strategies(
    picks: Iterable[dict],
    min_group_size: int = 10,
) -> tuple[list[dict], int]:
    """Drop (strategy, symbol) groups where n >= min_group_size AND every
    pick shares the same exit_price.

    2026-04-11 finding: ml_enhanced_TRXUSDT_1d_B_lightgbm has 15 picks
    all with exit=0.06697, varying entries 0.30957..0.31936 — a 79% loss
    on every row, pnl -11.81% cumulative. Resolver unit-scale bug.

    Detection: group by (strategy, symbol), count distinct exit prices,
    if exactly one distinct exit AND >= min_group_size members, drop
    the whole group.

    Returns (surviving_picks, num_dropped).
    """
    picks_list = list(picks)
    from collections import defaultdict as _dd
    groups: "_dd[tuple, list[dict]]" = _dd(list)
    for p in picks_list:
        key = (
            str(p.get("strategy", "") or "").strip(),
            str(p.get("symbol", "") or "").strip(),
        )
        groups[key].append(p)

    drop_keys: set = set()
    for key, members in groups.items():
        if len(members) < min_group_size:
            continue
        exits: set = set()
        for m in members:
            try:
                exits.add(float(m.get("exit_price") or 0))
            except (TypeError, ValueError):
                exits.add(None)
        if len(exits) == 1:
            drop_keys.add(key)

    out = []
    dropped = 0
    for p in picks_list:
        key = (
            str(p.get("strategy", "") or "").strip(),
            str(p.get("symbol", "") or "").strip(),
        )
        if key in drop_keys:
            dropped += 1
            continue
        out.append(p)
    return out, dropped


def normalize_pnl_units(picks: Iterable[dict]) -> tuple[list[dict], int]:
    """Normalize pnl_pct unit convention across picks via per-source detection.

    Replaces the 2026-04-11 |v|>=1 backwards heuristic from fc79cd60ae.

    Empirical finding (verified 2026-04-11 against
    audit_dashboard/data/dashboard_data.json::picks.recent_closed):
    the canonical dashboard convention stores pnl_pct in PERCENT form
    (e.g. -0.4758 means -0.4758% return = fraction -0.004758). 15/15
    sampled rows satisfied stored == (exit/entry - 1) * 100.

    The old per-row `|v|>1.0 => /100` heuristic correctly handled the
    outlier band (2.31 -> 0.0231) but LEFT the dense [0,1] band alone,
    so percent-form rows like 0.50 stayed at 0.50 and were reinterpreted
    downstream as 50% (fraction form). This inflated gross_loss in
    audit_trail/strategy_stats_rollup.py by 100x on the [0,1] band and
    dragged FG / OBV profit factors from ~15 / ~4 down to ~1.24 / ~0.86.

    New rule — per-source-system unit detector:

        1. Group picks by source_system.
        2. For each source, sample up to 50 pnl_pct values and compute
           median(|pnl_pct|).
        3. If median > 0.3  -> PERCENT form -> divide all pnl_pct values
           in that source by 100 (storing the original in pnl_pct_raw).
        4. If median <= 0.3 -> FRACTION form -> leave alone.

    The 0.3 threshold sits comfortably between realistic fractional
    returns (typically |v| < 0.1) and realistic percent-form returns
    (typically |v| in [0.5, 5]).

    Returns (picks_with_normalized_pnl, num_normalized_rows).
    """
    picks_list = list(picks)

    # Group row indices by source_system so we can make a source-level
    # unit decision rather than a per-row magnitude guess.
    from collections import defaultdict as _dd
    by_source: "_dd[str, list[int]]" = _dd(list)
    for idx, p in enumerate(picks_list):
        src = str(p.get("source_system") or p.get("source") or "").strip()
        by_source[src].append(idx)

    def _as_float(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    normalized = 0
    for src, indices in by_source.items():
        # Sample up to 50 rows per source for the unit decision.
        sample_vals: list[float] = []
        for i in indices[:50]:
            raw = picks_list[i].get("pnl_pct")
            if raw is None:
                raw = picks_list[i].get("pnl")
            fv = _as_float(raw)
            if fv is None:
                continue
            sample_vals.append(abs(fv))

        if not sample_vals:
            continue

        sample_vals.sort()
        n = len(sample_vals)
        median_abs = (
            sample_vals[n // 2]
            if n % 2 == 1
            else 0.5 * (sample_vals[n // 2 - 1] + sample_vals[n // 2])
        )

        if median_abs <= 0.3:
            # Fraction form — leave alone.
            continue

        # Percent form — convert every row in this source to fraction.
        for i in indices:
            p = picks_list[i]
            stored = _as_float(p.get("pnl_pct"))
            if stored is None:
                stored = _as_float(p.get("pnl"))
            if stored is None:
                continue
            p["pnl_pct_raw"] = stored
            p["pnl_pct"] = round(stored / 100.0, 6)
            normalized += 1

    return picks_list, normalized


def is_maticusdt_ghost(pick: dict) -> bool:
    """Narrow MATICUSDT-style placeholder check — kept for backward-compat
    tests that explicitly target the MATIC pattern. Prefer
    dedupe_picks_by_fingerprint for new consumers."""
    try:
        entry = float(pick.get("entry_price") or 0)
        exitp = float(pick.get("exit_price") or 0)
        pnl = float(pick.get("pnl_pct") or pick.get("pnl") or 0)
    except (TypeError, ValueError):
        return False
    reason = str(pick.get("exit_reason", "") or "").strip().lower()
    return (
        entry > 0
        and entry == exitp
        and abs(pnl - (-0.15)) < 1e-9
        and reason == "time_exit"
    )
