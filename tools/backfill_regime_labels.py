#!/usr/bin/env python3
"""Regime backfill for closed_picks.json.

Reads alpha_engine/data/regime_report.json and writes regime labels to
any pick in closed_picks.json that doesn't have one.

Writes atomically: temp file first, then rename on success.
Fallback for unmatched entries: "UNKNOWN" (not CHOPPY to avoid false positives).

Usage: python tools/backfill_regime_labels.py [--dry-run]
"""
import json
import shutil
from pathlib import Path

CLOSED_PATH = Path('alpha_engine/data/closed_picks.json')
REGIME_PATH = Path('alpha_engine/data/regime_report.json')
BACKUP_SUFFIX = '.bak.regime_backfill'

def load_regime():
    if not REGIME_PATH.exists():
        return None
    with open(REGIME_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def classify_from_entry_time(entry_time, regime_windows):
    """Map entry_time (iso str) to regime label or None."""
    import datetime
    try:
        entry_dt = datetime.datetime.fromisoformat(entry_time.replace('Z', '+00:00'))
    except Exception:
        return None
    for window in regime_windows:
        start_str = window.get('start') or window.get('start_time')
        end_str   = window.get('end')   or window.get('end_time')
        if not start_str or not end_str:
            continue
        try:
            start_dt = datetime.datetime.fromisoformat(start_str.replace('Z', '+00:00'))
            end_dt   = datetime.datetime.fromisoformat(end_str.replace('Z', '+00:00'))
            if start_dt <= entry_dt <= end_dt:
                return window.get('regime') or window.get('label') or window.get('state')
        except Exception:
            continue
    return None

def run(dry_run=False):
    with open(CLOSED_PATH, 'r', encoding='utf-8') as f:
        picks = json.load(f)

    regime_doc = load_regime()
    if not regime_doc:
        print('ERROR: regime_report.json not found')
        return

    regime_windows = (
        regime_doc.get('windows', []) or
        regime_doc.get('regime_windows', []) or
        regime_doc.get('data', [])
    )
    print(f'Loaded {len(regime_windows)} regime windows from regime_report.json')

    current = (
        regime_doc.get('current_regime') or
        regime_doc.get('regime') or
        regime_doc.get('label') or
        'UNKNOWN'
    )
    print(f'Current regime (fallback): {current}')

    labeled = skipped = defaults = 0
    for pick in picks:
        if pick.get('regime') or pick.get('_regime') or pick.get('regime_label'):
            skipped += 1
            continue
        et = pick.get('entry_time') or pick.get('timestamp') or pick.get('created_at')
        regime = classify_from_entry_time(et, regime_windows) if et else None
        if regime:
            pick['regime'] = regime
            labeled += 1
        else:
            pick['regime'] = 'UNKNOWN'
            defaults += 1

    print(f'Labeled: {labeled}  |  Already had label: {skipped}  |  Fell back to UNKNOWN: {defaults}')
    print(f'Total picks: {len(picks)}')

    if dry_run:
        print('[dry-run] No changes written.')
        return

    backup = CLOSED_PATH.with_suffix(CLOSED_PATH.suffix + BACKUP_SUFFIX)
    shutil.copy2(CLOSED_PATH, backup)
    print(f'Backup written: {backup}')

    tmp = CLOSED_PATH.with_suffix('.tmp.regime_backfill.json')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(picks, f, indent=2, ensure_ascii=False)
    tmp.rename(CLOSED_PATH)
    print(f'Updated: {CLOSED_PATH}')

if __name__ == '__main__':
    import sys
    dry = '--dry-run' in sys.argv or '-n' in sys.argv
    run(dry_run=dry)
