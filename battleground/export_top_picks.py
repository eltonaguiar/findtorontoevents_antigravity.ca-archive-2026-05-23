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

try:
    import requests
except ImportError:
    requests = None  # type: ignore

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


def _fetch_current_price(symbol: str) -> float | None:
    """Fetch current price from OKX (no geo-block) or CoinGecko fallback."""
    if requests is None:
        return None
    # OKX
    try:
        inst = symbol.replace("USDT", "-USDT")
        r = requests.get(f"https://www.okx.com/api/v5/market/ticker?instId={inst}", timeout=8)
        if r.status_code == 200:
            data = r.json().get("data", [])
            if data:
                return float(data[0]["last"])
    except Exception:
        pass
    # CoinGecko
    try:
        cg_map = {"BTCUSDT": "bitcoin", "ETHUSDT": "ethereum", "SOLUSDT": "solana",
                   "XRPUSDT": "ripple", "BNBUSDT": "binancecoin", "DOGEUSDT": "dogecoin",
                   "ADAUSDT": "cardano", "AVAXUSDT": "avalanche-2"}
        cg_id = cg_map.get(symbol)
        if cg_id:
            r = requests.get(f"https://api.coingecko.com/api/v3/simple/price?ids={cg_id}&vs_currencies=usd", timeout=8)
            if r.status_code == 200:
                return float(r.json()[cg_id]["usd"])
    except Exception:
        pass
    return None


def _generate_signal_pick(strat: dict) -> dict | None:
    """Generate a pick from a qualifying strategy's recent trade pattern.

    When a strategy passes quality gates but has no live picks (its
    generate_signals() didn't fire on the latest bar), we create a
    signal-based pick using its most recent trade direction + current price.
    """
    trades = strat.get("forward_trades", [])
    if not trades:
        return None

    # Use the most recent 5 trades to determine dominant direction
    recent = trades[-5:]
    longs = sum(1 for t in recent if t.get("direction", "").upper() in ("LONG", "BUY"))
    shorts = len(recent) - longs
    direction = "BUY" if longs >= shorts else "SELL"

    # Get symbol from recent trades
    symbol = recent[-1].get("symbol", "BTCUSDT")

    # Fetch live price
    price = _fetch_current_price(symbol)
    if price is None:
        # Fallback: use last trade's exit price
        price = recent[-1].get("exit_price")
        if price is None:
            return None

    # Compute TP/SL from average win/loss of this strategy's trades
    win_pcts = [abs(t["pnl_pct"]) for t in trades if t.get("pnl_pct", 0) > 0]
    loss_pcts = [abs(t["pnl_pct"]) for t in trades if t.get("pnl_pct", 0) < 0]
    avg_win = sum(win_pcts) / len(win_pcts) if win_pcts else 1.5
    avg_loss = sum(loss_pcts) / len(loss_pcts) if loss_pcts else 1.0
    # Use avg win for TP and avg loss for SL, as percentages
    tp_pct = min(avg_win / 100, 0.05)   # cap at 5%
    sl_pct = min(avg_loss / 100, 0.03)   # cap at 3%

    if direction == "BUY":
        take_profit = round(price * (1 + tp_pct), 2)
        stop_loss = round(price * (1 - sl_pct), 2)
    else:
        take_profit = round(price * (1 - tp_pct), 2)
        stop_loss = round(price * (1 + sl_pct), 2)

    return {
        "side": direction,
        "symbol": symbol,
        "entry_price": round(price, 2),
        "take_profit": take_profit,
        "stop_loss": stop_loss,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "signal_based",
    }


def build_active_picks(qualifying: list[dict]) -> list[dict]:
    """Collect forward_live_picks from qualifying strategies into FC-PRO format.

    If a qualifying strategy has no live picks but has recent trade history,
    generate a signal-based pick from its dominant direction and current price.
    """
    picks = []
    for strat in qualifying:
        fm = strat.get("forward_metrics", {})
        wr = fm.get("win_rate", 0)
        wr_pct = wr if wr > 1 else wr * 100
        total = fm.get("total_trades", 0)
        # Confidence: scale win-rate into 0..1 range, cap at 0.95
        confidence = round(min(wr_pct / 100.0, 0.95), 4)

        live_picks = strat.get("forward_live_picks", [])

        # If no live picks, generate signal-based pick from recent trades
        if not live_picks:
            generated = _generate_signal_pick(strat)
            if generated:
                live_picks = [generated]
                print(f"  [signal] Generated {generated['side']} pick for {strat['name']} "
                      f"@ {generated['entry_price']} ({generated['symbol']})")

        for pick in live_picks:
            picks.append({
                "symbol": pick.get("symbol", "BTCUSDT"),
                "direction": direction_from_side(pick.get("side", pick.get("direction", "BUY"))),
                "entry_price": pick.get("entry_price"),
                "take_profit": pick.get("take_profit"),
                "stop_loss": pick.get("stop_loss"),
                "confidence": confidence,
                "strategy": strat["name"],
                "source_system": "battleground",
                "forward_wr": round(wr_pct / 100.0, 4),
                "forward_trades": total,
                "forward_validated": True,
                "pick_source": pick.get("source", "forward_live"),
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
