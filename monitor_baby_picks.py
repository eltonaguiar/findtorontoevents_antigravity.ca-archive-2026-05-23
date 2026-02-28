#!/usr/bin/env python3
"""
Baby Picks Monitor - Hourly automated tracking
Monitors all baby bundle picks and creates new strategies if performance drops
"""
import sqlite3
import json
import requests
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("battleground/data/bundle_babies.db")

def get_prices(symbols):
    """Fetch current prices from Binance"""
    prices = {}
    for sym in symbols:
        try:
            url = f"https://api.binance.com/api/v3/ticker/price?symbol={sym}"
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                prices[sym] = float(r.json()['price'])
        except:
            pass
    return prices

def check_performance():
    """Check if we need new strategies based on performance"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Get closed trades performance
    cursor.execute("SELECT COUNT(*), SUM(realized_pnl_pct) FROM bundle_trades WHERE status = 'CLOSED'")
    closed_count, total_realized = cursor.fetchone()
    total_realized = total_realized or 0
    
    # Get open trades
    cursor.execute("SELECT COUNT(*), AVG(unrealized_pnl_pct) FROM bundle_trades WHERE status = 'OPEN'")
    open_count, avg_unrealized = cursor.fetchone()
    open_count = open_count or 0
    avg_unrealized = avg_unrealized or 0
    
    # Check top bundle performance
    cursor.execute("""SELECT bundle_id, forward_trades, forward_realized_pnl, forward_status 
                      FROM bundle_babies ORDER BY forward_realized_pnl DESC LIMIT 1""")
    top_bundle = cursor.fetchone()
    
    conn.close()
    
    # Decision logic
    need_new_strategies = False
    reasons = []
    
    if total_realized < -10:
        need_new_strategies = True
        reasons.append(f"Total realized loss: {total_realized:.2f}%")
    
    if open_count > 5 and avg_unrealized < -3:
        need_new_strategies = True  
        reasons.append(f"Open trades underwater: {avg_unrealized:.2f}%")
        
    if top_bundle and top_bundle[1] >= 20 and top_bundle[2] < 0:
        need_new_strategies = True
        reasons.append(f"Top bundle negative after 20+ trades")
    
    return {
        'need_new': need_new_strategies,
        'reasons': reasons,
        'stats': {
            'closed_trades': closed_count,
            'total_realized_pnl': total_realized,
            'open_trades': open_count,
            'avg_unrealized': avg_unrealized,
            'top_bundle': top_bundle[0] if top_bundle else None,
            'top_bundle_pnl': top_bundle[2] if top_bundle else 0
        }
    }

def generate_report():
    """Generate hourly status report"""
    result = check_performance()
    stats = result['stats']
    
    print("="*70)
    print("[BABY BUNDLE MONITOR] Hourly Report")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} EST")
    print("="*70)
    print(f"\n[STATS]")
    print(f"  Closed Trades: {stats['closed_trades']} | Total PnL: {stats['total_realized_pnl']:+.2f}%")
    print(f"  Open Trades: {stats['open_trades']} | Avg Unrealized: {stats['avg_unrealized']:+.2f}%")
    print(f"  Top Bundle: {stats['top_bundle']}")
    print(f"  Top Bundle PnL: {stats['top_bundle_pnl']:+.2f}%")
    
    if result['need_new']:
        print(f"\n[!] ACTION NEEDED:")
        for r in result['reasons']:
            print(f"    - {r}")
        print(f"\n[RECOMMENDATION] Create new baby bundle with different strategy mix")
    else:
        print(f"\n[OK] Performance acceptable. Continue monitoring.")
    
    print("="*70)
    return result

if __name__ == "__main__":
    generate_report()
