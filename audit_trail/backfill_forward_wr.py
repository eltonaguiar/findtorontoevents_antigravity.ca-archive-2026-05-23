#!/usr/bin/env python3
r'''
backfill_forward_wr.py — Forward Win-Rate Backfill for Resolved Picks
======================================================================
Fixes: universal_resolved_picks.json had 4,514/5,000 picks (90.3%) missing
`forward_wr` and `strat_fwd_wr` fields. The forward tracker relies on these
to score active picks; missing values = broken quality gates.

Logic (consistent with stamp_pick_quality.py):
  1. Load closed_picks.json — stratify by strategy × direction
  2. Compute Laplace-smoothed win rate per strategy: (wins + 1) / (total + 2)
  3. Walk universal_resolved_picks.json — for each pick with missing forward_wr,
     annotate with strategy's forward_wr and strat_fwd_wr
  4. Also update audit_trail/data/forward_stats.json so future dashboard
     generations get fresh numbers

Laplace smoothing: with alpha=1 (equiv to 1 pseudo-win + 1 pseudo-loss added
to the count), strategies with very few trades still get a meaningful
estimate anchored to 0.5 rather than 0 or 1.

Usage:
  python audit_trail/backfill_forward_wr.py          # annotate in place
  python audit_trail/backfill_forward_wr.py --dry     # print only, no writes
  python audit_trail/backfill_forward_wr.py --target /path/to/picks.json
'''

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO))

# ------------------------------------------------------------------
# Paths
# ------------------------------------------------------------------
CLOSED_PATH      = _REPO / 'alpha_engine' / 'data' / 'closed_picks.json'
RESOLVED_PATH    = _REPO / 'audit_trail'  / 'data' / 'universal_resolved_picks.json'
FORWARD_STATS_PATH = _REPO / 'audit_trail'  / 'data' / 'forward_stats.json'
LAPLACE_ALPHA    = 1  # pseudo-wins + pseudo-losses added to each strategy count

# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _float(v, default=0.0):
    try:
        return float(v) if v is not None else default
    except (ValueError, TypeError):
        return default


def _is_won(p: dict) -> bool:
    status = str(p.get('status', '')).upper()
    if status == 'WON':
        return True
    if status in ('LOST', 'EXPIRED'):
        return False
    # Fall back to exit_reason
    exit_r = str(p.get('exit_reason', '')).upper()
    if 'TP' in exit_r or 'PROFIT' in exit_r:
        return True
    if 'SL' in exit_r or 'LOSS' in exit_r:
        return False
    # Fall back to pnl_pct
    pnl = p.get('pnl_pct')
    return float(pnl) > 0 if pnl is not None else False


def _strategy_key(p: dict) -> str:
    return (p.get('strategy') or p.get('algorithm') or
            p.get('source_system') or '').strip()


# ------------------------------------------------------------------
# Build per-strategy forward stats from closed picks
# ------------------------------------------------------------------

def build_strategy_stats(closed: list) -> dict:
    '''
    Returns dict: strategy -> {
        'n': total trades,
        'wins': wins,
        'wr_raw': wins/total (0 if no trades),
        'wr_smoothed': (wins + LAPLACE_ALPHA) / (total + 2*LAPLACE_ALPHA),
        'avg_pnl': mean pnl_pct,
    }
    '''
    by_strat = defaultdict(lambda: {'wins': 0, 'total': 0, 'pnl_sum': 0.0})
    for p in closed:
        s = _strategy_key(p)
        if not s:
            continue
        by_strat[s]['total'] += 1
        pnl = p.get('pnl_pct')
        by_strat[s]['pnl_sum'] += _float(pnl)
        if _is_won(p):
            by_strat[s]['wins'] += 1

    result = {}
    for s, d in by_strat.items():
        n = d['total']
        w = d['wins']
        wr_raw = w / n if n > 0 else 0.0
        # Laplace smoothing: alpha pseudo-wins + alpha pseudo-losses
        wr_smooth = (w + LAPLACE_ALPHA) / (n + 2 * LAPLACE_ALPHA)
        avg_pnl = d['pnl_sum'] / n if n > 0 else 0.0
        result[s] = {
            'n': n,
            'wins': w,
            'wr_raw': round(wr_raw, 4),
            'wr_smoothed': round(wr_smooth, 4),
            'avg_pnl': round(avg_pnl, 4),
        }
    return result


# ------------------------------------------------------------------
# Main
# ------------------------------------------------------------------

def run(target_path: Path, dry: bool = False) -> None:
    print(f'[backfill_fwd_wr] Step 1: Loading closed picks ...')
    if not CLOSED_PATH.exists():
        print(f'ERROR: {CLOSED_PATH} not found'); sys.exit(1)
    with open(CLOSED_PATH, 'r', encoding='utf-8-sig', errors='replace') as f:
        closed = json.load(f)
    print(f'  {len(closed)} closed picks loaded')

    print('[backfill_fwd_wr] Step 2: Computing strategy win rates (Laplace-smoothed) ...')
    stats = build_strategy_stats(closed)
    print(f'  {len(stats)} strategies with history')

    # Print top strategies by smoothed WR (for diagnostics)
    top = sorted(stats.items(), key=lambda x: -x[1]['wr_smoothed'])[:10]
    print('  Top 10 by smoothed WR:')
    for s, d in top:
        print(f'    {s:<45} WR={d["wr_smoothed"]:.1%} ({d["n"]} trades), raw={d["wr_raw"]:.1%}')

    print(f'[backfill_fwd_wr] Step 3: Loading resolved picks from {target_path.name} ...')
    if not target_path.exists():
        print(f'ERROR: {target_path} not found'); sys.exit(1)
    with open(target_path, 'r', encoding='utf-8-sig', errors='replace') as f:
        picks = json.load(f)
    n_total = len(picks)
    print(f'  {n_total} resolved picks loaded')

    # Count before
    with_fw_before  = sum(1 for p in picks if p.get('forward_wr') is not None)
    with_sfwr_before = sum(1 for p in picks if p.get('strat_fwd_wr') is not None)

    annotated = 0
    up_to_date = 0

    for p in picks:
        if not isinstance(p, dict):
            continue

        strategy = _strategy_key(p)
        st = stats.get(strategy, {})

        # Use forward_wr if missing; preserve existing values
        if p.get('forward_wr') is None and st:
            p['forward_wr'] = st['wr_smoothed']
            p['forward_wr_n'] = st['n']        # track how many trades informed this
            p['forward_wr_raw'] = st['wr_raw'] # unsmoothed for transparency
            annotated += 1

        # Always stamp strat_fwd_wr from the strategy stats (source of truth)
        p['strat_fwd_wr']      = st.get('wr_smoothed', 0.0)
        p['strat_fwd_trades']  = st.get('n', 0)
        p['strat_fwd_avg_pnl'] = st.get('avg_pnl', 0.0)
        if st:
            up_to_date += 1

        # Stamp backfill timestamp only when forward_wr was newly annotated
        if p.get('forward_wr') is not None and st:
            p['forward_wr_backfilled_at'] = datetime.now(timezone.utc).isoformat()

    with_fw_after   = sum(1 for p in picks if p.get('forward_wr') is not None)
    with_sfwr_after = sum(1 for p in picks if p.get('strat_fwd_wr') is not None)

    print('[backfill_fwd_wr] Results:')
    print(f'  forward_wr   before: {with_fw_before}/{n_total}  → after: {with_fw_after}/{n_total}  (newly annotated: {annotated})')
    print(f'  strat_fwd_wr before: {with_sfwr_before}/{n_total}  → after: {with_sfwr_after}/{n_total}  (updated: {up_to_date})')

    if dry:
        print('[backfill_fwd_wr] DRY RUN — no files written')
        return

    print(f'[backfill_fwd_wr] Step 4: Writing back to {target_path.name} ...')
    with open(target_path, 'w', encoding='utf-8', errors='replace') as f:
        json.dump(picks, f, indent=2, default=str)
    print(f'  Saved {len(picks)} annotated picks')

    # Step 5: Update forward_stats.json cache (canonical source for dashboard_generator)
    print('[backfill_fwd_wr] Step 5: Updating forward_stats.json cache ...')
    stats_out = {
        s: {
            'n': d['n'],
            'wins': d['wins'],
            'wr_raw': d['wr_raw'],
            'wr_smoothed': d['wr_smoothed'],
            'avg_pnl': d['avg_pnl'],
            'backfilled_at': datetime.now(timezone.utc).isoformat(),
        }
        for s, d in stats.items()
    }
    with open(FORWARD_STATS_PATH, 'w', encoding='utf-8', errors='replace') as f:
        json.dump({
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'strategy_stats': stats_out,
            'source': str(CLOSED_PATH),
            'n_closed': len(closed),
            'n_resolved_annotated': n_total,
            'newly_annotated': annotated,
        }, f, indent=2, default=str)
    print(f'  forward_stats.json updated ({len(stats_out)} strategies)')


if __name__ == '__main__':
    dry = '--dry' in sys.argv
    target_arg = next((a for a in sys.argv[1:] if not a.startswith('--')), None)
    target = Path(target_arg) if target_arg else RESOLVED_PATH
    run(target, dry=dry)