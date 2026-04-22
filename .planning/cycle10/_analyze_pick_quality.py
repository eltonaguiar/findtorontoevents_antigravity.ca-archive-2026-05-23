"""One-off read-only analysis for 2026-04-20 and 2026-04-21 pick quality.
Uses entry_date / timestamp (NOT created_at) to determine pick entry day.
"""
import json, re
from collections import Counter, defaultdict

REPO = 'e:/findtorontoevents_antigravity.ca'

def load(p):
    with open(p,'r',encoding='utf-8') as f:
        return json.load(f)

active = load(f'{REPO}/alpha_engine/data/active_picks.json')
closed = load(f'{REPO}/alpha_engine/data/closed_picks.json')

TARGET = ('2026-04-20', '2026-04-21')

def pick_date(p):
    # Strictly use entry_date or timestamp (NOT created_at, which is append time)
    return p.get('entry_date') or (p.get('timestamp') or '')[:10]

FX_PAIRS = re.compile(r'^(USD|EUR|GBP|JPY|AUD|NZD|CAD|CHF|SEK|NOK|MXN)(USD|EUR|GBP|JPY|AUD|NZD|CAD|CHF|SEK|NOK|MXN)=?X?$')
CRYPTO_USD = re.compile(r'^[A-Z0-9]{2,10}USDT?$')
COMMODITY = {'GC=F','SI=F','CL=F','NG=F','HG=F','ZC=F','ZS=F','ZW=F','KC=F','CC=F','SB=F','PL=F','PA=F','HO=F','RB=F','BZ=F','CT=F','LE=F','HE=F','GF=F'}

def asset_class(p):
    cat = (p.get('category') or '').lower()
    if cat in ('crypto','equity','forex','commodity','futures','stocks'):
        return 'EQUITY' if cat=='stocks' else cat.upper()
    sym = (p.get('symbol') or '').upper()
    if sym in COMMODITY: return 'COMMODITY'
    if sym.endswith('=F'): return 'FUTURES'
    if sym.endswith('=X') or FX_PAIRS.match(sym): return 'FOREX'
    if CRYPTO_USD.match(sym) or sym.endswith('-USD'): return 'CRYPTO'
    if re.match(r'^[A-Z]{1,5}$', sym): return 'EQUITY'
    return 'UNKNOWN'

def direction(p):
    d = (p.get('direction') or p.get('signal_type') or '').upper()
    if d in ('LONG','BUY'): return 'LONG'
    if d in ('SHORT','SELL'): return 'SHORT'
    return 'UNK'

all_picks = []
for p in active: p['_origin']='active'; all_picks.append(p)
for p in closed: p['_origin']='closed'; all_picks.append(p)
for p in all_picks:
    p['_ac'] = asset_class(p)
    p['_dir'] = direction(p)

target_picks = [p for p in all_picks if pick_date(p) in TARGET]

def is_hc(p):
    conf = p.get('confidence')
    eg = (p.get('elite_grade') or '').upper()
    tier = (p.get('kelly_tier') or '').upper()
    if conf is not None and conf >= 0.85: return True
    if eg == 'A': return True
    if tier == 'HIGH': return True
    return False

def unreal(p):
    # NB: in active_picks.json, `pnl_pct` is in PERCENT units (e.g. 3.35 = 3.35%);
    # `unrealized_pnl_pct` is a fraction (0.0335). We return the FRACTION.
    u = p.get('unrealized_pnl_pct')
    if u is not None: return u
    cp = p.get('current_price'); ep = p.get('entry_price')
    if cp and ep:
        if p['_dir']=='LONG': return (cp-ep)/ep
        elif p['_dir']=='SHORT': return (ep-cp)/ep
    return None

def resolved_pnl_fraction(p):
    """Return pnl as fraction. closed picks: pnl_pct already a fraction.
       active/open picks: prefer unrealized_pnl_pct (fraction); pnl_pct in active is PERCENT.
    """
    if p['_origin']=='closed' and p.get('pnl_pct') is not None:
        return p['pnl_pct']
    return unreal(p)

def realized_stats(picks, label):
    closed_pl = [p for p in picks if p['_origin']=='closed' and p.get('pnl_pct') is not None]
    if not closed_pl:
        print(f'{label}: no closed picks'); return
    wins = [p for p in closed_pl if p['pnl_pct']>0]
    losses = [p for p in closed_pl if p['pnl_pct']<=0]
    gp = sum(p['pnl_pct'] for p in wins)
    gl = abs(sum(p['pnl_pct'] for p in losses))
    pf = gp/gl if gl>0 else float('inf')
    total_pnl = sum(p['pnl_pct'] for p in closed_pl)
    wr = len(wins)/len(closed_pl)*100
    print(f'{label}: n={len(closed_pl)}  WR={wr:.1f}%  total_pnl={total_pnl*100:+.2f}%  gp={gp*100:+.2f}%  gl={-gl*100:+.2f}%  PF={pf:.2f}')

print('================================================================')
print(' PICK QUALITY ANALYSIS: 2026-04-20 + 2026-04-21')
print('  (pick entry = entry_date or timestamp, not append-time)')
print('================================================================')

# Q1 totals
print(f'\n[Q1] TOTAL picks entered on 04-20 + 04-21: {len(target_picks)}')
print(f'      origin: active={sum(1 for p in target_picks if p["_origin"]=="active")}  closed={sum(1 for p in target_picks if p["_origin"]=="closed")}')

for day in TARGET:
    dp = [p for p in target_picks if pick_date(p)==day]
    ac = Counter(p['_ac'] for p in dp)
    dirs = Counter(p['_dir'] for p in dp)
    src = Counter(p.get('source_system') or p.get('strategy','?') for p in dp)
    print(f'\n  {day}: n={len(dp)}  AC={dict(ac)}  dir={dict(dirs)}')
    print(f'    top source_system:')
    for k,v in src.most_common(8): print(f'      {k}: {v}')

# Q2 HC
hc_picks = [p for p in target_picks if is_hc(p)]
print(f'\n[Q2] HIGH-CONVICTION (conf>=0.85 OR elite_grade=A OR kelly_tier=HIGH): n={len(hc_picks)}')
print(f'      closed={sum(1 for p in hc_picks if p["_origin"]=="closed")}  open={sum(1 for p in hc_picks if p["_origin"]=="active")}')
print(f'      AC:  {dict(Counter(p["_ac"] for p in hc_picks))}')
print(f'      dir: {dict(Counter(p["_dir"] for p in hc_picks))}')
print(f'      sources:')
for k,v in Counter(p.get('source_system') or p.get('strategy','?') for p in hc_picks).most_common(10):
    print(f'        {k}: {v}')
print(f'      all HC picks:')
for p in hc_picks:
    u_or_r = resolved_pnl_fraction(p)
    u_str = f"{u_or_r*100:+.2f}%" if u_or_r is not None else "unresolved"
    print(f'        {p.get("symbol","?"):14} {p["_dir"]:5} {p["_ac"]:9} conf={p.get("confidence"):.2f} grade={p.get("elite_grade","?"):2} {(p.get("source_system") or p.get("strategy",""))[:32]:32} {p.get("status",""):8} pnl={u_str}  [{pick_date(p)}]')

# Q3 PnL
print('\n[Q3a] REALIZED stats (closed picks entered on 04-20/04-21)')
realized_stats(target_picks, '  ALL ACs')
for ac in ['CRYPTO','EQUITY','FOREX','FUTURES','COMMODITY']:
    realized_stats([p for p in target_picks if p['_ac']==ac], f'  {ac:10}')

# Q3b open classification
open_picks = [p for p in target_picks if p['_origin']=='active' or p.get('status') in ('OPEN','ACTIVE')]
print(f'\n[Q3b] STILL-OPEN: n={len(open_picks)}')
classified = Counter()
for p in open_picks:
    u = unreal(p)
    if u is None:
        classified['unresolved'] += 1; continue
    tp = p.get('take_profit'); sl = p.get('stop_loss'); cp = p.get('current_price')
    hit = None
    if cp and tp and sl:
        if p['_dir']=='LONG':
            if cp >= tp: hit='profit_taken'
            elif cp <= sl: hit='stopped_out'
        else:
            if cp <= tp: hit='profit_taken'
            elif cp >= sl: hit='stopped_out'
    if hit: classified[hit] += 1
    elif u >= 0: classified['on_track_pos'] += 1
    else: classified['on_track_neg'] += 1
print('  classification:', dict(classified))
uv = [unreal(p) for p in open_picks]; uv=[u for u in uv if u is not None]
if uv:
    pos=[u for u in uv if u>0]; neg=[u for u in uv if u<=0]
    print(f'  unrealized: n={len(uv)} pos={len(pos)} neg={len(neg)}  sum={sum(uv)*100:+.2f}%  avg={sum(uv)/len(uv)*100:+.3f}%')

# Q3c HC-only
print(f'\n[Q3c] HIGH-CONVICTION only: n_HC={len(hc_picks)}')
realized_stats(hc_picks, '  HC realized')
hc_open = [p for p in hc_picks if p['_origin']=='active' or p.get('status') in ('OPEN','ACTIVE')]
hc_u = [unreal(p) for p in hc_open]; hc_u=[u for u in hc_u if u is not None]
if hc_u:
    w=[u for u in hc_u if u>0]; l=[u for u in hc_u if u<=0]
    gp=sum(w); gl=abs(sum(l)); pf=gp/gl if gl>0 else float('inf')
    print(f'  HC unrealized: n={len(hc_u)} pos={len(w)} neg={len(l)}  WR*={len(w)/len(hc_u)*100:.1f}%  sum={sum(hc_u)*100:+.2f}%  avg={sum(hc_u)/len(hc_u)*100:+.3f}%  PF*={pf:.2f}')

def summarize(picks, lbl):
    closed_pl = [p for p in picks if p['_origin']=='closed' and p.get('pnl_pct') is not None]
    open_p = [p for p in picks if p['_origin']=='active' or p.get('status') in ('OPEN','ACTIVE')]
    uv = [unreal(p) for p in open_p]; uv=[u for u in uv if u is not None]
    allp = [p['pnl_pct'] for p in closed_pl] + uv
    if not allp: print(f'{lbl}: no data'); return
    w=[x for x in allp if x>0]; l=[x for x in allp if x<=0]
    gp=sum(w); gl=abs(sum(l)); pf=gp/gl if gl>0 else float('inf')
    print(f'{lbl}: n={len(allp)}  WR={len(w)/len(allp)*100:.1f}%  tot_pnl={sum(allp)*100:+.2f}%  avg_per_pick={sum(allp)/len(allp)*100:+.3f}%  PF={pf:.2f}')

print('\n[FULL vs HC, combined realized+unrealized]')
summarize(target_picks, '  FULL SET')
summarize(hc_picks, '  HC ONLY')

# Q4 per-source solid/bad
print('\n[Q4] Solid vs Bad per source (solid=closed-winner OR open>0%; bad=closed-loser OR open<-5%)')
per_source = defaultdict(lambda: {'solid':0,'bad':0,'neutral':0,'n':0,'pnl_sum':0.0})
for p in target_picks:
    src = p.get('source_system') or p.get('strategy','?')
    s = per_source[src]; s['n'] += 1
    if p['_origin']=='closed' and p.get('pnl_pct') is not None:
        v = p['pnl_pct']; s['pnl_sum'] += v
        if v>0: s['solid']+=1
        else: s['bad']+=1
    else:
        u = unreal(p)
        if u is None: s['neutral']+=1; continue
        s['pnl_sum'] += u
        if u>0: s['solid']+=1
        elif u<-0.05: s['bad']+=1
        else: s['neutral']+=1

rows = sorted(per_source.items(), key=lambda kv: -kv[1]['n'])
print(f'{"source":<36} {"n":>4} {"solid":>5} {"bad":>5} {"neu":>4} {"pnl%":>7}')
for src,s in rows:
    print(f'{src:<36} {s["n"]:>4} {s["solid"]:>5} {s["bad"]:>5} {s["neutral"]:>4} {s["pnl_sum"]*100:>+7.2f}')

# Worst source
worst = max(rows, key=lambda kv: kv[1]['bad']-kv[1]['solid'])
print(f'\n  WORST source (bad - solid): {worst[0]}  (n={worst[1]["n"]}, solid={worst[1]["solid"]}, bad={worst[1]["bad"]}, pnl={worst[1]["pnl_sum"]*100:+.2f}%)')

# Q5 patterns
print('\n[Q5] Pattern flags')
by_src_dir = defaultdict(Counter)
for p in target_picks:
    src = p.get('source_system') or p.get('strategy','?')
    by_src_dir[src][p['_dir']] += 1
print('  LONG-bias (>=5 picks, >=99% LONG):')
for src,c in by_src_dir.items():
    total=sum(c.values())
    if total>=5 and c.get('LONG',0)/total>=0.99 and c.get('SHORT',0)==0:
        print(f'    {src}: n={total} (all LONG)')

print('  Confidence-edge check:')
hc_pnls=[]; all_pnls=[]
for p in hc_picks:
    v = resolved_pnl_fraction(p)
    if v is not None: hc_pnls.append(v)
for p in target_picks:
    v = resolved_pnl_fraction(p)
    if v is not None: all_pnls.append(v)
if hc_pnls:
    print(f'    HC avg pnl/pick   = {sum(hc_pnls)/len(hc_pnls)*100:+.3f}%   (n={len(hc_pnls)})')
if all_pnls:
    print(f'    ALL avg pnl/pick  = {sum(all_pnls)/len(all_pnls)*100:+.3f}%   (n={len(all_pnls)})')

print('  Asset-class skew:')
ac_count = Counter(p['_ac'] for p in target_picks)
for ac,n in ac_count.most_common():
    arr = [p.get('pnl_pct') if p.get('pnl_pct') is not None else unreal(p) for p in target_picks if p['_ac']==ac]
    arr = [x for x in arr if x is not None]
    if arr:
        w=sum(1 for x in arr if x>0)
        print(f'    {ac:10} n={n:3}  resolved={len(arr):3} WR={w/len(arr)*100:5.1f}% avg={sum(arr)/len(arr)*100:+.3f}%')
    else:
        print(f'    {ac:10} n={n:3}  (no resolved pnl yet)')
