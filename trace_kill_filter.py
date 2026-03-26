#!/usr/bin/env python3
"""Trace exactly what happens in kill list filter."""
import json
from pathlib import Path
from audit_trail.dashboard_generator import _normalize_pick

# Load the raw data
intel_path = Path('copy_trader_intel/data/active_picks.json')
with open(intel_path) as f:
    intel_raw = json.load(f)

highscore_path = Path('copy_trader_intel/data/highscore_active_picks.json')
with open(highscore_path) as f:
    highscore_raw = json.load(f)

# Normalize picks
intel_picks = [_normalize_pick(p, 'copy_trader_intel', 'OPEN') for p in intel_raw]
highscore_picks = [_normalize_pick(p, 'copy_trader_highscore', 'OPEN') for p in highscore_raw]

all_picks = intel_picks + highscore_picks

print("Normalized picks:")
for p in all_picks:
    print(f"  Symbol: {p.get('symbol')}")
    print(f"  Strategy: '{p.get('strategy')}'")
    print(f"  Strategy lower: '{p.get('strategy', '').lower()}'")
    print(f"  Source: {p.get('source_system')}")
    print()

# Load kill set like dashboard does
ROOT = Path('E:/findtorontoevents_antigravity.ca')
wl_path = ROOT / "alpha_engine" / "data" / "core_whitelist.json"
wl_data = json.loads(wl_path.read_text(encoding="utf-8"))
core_strats = {s.lower() for s in wl_data.get("core_strategies", [])}
kill_set = set()
for s in wl_data.get("kill_list", []):
    kill_set.add(s.lower())
    if "::" in s:
        bare = s.split("::", 1)[1].lower()
        if bare not in core_strats:
            kill_set.add(bare)

print(f"Kill set size: {len(kill_set)}")
print("\nChecking each pick against kill_set:")
for p in all_picks:
    strat = p.get("strategy", "").lower()
    in_kill = strat in kill_set
    status = "KILLED" if in_kill else "OK"
    print(f"  {p.get('symbol')} | '{strat}' | {status}")
