#!/usr/bin/env python3
"""Refresh copy_trader_highscore with current timestamp and normalized confidence."""
import json
from pathlib import Path
from datetime import datetime, timezone

highscore_path = Path('copy_trader_intel/data/highscore_active_picks.json')

with open(highscore_path) as f:
    picks = json.load(f)

if picks:
    p = picks[0]
    # Update timestamp to now
    p['timestamp'] = datetime.now(timezone.utc).isoformat()
    p['open_time'] = datetime.now(timezone.utc).isoformat()
    
    # Normalize confidence (75.4 -> 0.754)
    conf = p.get('confidence', 0)
    if conf > 1.0:
        p['confidence'] = round(conf / 100.0, 4)
    
    # Ensure status is OPEN
    p['status'] = 'OPEN'
    
    print(f"Refreshed highscore pick:")
    print(f"  Symbol: {p.get('symbol')}")
    print(f"  Strategy: {p.get('strategy')}")
    print(f"  Confidence: {p.get('confidence')}")
    print(f"  New timestamp: {p['timestamp']}")
    
    # Save back
    with open(highscore_path, 'w') as f:
        json.dump(picks, f, indent=2)
    print(f"\nSaved to {highscore_path}")
else:
    print("No highscore picks to refresh")
