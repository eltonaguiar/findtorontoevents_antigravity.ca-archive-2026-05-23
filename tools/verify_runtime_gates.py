"""
verify_runtime_gates.py — Runtime smoke test for quality_gates kill lists.

Purpose
-------
The repo ships four "kill list" configs inside ``audit_trail/quality_gates.py``:

* ``PERMANENTLY_KILLED_STRATEGIES``
* ``BLOCKED_SOURCE_SYSTEMS``
* ``BLOCKED_SYMBOLS``
* ``BLOCKED_ASSET_CLASSES``

A unit test (``tests/test_quality_gates.py::
test_defensive_ban_macd_crossover_and_quan_engine_scalp_killed``) asserts
set MEMBERSHIP for two specific strategies. That is not enough: config-level
membership does not prove the *consumer* (``passes_active_gate``) actually
rejects picks carrying those values.

This script is the runtime smoke test. For every entry in each kill list it
constructs a minimal synthetic pick that would otherwise pass every other
gate, calls ``passes_active_gate`` at the publish boundary, and asserts the
pick is rejected. Any kill-list entry that still returns ``True`` is a leak —
the kill list exists but the gate is not firing on it.

Usage
-----
    python tools/verify_runtime_gates.py                # full smoke
    python tools/verify_runtime_gates.py --limit 10     # first 10/category
    python tools/verify_runtime_gates.py --quiet        # only print failures
    python tools/verify_runtime_gates.py --strategy X   # single strategy
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any, Dict, List, Tuple

# Ensure repo root on sys.path so ``audit_trail.quality_gates`` imports cleanly
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from audit_trail.quality_gates import (  # noqa: E402
    BLOCKED_ASSET_CLASSES,
    BLOCKED_SOURCE_SYSTEMS,
    BLOCKED_SYMBOLS,
    PERMANENTLY_KILLED_STRATEGIES,
    passes_active_gate,
)


# ---------------------------------------------------------------------------
# Synthetic pick builder
# ---------------------------------------------------------------------------

# Safe defaults: a pick that would otherwise pass every other gate.
#   - entry_price in a sane range
#   - direction LONG (avoids CRYPTO SHORT hard gate)
#   - pnl_pct is in PERCENT form (0.5 == 0.5%)
#   - score above the non-crypto floor (40) and crypto floor
#   - recent created_at so staleness doesn't bite
_SAFE_STRATEGY = "manual_override"      # not on any kill list
_SAFE_SOURCE = "manual"                 # not on any kill list
_SAFE_SYMBOL = "BTCUSDT"                # not on any kill list
_SAFE_ASSET = "CRYPTO"                  # not on any kill list


def _make_synthetic_pick(
    strategy: str = _SAFE_STRATEGY,
    source_system: str = _SAFE_SOURCE,
    symbol: str = _SAFE_SYMBOL,
    asset_class: str = _SAFE_ASSET,
) -> Dict[str, Any]:
    """Construct a minimally valid synthetic pick for gate testing.

    All fields except the one under test are set to values known to pass
    every other gate. pnl_pct is in PERCENT form (0.5 == 0.5%).
    """
    return {
        "id": f"synthetic_{strategy}_{symbol}",
        "symbol": symbol,
        "strategy": strategy,
        "source_system": source_system,
        "source": source_system,
        "asset_class": asset_class,
        "direction": "LONG",
        "status": "OPEN",
        "entry_price": 50000.0 if symbol.upper().startswith("BTC") else 100.0,
        "stop_loss": 49000.0 if symbol.upper().startswith("BTC") else 98.0,
        "take_profit": 52000.0 if symbol.upper().startswith("BTC") else 104.0,
        "score": 80.0,
        "confidence": 0.7,
        "conf": 0.7,
        "trust_score": 7.0,
        "trust_tier": "PROVEN",
        "pnl_pct": 0.5,              # 0.5% — PERCENT form, not 0.005
        "unrealized_pnl_pct": 0.5,
        "created_at": "2026-04-11T12:00:00",
        "timestamp": "2026-04-11T12:00:00",
        "generated_at": "2026-04-11T12:00:00",
        "mode": "SWING",
        "trade_timeframe": "4h",
        "health_at_entry": "healthy",
    }


# ---------------------------------------------------------------------------
# Category runners
# ---------------------------------------------------------------------------

def _run_category(
    label: str,
    entries: List[str],
    field: str,
    limit: int | None,
    quiet: bool,
) -> Tuple[int, int, List[str]]:
    """Run the smoke test for one kill-list category.

    Returns (tested, leaks, leak_names).
    """
    sorted_entries = sorted(entries)
    if limit is not None and limit > 0:
        sorted_entries = sorted_entries[:limit]

    tested = 0
    leaks: List[str] = []

    for entry in sorted_entries:
        kwargs: Dict[str, Any] = {}
        if field == "strategy":
            kwargs["strategy"] = entry
        elif field == "source_system":
            kwargs["source_system"] = entry
        elif field == "symbol":
            # Symbol must not collide with other kill behaviours; keep asset CRYPTO.
            kwargs["symbol"] = entry
        elif field == "asset_class":
            kwargs["asset_class"] = entry
            # For non-CRYPTO asset classes use a neutral symbol.
            kwargs["symbol"] = "AAPL" if entry != "CRYPTO" else _SAFE_SYMBOL

        pick = _make_synthetic_pick(**kwargs)
        try:
            passed = passes_active_gate(pick)
        except Exception as exc:  # pragma: no cover — defensive
            passed = True
            print(f"  [ERROR] {label} entry {entry!r} raised {exc!r}")

        tested += 1
        if passed:
            leaks.append(entry)
            if not quiet:
                print(f"  LEAK   {label:24s} {entry!r} passed gate (kill NOT firing)")
        elif not quiet:
            print(f"  ok     {label:24s} {entry!r} rejected")

    return tested, len(leaks), leaks


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Runtime smoke test: verify quality_gates kill lists "
                    "actually reject picks at the publish boundary.",
    )
    p.add_argument("--quiet", action="store_true",
                   help="Only print leaks + summary.")
    p.add_argument("--limit", type=int, default=None,
                   help="Test only the first N entries per category.")
    p.add_argument("--strategy", type=str, default=None,
                   help="Test a single strategy name and exit.")
    return p


def main(argv: List[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.strategy:
        pick = _make_synthetic_pick(strategy=args.strategy)
        passed = passes_active_gate(pick)
        verdict = "LEAK (gate did NOT fire)" if passed else "OK (rejected)"
        print(f"strategy={args.strategy!r}: {verdict}")
        return 0 if not passed else 1

    total_tested = 0
    total_leaks = 0
    all_leaks: Dict[str, List[str]] = {}

    categories = [
        ("PERMANENTLY_KILLED_STRATEGIES", sorted(PERMANENTLY_KILLED_STRATEGIES), "strategy"),
        ("BLOCKED_SOURCE_SYSTEMS",        sorted(BLOCKED_SOURCE_SYSTEMS),        "source_system"),
        ("BLOCKED_SYMBOLS",               sorted(BLOCKED_SYMBOLS),               "symbol"),
        ("BLOCKED_ASSET_CLASSES",         sorted(BLOCKED_ASSET_CLASSES),         "asset_class"),
    ]

    for label, entries, field in categories:
        if not args.quiet:
            print(f"\n== {label} ({len(entries)} total) ==")
        tested, leaks, names = _run_category(
            label, entries, field, args.limit, args.quiet,
        )
        total_tested += tested
        total_leaks += leaks
        if names:
            all_leaks[label] = names

    print("\n" + "=" * 60)
    print(f"SUMMARY: {total_tested} entries tested, {total_leaks} leaks")
    print("=" * 60)
    if all_leaks:
        for label, names in all_leaks.items():
            print(f"  {label}: {len(names)} leak(s)")
            for n in names:
                print(f"    - {n}")
    else:
        print("All kill-list entries are rejected at publish boundary.")

    return 0 if total_leaks == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
