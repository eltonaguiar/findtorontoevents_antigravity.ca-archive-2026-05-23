#!/usr/bin/env python3
"""
Baby Battleground -> FC-PRO exporter.

Reads battleground/data/baby_strats_dashboard.json, filters for strategies
that meet forward-test quality gates, and writes:
  - battleground/data/active_picks.json  (open positions from qualifying strats)
  - battleground/data/closed_picks.json  (resolved trades with WIN/LOSS status)

Quality gates (forward metrics):
  - win_rate  >= 55  (percent, e.g. 55.0 means 55%)
  - total_trades >= 10

Run standalone:
    python battleground/export_top_picks.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_JSON = REPO_ROOT / "battleground" / "data" / "baby_strats_dashboard.json"
ACTIVE_OUT = REPO_ROOT / "battleground" / "data" / "active_picks.json"
CLOSED_OUT = REPO_ROOT / "battleground" / "data" / "closed_picks.json"

# ── Quality gates ────────────────────────────────────────────────────
MIN_WIN_RATE = 55.0      # percent (dashboard stores 55.17, not 0.5517)
MAX_WIN_RATE = 95.0      # percent — 100% WR on 16 trades is overfitting, not skill
MIN_TRADES = 10


def load_dashboard() -> dict:
    """Load the baby strats dashboard JSON."""
    if not DASHBOARD_JSON.exists():
        print(f"[ERROR] Dashboard not found: {DASHBOARD_JSON}")
        sys.exit(1)
    with open(DASHBOARD_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def passes_gates(strat: dict) -> bool:
    """Return True if strategy meets forward-test quality gates."""
    fm = strat.get("forward_metrics")
    if not fm:
        return False
    wr = fm.get("win_rate")
    trades = fm.get("total_trades", 0)
    if wr is None or trades is None:
        return False
    # win_rate is stored as percentage (e.g. 55.17)
    # Handle both percentage (>1) and decimal (<1) formats defensively
    wr_pct = wr if wr > 1 else wr * 100
    return MIN_WIN_RATE <= wr_pct <= MAX_WIN_RATE and trades >= MIN_TRADES


def direction_from_side(side: str) -> str:
    """Normalize direction: LONG/BUY -> BUY, SHORT/SELL -> SELL."""
    s = side.upper()
    if s in ("LONG", "BUY"):
        return "BUY"
    if s in ("SHORT", "SELL"):
        return "SELL"
    return s


def build_active_picks(qualifying: list[dict]) -> list[dict]:
    """Collect forward_live_picks from qualifying strategies into FC-PRO format."""
    picks = []
    for strat in qualifying:
        fm = strat.get("forward_metrics", {})
        wr = fm.get("win_rate", 0)
        wr_pct = wr if wr > 1 else wr * 100
        total = fm.get("total_trades", 0)
        # Confidence: scale win-rate into 0..1 range, cap at 0.95
        confidence = round(min(wr_pct / 100.0, 0.95), 4)

        for pick in strat.get("forward_live_picks", []):
            picks.append({
                "symbol": pick.get("symbol", "BTCUSDT"),
                "direction": direction_from_side(pick.get("side", pick.get("direction", "BUY"))),
                "entry_price": pick.get("entry_price"),
                "take_profit": pick.get("take_profit"),
                "stop_loss": pick.get("stop_loss"),
                "confidence": confidence,
                "strategy": strat["name"],
                "forward_wr": round(wr_pct / 100.0, 4),
                "forward_trades": total,
                "timestamp": pick.get("generated_at", datetime.now(timezone.utc).isoformat()),
            })
    return picks


def build_closed_picks(qualifying: list[dict]) -> list[dict]:
    """Collect forward_trades from qualifying strategies, tag WIN/LOSS."""
    closed = []
    for strat in qualifying:
        fm = strat.get("forward_metrics", {})
        wr = fm.get("win_rate", 0)
        wr_pct = wr if wr > 1 else wr * 100
        total = fm.get("total_trades", 0)

        for trade in strat.get("forward_trades", []):
            pnl = trade.get("pnl_pct", 0)
            closed.append({
                "symbol": trade.get("symbol", "BTCUSDT"),
                "direction": direction_from_side(trade.get("direction", "LONG")),
                "entry_price": trade.get("entry_price"),
                "exit_price": trade.get("exit_price"),
                "pnl_pct": pnl,
                "status": "WIN" if pnl > 0 else "LOSS",
                "exit_reason": trade.get("exit_reason", ""),
                "strategy": strat["name"],
                "forward_wr": round(wr_pct / 100.0, 4),
                "forward_trades": total,
                "entry_time": trade.get("entry_time", ""),
                "exit_time": trade.get("exit_time", ""),
            })
    return closed


def main():
    print(f"[baby_battleground] Loading dashboard: {DASHBOARD_JSON}")
    dash = load_dashboard()
    strategies = dash.get("strategies", [])
    print(f"[baby_battleground] Total strategies in dashboard: {len(strategies)}")

    qualifying = [s for s in strategies if passes_gates(s)]
    print(f"[baby_battleground] Strategies passing gates "
          f"(WR>={MIN_WIN_RATE}%, trades>={MIN_TRADES}): {len(qualifying)}")

    if qualifying:
        for s in qualifying:
            fm = s["forward_metrics"]
            print(f"  -> {s['name']:50s}  WR={fm['win_rate']:6.2f}%  "
                  f"trades={fm['total_trades']:4d}  "
                  f"picks={s.get('forward_live_pick_count', 0)}")

    # ── Active picks ─────────────────────────────────────────────────
    active = build_active_picks(qualifying)
    ACTIVE_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(ACTIVE_OUT, "w", encoding="utf-8") as f:
        json.dump(active, f, indent=2, default=str)
    print(f"[baby_battleground] Wrote {len(active)} active picks -> {ACTIVE_OUT}")

    # ── Closed picks ─────────────────────────────────────────────────
    closed = build_closed_picks(qualifying)
    with open(CLOSED_OUT, "w", encoding="utf-8") as f:
        json.dump(closed, f, indent=2, default=str)
    print(f"[baby_battleground] Wrote {len(closed)} closed picks -> {CLOSED_OUT}")

    # ── Summary ──────────────────────────────────────────────────────
    wins = sum(1 for c in closed if c["status"] == "WIN")
    losses = len(closed) - wins
    wr = (wins / len(closed) * 100) if closed else 0
    print(f"[baby_battleground] Closed summary: {wins}W / {losses}L  "
          f"({wr:.1f}% WR)")


if __name__ == "__main__":
    main()
