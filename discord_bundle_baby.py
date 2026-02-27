#!/usr/bin/env python3
"""
Discord Command: !fc-bundle

Shows Bundle Babies - the TOP tier of battleground
With forward test results and audit trail

Usage:
    !fc-bundle          - Show top bundle babies
    !fc-bundle audit    - Full audit trail
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Any
import os
import requests

BUNDLE_DB = Path("battleground/data/bundle_babies.db")
BATTLEGROUND = Path("battleground/data/baby_strats_dashboard.json")


def get_bundle_babies() -> List[Dict]:
    """Get bundle babies from database"""
    if not BUNDLE_DB.exists():
        return []
    
    conn = sqlite3.connect(BUNDLE_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM bundle_babies
        ORDER BY forward_sharpe DESC, backtest_sharpe DESC
    ''')
    
    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()
    conn.close()
    
    bundles = []
    for row in rows:
        data = dict(zip(columns, row))
        data['strategy_names'] = json.loads(data['strategy_names'])
        bundles.append(data)
    
    return bundles


def get_bundle_trades(bundle_id: str, limit: int = 10) -> List[Dict]:
    """Get recent trades for bundle"""
    if not BUNDLE_DB.exists():
        return []
    
    conn = sqlite3.connect(BUNDLE_DB)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM bundle_trades
        WHERE bundle_id = ?
        ORDER BY entry_time_est DESC
        LIMIT ?
    ''', (bundle_id, limit))
    
    columns = [desc[0] for desc in cursor.description]
    trades = [dict(zip(columns, row)) for row in cursor.fetchall()]
    conn.close()
    
    return trades


def format_timestamp(ts: str) -> str:
    """Format timestamp for display"""
    if not ts:
        return "N/A"
    try:
        dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        return dt.strftime('%m/%d %H:%M')
    except:
        return ts[:16]


def generate_discord_message() -> str:
    """Generate Discord message for bundle babies"""
    now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    bundles = get_bundle_babies()
    
    if not bundles:
        return f"""[BUNDLE BABIES - TOP TIER]
*{now}* | Command: `!fc-bundle`

No active bundles found.
Run: `python bundle_baby_system.py --create`
"""
    
    msg = f"""[BUNDLE BABIES - TOP TIER STRATEGIES]
*{now}* | Command: `!fc-bundle`

THESE ARE THE MAIN THING - Forward-tested bundles only
================================================================================

"""
    
    for i, bundle in enumerate(bundles[:5], 1):
        # Status emoji
        if bundle['forward_status'] == 'graduated':
            status_emoji = '[GRADUATED]'
        elif bundle['forward_status'] == 'paper':
            status_emoji = '[PAPER]'
        else:
            status_emoji = '[FAILED]'
        
        msg += f"""**{i}. {status_emoji} {bundle['name']}**
```
Bundle ID: {bundle['bundle_id']}
Classification: {bundle['symbol_scope']} | {bundle['timeframe_scope']} | {bundle['direction_bias']}
Strategies: {', '.join(bundle['strategy_names'][:2])}

BACKTEST (Historical):
  Sharpe: {bundle['backtest_sharpe']:.2f}
  Win Rate: {bundle['backtest_win_rate']:.1f}%
  Max DD: {bundle['backtest_max_dd']:.1f}%
  Trades: {bundle['backtest_trades']}

FORWARD (Live Paper Trading - THE MAIN THING):
  Status: {bundle['forward_status'].upper()}
  Sharpe: {bundle.get('forward_sharpe', 0):.2f}
  Win Rate: {bundle.get('forward_win_rate', 0):.1f}%
  Realized P&L: {bundle.get('forward_realized_pnl', 0):+.2f}%
  Unrealized P&L: {bundle.get('forward_unrealized_pnl', 0):+.2f}%
  Total Trades: {bundle.get('forward_trades', 0)}
```
"""
        
        # Get recent trades
        trades = get_bundle_trades(bundle['bundle_id'], 5)
        if trades:
            msg += "**Recent Trades:**\n```\n"
            msg += f"{'Status':<8} {'Side':<6} {'Entry':<14} {'Exit':<14} {'P&L':<10}\n"
            msg += "-" * 54 + "\n"
            
            for t in trades:
                status = t['status']
                side = t['side'][:5]
                entry = format_timestamp(t['entry_time_est'])
                exit_t = format_timestamp(t['exit_time_est']) if t['exit_time_est'] else 'OPEN'
                
                if status == 'CLOSED':
                    pnl = f"{t['realized_pnl_pct']:+.2f}%"
                else:
                    pnl = f"{t['unrealized_pnl_pct']:+.2f}% (U)"
                
                msg += f"{status:<8} {side:<6} {entry:<14} {exit_t:<14} {pnl:<10}\n"
            
            msg += "```\n"
        
        msg += "\n"
    
    msg += """================================================================================
[NOTES]
- Bundle Babies = Strategies grouped by classification
- Forward tested = Real paper trading results
- Goal: Find bundles with Forward WR > 55% and Sharpe > 1.0
- Audit trail: Full trade history in bundle_babies.db

[LINKS]
- Database: battleground/data/bundle_babies.db
- Tracker: python bundle_baby_live_tracker.py --watch
"""
    
    return msg


def send_to_discord(webhook_url: str = None):
    """Send to Discord webhook"""
    webhook_url = webhook_url or os.getenv('DISCORD_BUNDLE_WEBHOOK') or os.getenv('DISCORD_WEBHOOK_URL')
    
    msg = generate_discord_message()
    
    if not webhook_url:
        print(msg)
        return False
    
    # Split if too long
    chunks = []
    while len(msg) > 2000:
        split = msg.rfind('\n\n', 0, 2000)
        if split == -1:
            split = msg.rfind('\n', 0, 2000)
        if split == -1:
            split = 2000
        chunks.append(msg[:split])
        msg = msg[split:]
    chunks.append(msg)
    
    for chunk in chunks:
        try:
            requests.post(webhook_url, json={"content": chunk}, timeout=10)
        except Exception as e:
            print(f"Error sending: {e}")
    
    return True


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--send', action='store_true', help='Send to Discord')
    parser.add_argument('--preview', action='store_true', help='Preview in terminal')
    
    args = parser.parse_args()
    
    if args.send:
        send_to_discord()
    else:
        print(generate_discord_message())
