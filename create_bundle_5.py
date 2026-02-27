#!/usr/bin/env python3
"""Create Bundle #5: Single_Symbol Multi_Timeframe Both with 052_EMARibbon"""
import sqlite3
import json
from datetime import datetime, timezone

conn = sqlite3.connect('battleground/data/bundle_babies.db')
cursor = conn.cursor()

bundle_id = 'bundle_single_symbol_multi_timeframe_both_20260227'

# Check if bundle exists
cursor.execute('SELECT COUNT(*) FROM bundle_babies WHERE bundle_id = ?', (bundle_id,))
if cursor.fetchone()[0] > 0:
    print(f"Bundle {bundle_id} already exists. Updating...")
    # Update existing
    cursor.execute('''
        UPDATE bundle_babies SET
            strategy_names = ?,
            best_symbol = ?,
            best_timeframe = ?,
            updated_at = ?
        WHERE bundle_id = ?
    ''', (
        json.dumps(['strategy_052_ema_ribbon']),
        'SOL/USDT',
        '1h/4h/1d',
        datetime.now(timezone.utc).isoformat(),
        bundle_id
    ))
else:
    print(f"Creating new Bundle #5: {bundle_id}")
    # Insert new bundle
    cursor.execute('''
        INSERT INTO bundle_babies (
            bundle_id, name, symbol_scope, timeframe_scope, direction_bias,
            strategy_names, best_symbol, best_timeframe, best_direction,
            backtest_sharpe, backtest_win_rate, backtest_max_dd,
            backtest_trades, backtest_total_return,
            forward_status, forward_start_date, forward_sharpe,
            forward_win_rate, forward_max_dd, forward_trades,
            forward_realized_pnl, forward_unrealized_pnl, quality_score, rank,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        bundle_id,
        'Single_Symbol Multi_Timeframe Both (T2-FULL)',
        'single_symbol',
        'multi_timeframe',
        'both_directions',
        json.dumps(['strategy_052_ema_ribbon']),
        'SOL/USDT',
        '1h/4h/1d',
        'BOTH',
        2.69,  # avg sharpe across timeframes
        67.3,  # avg win rate
        17.4,  # max dd
        54,    # total trades
        0.0,   # total return
        'paper',
        None,
        0.0,
        0.0,
        0.0,
        0,
        0.0,
        0.0,
        0.0,
        None,
        datetime.now(timezone.utc).isoformat(),
        datetime.now(timezone.utc).isoformat()
    ))

conn.commit()

# Verify
print("\n=== VERIFICATION ===")
cursor.execute('SELECT bundle_id, name, strategy_names, backtest_sharpe FROM bundle_babies WHERE bundle_id = ?', (bundle_id,))
row = cursor.fetchone()
if row:
    print(f"Bundle: {row[1]}")
    print(f"  ID: {row[0]}")
    print(f"  Strategies: {json.loads(row[2])}")
    print(f"  Sharpe: {row[3]}")
else:
    print("Bundle not found!")

conn.close()
print("\nBundle #5 created successfully!")
