#!/usr/bin/env python3
"""
Sync forward_test.db signals into bundle_babies.db bundle_trades table.

The forward signal scanner writes picks to incubator/forward_test.db,
but bundles track their own trades in battleground/data/bundle_babies.db.
This script bridges the gap by matching strategy names.

Run after every forward signal scan to keep bundle metrics current.
"""

import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
FORWARD_DB = REPO_ROOT / "incubator" / "forward_test.db"
BUNDLE_DB = REPO_ROOT / "battleground" / "data" / "bundle_babies.db"

EST = timezone(timedelta(hours=-5))


def utc_to_est(utc_str: str) -> str:
    if not utc_str:
        return None
    try:
        dt = datetime.fromisoformat(utc_str.replace('Z', '+00:00'))
        return dt.astimezone(EST).strftime('%Y-%m-%d %H:%M:%S')
    except Exception:
        return utc_str


def get_bundle_strategy_map() -> dict:
    """Build {strategy_name: [bundle_id, ...]} from bundle_babies table."""
    if not BUNDLE_DB.exists():
        return {}
    conn = sqlite3.connect(BUNDLE_DB)
    c = conn.cursor()
    c.execute("SELECT bundle_id, strategy_names FROM bundle_babies")
    mapping = {}
    for row in c.fetchall():
        bundle_id = row[0]
        strategies = json.loads(row[1])
        for s in strategies:
            mapping.setdefault(s, []).append(bundle_id)
    conn.close()
    return mapping


def get_existing_trade_keys() -> set:
    """Get set of (bundle_id, strategy_name, entry_time) already in bundle_trades."""
    if not BUNDLE_DB.exists():
        return set()
    conn = sqlite3.connect(BUNDLE_DB)
    c = conn.cursor()
    c.execute("SELECT bundle_id, strategy_name, entry_time_utc FROM bundle_trades")
    keys = {(r[0], r[1], r[2]) for r in c.fetchall()}
    conn.close()
    return keys


def get_forward_signals() -> list:
    """Load all signals from forward_test.db."""
    if not FORWARD_DB.exists():
        return []
    conn = sqlite3.connect(FORWARD_DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='forward_signals'")
    if not c.fetchone():
        conn.close()
        return []
    c.execute("SELECT * FROM forward_signals ORDER BY entry_time DESC")
    signals = [dict(r) for r in c.fetchall()]
    conn.close()
    return signals


def sync():
    """Sync forward signals into bundle_trades."""
    strategy_map = get_bundle_strategy_map()
    if not strategy_map:
        print("[SYNC] No bundles found.")
        return 0

    existing_keys = get_existing_trade_keys()
    signals = get_forward_signals()

    if not signals:
        print("[SYNC] No forward signals found.")
        return 0

    conn = sqlite3.connect(BUNDLE_DB)
    c = conn.cursor()
    synced = 0

    for sig in signals:
        strat_name = sig['strategy_name']
        bundle_ids = strategy_map.get(strat_name, [])

        if not bundle_ids:
            continue

        for bundle_id in bundle_ids:
            key = (bundle_id, strat_name, sig['entry_time'])
            if key in existing_keys:
                continue

            direction = sig['direction']
            side = 'LONG' if direction in ('BUY', 'LONG') else 'SHORT'

            entry_price = sig['entry_price']
            tp = sig['take_profit']
            sl = sig['stop_loss']

            if side == 'LONG':
                tp_dist = ((tp - entry_price) / entry_price) * 100 if entry_price else 0
                sl_dist = ((entry_price - sl) / entry_price) * 100 if entry_price else 0
            else:
                tp_dist = ((entry_price - tp) / entry_price) * 100 if entry_price else 0
                sl_dist = ((sl - entry_price) / entry_price) * 100 if entry_price else 0

            trade_id = f"{bundle_id}_{strat_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{synced}"

            status = sig['status']
            exit_time = sig.get('exit_time')
            exit_price = sig.get('exit_price')
            exit_reason = sig.get('exit_reason')
            pnl = sig.get('pnl_pct', 0) or 0

            c.execute('''
                INSERT INTO bundle_trades (
                    trade_id, bundle_id, strategy_name,
                    entry_time_utc, entry_time_est, entry_price,
                    side, symbol,
                    exit_time_utc, exit_time_est, exit_price, exit_reason,
                    take_profit, stop_loss,
                    tp_distance_remaining_pct, sl_distance_remaining_pct,
                    realized_pnl_pct, unrealized_pnl_pct,
                    max_profit_pct, max_loss_pct,
                    status, bars_held, time_in_trade_minutes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade_id, bundle_id, strat_name,
                sig['entry_time'], utc_to_est(sig['entry_time']), entry_price,
                side, sig['symbol'],
                exit_time, utc_to_est(exit_time) if exit_time else None,
                exit_price, exit_reason,
                tp, sl,
                tp_dist, sl_dist,
                pnl if status == 'CLOSED' else 0,
                pnl if status == 'OPEN' else 0,
                sig.get('max_favorable', 0) or 0,
                sig.get('max_adverse', 0) or 0,
                status,
                sig.get('bars_held', 0) or 0,
                0
            ))
            synced += 1
            existing_keys.add(key)
            print(f"  [SYNCED] {strat_name} -> {bundle_id} ({side} {sig['symbol']} @ {entry_price})")

    conn.commit()

    # Update forward metrics for affected bundles
    affected_bundles = set()
    for sig in signals:
        for bid in strategy_map.get(sig['strategy_name'], []):
            affected_bundles.add(bid)

    for bid in affected_bundles:
        c.execute("""
            SELECT COUNT(*),
                   SUM(CASE WHEN status='CLOSED' AND realized_pnl_pct > 0 THEN 1 ELSE 0 END),
                   SUM(CASE WHEN status='CLOSED' THEN 1 ELSE 0 END),
                   SUM(CASE WHEN status='CLOSED' THEN realized_pnl_pct ELSE 0 END),
                   SUM(CASE WHEN status='OPEN' THEN unrealized_pnl_pct ELSE 0 END)
            FROM bundle_trades WHERE bundle_id = ?
        """, (bid,))
        row = c.fetchone()
        total = row[0] or 0
        wins = row[1] or 0
        closed = row[2] or 0
        realized = row[3] or 0
        unrealized = row[4] or 0
        wr = (wins / closed * 100) if closed > 0 else 0

        c.execute("""
            UPDATE bundle_babies SET
                forward_trades = ?,
                forward_win_rate = ?,
                forward_realized_pnl = ?,
                forward_unrealized_pnl = ?,
                updated_at = ?
            WHERE bundle_id = ?
        """, (total, wr, realized, unrealized, datetime.now(timezone.utc).isoformat(), bid))

    conn.commit()
    conn.close()

    print(f"\n[SYNC] Done: {synced} new trades synced across {len(affected_bundles)} bundles.")
    return synced


if __name__ == "__main__":
    sync()
