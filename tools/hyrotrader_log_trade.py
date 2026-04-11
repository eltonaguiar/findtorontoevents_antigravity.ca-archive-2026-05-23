#!/usr/bin/env python3
"""Append-only trade logger for audit_dashboard/data/hyrotrader_journal.json.
Opens new trades or closes existing open trades by pick_id. Never overwrites closed entries.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent.parent
JOURNAL_PATH = WORKSPACE / "audit_dashboard" / "data" / "hyrotrader_journal.json"

RISK_PCT = 0.01  # 1% of baseline equity per trade


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_journal(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_journal_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def open_trade(journal: dict, args: argparse.Namespace) -> dict:
    trades = journal.setdefault("trades", [])
    trade_id = f"hyro-trade-{len(trades) + 1:05d}-{args.pick_id}"
    trade = {
        "id": trade_id,
        "pick_id": args.pick_id,
        "symbol": args.symbol,
        "direction": args.direction.upper(),
        "entry_price": float(args.entry_price),
        "entry_time": args.entry_time or _now_iso(),
        "stop_loss": float(args.stop_loss),
        "take_profit": float(args.take_profit),
        "status": "open",
    }
    trades.append(trade)
    return trade


def close_trade(journal: dict, args: argparse.Namespace) -> dict:
    trades = journal.get("trades", [])
    baseline = float(journal.get("baseline_equity_usdt", 5000))
    target = None
    for t in trades:
        if t.get("pick_id") == args.close_pick_id and t.get("status") == "open":
            target = t
            break
    if target is None:
        print(f"ERROR: no open trade found for pick_id={args.close_pick_id}", file=sys.stderr)
        sys.exit(2)

    entry = float(target["entry_price"])
    sl = float(target["stop_loss"])
    exit_price = float(args.exit_price)
    direction = target["direction"]

    price_risk = abs(entry - sl)
    if price_risk == 0:
        print("ERROR: price_risk is zero, cannot compute PnL", file=sys.stderr)
        sys.exit(2)
    risk_amount = baseline * RISK_PCT
    size = risk_amount / price_risk

    if direction == "LONG":
        price_diff = exit_price - entry
    else:
        price_diff = entry - exit_price
    pnl_usdt = price_diff * size
    # M8 NOTE: kept in PERCENT form to match dashboard's existing mixed
    # convention. Hygiene pipeline (closed_picks_hygiene.normalize_pnl_units)
    # converges at analysis time. See CURSOR_QUANT_AUDIT_FINDINGS_2026-04-11.md
    pnl_pct = (price_diff / entry) * 100.0

    target["closed_at"] = args.exit_time or _now_iso()
    target["exit_price"] = exit_price
    target["exit_reason"] = args.exit_reason
    target["pnl_usdt"] = round(pnl_usdt, 4)
    target["pnl_pct"] = round(pnl_pct, 4)
    target["won"] = pnl_pct > 0
    target["bars_held"] = args.bars_held
    target["status"] = "closed"
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Append-only trade logger for hyrotrader journal")
    parser.add_argument("--pick-id", help="Pick ID (required to open a trade)")
    parser.add_argument("--symbol")
    parser.add_argument("--direction", choices=["LONG", "SHORT", "long", "short"])
    parser.add_argument("--entry-price", type=float)
    parser.add_argument("--entry-time")
    parser.add_argument("--stop-loss", type=float)
    parser.add_argument("--take-profit", type=float)

    parser.add_argument("--close-pick-id", help="Pick ID of open trade to close")
    parser.add_argument("--exit-price", type=float)
    parser.add_argument("--exit-time")
    parser.add_argument("--exit-reason", choices=["take_profit", "stop_loss", "manual", "timeout", "trailing_stop"])
    parser.add_argument("--bars-held", type=int, default=None)

    parser.add_argument("--journal", default=str(JOURNAL_PATH))
    args = parser.parse_args()

    path = Path(args.journal)
    journal = load_journal(path)

    if args.close_pick_id:
        if args.exit_price is None or args.exit_reason is None:
            print("ERROR: --exit-price and --exit-reason required to close", file=sys.stderr)
            return 2
        closed = close_trade(journal, args)
        write_journal_atomic(path, journal)
        print(f"CLOSED {closed['id']} {closed['symbol']} {closed['direction']} pnl={closed['pnl_usdt']} ({closed['pnl_pct']}%) reason={closed['exit_reason']}")
        return 0

    required = [args.pick_id, args.symbol, args.direction, args.entry_price, args.stop_loss, args.take_profit]
    if any(v is None for v in required):
        print("ERROR: opening a trade requires --pick-id --symbol --direction --entry-price --stop-loss --take-profit", file=sys.stderr)
        return 2
    opened = open_trade(journal, args)
    write_journal_atomic(path, journal)
    print(f"OPENED {opened['id']} {opened['symbol']} {opened['direction']} entry={opened['entry_price']} SL={opened['stop_loss']} TP={opened['take_profit']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
