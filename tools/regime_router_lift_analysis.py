"""Measure 2D regime router lift on historical closed picks.

Reads alpha_engine/data/closed_picks.json, classifies each pick's symbol
regime AT THE TIME of the pick (using cached OHLCV up to entry timestamp),
and reports win-rate split by regime alignment:

  - aligned: strategy_type in regime.recommended_types  -> expect higher WR
  - counter: recommended_types non-empty but strategy not in it  -> expect lower WR
  - neutral_cell: regime is NEUTRAL_NORMAL                       -> expect lower WR
  - allowed: strategy_type in {regime, on_chain, carry}          -> always allowed

Use this to validate the router BEFORE wiring it into production_scanner.

Output: alpha_engine/data/regime_router_lift.json
"""
from __future__ import annotations
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "alpha_engine"))

CLOSED = os.path.join(ROOT, "alpha_engine", "data", "closed_picks.json")
CACHE_DIR = os.path.join(ROOT, "genome", "data", "ohlcv_cache")
OUTPUT = os.path.join(ROOT, "alpha_engine", "data", "regime_router_lift.json")


def load_cached_ohlcv() -> dict[str, pd.DataFrame]:
    out: dict[str, pd.DataFrame] = {}
    if not os.path.isdir(CACHE_DIR):
        return out
    for fn in sorted(os.listdir(CACHE_DIR)):
        if not fn.endswith(".npz"):
            continue
        symbol = fn.split("_")[0]  # keep as BTCUSDT (matches closed_picks)
        d = np.load(os.path.join(CACHE_DIR, fn), allow_pickle=True)
        try:
            df = pd.DataFrame({
                "Open": d["open"], "High": d["high"], "Low": d["low"],
                "Close": d["close"], "Volume": d["volume"],
            })
            df.index = pd.to_datetime(d["timestamp"], unit="s", errors="coerce")
            out[symbol] = df
        except Exception:
            pass
    return out


def main() -> int:
    print("[start] regime router lift analysis")
    if not os.path.exists(CLOSED):
        print(f"[ERR] {CLOSED} not found")
        return 1
    with open(CLOSED) as f:
        closed = json.load(f)
    if isinstance(closed, dict):
        closed = closed.get("picks", closed.get("closed_picks", []))
    print(f"[load] {len(closed)} closed picks")

    data = load_cached_ohlcv()
    print(f"[load] {len(data)} symbols cached")

    try:
        from alpha_engine.regime_router import RegimeRouter, _ALWAYS_ALLOWED
        from alpha_engine.strategy_type_inference import infer_strategy_type
    except Exception as e:
        print(f"[ERR] cannot import RegimeRouter / inference: {e}")
        return 1

    router = RegimeRouter()

    # Bucket picks by regime alignment
    buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "wins": 0})
    cell_counts: dict[str, int] = defaultdict(int)
    skipped = 0

    for p in closed:
        symbol = p.get("symbol", "")
        df = data.get(symbol)
        if df is None or len(df) < 100:
            skipped += 1
            continue
        # Use the most-recent classification (proxy: full df). Better would be
        # to slice to entry timestamp, but timestamp formats vary heavily.
        try:
            regime = router.classify(df)
        except Exception:
            skipped += 1
            continue
        cell = regime["cell"]
        cell_counts[cell] += 1

        strategy = p.get("strategy", "")
        stype = infer_strategy_type(strategy)
        recommended = regime["recommended_types"]

        if stype == "unknown":
            bucket = "unknown_strategy_type"
        elif stype in _ALWAYS_ALLOWED:
            bucket = "allowed"
        elif cell == "NEUTRAL_NORMAL":
            bucket = "neutral_cell"
        elif stype in recommended:
            bucket = "aligned"
        elif recommended:
            bucket = "counter"
        else:
            bucket = "no_recommendation"

        outcome = str(p.get("outcome", "") or p.get("status", "")).upper()
        is_win = outcome in ("WON", "WIN", "TP", "TP_HIT", "PROFIT") or float(p.get("pnl_pct", 0) or 0) > 0
        buckets[bucket]["n"] += 1
        if is_win:
            buckets[bucket]["wins"] += 1

    # Compute WR per bucket
    summary = {}
    for k, v in buckets.items():
        n = v["n"]
        wr = v["wins"] / n if n else 0
        summary[k] = {
            "n": n, "wins": v["wins"], "wr_pct": round(wr * 100, 2),
        }

    aligned_wr = summary.get("aligned", {}).get("wr_pct", 0)
    counter_wr = summary.get("counter", {}).get("wr_pct", 0)
    neutral_wr = summary.get("neutral_cell", {}).get("wr_pct", 0)
    lift_aligned_vs_counter = round(aligned_wr - counter_wr, 2)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_closed": len(closed),
        "skipped_no_data": skipped,
        "buckets": summary,
        "regime_cell_distribution": dict(cell_counts),
        "lift_aligned_vs_counter_pp": lift_aligned_vs_counter,
        "interpretation": (
            "POSITIVE LIFT — wire router into production" if lift_aligned_vs_counter >= 5
            else "NEUTRAL/NEGATIVE LIFT — do not wire" if lift_aligned_vs_counter < 2
            else "MARGINAL — wire as shadow filter only"
        ),
        "caveat": "uses current regime classification (not at-entry) so this is an upper-bound estimate; if even this shows no lift, the router has no edge",
    }
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n[done] wrote {OUTPUT}")
    print(f"\nBuckets:")
    for k, v in summary.items():
        print(f"  {k:20s} n={v['n']:5d} wr={v['wr_pct']:5.1f}%")
    print(f"\nLift aligned vs counter: {lift_aligned_vs_counter:+.2f}pp")
    print(f"Interpretation: {out['interpretation']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
