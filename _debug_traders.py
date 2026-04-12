import json
d = json.load(open('copy_trader_intel/data/copytrader_database.json'))
crypto_traders = d.get('crypto_traders', [])
print('Total crypto traders:', len(crypto_traders))
for t in sorted(crypto_traders, key=lambda x: -float(x.get('win_rate',0) or 0))[:8]:
    acct = float(t.get('account_value_usd', 0) or 0)
    pnl = float(t.get('total_realized_pnl', 0) or 0)
    roi = pnl/acct if acct > 1000 else 0
    wr_raw = float(t.get('win_rate',0) or 0)
    wr = wr_raw/100 if wr_raw > 1 else wr_raw
    dd_raw = float(t.get('max_drawdown_pct', 50) or 50)
    dd = dd_raw/100
    name = t.get('name', '?')
    trades = t.get('total_trades', 0)
    coins = [c for c in t.get('coins_traded', []) if isinstance(c, str) and c.isalpha() and len(c) <= 10]
    print(f"  {name}: roi={roi:.3f}, wr={wr:.2f}, dd={dd:.4f}, trades={trades}, clean_coins={coins}")
