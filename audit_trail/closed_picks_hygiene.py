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
