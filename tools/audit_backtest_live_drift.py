"""Backtest -> Live drift audit.

User question (2026-04-12): "if something passes a backtest after backtest
regardless of timeline, it would be quite a top performer in a real market
— but see if it holds true."

Hypothesis to test: strategies that pass BOTH primary backtest (high WR)
AND walk-forward OOS (high WR) should be top live performers.

Data sources:
  alpha_engine/data/walkforward_results.json  — per-strategy backtest + WF OOS
  audit_dashboard/data/dashboard_data.json    — canonical closed picks for live WR

For each strategy:
  1. backtest_wr           from walkforward_results.json win_rate
  2. wf_oos_wr             from walkforward_results.json wf_oos_wr
  3. live_wr               computed from canonical closed picks
  4. backtest_to_wf_decay  = backtest_wr - wf_oos_wr
  5. wf_to_live_decay      = wf_oos_wr - live_wr
  6. backtest_to_live_decay = backtest_wr - live_wr

Bucket classification (binary gates):
  PASSES_BOTH_BACKTESTS: win_rate >= 60 AND wf_oos_wr >= 55
  ONLY_BACKTEST:         win_rate >= 60 AND wf_oos_wr <  55  (classic overfit)
  ONLY_WALK_FORWARD:     win_rate <  60 AND wf_oos_wr >= 55  (rare, rehab candidate)
  PASSES_NEITHER:        both below thresholds

Verdict per-strategy (live validation):
  CONSISTENT_STRONG:  passes both backtests AND live WR >= 55
  BACKTEST_LIED:      passes both backtests BUT live WR < 50   (drift >= 10pp)
  EXPECTED_WEAK:      passes neither AND live WR < 50           (backtest correctly predicted)
  LIVE_SURPRISE:      passes neither BUT live WR >= 55          (backtest missed real edge)

Output: tools/data/backtest_live_drift_audit.json + stdout summary

Read-only. Answers the "does passing backtests predict live performance?"
question directly.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WALKFORWARD = REPO_ROOT / "alpha_engine" / "data" / "walkforward_results.json"
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "backtest_live_drift_audit.json"

BACKTEST_WR_GATE = 60.0   # "passes backtest"
WF_OOS_WR_GATE = 55.0     # "passes walk-forward OOS"
LIVE_WR_STRONG = 55.0     # "live top performer"
LIVE_WR_WEAK = 50.0       # "live underperformer"
MIN_LIVE_N = 10           # minimum live closed picks to classify
BACKTEST_LIED_DRIFT = 10.0  # flag if backtest_to_live_decay >= this


def _load_wf() -> list[dict]:
    if not WALKFORWARD.exists():
        return []
    try:
        d = json.loads(WALKFORWARD.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return d.get("strategies", []) or []


def _load_closed() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        return []
    try:
        d = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return d.get("picks", {}).get("recent_closed", []) or []


def _is_win(p: dict) -> bool | None:
    s = str(p.get("status") or p.get("outcome") or "").upper()
    if s in ("WON", "WIN", "TP_HIT"):
        return True
    if s in ("LOST", "LOSS", "SL_HIT"):
        return False
    pnl = p.get("pnl_pct")
    if pnl is None:
        return None
    try:
        return float(pnl) > 0
    except (TypeError, ValueError):
        return None


def _live_stats_by_strategy(picks: list[dict]) -> dict[str, dict]:
    by: dict[str, dict] = defaultdict(lambda: {"n": 0, "wins": 0})
    for p in picks:
        w = _is_win(p)
        if w is None:
            continue
        strat = str(p.get("strategy") or "")
        src = str(p.get("source_system") or "")
        # Try strategy first, then source_system
        for key in (strat, src):
            if not key:
                continue
            by[key]["n"] += 1
            if w:
                by[key]["wins"] += 1
    out: dict[str, dict] = {}
    for k, v in by.items():
        if v["n"] >= 1:
            out[k] = {
                "n": v["n"],
                "wins": v["wins"],
                "wr": round(v["wins"] / v["n"] * 100, 2),
            }
    return out


def _classify(backtest_wr: float, wf_oos_wr: float, live_wr: float | None, live_n: int) -> tuple[str, str]:
    passes_bt = backtest_wr >= BACKTEST_WR_GATE
    passes_wf = wf_oos_wr >= WF_OOS_WR_GATE

    if passes_bt and passes_wf:
        bucket = "PASSES_BOTH_BACKTESTS"
    elif passes_bt and not passes_wf:
        bucket = "ONLY_BACKTEST"
    elif not passes_bt and passes_wf:
        bucket = "ONLY_WALK_FORWARD"
    else:
        bucket = "PASSES_NEITHER"

    if live_n < MIN_LIVE_N or live_wr is None:
        verdict = "INSUFFICIENT_LIVE_DATA"
    elif bucket == "PASSES_BOTH_BACKTESTS" and live_wr >= LIVE_WR_STRONG:
        verdict = "CONSISTENT_STRONG"
    elif bucket == "PASSES_BOTH_BACKTESTS" and live_wr < LIVE_WR_WEAK:
        verdict = "BACKTEST_LIED"
    elif bucket == "PASSES_BOTH_BACKTESTS":
        verdict = "CONSISTENT_MID"
    elif bucket == "PASSES_NEITHER" and live_wr < LIVE_WR_WEAK:
        verdict = "EXPECTED_WEAK"
    elif bucket == "PASSES_NEITHER" and live_wr >= LIVE_WR_STRONG:
        verdict = "LIVE_SURPRISE"
    elif bucket == "ONLY_BACKTEST" and live_wr < LIVE_WR_WEAK:
        verdict = "BACKTEST_ONLY_LIED"
    elif bucket == "ONLY_BACKTEST" and live_wr >= LIVE_WR_STRONG:
        verdict = "BACKTEST_ONLY_OK"
    else:
        verdict = "MIXED"

    return bucket, verdict


def main() -> int:
    wf_strats = _load_wf()
    if not wf_strats:
        print("[error] no walkforward_results.json", file=sys.stderr)
        return 2
    closed = _load_closed()
    if not closed:
        print("[error] no closed picks", file=sys.stderr)
        return 2

    live_by_name = _live_stats_by_strategy(closed)

    rows = []
    bucket_counts: dict[str, int] = defaultdict(int)
    verdict_counts: dict[str, int] = defaultdict(int)

    for s in wf_strats:
        name = s.get("strategy", "")
        backtest_wr = float(s.get("win_rate") or 0)
        wf_oos_wr = float(s.get("wf_oos_wr") or 0)
        wf_folds = int(s.get("wf_folds") or 0)
        wf_decay = float(s.get("wf_decay") or 0)
        bt_pf = float(s.get("profit_factor") or 0)
        bt_sharpe = float(s.get("sharpe") or 0)
        bt_trades = int(s.get("trades") or 0)
        verdict_bt = str(s.get("verdict") or "")

        live = live_by_name.get(name, {})
        live_n = int(live.get("n", 0))
        live_wr = live.get("wr")

        bucket, verdict = _classify(backtest_wr, wf_oos_wr, live_wr, live_n)
        bucket_counts[bucket] += 1
        verdict_counts[verdict] += 1

        drift_bt_to_live = round(backtest_wr - (live_wr or 0), 2) if live_wr is not None else None
        drift_wf_to_live = round(wf_oos_wr - (live_wr or 0), 2) if live_wr is not None else None

        rows.append({
            "strategy": name,
            "bt_trades": bt_trades,
            "backtest_wr": backtest_wr,
            "bt_pf": bt_pf,
            "bt_sharpe": bt_sharpe,
            "wf_folds": wf_folds,
            "wf_oos_wr": wf_oos_wr,
            "wf_decay": wf_decay,
            "verdict_bt": verdict_bt,
            "live_n": live_n,
            "live_wr": live_wr,
            "drift_bt_to_live": drift_bt_to_live,
            "drift_wf_to_live": drift_wf_to_live,
            "bucket": bucket,
            "verdict": verdict,
        })

    # Sort by drift_bt_to_live descending (biggest decliners first)
    rows_sorted = sorted(rows, key=lambda r: -(r["drift_bt_to_live"] or -999))

    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_strategies": len(rows),
        "bucket_counts": dict(bucket_counts),
        "verdict_counts": dict(verdict_counts),
        "gates": {
            "backtest_wr_gate": BACKTEST_WR_GATE,
            "wf_oos_wr_gate": WF_OOS_WR_GATE,
            "live_wr_strong": LIVE_WR_STRONG,
            "live_wr_weak": LIVE_WR_WEAK,
            "min_live_n": MIN_LIVE_N,
        },
        "rows": rows_sorted,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    print(f"=== Backtest -> Live Drift Audit ===")
    print(f"  total strategies: {len(rows)}")
    print(f"  gates: backtest>={BACKTEST_WR_GATE}% WR, WF OOS >={WF_OOS_WR_GATE}%, live strong >={LIVE_WR_STRONG}%, live weak <{LIVE_WR_WEAK}%, min live n={MIN_LIVE_N}")
    print()
    print(f"--- Bucket distribution ---")
    for b, n in sorted(bucket_counts.items(), key=lambda kv: -kv[1]):
        print(f"  {b:28} {n:>4}")
    print()
    print(f"--- Verdict distribution ---")
    for v, n in sorted(verdict_counts.items(), key=lambda kv: -kv[1]):
        print(f"  {v:28} {n:>4}")
    print()

    # The answer to the user's question:
    passed_both = [r for r in rows if r["bucket"] == "PASSES_BOTH_BACKTESTS"]
    with_live = [r for r in passed_both if r["live_n"] >= MIN_LIVE_N]
    print(f"=== User hypothesis test ===")
    print(f'  "If it passes both backtest and walk-forward, is it a live top performer?"')
    print(f"  Strategies passing BOTH backtests: {len(passed_both)}")
    print(f"    with sufficient live data: {len(with_live)}")
    if with_live:
        live_strong = sum(1 for r in with_live if (r["live_wr"] or 0) >= LIVE_WR_STRONG)
        live_weak = sum(1 for r in with_live if (r["live_wr"] or 0) < LIVE_WR_WEAK)
        live_mid = len(with_live) - live_strong - live_weak
        print(f"    live WR >= {LIVE_WR_STRONG}%:        {live_strong}  ({live_strong/len(with_live)*100:.0f}%)")
        print(f"    live WR {LIVE_WR_WEAK}-{LIVE_WR_STRONG}%:        {live_mid}  ({live_mid/len(with_live)*100:.0f}%)")
        print(f"    live WR < {LIVE_WR_WEAK}% (BACKTEST LIED): {live_weak}  ({live_weak/len(with_live)*100:.0f}%)")
        hypothesis_rate = live_strong / len(with_live) * 100
        print()
        print(f"  VERDICT: backtest+walk-forward predicts LIVE TOP PERFORMER {hypothesis_rate:.0f}% of the time")
        if hypothesis_rate >= 70:
            print(f"    Hypothesis HOLDS. Backtest chain is predictive.")
        elif hypothesis_rate >= 50:
            print(f"    Hypothesis PARTIAL. Backtest chain is weakly predictive — 1 in 3 winners becomes a live loser.")
        else:
            print(f"    Hypothesis FAILS. Backtest chain does not reliably predict live performance.")
    print()

    # Top decliners (biggest BACKTEST_LIED cases)
    decliners = sorted(
        [r for r in rows if r["drift_bt_to_live"] is not None and r["drift_bt_to_live"] >= BACKTEST_LIED_DRIFT and r["live_n"] >= MIN_LIVE_N],
        key=lambda r: -r["drift_bt_to_live"],
    )
    if decliners:
        print(f"--- TOP 15 DRIFT DECLINERS (backtest WR - live WR >= {BACKTEST_LIED_DRIFT}pp) ---")
        print(f"  {'strategy':<44} {'bt_wr':>6} {'wf_oos':>7} {'live_wr':>8} {'live_n':>7} {'drift':>7}")
        for r in decliners[:15]:
            print(f"  {r['strategy'][:44]:<44} {r['backtest_wr']:>6.1f} {r['wf_oos_wr']:>7.1f} {r['live_wr']:>8.1f} {r['live_n']:>7} {r['drift_bt_to_live']:>+7.1f}")
    print()
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
