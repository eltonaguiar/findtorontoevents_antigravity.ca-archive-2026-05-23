#!/usr/bin/env python3
"""Debug why valid copy_trader picks are being killed."""
import json
from pathlib import Path
from alpha_engine.auto_tuner import PERMANENTLY_KILLED

# Load kill list
kill_set = set(str(s).lower().split('::')[-1] for s in PERMANENTLY_KILLED)

print("Checking if valid strategies are in kill list:")
valid_strategies = ['bitget_copy_elbullmino', 'bitget_copy_BTC-Victory', 'hs_PensionFund_24M']
for strat in valid_strategies:
    strat_lower = strat.lower()
    in_kill = strat_lower in kill_set
    print(f"  {strat}: {'KILLED' if in_kill else 'OK'}")

print("\nKill list entries containing 'copy' or 'bitget' or 'highscore':")
for s in sorted(kill_set):
    if any(x in s for x in ['copy', 'bitget', 'highscore', 'elbullmino', 'victory', 'pension']):
        print(f"  - {s}")

# Check the actual picks
print("\n" + "="*60)
print("Checking actual pick strategies in files:")
print("="*60)

intel_path = Path('copy_trader_intel/data/active_picks.json')
with open(intel_path) as f:
    intel_picks = json.load(f)

print(f"\nIntel picks ({len(intel_picks)}):")
for p in intel_picks:
    strat = p.get('strategy', '')
    strat_lower = strat.lower()
    in_kill = strat_lower in kill_set
    print(f"  {p.get('symbol')} | {strat} | {'KILLED' if in_kill else 'OK'}")

highscore_path = Path('copy_trader_intel/data/highscore_active_picks.json')
with open(highscore_path) as f:
    highscore_picks = json.load(f)

print(f"\nHighscore picks ({len(highscore_picks)}):")
for p in highscore_picks:
    strat = p.get('strategy', '')
    strat_lower = strat.lower()
    in_kill = strat_lower in kill_set
    print(f"  {p.get('symbol')} | {strat} | {'KILLED' if in_kill else 'OK'}")
