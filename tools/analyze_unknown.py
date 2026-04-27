#!/usr/bin/env python3
"""Analyze UNKNOWN asset class picks from past 4 days."""
import json

with open('alpha_engine/data/closed_picks.json', 'r') as f:
    picks = json.load(f)

unknowns = [p for p in picks 
           if 'resolved_at' in p and p['resolved_at'].startswith('2026-04-2')
           and p.get('asset_class', 'UNKNOWN') == 'UNKNOWN'][:200]

print(f"Total UNKNOWN picks (past 4 days): {len(unknowns)}")

# Get unique systems
systems = set(p.get('source_system', '?') for p in unknowns)
print(f"\nUnique systems ({len(systems)}):")
for s in sorted(systems):
    count = sum(1 for p in unknowns if p.get('source_system') == s)
    wins = sum(1 for p in unknowns if p.get('source_system') == s and p.get('pnl_pct', 0) > 0)
    print(f"  {s}: {count} picks, {wins}W")

# Get unique categories
categories = set(p.get('category', '?') for p in unknowns)
print(f"\nUnique categories ({len(categories)}): {categories}")

# Show sample picks
print("\nSample UNKNOWN picks:")
for p in unknowns[:10]:
    print(f"  symbol={p.get('symbol','?')}, dir={p.get('direction','?')}, "
          f"pnl={p.get('pnl_pct',0):.2f}%, sys={p.get('source_system','?')}, "
          f"cat={p.get('category','?')}")
