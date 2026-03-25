import json, sys
from datetime import datetime, timedelta, timezone

EST = timezone(timedelta(hours=-5))
UTC = timezone.utc
now_utc = datetime.now(UTC)
cutoff_24h = now_utc - timedelta(hours=24)

def parse_dt(s):
    if not s: return None
    for fmt in ['%Y-%m-%dT%H:%M:%S.%f%z','%Y-%m-%dT%H:%M:%S%z','%Y-%m-%dT%H:%M:%S.%f','%Y-%m-%dT%H:%M:%S','%Y-%m-%d']:
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            return dt
        except:
            pass
    return None

def to_est(dt):
    if dt: return dt.astimezone(EST).strftime('%Y-%m-%d %H:%M EST')
    return 'N/A'

def fmt_price(p):
    if not p: return '?'
    p = float(p)
    if p < 0.01: return '%.6f' % p
    if p < 1: return '%.4f' % p
    return '%.2f' % p

with open('alpha_engine/data/active_picks.json','r',encoding='utf-8') as f:
    active = json.load(f)

print('=' * 130)
print('ACTIVE PICKS (ALL %d)' % len(active))
print('=' * 130)

cats = {}
for p in active:
    cat = (p.get('category') or 'unknown').lower()
    cats.setdefault(cat, []).append(p)

grand_pnl = 0
for cat in sorted(cats.keys()):
    picks = cats[cat]
    print()
    print('--- %s (%d picks) ---' % (cat.upper(), len(picks)))
    print('%-14s %-6s %-36s %12s %12s %8s %6s %6s %s' % ('Symbol','Dir','Strategy','Entry','Current','PnL%','Elite','Conf','Created (EST)'))
    print('-' * 130)
    total_pnl = 0
    for p in sorted(picks, key=lambda x: x.get('unrealized_pnl_pct') or 0, reverse=True):
        sym = p.get('symbol','?')[:13]
        d = p.get('direction','?')
        strat = p.get('strategy','?')[:35]
        ep = p.get('entry_price', 0)
        cp = p.get('current_price', 0)
        pnl = p.get('unrealized_pnl_pct') or p.get('pnl_pct') or 0
        elite = p.get('elite_score','?')
        conf = p.get('confidence','?')
        ts = p.get('created_at') or p.get('timestamp') or p.get('entry_date')
        dt = parse_dt(str(ts)) if ts else None
        est_str = to_est(dt)
        total_pnl += float(pnl) if pnl else 0
        print('%-14s %-6s %-36s %12s %12s %+7.2f%% %6s %6s %s' % (sym, d, strat, fmt_price(ep), fmt_price(cp), float(pnl), str(elite), str(conf), est_str))
    grand_pnl += total_pnl
    print('  >> %s total unrealized PnL: %+.2f%%' % (cat.upper(), total_pnl))

print()
print('GRAND TOTAL unrealized PnL across all %d picks: %+.2f%%' % (len(active), grand_pnl))

# ===== CLOSED PICKS (last 24h) =====
print()
print('=' * 130)
print('CLOSED PICKS (LAST 24 HOURS)')
print('=' * 130)

with open('alpha_engine/data/closed_picks.json','r',encoding='utf-8') as f:
    closed = json.load(f)

recent = []
for p in closed:
    ca = p.get('closed_at') or p.get('exit_date')
    dt = parse_dt(str(ca)) if ca else None
    if dt and dt >= cutoff_24h:
        p['_closed_dt'] = dt
        recent.append(p)

print('Total closed: %d | Last 24h: %d' % (len(closed), len(recent)))

cats_c = {}
for p in recent:
    cat = (p.get('category') or 'unknown').lower()
    cats_c.setdefault(cat, []).append(p)

all_recent_for_scoring = []
grand_wins = 0
grand_losses = 0
grand_closed_pnl = 0

for cat in sorted(cats_c.keys()):
    picks = cats_c[cat]
    print()
    print('--- %s (%d closed last 24h) ---' % (cat.upper(), len(picks)))
    print('%-14s %-7s %8s %-36s %-22s %s' % ('Symbol','Status','PnL%','Strategy','Open (EST)','Close (EST)'))
    print('-' * 130)
    wins = 0; losses = 0; total_pnl = 0
    for p in sorted(picks, key=lambda x: x.get('pnl_pct') or 0, reverse=True):
        sym = p.get('symbol','?')[:13]
        status = p.get('status','?')
        pnl = p.get('pnl_pct') or 0
        strat = p.get('strategy','?')[:35]
        open_dt = parse_dt(str(p.get('entry_date') or p.get('created_at') or ''))
        close_dt = p.get('_closed_dt')
        total_pnl += float(pnl)
        if status and 'WON' in str(status).upper(): wins += 1
        elif status and 'LOST' in str(status).upper(): losses += 1
        all_recent_for_scoring.append(p)
        print('%-14s %-7s %+7.2f%% %-36s %-22s %s' % (sym, status, float(pnl), strat, to_est(open_dt), to_est(close_dt)))
    total = wins + losses
    wr = (wins/total*100) if total > 0 else 0
    grand_wins += wins
    grand_losses += losses
    grand_closed_pnl += total_pnl
    print('  >> %s: W%d/L%d = %.1f%% WR | Total PnL: %+.2f%%' % (cat.upper(), wins, losses, wr, total_pnl))

gt = grand_wins + grand_losses
gwr = (grand_wins/gt*100) if gt > 0 else 0
print()
print('GRAND TOTAL CLOSED (24h): W%d/L%d = %.1f%% WR | Total PnL: %+.2f%%' % (grand_wins, grand_losses, gwr, grand_closed_pnl))

# ===== SCORING ACCURACY =====
print()
print('=' * 130)
print('SCORING ACCURACY ANALYSIS (closed last 24h)')
print('=' * 130)

high_score_losses = []
low_score_wins = []
scored = []

for p in all_recent_for_scoring:
    es = p.get('elite_score')
    status = str(p.get('status','')).upper()
    pnl = p.get('pnl_pct') or 0
    if es is not None:
        try:
            es = float(es)
        except:
            continue
        scored.append((es, float(pnl), status, p.get('symbol'), p.get('strategy')))
        if es >= 50 and 'LOST' in status:
            high_score_losses.append(p)
        if es < 20 and 'WON' in status:
            low_score_wins.append(p)

print('Picks with elite_score: %d' % len(scored))

if high_score_losses:
    print()
    print('FLAG: HIGH-SCORE LOSSES (elite_score >= 50 but LOST): %d' % len(high_score_losses))
    for p in high_score_losses:
        print('  %-14s score=%s pnl=%+.2f%% strat=%s' % (p['symbol'], p['elite_score'], float(p.get('pnl_pct',0)), p['strategy']))
else:
    print('No high-score losses (score>=50 + LOST)')

if low_score_wins:
    print()
    print('FLAG: LOW-SCORE WINS (elite_score < 20 but WON): %d' % len(low_score_wins))
    for p in low_score_wins:
        print('  %-14s score=%s pnl=%+.2f%% strat=%s' % (p['symbol'], p['elite_score'], float(p.get('pnl_pct',0)), p['strategy']))
else:
    print('No low-score wins (score<20 + WON)')

# Correlation
if len(scored) >= 3:
    scores = [s[0] for s in scored]
    pnls = [s[1] for s in scored]
    n = len(scores)
    mean_s = sum(scores)/n
    mean_p = sum(pnls)/n
    cov = sum((scores[i]-mean_s)*(pnls[i]-mean_p) for i in range(n))/n
    std_s = (sum((s-mean_s)**2 for s in scores)/n)**0.5
    std_p = (sum((pp-mean_p)**2 for pp in pnls)/n)**0.5
    corr = cov/(std_s*std_p) if std_s*std_p > 0 else 0
    print()
    print('Score-PnL Correlation (Pearson r): %+.4f (n=%d)' % (corr, n))
    print('  Mean elite_score: %.1f | Mean PnL: %+.2f%%' % (mean_s, mean_p))

    # Breakdown by score bucket
    buckets = {'0-19': [], '20-39': [], '40-59': [], '60-79': [], '80-100': []}
    for s, pnl, status, sym, strat in scored:
        if s < 20: buckets['0-19'].append((pnl, status))
        elif s < 40: buckets['20-39'].append((pnl, status))
        elif s < 60: buckets['40-59'].append((pnl, status))
        elif s < 80: buckets['60-79'].append((pnl, status))
        else: buckets['80-100'].append((pnl, status))

    print()
    print('Score Bucket Breakdown:')
    print('%-10s %6s %10s %8s' % ('Bucket','Count','Avg PnL','WR'))
    for b in ['0-19','20-39','40-59','60-79','80-100']:
        items = buckets[b]
        if items:
            avg = sum(x[0] for x in items)/len(items)
            w = sum(1 for x in items if 'WON' in x[1])
            wr = w/len(items)*100
            print('%-10s %6d %+9.2f%% %7.1f%%' % (b, len(items), avg, wr))
        else:
            print('%-10s %6d %10s %8s' % (b, 0, 'N/A', 'N/A'))

print()
print('Analysis complete. Timestamp: %s' % to_est(now_utc))
