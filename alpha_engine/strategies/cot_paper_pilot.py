#!/usr/bin/env python3
"""COT Paper Pilot — SHADOW state tracker for cot_positioning + CT=F.

SUPREME EDGE 2026-05-12 — user accepted single-class deviation. This script
provides an isolated paper-pilot ledger for the DSR=1.0000 verified
cot_positioning + CT=F edge (n=100, WR 90%, Sharpe +1.377) ahead of any
real-money LIVE_EXECUTION decision.

## Architecture

Reads existing trading_picks rows WHERE strategy='cot_positioning' AND
symbol='CT=F' (no new pick emission — the strategy is already running per
Agent A DB probe). Computes rolling P&L at 1-contract notional ($5/tick × 50,000
lb cotton contract), compares to expected $3.40-$13.40 net per trade.

Output: audit_dashboard/data/cot_paper_pilot_status.json — consumed by
audit_dashboard/paper_pilot.html viewer.

## Codex SHADOW state advance

Per master plan governance:
  REHAB → OOS_READY (DSR>=0.95 + n>=100 + Tier-2 metrics) ← already verified
  OOS_READY → SHADOW (14-30d forward shadow tracking) ← THIS PILOT
  SHADOW → LIVE_ELIGIBLE (variance ±50% of expected for 4+ weeks)

## Graduation gate

After 4 weeks of paper tracking:
  - Net P&L within ±50% of expected $3.40-$13.40/trade × n_trades → READY
  - Net P&L outside band → FAIL (back to REHAB; re-investigate)
  - n_trades < 4 → INSUFFICIENT_DATA (extend window)

Usage:
    python alpha_engine/strategies/cot_paper_pilot.py            # default
    python alpha_engine/strategies/cot_paper_pilot.py --dry-run  # no JSON write
    python alpha_engine/strategies/cot_paper_pilot.py --window-days 60

NFA — paper pilot only. No real-money sizing without user explicit approval +
graduation gate clear.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

try:
    import pymysql
except ImportError:
    print("ERROR: pymysql not installed", file=sys.stderr)
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent.parent

# Contract spec
CONTRACT_NOTIONAL_LBS = 50_000
TICK_USD = 5.00   # $0.0001/lb × 50,000 lbs = $5
ROUND_TRIP_COST_USD = 10.00  # $5 commission + $5 slippage
EXPECTED_NET_PER_TRADE_USD_LOW = 3.40
EXPECTED_NET_PER_TRADE_USD_HIGH = 13.40


def connect():
    return pymysql.connect(
        host=os.environ.get("DB_STOCKS_HOST", "mysql.50webs.com"),
        user=os.environ.get("DB_STOCKS_USER", "ejaguiar1_stocks"),
        password=os.environ.get("DB_STOCKS_PASSWORD", "stocks"),
        database=os.environ.get("DB_STOCKS_NAME", "ejaguiar1_stocks"),
        port=int(os.environ.get("DB_STOCKS_PORT", "3306")),
        connect_timeout=30,
        read_timeout=60,
    )


def fetch_cot_picks(cur, window_days: int):
    """Pull cot_positioning + CT=F closed picks within window_days."""
    cur.execute(f"""
        SELECT id, status, direction, entry_price, exit_price, pnl_pct,
               created_at, closed_at
        FROM trading_picks
        WHERE strategy = 'cot_positioning'
          AND symbol = 'CT=F'
          AND created_at >= NOW() - INTERVAL %s DAY
        ORDER BY created_at DESC
    """, (window_days,))
    return cur.fetchall()


def compute_paper_pnl(rows, base_price_usd_per_lb: float = 0.70):
    """For each closed row compute paper-pilot P&L in USD per 1 contract.

    Approximation: pnl_pct × current price × contract_size.
    """
    closed = [r for r in rows if r["status"] in ("WON", "LOST", "WIN", "LOSS", "TP_HIT", "SL_HIT")]
    won = [r for r in closed if r["status"] in ("WON", "WIN", "TP_HIT")]
    lost = [r for r in closed if r["status"] in ("LOST", "LOSS", "SL_HIT")]

    notional_usd = base_price_usd_per_lb * CONTRACT_NOTIONAL_LBS  # ~$35,000

    trades = []
    cum_pnl = 0.0
    n_wins = 0
    n_losses = 0
    for r in closed:
        pnl_pct = float(r.get("pnl_pct") or 0.0)
        pnl_usd_gross = pnl_pct / 100.0 * notional_usd
        pnl_usd_net = pnl_usd_gross - ROUND_TRIP_COST_USD
        cum_pnl += pnl_usd_net
        if r["status"] in ("WON", "WIN", "TP_HIT"):
            n_wins += 1
        elif r["status"] in ("LOST", "LOSS", "SL_HIT"):
            n_losses += 1
        trades.append({
            "id": r.get("id"),
            "status": r["status"],
            "direction": r.get("direction"),
            "entry_price": float(r.get("entry_price") or 0.0),
            "exit_price": float(r.get("exit_price") or 0.0),
            "pnl_pct": pnl_pct,
            "pnl_usd_gross": round(pnl_usd_gross, 2),
            "pnl_usd_net": round(pnl_usd_net, 2),
            "cum_pnl_net": round(cum_pnl, 2),
            "created_at": str(r.get("created_at") or ""),
            "closed_at": str(r.get("closed_at") or ""),
        })

    n_total = len(closed)
    wr = (n_wins * 100.0 / n_total) if n_total else 0.0
    avg_pnl_net = (cum_pnl / n_total) if n_total else 0.0

    return {
        "n_total": n_total,
        "n_wins": n_wins,
        "n_losses": n_losses,
        "wr_pct": round(wr, 2),
        "cum_pnl_usd": round(cum_pnl, 2),
        "avg_pnl_per_trade_usd": round(avg_pnl_net, 2),
        "expected_per_trade_low_usd": EXPECTED_NET_PER_TRADE_USD_LOW,
        "expected_per_trade_high_usd": EXPECTED_NET_PER_TRADE_USD_HIGH,
        "trades": trades,
    }


def graduation_gate_verdict(stats: dict, min_trades: int = 4) -> dict:
    """Determine SHADOW → LIVE_ELIGIBLE gate state."""
    n = stats["n_total"]
    if n < min_trades:
        return {
            "verdict": "INSUFFICIENT_DATA",
            "detail": f"need {min_trades}+ trades, have {n}",
            "ready_for_live": False,
        }
    avg = stats["avg_pnl_per_trade_usd"]
    expected_low = stats["expected_per_trade_low_usd"]
    expected_high = stats["expected_per_trade_high_usd"]
    # Within ±50% of [expected_low, expected_high] midpoint
    mid = (expected_low + expected_high) / 2.0
    tol_low = mid * 0.5
    tol_high = mid * 1.5
    if tol_low <= avg <= tol_high:
        return {
            "verdict": "READY_FOR_LIVE",
            "detail": f"avg ${avg} within tolerance band [${tol_low:.2f}, ${tol_high:.2f}]",
            "ready_for_live": True,
        }
    if avg < tol_low:
        return {
            "verdict": "BELOW_EXPECTED",
            "detail": f"avg ${avg} below tolerance floor ${tol_low:.2f}; investigate before sizing",
            "ready_for_live": False,
        }
    return {
        "verdict": "ABOVE_EXPECTED",
        "detail": f"avg ${avg} above tolerance ceiling ${tol_high:.2f}; verify (possible regime tailwind)",
        "ready_for_live": False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--window-days", type=int, default=28,
                   help="Lookback window in days (default 28 = 4 weeks for SHADOW gate)")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--out", default="audit_dashboard/data/cot_paper_pilot_status.json")
    p.add_argument("--base-price", type=float, default=0.70,
                   help="Reference cotton price USD/lb for notional sizing")
    args = p.parse_args()

    print(f"# COT Paper Pilot — cot_positioning + CT=F", file=sys.stderr)
    print(f"# Window: {args.window_days} days  Base price: ${args.base_price}/lb", file=sys.stderr)

    try:
        conn = connect()
    except Exception as e:
        print(f"DB connect failed: {e}", file=sys.stderr)
        sys.exit(1)

    cur = conn.cursor(pymysql.cursors.DictCursor)
    rows = fetch_cot_picks(cur, args.window_days)
    cur.close()
    conn.close()

    stats = compute_paper_pnl(rows, args.base_price)
    gate = graduation_gate_verdict(stats)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "strategy_name": "cot_positioning",
        "symbol": "CT=F",
        "asset_class": "COMMODITY",
        "tier": "TIER_1_RENAISSANCE",
        "dsr": 1.0000,
        "evidence_source": "anti_overfit_audit DSR + Agent A DB probe + Antigravity audit",
        "contract_spec": {
            "exchange": "ICE Futures US",
            "size_lbs": CONTRACT_NOTIONAL_LBS,
            "tick_usd": TICK_USD,
            "round_trip_cost_usd": ROUND_TRIP_COST_USD,
            "base_price_usd_per_lb": args.base_price,
            "notional_usd": round(args.base_price * CONTRACT_NOTIONAL_LBS, 2),
            "micro_contract_available": False,
        },
        "window_days": args.window_days,
        "stats": stats,
        "graduation_gate": gate,
        "codex_state_machine": {
            "current_state": "OOS_READY" if stats["n_total"] >= 4 else "REHAB",
            "next_state": "SHADOW" if gate["ready_for_live"] else "OOS_READY",
            "target_state": "LIVE_ELIGIBLE",
            "global_blockers": [
                "all-classes-first per Codex governance (currently 0/6 SHADOW)",
                "user single-class deviation accepted 2026-05-12",
            ],
        },
        "nfa": "Research surface only. No real-money sizing without explicit user approval + graduation gate clear.",
    }

    print(f"# n_trades={stats['n_total']}  WR={stats['wr_pct']}%  cum_pnl=${stats['cum_pnl_usd']}  avg=${stats['avg_pnl_per_trade_usd']}", file=sys.stderr)
    print(f"# Graduation: {gate['verdict']}  ready_for_live={gate['ready_for_live']}", file=sys.stderr)

    if args.dry_run:
        print(json.dumps(payload, indent=2))
        return

    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"# wrote {out_path}  ({out_path.stat().st_size:,} bytes)", file=sys.stderr)


if __name__ == "__main__":
    main()
