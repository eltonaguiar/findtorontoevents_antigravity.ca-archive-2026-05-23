#!/usr/bin/env python3
"""Filter copy_trader_intel to only include non-killed strategies."""
import json
from pathlib import Path
from alpha_engine.auto_tuner import PERMANENTLY_KILLED

# Load kill list
kill_set = set(str(s).lower().split('::')[-1] for s in PERMANENTLY_KILLED)

intel_path = Path('copy_trader_intel/data/active_picks.json')

with open(intel_path) as f:
    picks = json.load(f)

print(f"Original picks: {len(picks)}")

# Filter out killed strategies
valid_picks = []
removed = []
for p in picks:
    strat = p.get('strategy', '').lower().split('::')[-1]
    if strat in kill_set:
        removed.append(p)
    else:
        valid_picks.append(p)

print(f"Removed (killed strategies): {len(removed)}")
for p in removed:
    print(f"  - {p.get('symbol')} | {p.get('strategy')}")

print(f"\nValid picks kept: {len(valid_picks)}")
for p in valid_picks:
    print(f"  - {p.get('symbol')} | {p.get('strategy')} | conf={p.get('confidence')}")

# Save filtered picks
with open(intel_path, 'w') as f:
    json.dump(valid_picks, f, indent=2)

print(f"\nSaved {len(valid_picks)} valid picks to {intel_path}")
