"""Rank every strategy by strict REAL-MONEY-DEPLOYMENT criteria.

User direction 2026-04-11: "do NOT kill any bots, but find which strategies
REALLY have an edge from a real-money risk-management perspective. Prove it."

This tool reads the canonical closed-picks ledger and applies industry-
standard real-money-deployment hard gates. Each strategy is classified into
one of three tiers, with REASONS attached so a human reviewer can audit
every claim.

Real-money hard gates (ALL must pass for TIER_A):
  G1. Sample size       n >= 100      (statistical significance)
  G2. Win rate          >= 50.0 %     (better than random)
  G3. Profit factor     >= 1.30       (gross win / gross loss)
  G4. Net expectancy    >= +0.20 %    AFTER 0.30% round-trip cost deduction
  G5. Per-trade Sharpe  >= 0.10
  G6. Max drawdown      <= 25.0 %     (cumulative drawdown of trade PnL series)
  G7. Worst trade       >  -10.0 %    (no catastrophic single losses)
  G8. Recency           >= 10 trades in last 30 days
                        OR last_trade < 14 days old (active enough)

Tiering:
  TIER_A (REAL_MONEY_READY): passes ALL 8 gates
  TIER_B (PAPER_TRADE):      passes G1-G4 (the math gates) but fails 1-2 of G5-G8
  TIER_C (DO_NOT_DEPLOY):    fails G1-G4 (math doesn't work)
  TIER_X (INSUFFICIENT_DATA):n < 30 trades

The point of this tool is to PROVE worthiness on real data, not opinion.

Output:
  - stdout summary
  - tools/data/real_money_worthy_strategies.json (ranked, full evidence)

Usage:
    python tools/find_real_money_worthy_strategies.py
    python tools/find_real_money_worthy_strategies.py --asset-class CRYPTO
    python tools/find_real_money_worthy_strategies.py --min-trades 50
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "real_money_worthy_strategies.json"

# Hard gates
G1_MIN_TRADES = 100
G2_MIN_WR_PCT = 50.0
G3_MIN_PF = 1.30
G4_MIN_NET_EXPECTANCY_PCT = 0.20  # AFTER cost deduction
G5_MIN_SHARPE = 0.10
G6_MAX_DRAWDOWN_PCT = 25.0
G7_WORST_TRADE_FLOOR_PCT = -10.0
G8_MIN_RECENT_TRADES = 10
G8_RECENCY_DAYS = 30
G8_LAST_TRADE_MAX_AGE_DAYS = 14
ROUND_TRIP_COST_PCT = 0.30  # crypto altcoin conservative

INSUFFICIENT_DATA_THRESHOLD = 30


def _load_picks() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        return []
    try:
        data = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    picks = data.get("picks") if isinstance(data, dict) else None
    if isinstance(picks, dict):
        for key in ("closed", "recent_closed", "all_closed"):
            v = picks.get(key)
            if isinstance(v, list):
                return v
    if isinstance(data, dict):
        for key in ("closed_picks", "closed", "all_closed"):
            v = data.get(key)
            if isinstance(v, list):
                return v
    return data if isinstance(data, list) else []


def _pnl(p: dict) -> float | None:
    for k in ("pnl_pct", "pnl_percent", "pnl", "return_pct"):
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
    return pnl > 0 if pnl is not None else None


def _ts(p: dict) -> datetime | None:
    for k in ("closed_at", "exit_time", "close_time", "resolved_at", "timestamp", "ts"):
        v = p.get(k)
        if not v:
            continue
        if isinstance(v, (int, float)):
            try:
                return datetime.fromtimestamp(v, tz=timezone.utc)
            except (OverflowError, OSError, ValueError):
                continue
        s = str(v).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(s)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _strategy(p: dict) -> str:
    return str(p.get("strategy") or "")


def _asset_class(p: dict) -> str:
    return str(p.get("asset_class") or p.get("asset") or "").upper()


def _max_drawdown(pnls_chrono: list[float]) -> float:
    if not pnls_chrono:
        return 0.0
    cum = 0.0
    peak = 0.0
    max_dd = 0.0
    for p in pnls_chrono:
        cum += p
        if cum > peak:
            peak = cum
        dd = peak - cum
        if dd > max_dd:
            max_dd = dd
    return max_dd


def _evaluate_strategy(picks: list[dict], now: datetime) -> dict:
    """Compute every metric the gates need."""
    rows = []
    for p in picks:
        win = _is_win(p)
        pnl = _pnl(p)
        ts = _ts(p)
        if win is None or pnl is None:
            continue
        rows.append((ts, pnl, win))
    if not rows:
        return None
    rows_with_ts = [r for r in rows if r[0] is not None]
    if rows_with_ts:
        rows_with_ts.sort(key=lambda r: r[0])
        chrono_pnls = [r[1] for r in rows_with_ts]
    else:
        chrono_pnls = [r[1] for r in rows]
    n = len(rows)
    wins = sum(1 for _, _, w in rows if w)
    losses = n - wins
    pnls = [r[1] for r in rows]
    gw = sum(p for p in pnls if p > 0)
    gl = abs(sum(p for p in pnls if p < 0))
    pf = (gw / gl) if gl > 0 else (99.9 if gw > 0 else 0.0)
    wr = wins / n * 100
    avg_pnl = sum(pnls) / n
    net_expectancy = avg_pnl - ROUND_TRIP_COST_PCT
    if n >= 2:
        try:
            std = statistics.stdev(pnls)
            sharpe = (avg_pnl / std) if std > 0 else 0.0
        except statistics.StatisticsError:
            sharpe = 0.0
    else:
        sharpe = 0.0
    max_dd = _max_drawdown(chrono_pnls)
    worst = min(pnls)
    best = max(pnls)
    last_trade_ts = rows_with_ts[-1][0] if rows_with_ts else None
    cutoff = now - timedelta(days=G8_RECENCY_DAYS)
    recent_count = sum(1 for ts, _, _ in rows_with_ts if ts >= cutoff)
    last_trade_age_days = (now - last_trade_ts).days if last_trade_ts else None
    return {
        "trades": n,
        "wins": wins,
        "losses": losses,
        "win_rate_pct": round(wr, 2),
        "profit_factor": round(pf, 3),
        "total_pnl_pct": round(sum(pnls), 2),
        "avg_pnl_pct": round(avg_pnl, 4),
        "net_expectancy_after_cost_pct": round(net_expectancy, 4),
        "per_trade_sharpe": round(sharpe, 4),
        "max_drawdown_pct": round(max_dd, 2),
        "worst_trade_pct": round(worst, 2),
        "best_trade_pct": round(best, 2),
        "last_trade_age_days": last_trade_age_days,
        "trades_last_30d": recent_count,
    }


def _classify(stats: dict) -> dict:
    n = stats["trades"]
    if n < INSUFFICIENT_DATA_THRESHOLD:
        return {"tier": "TIER_X", "label": "INSUFFICIENT_DATA", "passes": [], "fails": [f"n={n} < {INSUFFICIENT_DATA_THRESHOLD}"]}

    gates = {
        "G1_n_ge_100":             n >= G1_MIN_TRADES,
        "G2_wr_ge_50":             stats["win_rate_pct"] >= G2_MIN_WR_PCT,
        "G3_pf_ge_1_30":           stats["profit_factor"] >= G3_MIN_PF,
        "G4_net_exp_ge_0_20":      stats["net_expectancy_after_cost_pct"] >= G4_MIN_NET_EXPECTANCY_PCT,
        "G5_sharpe_ge_0_10":       stats["per_trade_sharpe"] >= G5_MIN_SHARPE,
        "G6_dd_le_25":             stats["max_drawdown_pct"] <= G6_MAX_DRAWDOWN_PCT,
        "G7_worst_gt_neg_10":      stats["worst_trade_pct"] > G7_WORST_TRADE_FLOOR_PCT,
        "G8_recent_active":        (
            (stats["trades_last_30d"] or 0) >= G8_MIN_RECENT_TRADES
            or (stats["last_trade_age_days"] is not None and stats["last_trade_age_days"] <= G8_LAST_TRADE_MAX_AGE_DAYS)
        ),
    }
    passes = [g for g, ok in gates.items() if ok]
    fails = [g for g, ok in gates.items() if not ok]

    math_gates_passed = all(gates[g] for g in ("G1_n_ge_100", "G2_wr_ge_50", "G3_pf_ge_1_30", "G4_net_exp_ge_0_20"))

    if not fails:
        tier, label = "TIER_A", "REAL_MONEY_READY"
    elif math_gates_passed:
        tier, label = "TIER_B", "PAPER_TRADE_FIRST"
    else:
        tier, label = "TIER_C", "DO_NOT_DEPLOY"

    return {"tier": tier, "label": label, "passes": passes, "fails": fails, "gate_results": gates}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset-class", default=None)
    ap.add_argument("--min-trades", type=int, default=INSUFFICIENT_DATA_THRESHOLD)
    args = ap.parse_args()

    picks = _load_picks()
    if not picks:
        print("[error] no closed picks loaded", file=sys.stderr)
        return 2

    by_strat: dict[str, list[dict]] = defaultdict(list)
    for p in picks:
        if args.asset_class and _asset_class(p) != args.asset_class.upper():
            continue
        s = _strategy(p)
        if s:
            by_strat[s].append(p)

    now = datetime.now(timezone.utc)
    results = []
    for strat, sp in by_strat.items():
        stats = _evaluate_strategy(sp, now)
        if not stats:
            continue
        if stats["trades"] < args.min_trades:
            continue
        cls = _classify(stats)
        results.append({"strategy": strat, **stats, **cls})

    def _rank_key(r):
        tier_order = {"TIER_A": 0, "TIER_B": 1, "TIER_C": 2, "TIER_X": 3}
        return (
            tier_order.get(r["tier"], 9),
            -(r["net_expectancy_after_cost_pct"] or 0),
            -(r["per_trade_sharpe"] or 0),
            -(r["trades"]),
        )

    results.sort(key=_rank_key)

    counts = defaultdict(int)
    for r in results:
        counts[r["tier"]] += 1
    summary = {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "filter_asset_class": args.asset_class.upper() if args.asset_class else "ALL",
        "min_trades_to_evaluate": args.min_trades,
        "round_trip_cost_pct": ROUND_TRIP_COST_PCT,
        "total_strategies_evaluated": len(results),
        "tier_counts": dict(counts),
        "gates": {
            "G1_min_trades": G1_MIN_TRADES,
            "G2_min_wr_pct": G2_MIN_WR_PCT,
            "G3_min_pf": G3_MIN_PF,
            "G4_min_net_expectancy_pct": G4_MIN_NET_EXPECTANCY_PCT,
            "G5_min_sharpe": G5_MIN_SHARPE,
            "G6_max_drawdown_pct": G6_MAX_DRAWDOWN_PCT,
            "G7_worst_trade_floor_pct": G7_WORST_TRADE_FLOOR_PCT,
            "G8_min_recent_30d": G8_MIN_RECENT_TRADES,
            "G8_last_trade_max_age_days": G8_LAST_TRADE_MAX_AGE_DAYS,
        },
        "ranked_strategies": results,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    # Stdout summary
    print(f"=== Real-Money Worthy Strategy Audit ({summary['filter_asset_class']}) ===")
    print(f"  evaluated: {len(results)} strategies (min {args.min_trades} trades)")
    print(f"  cost model: {ROUND_TRIP_COST_PCT}% round-trip")
    print(f"  tiers: TIER_A={counts['TIER_A']} TIER_B={counts['TIER_B']} TIER_C={counts['TIER_C']} TIER_X={counts['TIER_X']}")
    print()

    a = [r for r in results if r["tier"] == "TIER_A"]
    if a:
        print(f"--- TIER_A: REAL_MONEY_READY ({len(a)}) ---")
        for r in a:
            print(f"  {r['strategy'][:50]:50}  n={r['trades']:>4}  WR={r['win_rate_pct']:>5.1f}%  PF={r['profit_factor']:>5.2f}  netExp={r['net_expectancy_after_cost_pct']:+.2f}%  Sharpe={r['per_trade_sharpe']:+.2f}  DD={r['max_drawdown_pct']:.1f}%  recent30d={r['trades_last_30d']}")
    else:
        print("--- TIER_A: REAL_MONEY_READY (0) — NO strategy passes all 8 gates ---")
    print()

    b = [r for r in results if r["tier"] == "TIER_B"]
    if b:
        print(f"--- TIER_B: PAPER_TRADE_FIRST (top 15 of {len(b)}) ---")
        for r in b[:15]:
            print(f"  {r['strategy'][:50]:50}  n={r['trades']:>4}  WR={r['win_rate_pct']:>5.1f}%  PF={r['profit_factor']:>5.2f}  netExp={r['net_expectancy_after_cost_pct']:+.2f}%  Sharpe={r['per_trade_sharpe']:+.2f}  fails={','.join(r['fails'])[:50]}")
    print()

    print(f"  full ranked report: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
