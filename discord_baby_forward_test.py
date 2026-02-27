#!/usr/bin/env python3
"""
Discord Bot Command: !fc-baby

Baby Strat Forward Testing Report
Shows top performing strategies with actual picks, P&L, and backtest metadata.

Usage:
    python discord_baby_forward_test.py           # Preview in terminal
    python discord_baby_forward_test.py --send    # Send to Discord webhook
    python discord_baby_forward_test.py 5         # Show top 5 strategies
"""

import json
import os
import sqlite3
import requests
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any

# Paths
DB_PATH = Path("incubator/forward_test.db")
TIERED_DIR = Path("battleground/data")
BATTLEGROUND_DASHBOARD = Path("battleground/data/baby_strats_dashboard.json")


def format_timestamp(ts_str: str) -> str:
    """Convert timestamp to EST format"""
    if not ts_str:
        return "OPEN"
    try:
        if isinstance(ts_str, str):
            ts = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
        else:
            ts = ts_str
        # EST is UTC-5
        est = ts.astimezone(timezone(timedelta(hours=-5)))
        return est.strftime("%m/%d %H:%M")
    except:
        return str(ts_str)[:12]


def load_battleground_data() -> Dict:
    """Load battleground dashboard with all tracked strategies"""
    if not BATTLEGROUND_DASHBOARD.exists():
        return {'strategies': []}
    
    try:
        with open(BATTLEGROUND_DASHBOARD, 'r') as f:
            return json.load(f)
    except:
        return {'strategies': []}


def load_tiered_results() -> Dict:
    """Load latest tiered backtest results"""
    files = sorted(TIERED_DIR.glob("tiered_results_*.json"))
    if not files:
        # Fallback to tiered_backtest_results files
        files = sorted(TIERED_DIR.glob("tiered_backtest_results_*.json"))
    
    if not files:
        return {}
    
    try:
        with open(files[-1], 'r') as f:
            return json.load(f)
    except:
        return {}


def get_top_strategies_from_battleground(limit: int = 5) -> List[Dict]:
    """Get top strategies from battleground (Tier 2 passing)"""
    bg_data = load_battleground_data()
    strategies = bg_data.get('strategies', [])
    
    # Filter for Tier 2 strategies and sort by backtest performance
    tier2_strategies = [
        s for s in strategies 
        if s.get('tier') in ['tier2_fully_robust', 'tier2_partial']
    ]
    
    # Sort by backtest sharpe (descending)
    tier2_strategies.sort(key=lambda x: x.get('backtest_sharpe', 0), reverse=True)
    
    return tier2_strategies[:limit]


def get_top_strategies_from_tiered(limit: int = 5) -> List[Dict]:
    """Fallback: Get top strategies from tiered results"""
    tiered_data = load_tiered_results()
    
    strategies = []
    
    # Fully robust first
    for strat in tiered_data.get('tier2_fully_robust_details', []):
        strategies.append({
            'name': strat['name'],
            'agent_id': strat['agent_id'],
            'tier': 'tier2_fully_robust',
            'best_pair': strat['tier1_best_pair'],
            'backtest_sharpe': strat['tier1_best_sharpe'],
            'backtest_win_rate': strat['tier1_best_wr'],
            'backtest_max_dd': strat.get('tier1_max_dd', 0),
            'status': 'paper_trading'
        })
    
    # Then partial
    for strat in tiered_data.get('tier2_partial_details', []):
        strategies.append({
            'name': strat['name'],
            'agent_id': strat['agent_id'],
            'tier': 'tier2_partial',
            'best_pair': strat['tier1_best_pair'],
            'backtest_sharpe': strat['tier1_best_sharpe'],
            'backtest_win_rate': strat['tier1_best_wr'],
            'backtest_max_dd': strat.get('tier1_max_dd', 0),
            'status': 'paper_trading'
        })
    
    return strategies[:limit]


def get_forward_trades(strategy_name: str) -> List[Dict]:
    """Get forward test trades from database"""
    if not DB_PATH.exists():
        return []
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT entry_time, exit_time, direction, entry_price, exit_price, pnl_pct
            FROM forward_trades
            WHERE strategy_name = ?
            ORDER BY entry_time DESC
            LIMIT 5
        ''', (strategy_name,))
        
        trades = []
        for row in cursor.fetchall():
            trades.append({
                'entry': row[0],
                'exit': row[1],
                'dir': row[2],
                'entry_p': row[3],
                'exit_p': row[4],
                'pnl': row[5]
            })
        
        conn.close()
        return trades
    except:
        return []


def get_forward_metrics(strategy_name: str) -> Dict:
    """Get forward test metrics from database"""
    if not DB_PATH.exists():
        return {}
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT forward_sharpe, forward_win_rate, forward_max_dd, 
                   forward_pnl_pct, forward_trades_count, forward_days, status
            FROM strategies
            WHERE strategy_name = ?
        ''', (strategy_name,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'sharpe': row[0] or 0,
                'win_rate': row[1] or 0,
                'max_dd': row[2] or 0,
                'pnl': row[3] or 0,
                'trades': row[4] or 0,
                'days': row[5] or 0,
                'status': row[6] or 'paper_trading'
            }
    except:
        pass
    
    return {}


def calculate_pick_stats(trades: List[Dict]) -> Dict[str, Any]:
    """Calculate pick statistics"""
    closed = [t for t in trades if t['exit']]
    open_picks = [t for t in trades if not t['exit']]
    
    realized = sum(t['pnl'] for t in closed) if closed else 0
    unrealized = sum(t['pnl'] for t in open_picks) if open_picks else 0
    
    return {
        'total': len(trades),
        'closed': len(closed),
        'open': len(open_picks),
        'realized': realized,
        'unrealized': unrealized
    }


def generate_message(top_n: int = 3) -> str:
    """Generate Discord message with top strategies"""
    now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    
    # Try battleground first, then tiered results
    strategies = get_top_strategies_from_battleground(top_n)
    if not strategies:
        strategies = get_top_strategies_from_tiered(top_n)
    
    if not strategies:
        return f"""[BABY STRAT] Forward Test Report
*{now}*

[WAITING] No Tier 2 passing strategies found yet.
Run: `python run_parallel_tiered_tests.py --workers 4`

**Current Status:**
- Strategies in pipeline: Check battleground dashboard
- Forward testing: Active on passing strategies
"""
    
    # Count by tier
    fully_robust = sum(1 for s in strategies if s.get('tier') == 'tier2_fully_robust')
    partial = sum(1 for s in strategies if s.get('tier') == 'tier2_partial')
    
    msg = f"""[BABY STRAT] Forward Test - Top {len(strategies)} Performers
*{now}* | `!fc-baby {top_n}`

[GRADUATED]=Tier 2 Fully Robust [PARTIAL]=Tier 2 Partial [NEW]=No forward data
{fully_robust} Fully Robust | {partial} Partial | Showing top {len(strategies)}
--------------------------------------------------------------------------------

"""
    
    for i, s in enumerate(strategies, 1):
        # Get forward metrics if available
        fw = get_forward_metrics(s['name'])
        trades = get_forward_trades(s['name'])
        stats = calculate_pick_stats(trades)
        
        # Determine status emoji
        if fw.get('status') == 'graduated':
            emoji = '[GRAD]'
        elif s.get('tier') == 'tier2_fully_robust':
            emoji = '[GRAD]'
        elif s.get('tier') == 'tier2_partial':
            emoji = '[PARTIAL]'
        else:
            emoji = '[NEW]'
        
        # Calculate sharpe decay if forward data exists
        sharpe_decay = 0
        if s.get('backtest_sharpe', 0) > 0 and fw.get('sharpe', 0) > 0:
            sharpe_decay = ((fw['sharpe'] - s['backtest_sharpe']) / s['backtest_sharpe']) * 100
        
        # Show forward data if available, otherwise show backtest
        if fw.get('trades', 0) > 0:
            msg += f"""**{i}. {emoji} {s['name'][:32]}**
```yaml
FORWARD TEST (Live Paper Trading):
   Sharpe: {fw['sharpe']:.2f} (BT: {s['backtest_sharpe']:.2f}, Decay: {sharpe_decay:+.0f}%)
   Win Rate: {fw['win_rate']:.0%} (BT: {s['backtest_win_rate']:.0f}%)
   Max DD: {fw['max_dd']:.1f}% | P&L: {fw['pnl']:+.2f}%
   Trades: {fw['trades']} | Days: {fw['days']}

Picks: {stats['total']} total ({stats['closed']} closed, {stats['open']} open)
Realized P/L: {stats['realized']:+.2f}% | Unrealized: {stats['unrealized']:+.2f}%

BACKTEST META:
   Tier: {s.get('tier', 'N/A').replace('_', ' ').upper()}
   Best Pair: {s['best_pair']}
   Agent: {s['agent_id']}
```
"""
        else:
            # Backtest only
            msg += f"""**{i}. {emoji} {s['name'][:32]}**
```yaml
BACKTEST (Ready for Forward Test):
   Sharpe: {s['backtest_sharpe']:.2f}
   Win Rate: {s['backtest_win_rate']:.0f}%
   Max DD: {s.get('backtest_max_dd', 0):.1f}%
   Best Pair: {s['best_pair']}

Forward Test: Pending (Not started yet)
   Status: {s.get('status', 'paper_trading')}
   Agent: {s['agent_id']}
   Tier: {s.get('tier', 'N/A').replace('_', ' ').upper()}
```
"""
        
        # Recent picks if available
        if trades and fw.get('trades', 0) > 0:
            msg += "**Recent Picks:**\n```\n"
            msg += f"{'Status':<8} {'Side':<6} {'Entry':<12} {'Exit':<12} {'Price':<10} {'P&L':<8}\n"
            msg += "-" * 58 + "\n"
            
            for t in trades:
                status = 'CLOSED' if t['exit'] else 'OPEN'
                side = (t['dir'] or 'N/A')[:4]
                entry_t = format_timestamp(t['entry'])
                exit_t = format_timestamp(t['exit']) if t['exit'] else 'OPEN'
                price = f"${t['entry_p']:.2f}" if t['entry_p'] else 'N/A'
                pnl = f"{t['pnl']:+.2f}%" if t['pnl'] else 'N/A'
                msg += f"{status:<8} {side:<6} {entry_t:<12} {exit_t:<12} {price:<10} {pnl:<8}\n"
            
            msg += "```\n"
        
        msg += "\n"
    
    msg += """--------------------------------------------------------------------------------

[RECOMMENDATION] Use `!fc-bundle` instead!

The `!fc-bundle` command shows forward-tested BUNDLES of strategies,
which is more reliable than individual strategies shown here.
Bundles are grouped by:
- Symbol scope (single vs multi-symbol)
- Timeframe scope (single vs multi-timeframe)
- Direction bias (long vs short)

This provides better diversification and reduces overfitting risk.

--------------------------------------------------------------------------------

**Key Insights:**
- Only Tier 2 passing strategies shown (passed multi-timeframe validation)
- Forward testing reveals if backtest results hold in live markets
- Graduation requires: 30+ days, 20+ trades, Sharpe >= 0.8, Positive P&L
- Historical data shows only ~22% pass forward validation

**Reality Check:**
- Backtest performance typically decays 20-50% in forward tests
- Strategies with >50% backtest WR often see 40-45% in forward tests
- Focus on Sharpe > 1.0 and consistent performance across timeframes

**Links:**
- Battleground: `battleground/data/baby_strats_dashboard.json`
- Results: `battleground/data/tiered_results_*.json`
- Better View: Use `!fc-bundle` for bundled strategy tracking
- Code: <https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/discord_baby_forward_test.py>

*[WARNING] Not financial advice - DYOR!*
"""
    
    return msg


def send_discord(webhook_url: str = None, msg: str = None) -> bool:
    """Send to Discord webhook"""
    webhook_url = webhook_url or os.getenv('DISCORD_BABY_WEBHOOK') or os.getenv('DISCORD_WEBHOOK_URL')
    
    if not msg:
        msg = generate_message()
    
    if not webhook_url:
        print("[ERROR] No webhook URL. Set DISCORD_BABY_WEBHOOK")
        print("\n" + msg)
        return False
    
    # Chunk if needed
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
    
    success = True
    for chunk in chunks:
        try:
            resp = requests.post(webhook_url, json={"content": chunk}, timeout=10)
            if resp.status_code != 204:
                print(f"Discord error: {resp.status_code}")
                success = False
        except Exception as e:
            print(f"Send error: {e}")
            success = False
    
    return success


# Discord.py integration
async def fc_baby_command(ctx, n: str = "3"):
    """Discord command handler
    
    Usage:
        !fc-baby      - Top 3 strategies
        !fc-baby 5    - Top 5 strategies
        !fc-baby all  - All strategies
    """
    loading = await ctx.send("[BABY STRAT] Loading data...")
    
    try:
        count = 20 if n.lower() == "all" else min(int(n), 10)
    except:
        count = 3
    
    msg = generate_message(count)
    await loading.delete()
    
    # Send in chunks
    if len(msg) <= 2000:
        await ctx.send(msg)
    else:
        parts = []
        remaining = msg
        while len(remaining) > 2000:
            split = remaining.rfind('\n\n', 0, 2000)
            if split == -1:
                split = remaining.rfind('\n', 0, 2000)
            if split == -1:
                split = 2000
            parts.append(remaining[:split])
            remaining = remaining[split:]
        parts.append(remaining)
        
        for part in parts:
            await ctx.send(part)


if __name__ == "__main__":
    import sys
    
    args = sys.argv[1:]
    
    if "--send" in args:
        print("Sending to Discord...")
        if send_discord():
            print("[SUCCESS] Sent!")
    elif "--help" in args:
        print(__doc__)
    elif args and args[0].isdigit():
        print(generate_message(int(args[0])))
    else:
        print(generate_message())
        print("\n" + "="*50)
        print("Commands:")
        print("  python discord_baby_forward_test.py --send   # Send to Discord")
        print("  python discord_baby_forward_test.py 5        # Show top 5")
