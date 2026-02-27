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


def load_tiered_data() -> Dict:
    """Load latest tiered backtest results"""
    files = sorted(TIERED_DIR.glob("tiered_backtest_results_*.json"))
    if not files:
        return {}
    try:
        with open(files[-1], 'r') as f:
            return json.load(f)
    except:
        return {}


def get_top_strategies(limit: int = 3) -> List[Dict]:
    """Get top strategies from forward test DB"""
    if not DB_PATH.exists():
        return []
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT strategy_name, agent_id, status, forward_sharpe, forward_win_rate,
               forward_max_dd, forward_pnl_pct, forward_trades_count, forward_days,
               backtest_sharpe, paper_started_at
        FROM strategies
        WHERE forward_sharpe IS NOT NULL OR forward_pnl_pct != 0
        ORDER BY forward_sharpe DESC NULLS LAST
        LIMIT ?
    ''', (limit,))
    
    results = []
    for row in cursor.fetchall():
        results.append({
            'name': row[0],
            'agent': row[1],
            'status': row[2],
            'f_sharpe': row[3] or 0,
            'f_wr': row[4] or 0,
            'f_dd': row[5] or 0,
            'f_pnl': row[6] or 0,
            'f_trades': row[7] or 0,
            'f_days': row[8] or 0,
            'b_sharpe': row[9] or 0,
            'started': row[10]
        })
    
    conn.close()
    return results


def get_trades(strategy_name: str) -> List[Dict]:
    """Get trades for a strategy"""
    if not DB_PATH.exists():
        return []
    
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


def get_backtest_meta(strategy_name: str, tiered_data: Dict) -> Dict:
    """Get backtest metadata"""
    # Check tier1 passed
    for r in tiered_data.get('tier1_passed', []):
        if r.get('strategy_name') == strategy_name:
            return {
                'tier': 'T1✓',
                'pair': r.get('best_pair', 'N/A'),
                'tfs': ['1h'],
                'symbols': ['BTC', 'ETH', 'SOL']
            }
    
    # Check tier2
    for r in tiered_data.get('tier2_passed', []):
        if r.get('strategy_name') == strategy_name:
            return {
                'tier': 'T2✓✓',
                'pair': r.get('best_pair', 'N/A'),
                'tfs': ['1h', '4h', '1d'],
                'symbols': ['BTC', 'ETH', 'SOL']
            }
    
    for r in tiered_data.get('tier2_partial', []):
        if r.get('strategy_name') == strategy_name:
            return {
                'tier': 'T2~',
                'pair': r.get('best_pair', 'N/A'),
                'tfs': r.get('passed_timeframes', []),
                'symbols': ['BTC', 'ETH', 'SOL']
            }
    
    return {'tier': '?', 'pair': '?', 'tfs': [], 'symbols': []}


def generate_message(top_n: int = 3) -> str:
    """Generate Discord message"""
    now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    strategies = get_top_strategies(top_n)
    tiered_data = load_tiered_data()
    
    if not strategies:
        return f"""🍼 **Baby Strat Forward Test Report**
*{now}*

⏳ No forward test data available yet.
Paper trading in progress... Check back soon!

**Strategies in pipeline:** Check `incubator/forward_test.db`
"""
    
    msg = f"""🍼 **Baby Strat Forward Test — Top {len(strategies)} Performers**
*{now}* | `!fc-baby {top_n}`

🟢=Graduated 🟡=Paper Trading 🔴=Failed
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
    
    for i, s in enumerate(strategies, 1):
        emoji = {'graduated': '🟢', 'live': '🟢', 'paper_trading': '🟡', 'failed': '🔴'}.get(s['status'], '⚪')
        meta = get_backtest_meta(s['name'], tiered_data)
        trades = get_trades(s['name'])
        
        # Calculate stats
        closed = [t for t in trades if t['exit']]
        open_picks = [t for t in trades if not t['exit']]
        realized = sum(t['pnl'] for t in closed) if closed else 0
        
        # Sharpe decay
        decay = 0
        if s['b_sharpe'] > 0:
            decay = ((s['f_sharpe'] - s['b_sharpe']) / s['b_sharpe']) * 100
        
        msg += f"""**{i}. {emoji} {s['name'][:32]}**
```yaml
Performance (Forward):
  Sharpe: {s['f_sharpe']:.2f} (BT: {s['b_sharpe']:.2f}, Decay: {decay:+.0f}%)
  Win Rate: {s['f_wr']:.0%} | Max DD: {s['f_dd']:.1%}
  P&L: {s['f_pnl']:+.2f}% | Days: {s['f_days']}

Picks: {len(trades)} total ({len(closed)} closed, {len(open_picks)} open)
Realized P/L: {realized:+.2f}% | Unrealized: 0.00%

Backtest Meta:
  Tier: {meta['tier']} | Best: {meta['pair']}
  Timeframes: {', '.join(meta['tfs']) or 'N/A'}
  Symbols: {', '.join(meta['symbols'])}
```
"""
        
        # Recent picks table
        if trades:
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
    
    msg += """━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
**📊 Summary:**
• Forward testing validates backtest performance in live markets
• Only ~22% of strategies typically pass forward validation
• Graduation requires: 30+ days, 20+ trades, Sharpe ≥ 0.8, +P&L

**🔗 Links:**
• DB: `incubator/forward_test.db`
• Reports: `battleground/data/forward_test/`
• Code: <https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/discord_baby_forward_test.py>

*⚠️ Paper trading only — Not financial advice*
"""
    
    return msg


def send_discord(webhook_url: str = None, msg: str = None) -> bool:
    """Send to Discord webhook"""
    webhook_url = webhook_url or os.getenv('DISCORD_BABY_WEBHOOK') or os.getenv('DISCORD_WEBHOOK_URL')
    
    if not msg:
        msg = generate_message()
    
    if not webhook_url:
        print("❌ No webhook URL. Set DISCORD_BABY_WEBHOOK")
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
    loading = await ctx.send("🍼 Loading Baby Strat data...")
    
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
            print("✅ Sent!")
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
