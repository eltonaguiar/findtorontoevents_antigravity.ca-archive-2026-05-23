#!/usr/bin/env python3
"""Break down live performance - write to file for clean output"""
import json, sys, os
from collections import defaultdict
sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', closefd=False, errors='replace')

BASE = r"e:\findtorontoevents_antigravity.ca\alpha_engine\data"
OUT = os.path.join(BASE, "performance_breakdown.txt")

closed = json.load(open(os.path.join(BASE, "closed_picks.json"), encoding='utf-8'))
active = json.load(open(os.path.join(BASE, "active_picks.json"), encoding='utf-8'))

def classify(symbol):
    s = (symbol or '').upper().replace('-','')
    forex_pairs = ['EURUSD','GBPUSD','USDJPY','AUDUSD','NZDUSD','USDCAD','USDCHF','EURJPY','GBPJPY','AUDJPY']
    for f in forex_pairs:
        if f in s or s in f: return 'forex'
    stock_symbols = ['SPY','QQQ','AAPL','MSFT','NVDA','TSLA','AMZN','GOOGL','META','AMD']
    if s in stock_symbols: return 'equity'
    return 'crypto'

lines = []
L = lines.append

# BY ASSET CLASS
by_class = defaultdict(list)
for p in closed:
    by_class[classify(p.get('symbol',''))].append(p)

L("CLOSED PICKS BY ASSET CLASS")
L("=" * 90)
for cls in ['crypto', 'forex', 'equity', 'other']:
    picks = by_class.get(cls, [])
    if not picks: continue
    w = sum(1 for p in picks if (p.get('pnl_pct',0) or 0) > 0)
    l = sum(1 for p in picks if (p.get('pnl_pct',0) or 0) < 0)
    t = w + l
    wr = w/t*100 if t else 0
    tot = sum(p.get('pnl_pct',0) or 0 for p in picks)
    L(f"\n  {cls.upper()}: {len(picks)} picks | {w}W/{l}L = {wr:.1f}% WR | PnL: {tot:+.3f}%")
    
    strats = defaultdict(lambda: {'w':0,'l':0,'pnls':[]})
    for p in picks:
        s = p.get('strategy','?')
        pnl = p.get('pnl_pct',0) or 0
        if pnl > 0: strats[s]['w'] += 1
        elif pnl < 0: strats[s]['l'] += 1
        strats[s]['pnls'].append(pnl)
    ranked = sorted(strats.items(), key=lambda x: sum(x[1]['pnls']), reverse=True)
    for s, d in ranked:
        t2 = d['w']+d['l']
        if t2 == 0: continue
        wr2 = d['w']/t2*100
        tot2 = sum(d['pnls'])
        L(f"    {s[:42]:42s} {d['w']:3d}W/{d['l']:3d}L WR={wr2:5.1f}% PnL={tot2:+.4f}%")

# DIRECTION BY CLASS
L(f"\n\nDIRECTION BY ASSET CLASS")
L("=" * 90)
for cls in ['crypto', 'forex', 'equity']:
    picks = by_class.get(cls, [])
    if not picks: continue
    for dr in ['BUY','SELL']:
        dp = [p for p in picks if (p.get('direction','') or p.get('signal_type','')).upper() in
              ({'BUY':['BUY','LONG'],'SELL':['SELL','SHORT']}[dr])]
        if not dp: continue
        w = sum(1 for p in dp if (p.get('pnl_pct',0) or 0) > 0)
        l = sum(1 for p in dp if (p.get('pnl_pct',0) or 0) < 0)
        t = w+l; wr = w/t*100 if t else 0
        tot = sum(p.get('pnl_pct',0) or 0 for p in dp)
        L(f"  {cls:8s} {dr:5s}: {w:3d}W/{l:3d}L = {wr:5.1f}% WR | PnL={tot:+.4f}%")

# CONFIDENCE BUCKETS
L(f"\n\nPERFORMANCE BY CONFIDENCE")
L("=" * 90)
for lo,hi,label in [(0.8,1.0,"0.80+"),(0.70,0.80,"0.70-0.80"),(0.60,0.70,"0.60-0.70"),(0.0,0.60,"<0.60")]:
    bucket = [p for p in closed if lo <= (p.get('confidence',0) or 0) < hi]
    if not bucket: continue
    w = sum(1 for p in bucket if (p.get('pnl_pct',0) or 0) > 0)
    l = sum(1 for p in bucket if (p.get('pnl_pct',0) or 0) < 0)
    t = w+l; wr = w/t*100 if t else 0
    tot = sum(p.get('pnl_pct',0) or 0 for p in bucket)
    L(f"  Conf {label:10s}: {w:3d}W/{l:3d}L = {wr:5.1f}% | PnL={tot:+.4f}%")

# WHAT WORKS
L(f"\n\nWHAT ACTUALLY WORKS (PnL > 0 AND 5+ trades)")
L("=" * 90)
all_strats = defaultdict(lambda: {'w':0,'l':0,'pnls':[],'cls':set()})
for p in closed:
    s = p.get('strategy','?')
    pnl = p.get('pnl_pct',0) or 0
    if pnl > 0: all_strats[s]['w'] += 1
    elif pnl < 0: all_strats[s]['l'] += 1
    all_strats[s]['pnls'].append(pnl)
    all_strats[s]['cls'].add(classify(p.get('symbol','')))

winners = []
for s, d in all_strats.items():
    t = d['w']+d['l']
    if t < 5: continue
    tot = sum(d['pnls'])
    if tot <= 0: continue
    wr = d['w']/t*100
    winners.append({'strategy': s, 'w': d['w'], 'l': d['l'], 'wr': wr, 'pnl': tot, 'cls': list(d['cls'])})

winners.sort(key=lambda x: x['pnl'], reverse=True)
for w in winners:
    L(f"  {w['strategy'][:45]:45s} {w['w']:3d}W/{w['l']:3d}L WR={w['wr']:5.1f}% PnL={w['pnl']:+.4f}% {w['cls']}")

# ACTIVE MATCHING WINNERS
L(f"\n\nACTIVE PICKS FROM WINNING STRATEGIES")
L("=" * 90)
winning_names = set(w['strategy'] for w in winners)
L(f"Winning strategies: {winning_names}")
L(f"Total active: {len(active)}")
matching = [p for p in active if p.get('strategy','') in winning_names]
L(f"Matching: {len(matching)}")
for p in matching:
    score = p.get('elite_score', p.get('score', 0)) or 0
    conf = p.get('confidence', 0) or 0
    L(f"  {p.get('symbol','?'):15s} {(p.get('direction','') or p.get('signal_type','')):6s} "
      f"score={score:5.1f} conf={conf:.2f} strat={p.get('strategy','')[:35]}")

# ALL ACTIVE for reference
L(f"\n\nALL ACTIVE PICKS")
L("=" * 90)
for p in sorted(active, key=lambda x: x.get('elite_score', x.get('score', 0)) or 0, reverse=True):
    score = p.get('elite_score', p.get('score', 0)) or 0
    conf = p.get('confidence', 0) or 0
    strat = p.get('strategy', '')
    is_winner = "WINNER" if strat in winning_names else ""
    L(f"  {p.get('symbol','?'):15s} {(p.get('direction','') or p.get('signal_type','')):6s} "
      f"score={score:5.1f} conf={conf:.2f} strat={strat[:30]:30s} {is_winner}")

report = "\n".join(lines)
with open(OUT, 'w', encoding='utf-8') as f:
    f.write(report)
print(f"Written to {OUT}")

# Also save winning criteria
criteria = {
    'winners': winners,
    'winning_strategy_names': list(winning_names),
    'active_matches': [{
        'symbol': p.get('symbol'), 'direction': p.get('direction', p.get('signal_type','')),
        'strategy': p.get('strategy'), 'confidence': p.get('confidence',0),
        'elite_score': p.get('elite_score', p.get('score',0)),
        'entry_price': p.get('entry_price'), 'take_profit': p.get('take_profit'),
        'stop_loss': p.get('stop_loss'), 'reason': p.get('reason',''),
    } for p in matching],
}
with open(os.path.join(BASE, 'winning_criteria.json'), 'w') as f:
    json.dump(criteria, f, indent=2, default=str)
print("Saved winning_criteria.json")
