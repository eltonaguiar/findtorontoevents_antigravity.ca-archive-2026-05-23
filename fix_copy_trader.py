#!/usr/bin/env python3
"""Fix copy_trader visibility issues."""
import json
from pathlib import Path
from datetime import datetime, timezone

# Load kill list
from alpha_engine.auto_tuner import PERMANENTLY_KILLED
kill_set = set(str(s).lower().split('::')[-1] for s in PERMANENTLY_KILLED)

print("=" * 60)
print("COPY TRADER FIX REPORT")
print("=" * 60)

# 1. Check copy_trader_intel
print("\n1. COPY_TRADER_INTEL ANALYSIS")
print("-" * 40)
intel_path = Path('copy_trader_intel/data/active_picks.json')
with open(intel_path) as f:
    intel_picks = json.load(f)

print(f"Total picks: {len(intel_picks)}")

# Categorize by strategy status
killed_picks = []
valid_picks = []
for p in intel_picks:
    strat = p.get('strategy', '').lower().split('::')[-1]
    if strat in kill_set:
        killed_picks.append(p)
    else:
        valid_picks.append(p)

print(f"Killed strategy picks: {len(killed_picks)} (binance_smart_money)")
print(f"Valid strategy picks: {len(valid_picks)}")

if valid_picks:
    print("\nValid picks that should be visible:")
    for p in valid_picks:
        print(f"  - {p.get('symbol')} | {p.get('strategy')} | conf={p.get('confidence')}")
else:
    print("\nNo valid picks - all use killed strategies!")

# 2. Check copy_trader_highscore
print("\n2. COPY_TRADER_HIGHSCORE ANALYSIS")
print("-" * 40)
highscore_path = Path('copy_trader_intel/data/highscore_active_picks.json')
with open(highscore_path) as f:
    highscore_picks = json.load(f)

print(f"Total picks: {len(highscore_picks)}")

if highscore_picks:
    p = highscore_picks[0]
    ts = p.get('timestamp', '')
    print(f"Pick: {p.get('symbol')} | {p.get('strategy')} | conf={p.get('confidence')}")
    print(f"Timestamp: {ts}")
    
    # Check age
    try:
        dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
        print(f"Age: {age_hours:.1f} hours (crypto cutoff: 72h)")
        if age_hours > 72:
            print("  -> EXPIRED: Pick is older than 72h crypto cutoff")
    except Exception as e:
        print(f"Could not parse timestamp: {e}")

# 3. Fix recommendations
print("\n3. FIX RECOMMENDATIONS")
print("-" * 40)

if len(killed_picks) == len(intel_picks):
    print("ISSUE: All copy_trader_intel picks use killed strategies")
    print("FIX OPTIONS:")
    print("  a) Remove 'binance_smart_money' from kill list (if strategy is revived)")
    print("  b) Update copy_trader_intel to only use non-killed strategies")
    print("  c) Create a filtered view that excludes killed-strategy picks")

if highscore_picks:
    p = highscore_picks[0]
    ts = p.get('timestamp', '')
    try:
        dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
        if age_hours > 72:
            print(f"\nISSUE: Highscore pick is {age_hours:.1f}h old (>72h cutoff)")
            print("FIX: Refresh with new highscore picks or update timestamp")
    except:
        pass

print("\n" + "=" * 60)
