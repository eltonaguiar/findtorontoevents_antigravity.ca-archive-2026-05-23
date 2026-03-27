#!/usr/bin/env python3
"""CSV audit script for findtorontoevents.ca dashboard quality check."""
import csv
from collections import defaultdict

CLOSED = r'C:\Users\zerou\Downloads\antigravity_closed_picks_2026-03-27 (1).csv'
ACTIVE = r'C:\Users\zerou\Downloads\antigravity_active_picks_2026-03-27.csv'

with open(CLOSED, encoding='utf-8-sig') as f:
    closed = list(csv.DictReader(f))
with open(ACTIVE, encoding='utf-8-sig') as f:
    active = list(csv.DictReader(f))

def flt(v):
    try: return float(v or 0)
    except: return 0.0

def wr(w, l):
    return round(w/(w+l)*100, 1) if (w+l) > 0 else 0.0

# ===== SCORE DECILE vs WIN RATE =====
print("=== Score Decile vs WR (should INCREASE — anti-pattern = broken scoring) ===")
buckets = defaultdict(lambda: dict(w=0, l=0))
for r in closed:
    try: sc = int(flt(r.get('Score', 0)))
    except: sc = 0
    p = flt(r.get('PnL%', 0))
    b = (sc // 10) * 10
    if p > 0:   buckets[b]['w'] += 1
    elif p < 0: buckets[b]['l'] += 1

for bstart in range(0, 100, 10):
    s = buckets[bstart]
    t = s['w'] + s['l']
    w_rate = wr(s['w'], s['l'])
    bar_fill = '#' * (t // 10)
    print(f"  Score {bstart:3}-{bstart+9}: WR={w_rate:5.1f}%  n={t:4}  {bar_fill}")

# ===== ACTIVE: Score vs current PnL direction =====
print()
print("=== ACTIVE: Score vs PnL direction correlation ===")
abuckets = defaultdict(lambda: dict(pos=0, neg=0, zero=0))
for r in active:
    try: sc = int(flt(r.get('Score', 0)))
    except: sc = 0
    p = flt(r.get('PnL%', 0))
    b = (sc // 20) * 20
    if p > 0: abuckets[b]['pos'] += 1
    elif p < 0: abuckets[b]['neg'] += 1
    else: abuckets[b]['zero'] += 1

for bstart in [0, 20, 40, 60, 80]:
    s = abuckets[bstart]
    t = s['pos'] + s['neg'] + s['zero']
    if t == 0: continue
    print(f"  Score {bstart:3}-{bstart+19}: pos={s['pos']} neg={s['neg']} zero={s['zero']} n={t}")

# ===== PnL PLAUSIBILITY =====
print()
print("=== PnL Plausibility Checks (closed) ===")

big_wins = [(r['Symbol'], r['System'], r['PnL%'], r['Entry Price']) for r in closed if flt(r.get('PnL%')) > 50]
print(f"PnL > 50% (likely phantom/corrupt): {len(big_wins)}")
for sym, sys, pnl, ep in big_wins[:8]:
    print(f"  {sym:<15} {sys:<25} PnL={pnl}%  entry={ep}")

big_losses = [(r['Symbol'], r['System'], r['PnL%']) for r in closed if flt(r.get('PnL%')) < -30]
print(f"\nPnL < -30% (possible bad data): {len(big_losses)}")
for sym, sys, pnl in big_losses[:8]:
    print(f"  {sym:<15} {sys:<25} PnL={pnl}%")

# ===== EXIT REASON DISTRIBUTION =====
print()
print("=== Exit Reason distribution (closed) ===")
er_ct = defaultdict(int)
for r in closed:
    er_ct[r.get('Exit Reason') or '(empty)'] += 1
for k, v in sorted(er_ct.items(), key=lambda x: -x[1])[:15]:
    pct = round(v/len(closed)*100, 1)
    print(f"  {repr(k):<40} {v:5} ({pct}%)")

# ===== ACTIVE: Live Price gaps =====
print()
print("=== ACTIVE: Missing Live Price (13 picks — which systems?) ===")
no_price = [r for r in active if not r.get('Live Price','').strip()]
lp_sys = defaultdict(int)
for r in no_price:
    lp_sys[r.get('System', 'UNKNOWN')] += 1
for sys, cnt in sorted(lp_sys.items(), key=lambda x: -x[1]):
    print(f"  {sys}: {cnt}")

# ===== ACTIVE: TP/SL missing =====
print()
print("=== ACTIVE: Missing TP or SL ===")
no_tp = [r for r in active if not r.get('TP','').strip()]
no_sl = [r for r in active if not r.get('SL','').strip()]
print(f"  No TP: {len(no_tp)}")
print(f"  No SL: {len(no_sl)}")
if no_tp:
    for r in no_tp[:5]:
        print(f"    {r['Symbol']:15} {r['System']:25} entry={r['Entry Price']}")

# ===== ACTIVE: Extreme PnL checks (>20% up or >15% down while still ACTIVE) =====
print()
print("=== ACTIVE: Extreme unrealized PnL (should have triggered TP/SL) ===")
extreme = [(r['Symbol'], r['System'], flt(r.get('PnL%')), r.get('TP'), r.get('SL'), r.get('Age (hours)'))
           for r in active if abs(flt(r.get('PnL%', 0))) > 12]
if extreme:
    for sym, sys, p, tp, sl, age in sorted(extreme, key=lambda x: abs(x[2]), reverse=True)[:10]:
        print(f"  {sym:<15} {sys:<25} PnL={p:+6.1f}%  TP={tp}  SL={sl}  age={age}h")
else:
    print("  None found (good!)")

# ===== ENTRY PRICE SANITY (known symbol ceilings) =====
print()
print("=== Entry Price Sanity (suspicious prices) ===")
CEILINGS = {'DOGE': 10, 'SHIB': 1, 'PEPE': 1, 'FLOKI': 1, 'BONK': 0.1,
            'SOL': 5000, 'DOT': 5000, 'XRP': 100, 'ADA': 100, 'LINK': 2000}
bad_prices = []
for r in closed + active:
    sym = r.get('Symbol', '').upper().replace('-USD','').replace('USDT','')
    ep = flt(r.get('Entry Price', 0))
    for token, ceil in CEILINGS.items():
        if token in sym and ep > ceil:
            bad_prices.append((r.get('Symbol'), r.get('System'), ep, ceil))
            break
print(f"Suspicious entry prices: {len(bad_prices)}")
for sym, sys, ep, ceil in bad_prices[:10]:
    print(f"  {sym:<15} {sys:<25} entry={ep}  ceiling={ceil}")

# ===== DIRECTION DISTRIBUTION =====
print()
print("=== Direction Distribution ===")
for label, data in [('CLOSED', closed), ('ACTIVE', active)]:
    dirs = defaultdict(int)
    for r in data: dirs[r.get('Direction','?')] += 1
    print(f"  {label}: " + "  ".join(f"{k}={v}" for k,v in sorted(dirs.items())))

# ===== ACTIVE: Confidence field =====
print()
print("=== ACTIVE: Confidence distribution ===")
confs = [flt(r.get('Confidence',0)) for r in active if r.get('Confidence','').strip()]
if confs:
    print(f"  Count with confidence: {len(confs)}/{len(active)}")
    print(f"  Mean: {round(sum(confs)/len(confs),3)}")
    print(f"  Zero confidence: {sum(1 for c in confs if c==0)}")
    buckets_c = defaultdict(int)
    for c in confs:
        b = int(c*10)/10
        buckets_c[b] += 1
    for b in sorted(buckets_c.keys()):
        print(f"  Conf {b:.1f}-{b+0.1:.1f}: {buckets_c[b]}")

# ===== ACTIVE: Forward Validated check =====
print()
print("=== ACTIVE: Forward Validated distribution ===")
fv = defaultdict(int)
for r in active: fv[r.get('Forward Validated','') or '(empty)'] += 1
for k,v in sorted(fv.items(), key=lambda x:-x[1]):
    print(f"  {repr(k):<15} {v} ({round(v/len(active)*100,1)}%)")

# ===== baby_strats_forward deep dive (41.5% WR, biggest system) =====
print()
print("=== baby_strats_forward PnL distribution (687 picks, 41.5% WR) ===")
bs = [r for r in closed if r.get('System')=='baby_strats_forward']
wins = sum(1 for r in bs if flt(r.get('PnL%'))>0)
losses = sum(1 for r in bs if flt(r.get('PnL%'))<0)
zeros = sum(1 for r in bs if flt(r.get('PnL%'))==0)
avg_win = round(sum(flt(r.get('PnL%')) for r in bs if flt(r.get('PnL%'))>0)/wins, 2) if wins>0 else 0
avg_loss = round(sum(flt(r.get('PnL%')) for r in bs if flt(r.get('PnL%'))<0)/losses, 2) if losses>0 else 0
print(f"  W={wins} L={losses} Z={zeros}  AvgWin={avg_win}%  AvgLoss={avg_loss}%")
print(f"  WR={wr(wins,losses)}%  Expectancy={round(wr(wins,losses)/100*avg_win - (1-wr(wins,losses)/100)*abs(avg_loss),2)}%")

# ===== Timeframe distribution =====
print()
print("=== Timeframe distribution (active) ===")
tf = defaultdict(int)
for r in active: tf[r.get('Timeframe','?')] += 1
for k,v in sorted(tf.items(), key=lambda x:-x[1]):
    print(f"  {k}: {v}")

print()
print("=== Timeframe distribution (closed) ===")
tf2 = defaultdict(int)
for r in closed: tf2[r.get('Timeframe','?')] += 1
for k,v in sorted(tf2.items(), key=lambda x:-x[1]):
    print(f"  {k}: {v}")

print()
print("DONE.")
