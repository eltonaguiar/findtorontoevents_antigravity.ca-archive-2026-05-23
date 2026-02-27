#!/usr/bin/env python3
"""Add 052_EMARibbon strategy to Bundle #5"""
import sqlite3
import json
from datetime import datetime, timezone

conn = sqlite3.connect('battleground/data/bundle_babies.db')
cursor = conn.cursor()

bundle_id = 'bundle_single_symbol_multi_timeframe_both_20260227'

# Get current bundle info
cursor.execute('SELECT strategy_names FROM bundle_babies WHERE bundle_id = ?', (bundle_id,))
row = cursor.fetchone()

if row:
    current_strategies = json.loads(row[0]) if row[0] else []
    print(f"Current strategies in Bundle #5: {current_strategies}")
    
    # Add 052_EMARibbon if not present
    if 'strategy_052_ema_ribbon' not in current_strategies:
        current_strategies.append('strategy_052_ema_ribbon')
        
        cursor.execute('''
            UPDATE bundle_babies 
            SET strategy_names = ?, updated_at = ?
            WHERE bundle_id = ?
        ''', (json.dumps(current_strategies), datetime.now(timezone.utc).isoformat(), bundle_id))
        
        conn.commit()
        print(f"Added 052_EMARibbon to Bundle #5")
        print(f"Updated strategies: {current_strategies}")
    else:
        print("052_EMARibbon already in bundle")
else:
    print(f"Bundle {bundle_id} not found!")

# Verify all bundles with EMARibbon
cursor.execute('SELECT bundle_id, name, strategy_names FROM bundle_babies')
print("\n=== ALL BUNDLES ===")
for row in cursor.fetchall():
    strategies = json.loads(row[2]) if row[2] else []
    if any('EMARibbon' in s or '052' in s for s in strategies):
        print(f"[FOUND] {row[0]}: {row[1]}")
        print(f"  Strategies: {strategies}")

conn.close()
print("\nDone!")
