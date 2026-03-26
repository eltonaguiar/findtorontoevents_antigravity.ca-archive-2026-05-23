#!/usr/bin/env python3
"""Check kill_set contents."""
import json
from pathlib import Path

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

targets = ['bitget_copy_elbullmino', 'bitget_copy_btc-victory', 'hs_pensionfund_24m']

print("Checking for matches in kill_set:")
for t in targets:
    print(f"\nTarget: '{t}'")
    if t in kill_set:
        print(f"  -> Direct match in kill_set!")
    # Check for partial matches
    for k in sorted(kill_set):
        if t in k or k in t:
            print(f"  -> Partial match: '{k}'")
