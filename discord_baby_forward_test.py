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

# Paths — use absolute paths so bot can import from any CWD
REPO_ROOT = Path(__file__).resolve().parent
DB_PATH = REPO_ROOT / "incubator" / "forward_test.db"
TIERED_DIR = REPO_ROOT / "battleground" / "data"
TIERED_RESULTS = REPO_ROOT / "incubator" / "backtest_results" / "tiered_test_results.json"
BATTLEGROUND_DASHBOARD = REPO_ROOT / "battleground" / "data" / "baby_strats_dashboard.json"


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
    # Try canonical location first
    if TIERED_RESULTS.exists():
        try:
            with open(TIERED_RESULTS, 'r') as f:
                return json.load(f)
        except:
            pass

    # Fallback to battleground directory
    for pattern in ["tiered_results_*.json", "tiered_backtest_results_*.json",
                     "tiered_test_results*.json"]:
        files = sorted(TIERED_DIR.glob(pattern))
        if files:
            try:
                with open(files[-1], 'r') as f:
                    return json.load(f)
            except:
                continue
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
    """Get top strategies from tiered results"""
    tiered_data = load_tiered_results()
    if not tiered_data:
        return []

    details = tiered_data.get('details', {})
    tier2_full = set(tiered_data.get('tier2_full', []))
    tier2_partial = set(tiered_data.get('tier2_partial', []))
    tier1_pass = set(tiered_data.get('tier1_pass', []))

    strategies = []

    # Fully robust first, then partial, then tier1-only
    for name in list(tier2_full) + [n for n in tier2_partial if n not in tier2_full]:
        info = details.get(name, {})
        t1 = info.get('tier1', {})
        best = t1.get('best', {})

        tier = 'tier2_fully_robust' if name in tier2_full else 'tier2_partial'

        strategies.append({
            'name': name,
            'agent_id': 'claude_opus_batch',
            'tier': tier,
            'best_pair': t1.get('best_pair', 'N/A'),
            'backtest_sharpe': t1.get('best_sharpe', best.get('sharpe', 0)),
            'backtest_win_rate': best.get('win_rate', 0) * 100 if best.get('win_rate', 0) <= 1 else best.get('win_rate', 0),
            'backtest_max_dd': best.get('max_dd', 0),
            'status': 'paper_trading'
        })

    # Also get forward scanner data if available
    fwd_data = get_forward_scanner_summaries()
    for s in strategies:
        fwd = fwd_data.get(s['name'], {})
        if fwd:
            s['forward_signals'] = fwd.get('total_signals', 0)
            s['forward_closed'] = fwd.get('total_closed', 0)
            s['forward_pnl'] = fwd.get('total_pnl_pct', 0)
            s['forward_wr'] = fwd.get('win_rate', 0)
            s['forward_sharpe'] = fwd.get('sharpe', 0)

    # Sort: fully robust first, then by backtest sharpe
    strategies.sort(key=lambda x: (0 if x['tier'] == 'tier2_fully_robust' else 1,
                                    -x['backtest_sharpe']))
    return strategies[:limit]


def get_forward_scanner_summaries() -> Dict[str, Dict]:
    """Get forward signal scanner summaries from forward_test.db"""
    if not DB_PATH.exists():
        return {}
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='forward_summary'")
        if not cursor.fetchone():
            conn.close()
            return {}
        cursor.execute("SELECT * FROM forward_summary")
        rows = {r['strategy_name']: dict(r) for r in cursor.fetchall()}
        conn.close()
        return rows
    except:
        return {}


def get_forward_trades(strategy_name: str) -> List[Dict]:
    """Get forward test trades from database (checks both tables)"""
    if not DB_PATH.exists():
        return []

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        trades = []

        # Try forward_signals table first (from forward_signal_scanner.py)
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='forward_signals'")
        if cursor.fetchone():
            cursor.execute('''
                SELECT entry_time, exit_time, direction, entry_price, exit_price, pnl_pct
                FROM forward_signals
                WHERE strategy_name = ?
                ORDER BY entry_time DESC
                LIMIT 5
            ''', (strategy_name,))
            for row in cursor.fetchall():
                trades.append({
                    'entry': row[0], 'exit': row[1], 'dir': row[2],
                    'entry_p': row[3], 'exit_p': row[4], 'pnl': row[5]
                })

        # Also try forward_trades table (from forward_test_tracker.py)
        if not trades:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='forward_trades'")
            if cursor.fetchone():
                cursor.execute('''
                    SELECT entry_time, exit_time, direction, entry_price, exit_price, pnl_pct
                    FROM forward_trades
                    WHERE strategy_name = ?
                    ORDER BY entry_time DESC
                    LIMIT 5
                ''', (strategy_name,))
                for row in cursor.fetchall():
                    trades.append({
                        'entry': row[0], 'exit': row[1], 'dir': row[2],
                        'entry_p': row[3], 'exit_p': row[4], 'pnl': row[5]
                    })

        conn.close()
        return trades
    except:
        return []


def get_forward_metrics(strategy_name: str) -> Dict:
    """Get forward test metrics from forward_summary table."""
    if not DB_PATH.exists():
        return {}

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # Try forward_summary table (from forward_signal_scanner.py)
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='forward_summary'")
        if cursor.fetchone():
            cursor.execute('SELECT * FROM forward_summary WHERE strategy_name = ?', (strategy_name,))
            row = cursor.fetchone()
            conn.close()
            if row:
                row = dict(row)
                total = row.get('wins', 0) + row.get('losses', 0)
                return {
                    'sharpe': row.get('sharpe', 0) or 0,
                    'win_rate': row.get('win_rate', 0) or 0,
                    'max_dd': row.get('max_drawdown_pct', 0) or 0,
                    'pnl': row.get('total_pnl_pct', 0) or 0,
                    'trades': total,
                    'days': 0,
                    'status': 'paper_trading'
                }

        conn.close()
    except Exception:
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
