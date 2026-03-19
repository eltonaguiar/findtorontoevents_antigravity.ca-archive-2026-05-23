import json

with open('copy_trader_intel/data/qualified_traders.json') as f:
    d = json.load(f)

print(f"Qualified traders: {len(d['traders'])}")
print()
for t in d['traders']:
    label = t.get('label', 'unknown')
    wr = t.get('win_rate', 0) * 100
    pf = t.get('profit_factor', 0)
    pnl = t.get('total_realized_pnl', 0)
    trades = t.get('total_trades', 0)
    edge = t.get('edge_score', 0)
    acct = t.get('account_value', 0)
    coins = t.get('top_coins', [])
    top_coin_str = ', '.join([c[0] for c in coins[:3]]) if coins else 'N/A'
    print(f"  {label:30s} WR:{wr:5.1f}%  PF:{pf:5.1f}  PnL:${pnl:>12,.0f}  Trades:{trades:>5}  Edge:{edge:>3}  Coins:{top_coin_str}")

# Count total picks
with open('copy_trader_intel/data/active_picks.json') as f:
    picks = json.load(f)
print(f"\nTotal active picks: {len(picks)}")

# Show breakdown by direction
longs = sum(1 for p in picks if p.get('direction') == 'LONG')
shorts = sum(1 for p in picks if p.get('direction') == 'SHORT')
print(f"  LONG: {longs} | SHORT: {shorts}")

# Show unique coins
coins = set(p.get('symbol', '') for p in picks)
print(f"  Unique coins: {len(coins)}")

# Top 10 highest-edge picks
picks.sort(key=lambda x: x.get('elite_score', 0), reverse=True)
print(f"\nTop 10 highest-edge picks:")
for p in picks[:10]:
    print(f"  {p['direction']:5s} {p['symbol']:15s} @ {p['entry_price']:<12.4f} Edge:{p['elite_score']}  {p['reason'][:50]}")
