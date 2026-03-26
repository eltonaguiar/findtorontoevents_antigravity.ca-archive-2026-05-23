#!/usr/bin/env python3
"""Verify copy_trader fixes are working."""
from audit_trail.dashboard_generator import collect_all_picks
import logging

logging.basicConfig(level=logging.WARNING)

print("=" * 60)
print("VERIFY COPY TRADER FIXES")
print("=" * 60)

a, c, _ = collect_all_picks()

print(f"\nTotal active picks: {len(a)}")

ct_intel = [p for p in a if p.get('source_system') == 'copy_trader_intel']
ct_highscore = [p for p in a if p.get('source_system') == 'copy_trader_highscore']

print(f"\n1. COPY_TRADER_INTEL: {len(ct_intel)} picks")
for p in ct_intel:
    print(f"   - {p.get('symbol')} | {p.get('strategy')} | conf={p.get('confidence')}")

print(f"\n2. COPY_TRADER_HIGHSCORE: {len(ct_highscore)} picks")
for p in ct_highscore:
    print(f"   - {p.get('symbol')} | {p.get('strategy')} | conf={p.get('confidence')}")

print("\n" + "=" * 60)
if len(ct_intel) > 0 or len(ct_highscore) > 0:
    print("SUCCESS: Copy trader picks are now visible!")
else:
    print("ISSUE: Still no copy trader picks visible")
print("=" * 60)
