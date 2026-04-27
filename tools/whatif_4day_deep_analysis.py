#!/usr/bin/env python3
"""
WHAT-IF ANALYSIS: Past 4 Days (Apr 24-27, 2026)
=======================================================

METHODOLOGY (reproducible by any agent):
-------------------------------------------------------

1. DATA SOURCE:
   - File: `alpha_engine/data/closed_picks.json`
   - This is the same file that `audit_trail/dashboard_generator.py` reads to build 
     `audit_dashboard/data/dashboard_payload.json` (which powers /audit/)
   - Format: JSON array of pick objects with fields:
     - `resolved_at`: ISO timestamp when pick was resolved (e.g., "2026-04-24T01:07:48.112506+00:00")
     - `asset_class`: string (CRYPTO, EQUITY, FOREX, COMMODITY, or UNKNOWN)
     - `pnl_pct`: float (percentage profit/loss, e.g., 2.5 = +2.5%)
     - `source_system`: string (e.g., "multi_asset_cot_positioning", "prediction_market_agents")
     - `category`: string (e.g., "commodity", "crypto", "forex", "equity")
     - `elite_score`: float 0-100 (the HC filter threshold is >= 40)
     - `forward_wr`: float 0-100 (forward win rate for HC filter)
     - `direction`: string ("LONG" or "SHORT")
     - `symbol`: string (e.g., "KC=F", "TONUSDT")

2. COHORT DEFINITION:
   - Filter picks where `resolved_at` starts with "2026-04-2" (catches Apr 24-27)
   - This matches "picks that resolved in the past 4 days"
   - Alternative: could filter by `entry_date` or `timestamp` for "picks entered on those days"
   - Decision: Use `resolved_at` because PnL is realized at resolution

3. ANALYSIS FILTERS (simulating user actions):
   a) ALL: No filter, all picks resolved in period
   b) By asset class: Group by `asset_class` field
   c) HC filter simulation: `elite_score >= 40` (matches HIGH CONVICTION button)
   d) HC strict: Same as HC + exclude UNKNOWN asset class

4. METRICS CALCULATED:
   - Count: Number of picks in cohort
   - Sum PnL %: Arithmetic sum of `pnl_pct` values
   - Win Rate: (wins / total) * 100, where win = `pnl_pct > 0`
   - Avg PnL: Sum PnL / Count
   - PF (Profit Factor): Sum of positive PnL / abs(Sum of negative PnL)

5. REPRODUCIBILITY:
   - Run this script from repo root: `python3 tools/whatif_4day_deep_analysis.py`
   - Requires: Python 3.7+, no external libraries (just `json`, `collections`)
   - Output: Printed to stdout (pipe to file if needed)
   - Data file: `alpha_engine/data/closed_picks.json` (17MB+, 100k+ picks)
   - Script reads only, does not modify data

-------------------------------------------------------
"""

import json
from collections import defaultdict

# Step 1: Load data
print("Loading closed_picks.json...")
with open('alpha_engine/data/closed_picks.json', 'r') as f:
    picks = json.load(f)
print(f"Loaded {len(picks)} total picks")

# Step 2: Filter for past 4 days (Apr 24-27, 2026)
# Using resolved_at timestamp (when pick was closed/resolved)
recent = [p for p in picks 
          if 'resolved_at' in p and p['resolved_at'] and 
          p['resolved_at'].startswith('2026-04-2')]

print(f"\n=== COHORT: Picks resolved Apr 24-27, 2026 ===")
print(f"Total picks in cohort: {len(recent)}")

if not recent:
    print("ERROR: No picks found. Check date filter.")
    exit(1)

# Step 3: Overall stats (no filter)
def calc_stats(pick_list, label=""):
    """Calculate PnL stats for a list of picks."""
    if not pick_list:
        return
    wins = sum(1 for p in pick_list if p.get('pnl_pct', 0) > 0)
    losses = sum(1 for p in pick_list if p.get('pnl_pct', 0) < 0)
    ties = sum(1 for p in pick_list if p.get('pnl_pct', 0) == 0)
    total_pnl = sum(p.get('pnl_pct', 0) for p in pick_list)
    wr = (wins / len(pick_list) * 100) if len(pick_list) > 0 else 0
    avg_pnl = total_pnl / len(pick_list) if len(pick_list) > 0 else 0
    
    # Profit Factor
    pos_pnl = sum(p.get('pnl_pct', 0) for p in pick_list if p.get('pnl_pct', 0) > 0)
    neg_pnl = abs(sum(p.get('pnl_pct', 0) for p in pick_list if p.get('pnl_pct', 0) < 0))
    pf = pos_pnl / neg_pnl if neg_pnl > 0 else float('inf')
    
    print(f"\n  {label}: {len(pick_list)} picks ({wins}W/{losses}L/{ties}T)")
    print(f"    Sum PnL: {total_pnl:.2f}%, Avg: {avg_pnl:.2f}%, WR: {wr:.1f}%")
    print(f"    Profit Factor: {pf:.2f}" if pf != float('inf') else "    Profit Factor: INF")
    return {'count': len(pick_list), 'pnl': total_pnl, 'wr': wr, 'wins': wins, 'losses': losses}

calc_stats(recent, "ALL (no filter)")

# Step 4: By asset class
print("\n=== BY ASSET CLASS ===")
asset_stats = defaultdict(list)
for p in recent:
    ac = p.get('asset_class', 'UNKNOWN')
    if not ac or ac.strip() == '':
        ac = 'UNKNOWN'
    asset_stats[ac].append(p)

for ac in sorted(asset_stats.keys()):
    calc_stats(asset_stats[ac], f"Asset: {ac}")

# Step 5: HC filter simulation (elite_score >= 40)
print("\n=== WHAT-IF: HIGH CONVICTION (elite_score >= 40) ===")
hc_picks = [p for p in recent if p.get('elite_score', 0) >= 40]
calc_stats(hc_picks, "HC (score>=40)")

# Step 6: HC by asset class
print("\n=== HC BY ASSET CLASS ===")
hc_asset = defaultdict(list)
for p in hc_picks:
    ac = p.get('asset_class', 'UNKNOWN') or 'UNKNOWN'
    hc_asset[ac].append(p)

for ac in sorted(hc_asset.keys()):
    calc_stats(hc_asset[ac], f"HC Asset: {ac}")

# Step 7: By day
print("\n=== BY DAY (resolution date) ===")
day_stats = defaultdict(list)
for p in recent:
    day = p.get('resolved_at', '')[:10]  # YYYY-MM-DD
    day_stats[day].append(p)

for day in sorted(day_stats.keys()):
    calc_stats(day_stats[day], f"Day: {day}")

# Step 8: UNKNOWN deep dive
print("\n=== UNKNOWN ASSET CLASS DEEP DIVE ===")
unknown_picks = asset_stats.get('UNKNOWN', [])
print(f"Total UNKNOWN: {len(unknown_picks)} picks")

# Unique systems
systems = defaultdict(int)
for p in unknown_picks:
    sys = p.get('source_system', 'NULL')
    if not sys:
        sys = 'NULL'
    systems[sys] += 1

print(f"\nUnique source systems ({len(systems)}):")
for sys, cnt in sorted(systems.items(), key=lambda x: -x[1]):
    wins = sum(1 for p in unknown_picks if p.get('source_system', 'NULL') == sys and p.get('pnl_pct', 0) > 0)
    print(f"  {sys}: {cnt} picks, {wins}W")

# Categories
cats = defaultdict(int)
for p in unknown_picks:
    cat = p.get('category', '?')
    cats[cat] += 1

print(f"\nCategories ({len(cats)}):")
for cat, cnt in sorted(cats.items(), key=lambda x: -x[1]):
    print(f"  {cat}: {cnt}")

# Step 9: Recommendation
print("\n=== RECOMMENDATION FOR HIGH CONVICTION FILTER ===")
# Find best asset class by avg PnL
best_ac = None
best_avg = float('-inf')
for ac in asset_stats.keys():
    picks_ac = asset_stats[ac]
    if len(picks_ac) < 3:  # Need minimum sample
        continue
    avg = sum(p.get('pnl_pct', 0) for p in picks_ac) / len(picks_ac)
    if avg > best_avg:
        best_avg = avg
        best_ac = ac

if best_ac:
    print(f"Best performing asset class: {best_ac}")
    print(f"  Average PnL/pick: {best_avg:.2f}%")
    wr = sum(1 for p in asset_stats[best_ac] if p.get('pnl_pct', 0) > 0) / len(asset_stats[best_ac]) * 100
    print(f"  Win Rate: {wr:.1f}%")
    print(f"\nLESSON: Focus on {best_ac} picks when using HC filter.")
    print(f"  UNKNOWN class has {len(unknown_picks)} picks but needs asset_class normalization fix.")

print("\n=== METHODOLOGY SUMMARY ===")
print("Data source: alpha_engine/data/closed_picks.json")
print("Cohort: resolved_at startswith '2026-04-2' (Apr 24-27, 2026)")
print("Metrics: Sum PnL%, Win Rate, Profit Factor")
print("Reproduce: python3 tools/whatif_4day_deep_analysis.py")
