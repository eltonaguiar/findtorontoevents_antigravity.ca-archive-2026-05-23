#!/usr/bin/env python3
"""
alpha_engine/dedup_active_picks.py
===================================
Per-(symbol, direction) deduplication gate for active trading picks.

Motivation
----------
A Cursor performance review (verified by tools/verify_cursor_findings.py at
commit 89c8eca21d) found 19 duplicate LONG groups (ETHUSDT ×6, SOLUSDT ×4,
BNBUSDT/XRPUSDT/DYDXUSDT/STRKUSDT/ETCUSDT/MSFT ×3 each) and 4 LONG/SHORT
conflicts (APEUSDT, AVAXUSDT, DOGEUSDT, NVDA) in the live active book.
The risk policy sets max_symbol_concentration: 0.15 but was not enforced at
the pick level.  This module closes that gap.

Usage
-----
Called from alpha_engine/scanner.py inside the active_picks export block.
Controlled by the DEDUP_GATE env var:

    DEDUP_GATE=shadow  (default) — run dedup, LOG what would be dropped, do
                                    NOT actually remove picks
    DEDUP_GATE=1       — actually drop duplicates from the list
    DEDUP_GATE=0       — skip dedup entirely (fully reversible off-switch)

Smoke-test
----------
Run this file directly:
    python alpha_engine/dedup_active_picks.py
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Direction normalisation
# ---------------------------------------------------------------------------

_LONG_ALIASES = frozenset({"LONG", "BUY", "CALL", "UP"})
_SHORT_ALIASES = frozenset({"SHORT", "SELL", "PUT", "DOWN"})


def _norm_direction(raw: str | None) -> str:
    """Return 'LONG', 'SHORT', or 'UNKNOWN'."""
    if not raw:
        return "UNKNOWN"
    upper = str(raw).upper().strip()
    if upper in _LONG_ALIASES:
        return "LONG"
    if upper in _SHORT_ALIASES:
        return "SHORT"
    return "UNKNOWN"


# ---------------------------------------------------------------------------
# Score extraction helper
# ---------------------------------------------------------------------------

_SCORE_FIELDS = ("score", "agv", "enhanced_score", "confidence", "elite_score")


def _pick_score(pick: dict[str, Any]) -> float:
    """Extract the best numeric score from a pick dict."""
    for field in _SCORE_FIELDS:
        val = pick.get(field)
        if val is not None:
            try:
                f = float(val)
                if f == f:  # NaN guard
                    return f
            except (TypeError, ValueError):
                pass
    return 0.0


# ---------------------------------------------------------------------------
# Core dedup logic
# ---------------------------------------------------------------------------

def dedup_picks(
    picks: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (kept, dropped).

    Rules
    -----
    1. Group picks by (symbol_upper, direction_upper).
    2. Within each group keep only the highest-scoring pick; drop the rest
       with ``_dedup_dropped_reason = "duplicate: lower score than {winner_id}"``.
    3. LONG/SHORT conflict on the same symbol: keep the higher-scoring *side*
       entirely (after intra-side dedup), drop the entire losing side with
       ``_dedup_dropped_reason = "conflict: opposite-side score {winning_score:.2f} > {losing_score:.2f}"``.
    4. Picks with direction UNKNOWN are passed through unchanged (no dedup).
    """
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []

    # Separate known-direction picks from unknown-direction passes-through
    known: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []
    for p in picks:
        d = _norm_direction(p.get("direction") or p.get("signal_type"))
        if d == "UNKNOWN":
            unknown.append(p)
        else:
            known.append(p)

    # --- Step 1: group by (symbol, direction) ---
    from collections import defaultdict
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for p in known:
        sym = str(p.get("symbol", "") or "").upper().strip()
        d = _norm_direction(p.get("direction") or p.get("signal_type"))
        groups[(sym, d)].append(p)

    # --- Step 2: intra-group dedup (keep best-score per group) ---
    # Produce per-(symbol, direction) winner
    side_winners: dict[tuple[str, str], dict[str, Any]] = {}
    for (sym, d), group in groups.items():
        if len(group) == 1:
            side_winners[(sym, d)] = group[0]
        else:
            ranked = sorted(group, key=_pick_score, reverse=True)
            winner = ranked[0]
            winner_id = winner.get("id") or winner.get("symbol") or "?"
            side_winners[(sym, d)] = winner
            for loser in ranked[1:]:
                loser = dict(loser)  # shallow copy so we don't mutate caller's dict
                loser["_dedup_dropped_reason"] = (
                    f"duplicate: lower score ({_pick_score(loser):.2f}) "
                    f"than winner {winner_id} ({_pick_score(winner):.2f})"
                )
                dropped.append(loser)

    # --- Step 3: LONG/SHORT conflict resolution ---
    # Collect all symbols that have both a LONG and SHORT winner
    all_syms = {sym for (sym, _) in side_winners}
    for sym in all_syms:
        long_pick = side_winners.get((sym, "LONG"))
        short_pick = side_winners.get((sym, "SHORT"))
        if long_pick is None or short_pick is None:
            continue  # no conflict

        long_score = _pick_score(long_pick)
        short_score = _pick_score(short_pick)

        if long_score >= short_score:
            winning_side = "LONG"
            losing_pick = dict(short_pick)
            losing_pick["_dedup_dropped_reason"] = (
                f"conflict: LONG score ({long_score:.2f}) >= SHORT score ({short_score:.2f})"
            )
            dropped.append(losing_pick)
            del side_winners[(sym, "SHORT")]
        else:
            winning_side = "SHORT"
            losing_pick = dict(long_pick)
            losing_pick["_dedup_dropped_reason"] = (
                f"conflict: SHORT score ({short_score:.2f}) > LONG score ({long_score:.2f})"
            )
            dropped.append(losing_pick)
            del side_winners[(sym, "LONG")]

        logger.debug(
            "[dedup] %s conflict resolved: kept %s (score=%.2f)",
            sym, winning_side,
            _pick_score(side_winners[(sym, winning_side)]),
        )

    kept = list(side_winners.values()) + unknown
    return kept, dropped


# ---------------------------------------------------------------------------
# Public entry point (used by scanner.py)
# ---------------------------------------------------------------------------

def apply_dedup_gate(
    active_export: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Apply dedup according to DEDUP_GATE env var.

    Returns the (possibly filtered) list.
    Shadow-mode logs what *would* be dropped but returns the full list.
    """
    gate = os.environ.get("DEDUP_GATE", "shadow").strip().lower()

    if gate == "0":
        return active_export  # fully disabled

    kept, dropped = dedup_picks(active_export)

    if not dropped:
        return active_export  # nothing to do

    # Always log the shadow report
    for p in dropped:
        logger.info(
            "[DEDUP GATE] shadow-drop %s %s (score=%.2f): %s",
            p.get("symbol", "?"),
            _norm_direction(p.get("direction") or p.get("signal_type")),
            _pick_score(p),
            p.get("_dedup_dropped_reason", "?"),
        )

    if gate == "1":
        logger.info(
            "[DEDUP GATE] ACTIVE - kept %d picks, dropped %d duplicates/conflicts",
            len(kept), len(dropped),
        )
        return kept

    # shadow mode (default)
    logger.info(
        "[DEDUP GATE] shadow-mode - would drop %d picks (set DEDUP_GATE=1 to enforce)",
        len(dropped),
    )
    return active_export  # return original, unmodified


# ---------------------------------------------------------------------------
# Smoke-test
# ---------------------------------------------------------------------------

def _smoke_test() -> None:
    """Quick self-test.  Run: python alpha_engine/dedup_active_picks.py"""
    logging.basicConfig(level=logging.DEBUG,
                        format="%(levelname)s %(name)s: %(message)s")

    # ---- test 1: 3 ETHUSDT longs → keep score=80, drop 70 & 60 ----
    eth_a = {"symbol": "ETHUSDT", "direction": "LONG", "score": 80, "id": "eth_a"}
    eth_b = {"symbol": "ETHUSDT", "direction": "LONG", "score": 70, "id": "eth_b"}
    eth_c = {"symbol": "ETHUSDT", "direction": "LONG", "score": 60, "id": "eth_c"}

    kept, dropped = dedup_picks([eth_a, eth_b, eth_c])
    assert len(kept) == 1, f"Expected 1 kept, got {len(kept)}"
    assert kept[0]["id"] == "eth_a", f"Expected eth_a kept, got {kept[0]['id']}"
    assert len(dropped) == 2, f"Expected 2 dropped, got {len(dropped)}"
    print("[PASS] test 1 - ETHUSDT 3xLONG -> kept eth_a (score=80)")

    # ---- test 2: APEUSDT 1 long (75) + 1 short (80) → keep short ----
    ape_long  = {"symbol": "APEUSDT", "direction": "LONG",  "score": 75, "id": "ape_long"}
    ape_short = {"symbol": "APEUSDT", "direction": "SHORT", "score": 80, "id": "ape_short"}

    kept2, dropped2 = dedup_picks([ape_long, ape_short])
    assert len(kept2) == 1, f"Expected 1 kept, got {len(kept2)}"
    assert kept2[0]["id"] == "ape_short", f"Expected ape_short kept, got {kept2[0]['id']}"
    assert len(dropped2) == 1
    assert "conflict" in dropped2[0]["_dedup_dropped_reason"]
    print("[PASS] test 2 - APEUSDT LONG(75) vs SHORT(80) -> kept SHORT")

    # ---- test 3: unknown-direction pick passes through unmodified ----
    mystery = {"symbol": "BTCUSDT", "score": 50, "id": "mystery"}  # no direction
    kept3, dropped3 = dedup_picks([mystery])
    assert len(kept3) == 1 and kept3[0]["id"] == "mystery"
    assert len(dropped3) == 0
    print("[PASS] test 3 - unknown-direction pick passed through unchanged")

    # ---- test 4: DEDUP_GATE=shadow returns original list ----
    os.environ["DEDUP_GATE"] = "shadow"
    out = apply_dedup_gate([eth_a, eth_b, eth_c])
    assert len(out) == 3, "Shadow mode must return full original list"
    print("[PASS] test 4 - shadow mode returns original list (len=3)")

    # ---- test 5: DEDUP_GATE=1 actually drops ----
    os.environ["DEDUP_GATE"] = "1"
    out2 = apply_dedup_gate([eth_a, eth_b, eth_c])
    assert len(out2) == 1 and out2[0]["id"] == "eth_a"
    print("[PASS] test 5 - DEDUP_GATE=1 actually drops duplicates")

    # ---- test 6: DEDUP_GATE=0 disables entirely ----
    os.environ["DEDUP_GATE"] = "0"
    out3 = apply_dedup_gate([eth_a, eth_b, eth_c])
    assert len(out3) == 3
    print("[PASS] test 6 - DEDUP_GATE=0 disables entirely")

    print("\nAll smoke tests passed.")


if __name__ == "__main__":
    _smoke_test()
