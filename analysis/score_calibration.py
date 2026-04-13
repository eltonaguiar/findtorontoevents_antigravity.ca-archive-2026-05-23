#!/usr/bin/env python3
"""
Score Calibration Analyzer — discover optimal score thresholds per asset class.

Reads resolved (closed) picks from the audit dashboard payload and computes:
  1. Win rate, profit factor, and avg PnL by score band per asset class
  2. Optimal score threshold per asset class (maximizes profit factor)
  3. Rolling 30-day analysis showing how optimal thresholds shift over time
  4. Per-symbol breakdown for high-frequency symbols (>= 20 trades)

Usage:
  python analysis/score_calibration.py
  python analysis/score_calibration.py --payload path/to/dashboard_data.json
  python analysis/score_calibration.py --output data/score_thresholds.json
"""

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

_WORKSPACE = Path(__file__).resolve().parent.parent
_DEFAULT_PAYLOAD = _WORKSPACE / "audit_dashboard" / "data" / "dashboard_data.json"
_DEFAULT_OUTPUT = _WORKSPACE / "data" / "score_thresholds.json"

MIN_PNL_THRESHOLD = 0.01  # ±0.01% flat band
PNL_CAP = 500.0           # cap single-trade PnL at ±500%
MIN_TRADES_FOR_THRESHOLD = 10
MIN_TRADES_FOR_SYMBOL = 20


def _cap(v: float) -> float:
    return max(-PNL_CAP, min(PNL_CAP, v))


def _outcome(pnl: float) -> str:
    if pnl > MIN_PNL_THRESHOLD:
        return "win"
    if pnl < -MIN_PNL_THRESHOLD:
        return "loss"
    return "flat"


def load_closed_picks(payload_path: str) -> list[dict]:
    with open(payload_path, encoding="utf-8") as f:
        data = json.load(f)
    picks_section = data.get("picks", data)
    raw = picks_section.get("recent_closed", [])
    out = []
    for p in raw:
        pnl = p.get("pnl_pct")
        score = p.get("score")
        if pnl is None or score is None:
            continue
        try:
            pnl = float(pnl)
            score = float(score)
        except (TypeError, ValueError):
            continue
        if pnl == 0 and not p.get("exit_reason"):
            continue
        out.append({
            "symbol": p.get("symbol", "UNKNOWN"),
            "asset_class": (p.get("asset_class") or "UNKNOWN").upper(),
            "score": score,
            "pnl_pct": _cap(pnl),
            "outcome": _outcome(pnl),
            "confidence": float(p.get("confidence") or 0),
            "trust_score": float(p.get("trust_score") or 0),
            "forward_wr": float(p.get("forward_wr") or 0),
            "rr_ratio": float(p.get("rr_ratio") or 0),
            "source_system": p.get("source_system", "unknown"),
            "strategy": p.get("strategy", "unknown"),
            "closed_at": p.get("closed_at", ""),
            "direction": (p.get("direction") or "LONG").upper(),
        })
    return out


def score_band_analysis(picks: list[dict], asset_class: str = None) -> list[dict]:
    """Compute WR, PF, avg PnL by score band, optionally filtered by asset class."""
    subset = picks if not asset_class else [p for p in picks if p["asset_class"] == asset_class]
    bands = [(0, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 100)]
    results = []
    for lo, hi in bands:
        b = [p for p in subset if lo <= p["score"] < hi]
        if not b:
            results.append({"band": f"{lo}-{hi}", "count": 0})
            continue
        wins = sum(1 for p in b if p["outcome"] == "win")
        losses = sum(1 for p in b if p["outcome"] == "loss")
        win_pnl = sum(p["pnl_pct"] for p in b if p["pnl_pct"] > 0)
        loss_pnl = abs(sum(p["pnl_pct"] for p in b if p["pnl_pct"] < 0))
        total = wins + losses
        results.append({
            "band": f"{lo}-{hi}",
            "count": len(b),
            "wins": wins,
            "losses": losses,
            "win_rate": round(wins / total * 100, 1) if total > 0 else 0,
            "profit_factor": round(win_pnl / loss_pnl, 2) if loss_pnl > 0 else (999 if win_pnl > 0 else 0),
            "avg_pnl": round(sum(p["pnl_pct"] for p in b) / len(b), 3),
            "total_pnl": round(sum(p["pnl_pct"] for p in b), 2),
        })
    return results


def find_optimal_threshold(picks: list[dict], asset_class: str = None) -> dict:
    """Find the score threshold that maximizes profit factor for a given asset class."""
    subset = picks if not asset_class else [p for p in picks if p["asset_class"] == asset_class]
    if len(subset) < MIN_TRADES_FOR_THRESHOLD:
        return {"asset_class": asset_class or "ALL", "threshold": 50, "reason": "insufficient_data"}

    best = {"threshold": 0, "pf": 0, "wr": 0, "count": 0, "total_pnl": 0}
    for threshold in range(30, 81, 5):
        above = [p for p in subset if p["score"] >= threshold]
        resolved = [p for p in above if p["outcome"] != "flat"]
        if len(resolved) < MIN_TRADES_FOR_THRESHOLD:
            continue
        wins = sum(1 for p in resolved if p["outcome"] == "win")
        win_pnl = sum(p["pnl_pct"] for p in above if p["pnl_pct"] > 0)
        loss_pnl = abs(sum(p["pnl_pct"] for p in above if p["pnl_pct"] < 0))
        pf = win_pnl / loss_pnl if loss_pnl > 0 else (999 if win_pnl > 0 else 0)
        wr = wins / len(resolved) * 100 if resolved else 0
        total_pnl = sum(p["pnl_pct"] for p in above)
        if pf > best["pf"]:
            best = {
                "threshold": threshold,
                "pf": round(pf, 3),
                "wr": round(wr, 1),
                "count": len(above),
                "total_pnl": round(total_pnl, 2),
            }
    best["asset_class"] = asset_class or "ALL"
    return best


def per_symbol_analysis(picks: list[dict]) -> list[dict]:
    """Per-symbol optimal thresholds for symbols with enough data."""
    by_symbol = defaultdict(list)
    for p in picks:
        by_symbol[p["symbol"]].append(p)

    results = []
    for symbol, sp in sorted(by_symbol.items(), key=lambda x: -len(x[1])):
        if len(sp) < MIN_TRADES_FOR_SYMBOL:
            continue
        opt = find_optimal_threshold(sp)
        opt["symbol"] = symbol
        opt["asset_class"] = sp[0]["asset_class"]
        opt["total_trades"] = len(sp)
        results.append(opt)
    return results


def rolling_threshold_analysis(picks: list[dict], window_days: int = 30, step_days: int = 7) -> list[dict]:
    """Show how optimal thresholds shift over time using a rolling window."""
    dated = []
    for p in picks:
        ca = p.get("closed_at", "")
        if not ca:
            continue
        try:
            dt = datetime.fromisoformat(ca.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            dated.append({**p, "_dt": dt})
        except (ValueError, TypeError):
            continue

    if len(dated) < MIN_TRADES_FOR_THRESHOLD:
        return []

    dated.sort(key=lambda x: x["_dt"])
    start = dated[0]["_dt"]
    end = dated[-1]["_dt"]

    from datetime import timedelta
    results = []
    cursor = start
    while cursor + timedelta(days=window_days) <= end:
        window_end = cursor + timedelta(days=window_days)
        window = [p for p in dated if cursor <= p["_dt"] < window_end]
        if len(window) >= MIN_TRADES_FOR_THRESHOLD:
            opt = find_optimal_threshold(window)
            opt["window_start"] = cursor.isoformat()
            opt["window_end"] = window_end.isoformat()
            results.append(opt)
        cursor += timedelta(days=step_days)
    return results


def generate_thresholds_json(picks: list[dict]) -> dict:
    """Generate the data/score_thresholds.json output used by the scoring pipeline."""
    asset_classes = sorted(set(p["asset_class"] for p in picks))
    thresholds = {}
    for ac in asset_classes:
        opt = find_optimal_threshold(picks, ac)
        thresholds[ac] = opt

    thresholds["ALL"] = find_optimal_threshold(picks)
    symbol_overrides = per_symbol_analysis(picks)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_closed_picks": len(picks),
        "asset_class_thresholds": thresholds,
        "symbol_overrides": symbol_overrides[:50],
        "rolling_history": rolling_threshold_analysis(picks),
    }


def main():
    parser = argparse.ArgumentParser(description="Score calibration analyzer")
    parser.add_argument("--payload", default=str(_DEFAULT_PAYLOAD), help="Path to dashboard_data.json")
    parser.add_argument("--output", default=str(_DEFAULT_OUTPUT), help="Output thresholds JSON path")
    parser.add_argument("--verbose", action="store_true", help="Print detailed analysis")
    args = parser.parse_args()

    if not os.path.isfile(args.payload):
        print(f"ERROR: Payload not found at {args.payload}")
        sys.exit(1)

    picks = load_closed_picks(args.payload)
    print(f"Loaded {len(picks)} closed picks from {args.payload}")

    if not picks:
        print("No valid picks found. Exiting.")
        sys.exit(1)

    # Global analysis
    print("\n=== Global Score Band Analysis ===")
    for row in score_band_analysis(picks):
        if row.get("count", 0) == 0:
            continue
        print(f"  {row['band']:>7s}: {row['count']:4d} picks, WR={row['win_rate']:5.1f}%, "
              f"PF={row['profit_factor']:6.2f}, AvgPnL={row['avg_pnl']:+.3f}%, "
              f"TotalPnL={row['total_pnl']:+.1f}%")

    # Per-asset-class analysis
    asset_classes = sorted(set(p["asset_class"] for p in picks))
    print("\n=== Optimal Thresholds by Asset Class ===")
    for ac in asset_classes:
        opt = find_optimal_threshold(picks, ac)
        ac_picks = [p for p in picks if p["asset_class"] == ac]
        print(f"  {ac:>12s}: threshold={opt['threshold']:2d}, PF={opt.get('pf', 0):.2f}, "
              f"WR={opt.get('wr', 0):.1f}%, n={opt.get('count', 0)}, "
              f"PnL={opt.get('total_pnl', 0):+.1f}% (of {len(ac_picks)} total)")

    opt_all = find_optimal_threshold(picks)
    print(f"  {'ALL':>12s}: threshold={opt_all['threshold']:2d}, PF={opt_all.get('pf', 0):.2f}, "
          f"WR={opt_all.get('wr', 0):.1f}%, n={opt_all.get('count', 0)}")

    # Per-symbol analysis
    if args.verbose:
        print("\n=== Top Symbol Overrides ===")
        for s in per_symbol_analysis(picks)[:15]:
            print(f"  {s['symbol']:>15s} ({s['asset_class']:>8s}): threshold={s['threshold']:2d}, "
                  f"PF={s.get('pf', 0):.2f}, WR={s.get('wr', 0):.1f}%, n={s['total_trades']}")

    # Generate output
    output = generate_thresholds_json(picks)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)
    print(f"\nWrote thresholds to {args.output}")


if __name__ == "__main__":
    main()
