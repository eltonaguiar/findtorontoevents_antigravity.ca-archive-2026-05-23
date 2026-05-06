#!/usr/bin/env python3
r'''
Swarm History — Track, compare, and trend swarm runs over time
==============================================================

Logs each swarm run with metadata (timestamp, participants, verdicts, scores)
and lets you compare runs, trend performance, and find patterns.

Usage:
  python tools/SWARM/swarm_history.py log --branch feature-branch --run-id abc123 --participants kimi,hermes,buffy
  python tools/SWARM/swarm_history.py compare --run-id abc123 --run-id def456
  python tools/SWARM/swarm_history.py trend --days 30
  python tools/SWARM/swarm_history.py stats --participant kimi
  python tools/SWARM/swarm_history.py find --verdict TRUE --min-score 8
'''

import json
import sys
import argparse
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from typing import Optional

HISTORY_FILE = Path.home() / '.swarm_history.json'

def load_history() -> dict:
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE) as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {'runs': [], 'meta': {}}
    return {'runs': [], 'meta': {}}

def save_history(history: dict) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)

def log_run(args: argparse.Namespace) -> None:
    history = load_history()
    run = {
        'run_id': args.run_id or datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S'),
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'branch': args.branch or '',
        'participants': args.participants or [],
        'verdict': args.verdict or '',
        'score': args.score or 0.0,
        'summary': args.summary or '',
        'tags': args.tags or [],
        'files_changed': args.files_changed or [],
        'lines_added': args.lines_added or 0,
        'lines_removed': args.lines_removed or 0,
        'duration_seconds': args.duration or 0,
        'model': args.model or '',
        'issues_found': args.issues or [],
    }
    history['runs'].insert(0, run)
    # Keep last 1000 runs
    history['runs'] = history['runs'][:1000]
    save_history(history)
    print(f"Logged run {run['run_id']} ({len(history['runs'])} total runs)")

def compare_runs(args: argparse.Namespace) -> None:
    history = load_history()
    run_ids = args.run_ids
    runs = [r for r in history['runs'] if r['run_id'] in run_ids]
    if len(runs) < 2:
        print(f"Need at least 2 runs to compare. Found: {[r['run_id'] for r in runs]}")
        return
    print(f"\n=== Comparing {len(runs)} runs ===\n")
    for r in runs:
        print(f"Run: {r['run_id']}")
        print(f"  When:    {r['timestamp']}")
        print(f"  Branch:  {r['branch']}")
        print(f"  Verdict: {r['verdict']} | Score: {r['score']}")
        print(f"  Files:   {len(r.get('files_changed', []))} | +{r.get('lines_added',0)} -{r.get('lines_removed',0)}")
        print(f"  Agents:  {r.get('participants', [])}")
        print(f"  Tags:    {r.get('tags', [])}")
        print()

def trend_report(args: argparse.Namespace) -> None:
    history = load_history()
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    runs = [r for r in history['runs']
            if datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')) > cutoff]
    
    if not runs:
        print(f'No runs in the last {args.days} days.')
        return
    
    total = len(runs)
    verdicts = defaultdict(int)
    participants = defaultdict(int)
    scores = []
    
    for r in runs:
        verdicts[r.get('verdict', 'UNKNOWN')] += 1
        scores.append(r.get('score', 0))
        for p in r.get('participants', []):
            participants[p] += 1
    
    avg_score = sum(scores) / len(scores) if scores else 0
    print(f'\n=== Swarm Trend — Last {args.days} days ===')
    print(f'Total runs: {total}')
    print(f'Avg score:  {avg_score:.2f}')
    print(f'\nVerdicts:')
    for v, c in sorted(verdicts.items(), key=lambda x: -x[1]):
        pct = c/total*100
        bar = '█' * int(pct/2)
        print(f'  {v:10s} {c:4d} ({pct:.1f}%) {bar}')
    print(f'\nTop participants:')
    for p, c in sorted(participants.items(), key=lambda x: -x[1])[:5]:
        print(f'  {p:20s} {c} runs')

def participant_stats(args: argparse.Namespace) -> None:
    history = load_history()
    runs = [r for r in history['runs'] if args.participant in r.get('participants', [])]
    verdicts = defaultdict(int)
    scores = []
    for r in runs:
        verdicts[r.get('verdict', 'UNKNOWN')] += 1
        scores.append(r.get('score', 0))
    print(f'\n=== {args.participant} — {len(runs)} runs ===')
    print(f'Avg score: {sum(scores)/len(scores) if scores else 0:.2f}')
    for v, c in sorted(verdicts.items(), key=lambda x: -x[1]):
        print(f'  {v}: {c}')

def find_runs(args: argparse.Namespace) -> None:
    history = load_history()
    runs = history['runs']
    if args.verdict:
        runs = [r for r in runs if r.get('verdict') == args.verdict]
    if args.min_score:
        runs = [r for r in runs if r.get('score', 0) >= args.min_score]
    if args.tag:
        runs = [r for r in runs if args.tag in r.get('tags', [])]
    if args.branch:
        runs = [r for r in runs if args.branch in r.get('branch', '')]
    
    print(f"\nFound {len(runs)} matching runs:\n")
    for r in runs[:50]:
        ts = r['timestamp'][:10]
        print(f"  {r['run_id']} | {ts} | {r.get('verdict','?')} | score={r.get('score',0)} | {r.get('branch','')}")

def main():
    p = argparse.ArgumentParser(description='Swarm History CLI')
    sub = p.add_subparsers(dest='cmd', required=True)
    
    log = sub.add_parser('log', help='Log a new swarm run')
    log.add_argument('--run-id')
    log.add_argument('--branch')
    log.add_argument('--participants', nargs='+')
    log.add_argument('--verdict')
    log.add_argument('--score', type=float)
    log.add_argument('--summary')
    log.add_argument('--tags', nargs='+')
    log.add_argument('--files-changed', nargs='+')
    log.add_argument('--lines-added', type=int, default=0)
    log.add_argument('--lines-removed', type=int, default=0)
    log.add_argument('--duration', type=int, default=0)
    log.add_argument('--model')
    log.add_argument('--issues', nargs='+')
    
    cmp = sub.add_parser('compare', help='Compare two runs side by side')
    cmp.add_argument('--run-ids', nargs=2, required=True)
    
    trend = sub.add_parser('trend', help='Trend report over N days')
    trend.add_argument('--days', type=int, default=30)
    
    stats = sub.add_parser('stats', help='Per-participant stats')
    stats.add_argument('--participant', required=True)
    
    find = sub.add_parser('find', help='Find runs by criteria')
    find.add_argument('--verdict')
    find.add_argument('--min-score', type=float)
    find.add_argument('--tag')
    find.add_argument('--branch')
    
    args = p.parse_args()
    
    if args.cmd == 'log':
        log_run(args)
    elif args.cmd == 'compare':
        compare_runs(args)
    elif args.cmd == 'trend':
        trend_report(args)
    elif args.cmd == 'stats':
        participant_stats(args)
    elif args.cmd == 'find':
        find_runs(args)

if __name__ == '__main__':
    main()