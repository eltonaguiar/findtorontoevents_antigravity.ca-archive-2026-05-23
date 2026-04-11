"""Verify the named-vs-unknown strategy WR gap before flipping
NAMED_STRATEGY_STRICT from shadow to enforce.

Background
----------
Kimi Swarm 2026-04-11 v2 audit claims:
  - Named strategies   : 535 closed picks @ 50.0% WR
  - Unknown strategies : 1,130 closed picks @ 32.6% WR (-18.9pp gap)
The named-strategy gate already exists at audit_trail/quality_gates.py:3020
in shadow mode (env NAMED_STRATEGY_STRICT=shadow). This script reproduces
the bucket counts and win rates from real closed-picks data so peers can
sanity-check Kimi's claim before flipping to NAMED_STRATEGY_STRICT=1.

Source of truth: audit_dashboard/data/dashboard_data.json
                 (or alpha_engine/data/closed_picks.json fallback).
Bucketing       : alpha_engine.strategy_type_inference.infer_strategy_type
                  (same module the gate uses).

Output: stdout summary + tools/data/named_vs_unknown_wr_audit.json

Usage
-----
    python tools/audit_named_vs_unknown_wr.py
    python tools/audit_named_vs_unknown_wr.py --asset-class CRYPTO
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from alpha_engine.strategy_type_inference import infer_strategy_type  # noqa: E402

DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
CLOSED_PICKS_FALLBACK = REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "named_vs_unknown_wr_audit.json"


def _load_picks() -> list[dict]:
    candidates = [DASHBOARD_DATA, CLOSED_PICKS_FALLBACK]
    for p in candidates:
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"[warn] failed to read {p.name}: {e}", file=sys.stderr)
            continue
        if isinstance(data, list):
            return data
        for key in ("closed_picks", "closed", "picks_closed", "all_closed"):
            if isinstance(data, dict) and isinstance(data.get(key), list):
                return data[key]
        picks = data.get("picks") if isinstance(data, dict) else None
        if isinstance(picks, dict):
            for key in ("closed", "recent_closed", "all_closed"):
                if isinstance(picks.get(key), list):
                    return picks[key]
    return []


def _pnl(p: dict) -> float | None:
    for k in ("pnl_pct", "pnl_percent", "pnl", "return_pct", "result_pct"):
        v = p.get(k)
        if v is None:
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def _is_win(p: dict) -> bool | None:
    for k in ("status", "outcome", "result"):
        v = str(p.get(k) or "").upper()
        if v in ("WON", "WIN", "TP_HIT"):
            return True
        if v in ("LOST", "LOSS", "SL_HIT"):
            return False
    pnl = _pnl(p)
    if pnl is None:
        return None
    return pnl > 0


def _strategy(p: dict) -> str:
    return str(p.get("strategy") or p.get("source_system") or p.get("source") or "")


def _asset_class(p: dict) -> str:
    return str(p.get("asset_class") or p.get("asset") or "").upper()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset-class", default=None,
                    help="filter to single asset class (e.g. CRYPTO)")
    args = ap.parse_args()

    picks = _load_picks()
    if not picks:
        print("[error] no closed picks found", file=sys.stderr)
        return 2

    buckets: dict[str, dict] = {
        "named":   {"count": 0, "wins": 0, "losses": 0, "pnl": 0.0, "examples": []},
        "unknown": {"count": 0, "wins": 0, "losses": 0, "pnl": 0.0, "examples": []},
    }
    by_type_counts: dict[str, int] = defaultdict(int)
    skipped = 0

    for p in picks:
        if args.asset_class and _asset_class(p) != args.asset_class.upper():
            continue
        strat = _strategy(p)
        win = _is_win(p)
        if win is None:
            skipped += 1
            continue
        stype = infer_strategy_type(strat)
        by_type_counts[stype] += 1
        bucket = "unknown" if stype == "unknown" else "named"
        b = buckets[bucket]
        b["count"] += 1
        if win:
            b["wins"] += 1
        else:
            b["losses"] += 1
        pnl = _pnl(p) or 0.0
        b["pnl"] += pnl
        if len(b["examples"]) < 5:
            b["examples"].append(strat[:60])

    def _wr(b):
        n = b["count"]
        return round(b["wins"] / n * 100, 2) if n else 0.0

    summary = {
        "filter_asset_class": args.asset_class.upper() if args.asset_class else "ALL",
        "total_picks": sum(b["count"] for b in buckets.values()),
        "skipped_no_outcome": skipped,
        "named": {
            "count": buckets["named"]["count"],
            "wins": buckets["named"]["wins"],
            "losses": buckets["named"]["losses"],
            "win_rate_pct": _wr(buckets["named"]),
            "total_pnl": round(buckets["named"]["pnl"], 2),
            "avg_pnl": round(buckets["named"]["pnl"] / buckets["named"]["count"], 4)
                       if buckets["named"]["count"] else 0.0,
            "sample_strategies": buckets["named"]["examples"],
        },
        "unknown": {
            "count": buckets["unknown"]["count"],
            "wins": buckets["unknown"]["wins"],
            "losses": buckets["unknown"]["losses"],
            "win_rate_pct": _wr(buckets["unknown"]),
            "total_pnl": round(buckets["unknown"]["pnl"], 2),
            "avg_pnl": round(buckets["unknown"]["pnl"] / buckets["unknown"]["count"], 4)
                       if buckets["unknown"]["count"] else 0.0,
            "sample_strategies": buckets["unknown"]["examples"],
        },
        "wr_gap_pp": round(_wr(buckets["named"]) - _wr(buckets["unknown"]), 2),
        "by_type_counts": dict(sorted(by_type_counts.items(),
                                       key=lambda kv: -kv[1])),
        "kimi_v2_claim": {
            "named": {"count": 535, "wr": 50.0},
            "unknown": {"count": 1130, "wr": 32.6},
            "gap_pp": 17.4,
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    n = summary["named"]; u = summary["unknown"]
    print(f"=== named vs unknown WR audit ({summary['filter_asset_class']}) ===")
    print(f"  named   : n={n['count']:>6}  WR={n['win_rate_pct']:>5}%  pnl={n['total_pnl']:>10}  avg={n['avg_pnl']:>8}")
    print(f"  unknown : n={u['count']:>6}  WR={u['win_rate_pct']:>5}%  pnl={u['total_pnl']:>10}  avg={u['avg_pnl']:>8}")
    print(f"  gap     : {summary['wr_gap_pp']} pp  (Kimi v2 claim: 17.4 pp)")
    print(f"  skipped : {summary['skipped_no_outcome']} picks (no outcome field)")
    print(f"  wrote   : {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
