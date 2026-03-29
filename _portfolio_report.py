"""Portfolio analysis report generator — runs against live JSON data files."""
import json, statistics, sys
from collections import defaultdict
from datetime import datetime, timezone

def safe_load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        return None

# ─── Load data ───────────────────────────────────────────────────────────────
active   = safe_load('alpha_engine/data/active_picks.json') or []
smart_d  = safe_load('alpha_engine/data/smart_picks.json') or {}
closed   = safe_load('alpha_engine/data/closed_picks_fast.json') or []
univ     = safe_load('audit_trail/data/universal_resolved_picks.json') or []
dashboard= safe_load('audit_trail/data/dashboard_payload.json') or {}
corr     = safe_load('audit_trail/data/correlation_report.json') or {}
sp_hist  = safe_load('alpha_engine/data/smart_picks_history.json') or {}
sp_impro = safe_load('alpha_engine/data/smart_picks_improvement_report.json') or {}
sp_out   = safe_load('alpha_engine/data/smart_picks_outcomes.json') or {}
backtest = safe_load('audit_trail/data/backtest_4month_analysis.json') or {}
adv_risk = safe_load('alpha_engine/data/advanced_risk_report.json') or {}

NOW = datetime.now(timezone.utc).isoformat()

# ─── ACTIVE PICKS breakdown ──────────────────────────────────────────────────
by_src   = defaultdict(list)
by_strat = defaultdict(list)
for p in active:
    by_src[p.get('source_system','unknown')].append(p)
    by_strat[p.get('strategy','unknown')].append(p)

def stats(lst, field, default=0):
    vals = [float(v) for p in lst for v in [p.get(field, default)] if v is not None]
    if not vals:
        return {'mean': 0, 'min': 0, 'max': 0, 'count': len(lst)}
    return {'mean': round(statistics.mean(vals),3), 'min': round(min(vals),3),
            'max': round(max(vals),3), 'count': len(lst)}

print("=== SOURCE SYSTEM BREAKDOWN ===")
for src, picks in sorted(by_src.items(), key=lambda x: -len(x[1])):
    es = stats(picks, 'elite_score')
    cf = stats(picks, 'confidence')
    rr = stats([p for p in picks if p.get('risk_reward')], 'risk_reward')
    dirs = [p.get('direction') for p in picks]
    print(f"{src}: n={len(picks)}, elite_avg={es['mean']}, conf_avg={cf['mean']}, RR_avg={rr['mean']}, BUY={dirs.count('BUY')}, SELL={dirs.count('SELL')}")

# ─── CLOSED PICKS analysis ────────────────────────────────────────────────────
print()
print("=== CLOSED PICKS FAST SAMPLE KEYS ===")
if closed:
    print(list(closed[0].keys()))
    # find PnL field
    for candidate in ['pnl_pct','pnl_percent','realized_pnl','exit_pnl_pct','pnl']:
        if candidate in closed[0]:
            PNL_FIELD = candidate
            break
    else:
        PNL_FIELD = None
    print(f"PnL field: {PNL_FIELD}")
    if PNL_FIELD:
        pnl_vals = [float(p[PNL_FIELD]) for p in closed if p.get(PNL_FIELD) is not None]
        wins  = [v for v in pnl_vals if v > 0]
        losses= [v for v in pnl_vals if v <= 0]
        print(f"Closed total: {len(closed)}, wins={len(wins)}, losses={len(losses)}, wr={len(wins)/len(pnl_vals)*100:.1f}%")
        print(f"Avg win PnL: {statistics.mean(wins):.2f}% | Avg loss: {statistics.mean(losses):.2f}%")
        print(f"Avg overall PnL: {statistics.mean(pnl_vals):.2f}%")

# By exit reason
print()
exit_reasons = defaultdict(list)
for p in closed:
    er = p.get('exit_reason', p.get('status','UNKNOWN'))
    if PNL_FIELD and p.get(PNL_FIELD) is not None:
        exit_reasons[er].append(float(p[PNL_FIELD]))

print("=== EXIT REASON BREAKDOWN ===")
for reason, vals in sorted(exit_reasons.items(), key=lambda x: -len(x[1])):
    wins = [v for v in vals if v > 0]
    print(f"  {reason}: n={len(vals)}, wr={100*len(wins)/len(vals):.0f}%, avg_pnl={statistics.mean(vals):.2f}%")

# ─── STRATEGY breakdown on closed ─────────────────────────────────────────────
strat_closed = defaultdict(list)
for p in closed:
    s = p.get('strategy', p.get('source_system', 'UNKNOWN'))
    if PNL_FIELD and p.get(PNL_FIELD) is not None:
        strat_closed[s].append(float(p[PNL_FIELD]))

print()
print("=== CLOSED BY STRATEGY (n>=5) ===")
rows = []
for s, vals in strat_closed.items():
    if len(vals) < 5:
        continue
    wins = [v for v in vals if v > 0]
    rows.append((s, len(vals), 100*len(wins)/len(vals), statistics.mean(vals)))
rows.sort(key=lambda x: -x[2])
for s, n, wr, avgpnl in rows[:20]:
    print(f"  {s}: n={n}, wr={wr:.0f}%, avg_pnl={avgpnl:.2f}%")

# ─── SMART PICKS ─────────────────────────────────────────────────────────────
print()
print("=== SMART PICKS ===")
smart_picks = smart_d.get('picks', [])
print(f"Total: {len(smart_picks)}")
if smart_picks:
    print("Keys:", list(smart_picks[0].keys()) if smart_picks else [])
    sample = smart_picks[0]
    for k,v in sample.items():
        print(f"  {k}: {v}")

# ─── UNIVERSAL RESOLVED PICKS analysis ───────────────────────────────────────
print()
print("=== UNIVERSAL RESOLVED (sample) ===")
if univ:
    print("Keys:", list(univ[0].keys()))
    # find status breakdown
    statuses = defaultdict(int)
    for p in univ:
        statuses[p.get('status','?')] += 1
    print("Status breakdown:", dict(statuses))

    # For CLOSED picks
    univ_closed = [p for p in univ if p.get('status') == 'CLOSED']
    print(f"Closed in universal: {len(univ_closed)}")
    if univ_closed:
        u0 = univ_closed[0]
        print("Closed keys:", list(u0.keys()))
        for pf in ['pnl_pct','pnl_percent','realized_pnl','exit_pnl_pct']:
            if pf in u0:
                print(f"PnL field in universal closed: {pf} = {u0[pf]}")
                break

# ─── DASHBOARD PAYLOAD ────────────────────────────────────────────────────────
print()
print("=== DASHBOARD PAYLOAD KEYS ===")
print(list(dashboard.keys()))

# ─── CORRELATION REPORT ───────────────────────────────────────────────────────
print()
print("=== CORRELATION REPORT ===")
print(list(corr.keys()))
for k in ['top_correlations','key_findings','trust_score_v2','scoring_recalibration']:
    if k in corr:
        print(f"  {k}: {json.dumps(corr[k], default=str)[:300]}")

# ─── BACKTEST 4-MONTH ─────────────────────────────────────────────────────────
print()
print("=== BACKTEST 4-MONTH ===")
print(list(backtest.keys()))
for k in ['overall_stats','top_strategies','worst_strategies','summary']:
    if k in backtest:
        print(f"  {k}: {json.dumps(backtest[k], default=str)[:500]}")

# ─── ADV RISK ─────────────────────────────────────────────────────────────────
print()
print("=== ADVANCED RISK REPORT ===")
print(list(adv_risk.keys()))
for k in ['portfolio_health','concentration_risk','drawdown_metrics']:
    if k in adv_risk:
        print(f"  {k}: {json.dumps(adv_risk[k], default=str)[:300]}")
