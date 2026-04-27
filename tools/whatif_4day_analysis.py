#!/usr/bin/env python3
"""What-if analysis: past 4 days (Apr 24-27, 2026) of closed picks."""
import json
from collections import defaultdict
from datetime import datetime, timezone

# Load closed picks
with open('alpha_engine/data/closed_picks.json', 'r') as f:
    picks = json.load(f)

# Filter for past 4 days (Apr 24-27, 2026) by resolved_at
recent = [p for p in picks 
          if 'resolved_at' in p and p['resolved_at'] and 
          p['resolved_at'].startswith('2026-04-2')]

print(f"Total picks resolved in past 4 days (Apr 24-27): {len(recent)}")

if not recent:
    print("No picks found. Checking more...")
    recent = [p for p in picks 
              if 'resolved_at' in p and p['resolved_at'] and 
              p['resolved_at'].startswith('2026-04-')]
    print(f"Total found: {len(recent)}")

# Analyze by asset class
stats = defaultdict(lambda: {'count': 0, 'pnl': 0.0, 'wins': 0, 'losses': 0, 'ties': 0})

for p in recent:
    ac = p.get('asset_class', 'UNKNOWN')
    pnl = p.get('pnl_pct', 0)
    stats[ac]['count'] += 1
    stats[ac]['pnl'] += pnl
    if pnl > 0:
        stats[ac]['wins'] += 1
    elif pnl < 0:
        stats[ac]['losses'] += 1
    else:
        stats[ac]['ties'] += 1

print("\n=== PnL by Asset Class (Apr 24-27, 2026) ===")
for ac in sorted(stats.keys()):
    s = stats[ac]
    wr = (s['wins'] / s['count'] * 100) if s['count'] > 0 else 0
    print(f"  {ac}: {s['count']} picks, sum PnL={s['pnl']:.2f}%, WR={wr:.1f}% ({s['wins']}W/{s['losses']}L/{s['ties']}T)")

# Overall stats
total = len(recent)
wins = sum(1 for p in recent if p.get('pnl_pct', 0) > 0)
losses = sum(1 for p in recent if p.get('pnl_pct', 0) < 0)
ties = sum(1 for p in recent if p.get('pnl_pct', 0) == 0)
total_pnl = sum(p.get('pnl_pct', 0) for p in recent)
wr = (wins / total * 100) if total > 0 else 0

print(f"\n=== Overall (Apr 24-27, 2026) ===")
print(f"  Total: {total} picks")
print(f"  Results: {wins}W / {losses}L / {ties}T")
print(f"  Win Rate: {wr:.1f}%")
print(f"  Total PnL: {total_pnl:.2f}%")

# Analyze by day
print("\n=== By Day ===")
day_stats = defaultdict(lambda: {'count': 0, 'pnl': 0.0, 'wins': 0, 'losses': 0})
for p in recent:
    day = p.get('resolved_at', '')[:10] if 'resolved_at' in p else 'unknown'
    pnl = p.get('pnl_pct', 0)
    day_stats[day]['count'] += 1
    day_stats[day]['pnl'] += pnl
    if pnl > 0:
        day_stats[day]['wins'] += 1
    elif pnl < 0:
        day_stats[day]['losses'] += 1

for day in sorted(day_stats.keys()):
    s = day_stats[day]
    wr = (s['wins'] / s['count'] * 100) if s['count'] > 0 else 0
    print(f"  {day}: {s['count']} picks, sum PnL={s['pnl']:.2f}%, WR={wr:.1f}%")

# HC filter simulation (score >= 40 + forward WR filter)
print("\n=== What-if: Following HIGH CONVICTION (score>=40 + forward WR) ===")
hc_picks = [p for p in recent if p.get('elite_score', 0) >= 40]
hc_wins = sum(1 for p in hc_picks if p.get('pnl_pct', 0) > 0)
hc_losses = sum(1 for p in hc_picks if p.get('pnl_pct', 0) < 0)
hc_pnl = sum(p.get('pnl_pct', 0) for p in hc_picks)
hc_wr = (hc_wins / len(hc_picks) * 100) if hc_picks else 0

print(f"  HC picks: {len(hc_picks)} ({hc_wins}W/{hc_losses}L)")
print(f"  HC PnL: {hc_pnl:.2f}%, WR={hc_wr:.1f}%")

# Best asset class recommendation
print("\n=== Recommendation ===")
best_ac = max(stats.keys(), key=lambda ac: stats[ac]['pnl'] / stats[ac]['count'] if stats[ac]['count'] > 0 else float('-inf'))
best_wr = stats[best_ac]['wins'] / stats[best_ac]['count'] * 100 if stats[best_ac]['count'] > 0 else 0
print(f"  Best performing asset class: {best_ac}")
print(f"  Average PnL per pick: {stats[best_ac]['pnl']/stats[best_ac]['count']:.2f}%")
print(f"  Win Rate: {best_wr:.1f}%")
