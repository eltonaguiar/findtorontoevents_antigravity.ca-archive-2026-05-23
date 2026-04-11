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
    """Normalize pnl_pct unit convention across picks.

    2026-04-11 finding: closed_picks.json has two conflicting conventions:

        Fraction form: pnl_pct = 0.02  for a 2% gain
        Percent form:  pnl_pct = 2.5   for a 2.5% gain (wrong — should be 0.025)

    The fraction form can include fees / funding / slippage costs so it
    will often differ from the naive (exit/entry - 1) computation by small
    amounts (typically < 0.5%). That is NOT a unit bug, just realized-vs-gross
    divergence. We do not normalize those rows.

    The percent form is unambiguous: any `pnl_pct` with absolute value > 1.0
    is claiming > 100% return, which for crypto spot is vanishingly rare
    compared to the 471 TAOUSDT / HYPEUSDT / RENDERUSDT / KASUSDT rows that
    clearly have values 1.5..4.0 (ie 1.5..4.0 fraction = 150..400% — impossible).

    Rule: if |stored pnl_pct| > 1.0, treat as percent form and divide by 100.
    Leave everything else alone.

    Returns (picks_with_normalized_pnl, num_normalized).
    """
    picks_list = list(picks)
    normalized = 0
    for p in picks_list:
        try:
            stored = float(p.get("pnl_pct") or p.get("pnl") or 0)
        except (TypeError, ValueError):
            continue
        if abs(stored) <= 1.0:
            continue  # already in fraction form (or zero)
        # Rows with |pnl| > 1.0 are in percent form — convert to fraction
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
