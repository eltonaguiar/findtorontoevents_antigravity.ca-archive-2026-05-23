import json

path = 'e:/findtorontoevents_antigravity.ca/copy_trader_intel/data/active_picks.json'
with open(path, 'r', encoding='utf-8') as f:
    picks = json.load(f)

for p in picks:
    if 'OlivierDanvel' in str(p):
        print(f"{p.get('symbol')} | strategy={p.get('strategy')} | elite_score={p.get('elite_score')} | conf={p.get('confidence')} | pnl={p.get('pnl_pct')}")
