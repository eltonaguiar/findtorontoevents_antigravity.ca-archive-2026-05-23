#!/usr/bin/env python3
"""Deep analysis of closed picks to reverse-engineer winning patterns."""

import json
import numpy as np
from collections import defaultdict

with open('alpha_engine/data/closed_picks.json') as f:
    picks = json.load(f)

# Only use WON/LOST picks
picks = [p for p in picks if p.get('status') in ('WON', 'LOST')]
print(f'Analyzable picks (WON/LOST): {len(picks)}')

won = [p for p in picks if p['status'] == 'WON']
lost = [p for p in picks if p['status'] == 'LOST']
print(f'WON: {len(won)}, LOST: {len(lost)}, WR: {len(won)/len(picks)*100:.1f}%')


def safe_float(v):
    if v is None:
        return None
    try:
        f = float(v)
        if np.isnan(f) or np.isinf(f):
            return None
        return f
    except (ValueError, TypeError):
        return None


# All features to analyze
top_level_features = [
    'confidence', 'ml_score', 'risk_reward', 'volume_ratio', 'rsi_at_entry',
    'atr_at_entry', 'elite_score', 'hold_days', 'convergence', 'confluence_score',
    'entry_timing_score', 'net_edge_bps', 'gross_edge_bps', 'total_cost_bps',
    'pattern_predicted_wr', 'pattern_samples', 'mfe', 'mae',
    'funding_rate', 'orderbook_imbalance', 'obi_delta_5', 'obi_delta_15',
    'obi_acceleration', 'market_fear_greed', 'ema_position', 'spread_pct',
    'wick_ratio', 'entry_distance_vwap', 'bb_pct_b', 'vpin', 'galaxy_score',
    'forward_wr', 'kelly_fraction', 'conformal_width',
    'sentinel_confidence', 'sentinel_risk_multiplier', 'sentinel_mvrv', 'sentinel_fng',
    'sentinel_funding', 'hma_slope', 'rsi_1h', 'rsi_4h',
]

ml_feature_names = [
    'rsi_14', 'rsi_7', 'macd_signal', 'bb_position', 'atr_pct',
    'volume_ratio', 'price_vs_sma20', 'price_vs_sma50', 'price_vs_sma200',
    'hour_sin', 'hour_cos', 'day_of_week', 'is_weekend',
    'vol_ratio', 'vol_regime', 'momentum_7d', 'momentum_14d',
    'body_ratio', 'funding_rate_raw', 'funding_z_30d', 'funding_persistence',
]

results = {}

# Analyze top-level features
for feat in top_level_features:
    vals_won = [safe_float(p.get(feat)) for p in won]
    vals_lost = [safe_float(p.get(feat)) for p in lost]
    vals_won = [v for v in vals_won if v is not None]
    vals_lost = [v for v in vals_lost if v is not None]

    if len(vals_won) < 5 or len(vals_lost) < 5:
        continue

    mean_w = np.mean(vals_won)
    mean_l = np.mean(vals_lost)

    # Correlation with pnl_pct
    all_vals = []
    all_pnl = []
    for p in picks:
        v = safe_float(p.get(feat))
        pnl = safe_float(p.get('pnl_pct'))
        if v is not None and pnl is not None:
            all_vals.append(v)
            all_pnl.append(pnl)

    corr = float(np.corrcoef(all_vals, all_pnl)[0, 1]) if len(all_vals) > 10 else 0.0

    # Above/below median WR split
    all_feat_vals = [safe_float(p.get(feat)) for p in picks]
    valid = [(v, p['status']) for v, p in zip(all_feat_vals, picks) if v is not None]
    if len(valid) > 20:
        median_val = float(np.median([v for v, _ in valid]))
        above = [s for v, s in valid if v >= median_val]
        below = [s for v, s in valid if v < median_val]
        wr_above = sum(1 for s in above if s == 'WON') / len(above) if above else 0
        wr_below = sum(1 for s in below if s == 'WON') / len(below) if below else 0
    else:
        wr_above = wr_below = 0
        median_val = 0

    results[feat] = {
        'mean_won': round(mean_w, 6), 'mean_lost': round(mean_l, 6),
        'median_won': round(float(np.median(vals_won)), 6),
        'median_lost': round(float(np.median(vals_lost)), 6),
        'corr_pnl': round(corr, 4),
        'wr_above_median': round(wr_above, 4), 'wr_below_median': round(wr_below, 4),
        'wr_split': round(abs(wr_above - wr_below), 4),
        'n_won': len(vals_won), 'n_lost': len(vals_lost),
        'median_cutoff': round(median_val, 6),
        'source': 'top_level'
    }

# Analyze ML features
for feat in ml_feature_names:
    vals_won = []
    vals_lost = []
    for p in picks:
        ml = p.get('ml_features_at_entry') or {}
        v = safe_float(ml.get(feat))
        if v is not None:
            if p['status'] == 'WON':
                vals_won.append(v)
            else:
                vals_lost.append(v)

    if len(vals_won) < 5 or len(vals_lost) < 5:
        continue

    all_vals = []
    all_pnl = []
    for p in picks:
        ml = p.get('ml_features_at_entry') or {}
        v = safe_float(ml.get(feat))
        pnl = safe_float(p.get('pnl_pct'))
        if v is not None and pnl is not None:
            all_vals.append(v)
            all_pnl.append(pnl)

    corr = float(np.corrcoef(all_vals, all_pnl)[0, 1]) if len(all_vals) > 10 else 0.0

    valid = []
    for p in picks:
        ml = p.get('ml_features_at_entry') or {}
        v = safe_float(ml.get(feat))
        if v is not None:
            valid.append((v, p['status']))

    if len(valid) > 20:
        median_val = float(np.median([v for v, _ in valid]))
        above = [s for v, s in valid if v >= median_val]
        below = [s for v, s in valid if v < median_val]
        wr_above = sum(1 for s in above if s == 'WON') / len(above) if above else 0
        wr_below = sum(1 for s in below if s == 'WON') / len(below) if below else 0
    else:
        wr_above = wr_below = 0
        median_val = 0

    results['ml_' + feat] = {
        'mean_won': round(float(np.mean(vals_won)), 6),
        'mean_lost': round(float(np.mean(vals_lost)), 6),
        'median_won': round(float(np.median(vals_won)), 6),
        'median_lost': round(float(np.median(vals_lost)), 6),
        'corr_pnl': round(corr, 4),
        'wr_above_median': round(wr_above, 4), 'wr_below_median': round(wr_below, 4),
        'wr_split': round(abs(wr_above - wr_below), 4),
        'n_won': len(vals_won), 'n_lost': len(vals_lost),
        'median_cutoff': round(median_val, 6),
        'source': 'ml_features'
    }

# Sort by predictive power
ranked = sorted(results.items(), key=lambda x: x[1]['wr_split'] + abs(x[1]['corr_pnl']), reverse=True)

print()
print('=' * 100)
print('FEATURE RANKING BY PREDICTIVE POWER (wr_split + |corr|)')
print('=' * 100)
header = f"{'Feature':<35} {'Corr':>7} {'WR_Hi':>7} {'WR_Lo':>7} {'Split':>7} {'Mean_W':>12} {'Mean_L':>12} {'N':>5}"
print(header)
print('-' * 100)
for feat, data in ranked[:40]:
    n = data['n_won'] + data['n_lost']
    print(f"{feat:<35} {data['corr_pnl']:>7.4f} {data['wr_above_median']:>6.1%} {data['wr_below_median']:>6.1%} {data['wr_split']:>6.1%} {data['mean_won']:>12.6f} {data['mean_lost']:>12.6f} {n:>5}")

# ============================================================
# VOLUME RATIO DEEP DIVE
# ============================================================
print()
print('=' * 70)
print('VOLUME RATIO DEEP DIVE - PROVE OR DISPROVE')
print('=' * 70)

# Top-level volume_ratio
vr_won = [safe_float(p.get('volume_ratio')) for p in won]
vr_lost = [safe_float(p.get('volume_ratio')) for p in lost]
vr_won = [v for v in vr_won if v is not None]
vr_lost = [v for v in vr_lost if v is not None]
print(f'Top-level volume_ratio:')
if vr_won and vr_lost:
    print(f'  Winners: mean={np.mean(vr_won):.4f}, median={np.median(vr_won):.4f}, n={len(vr_won)}')
    print(f'  Losers:  mean={np.mean(vr_lost):.4f}, median={np.median(vr_lost):.4f}, n={len(vr_lost)}')
else:
    print(f'  Insufficient data: won={len(vr_won)}, lost={len(vr_lost)}')

# ML features volume_ratio
ml_vr_won = []
ml_vr_lost = []
for p in picks:
    ml = p.get('ml_features_at_entry') or {}
    v = safe_float(ml.get('volume_ratio'))
    if v is not None:
        if p['status'] == 'WON':
            ml_vr_won.append(v)
        else:
            ml_vr_lost.append(v)

print(f'\nML volume_ratio (from ml_features_at_entry):')
print(f'  Winners: mean={np.mean(ml_vr_won):.4f}, median={np.median(ml_vr_won):.4f}, n={len(ml_vr_won)}')
print(f'  Losers:  mean={np.mean(ml_vr_lost):.4f}, median={np.median(ml_vr_lost):.4f}, n={len(ml_vr_lost)}')

# Also check vol_ratio (different field)
ml_volr_won = []
ml_volr_lost = []
for p in picks:
    ml = p.get('ml_features_at_entry') or {}
    v = safe_float(ml.get('vol_ratio'))
    if v is not None:
        if p['status'] == 'WON':
            ml_volr_won.append(v)
        else:
            ml_volr_lost.append(v)

if ml_volr_won and ml_volr_lost:
    print(f'\nML vol_ratio (different field):')
    print(f'  Winners: mean={np.mean(ml_volr_won):.4f}, median={np.median(ml_volr_won):.4f}, n={len(ml_volr_won)}')
    print(f'  Losers:  mean={np.mean(ml_volr_lost):.4f}, median={np.median(ml_volr_lost):.4f}, n={len(ml_volr_lost)}')

# Quintile analysis
all_vr = []
for p in picks:
    ml = p.get('ml_features_at_entry') or {}
    v = safe_float(ml.get('volume_ratio'))
    if v is not None:
        all_vr.append((v, p['status'], safe_float(p.get('pnl_pct')) or 0))

all_vr.sort(key=lambda x: x[0])
n = len(all_vr)
q_size = n // 5
print(f'\nVolume Ratio Quintile Analysis (n={n}):')
for i in range(5):
    start = i * q_size
    end = (i + 1) * q_size if i < 4 else n
    q = all_vr[start:end]
    wr = sum(1 for _, s, _ in q if s == 'WON') / len(q)
    avg_pnl = np.mean([pnl for _, _, pnl in q])
    vr_range = f'{q[0][0]:.3f}-{q[-1][0]:.3f}'
    print(f'  Q{i+1} ({vr_range:>15}): WR={wr:.1%}, avg_pnl={avg_pnl:+.4f}, n={len(q)}')

# ============================================================
# STRATEGY ANALYSIS
# ============================================================
print()
print('=' * 70)
print('STRATEGY WIN RATES (min 5 trades)')
print('=' * 70)
strat_stats = defaultdict(lambda: {'won': 0, 'lost': 0, 'pnl': []})
for p in picks:
    s = p.get('strategy', '?')
    strat_stats[s]['won' if p['status'] == 'WON' else 'lost'] += 1
    strat_stats[s]['pnl'].append(safe_float(p.get('pnl_pct')) or 0)

strat_ranked = []
for s, d in strat_stats.items():
    total = d['won'] + d['lost']
    if total >= 5:
        strat_ranked.append((s, d['won'] / total, np.mean(d['pnl']), total))
strat_ranked.sort(key=lambda x: x[1], reverse=True)

for s, wr, avg_pnl, n in strat_ranked:
    print(f'  {s:<45} WR={wr:.1%}  avg_pnl={avg_pnl:+.4f}  n={n}')

# ============================================================
# TIME ANALYSIS
# ============================================================
print()
print('=' * 70)
print('TIME OF DAY & DAY OF WEEK ANALYSIS')
print('=' * 70)

dow_stats = defaultdict(lambda: {'won': 0, 'lost': 0})
hour_stats = defaultdict(lambda: {'won': 0, 'lost': 0})
for p in picks:
    ml = p.get('ml_features_at_entry') or {}
    dow = safe_float(ml.get('day_of_week'))
    if dow is not None:
        dow_stats[int(dow)]['won' if p['status'] == 'WON' else 'lost'] += 1

    ed = p.get('generated_at') or p.get('entry_date', '')
    if 'T' in str(ed):
        try:
            h = int(str(ed).split('T')[1].split(':')[0])
            hour_stats[h]['won' if p['status'] == 'WON' else 'lost'] += 1
        except (ValueError, IndexError):
            pass

days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
print('Day of Week:')
for d in range(7):
    s = dow_stats[d]
    total = s['won'] + s['lost']
    if total > 0:
        print(f"  {days[d]}: WR={s['won']/total:.1%}, n={total}")

print('\nHour (UTC):')
for h in sorted(hour_stats.keys()):
    s = hour_stats[h]
    total = s['won'] + s['lost']
    if total >= 3:
        print(f"  {h:02d}:00: WR={s['won']/total:.1%}, n={total}")

# ============================================================
# HOLD DURATION
# ============================================================
print()
print('=' * 70)
print('HOLD DURATION ANALYSIS')
print('=' * 70)
hd_stats = defaultdict(lambda: {'won': 0, 'lost': 0, 'pnl': []})
for p in picks:
    hd = safe_float(p.get('hold_days'))
    if hd is not None:
        bucket = '0-1d' if hd <= 1 else '2-3d' if hd <= 3 else '4-7d' if hd <= 7 else '8+d'
        hd_stats[bucket]['won' if p['status'] == 'WON' else 'lost'] += 1
        hd_stats[bucket]['pnl'].append(safe_float(p.get('pnl_pct')) or 0)

for bucket in ['0-1d', '2-3d', '4-7d', '8+d']:
    s = hd_stats[bucket]
    total = s['won'] + s['lost']
    if total > 0:
        print(f"  {bucket}: WR={s['won']/total:.1%}, avg_pnl={np.mean(s['pnl']):+.4f}, n={total}")

# ============================================================
# REGIME ANALYSIS
# ============================================================
print()
print('=' * 70)
print('REGIME ANALYSIS')
print('=' * 70)
regime_stats = defaultdict(lambda: {'won': 0, 'lost': 0})
for p in picks:
    r = p.get('sentinel_regime') or p.get('regime_at_entry') or 'unknown'
    regime_stats[r]['won' if p['status'] == 'WON' else 'lost'] += 1

for r, s in sorted(regime_stats.items(), key=lambda x: -(x[1]['won'] + x[1]['lost'])):
    total = s['won'] + s['lost']
    if total >= 5:
        print(f"  {r:<25}: WR={s['won']/total:.1%}, n={total}")

# ============================================================
# RSI SWEET SPOT ANALYSIS
# ============================================================
print()
print('=' * 70)
print('RSI ANALYSIS (ml_features rsi_14)')
print('=' * 70)
rsi_data = []
for p in picks:
    ml = p.get('ml_features_at_entry') or {}
    rsi = safe_float(ml.get('rsi_14'))
    if rsi is not None:
        rsi_data.append((rsi, p['status'], safe_float(p.get('pnl_pct')) or 0))

# RSI buckets
rsi_buckets = [(0, 30, 'Oversold 0-30'), (30, 40, 'Low 30-40'), (40, 50, 'Mid-Low 40-50'),
               (50, 60, 'Mid-High 50-60'), (60, 70, 'High 60-70'), (70, 100, 'Overbought 70+')]
for lo, hi, label in rsi_buckets:
    bucket = [x for x in rsi_data if lo <= x[0] < hi]
    if len(bucket) >= 3:
        wr = sum(1 for _, s, _ in bucket if s == 'WON') / len(bucket)
        avg_pnl = np.mean([pnl for _, _, pnl in bucket])
        print(f'  {label:<25}: WR={wr:.1%}, avg_pnl={avg_pnl:+.4f}, n={len(bucket)}')

# ============================================================
# ELITE SCORE ANALYSIS
# ============================================================
print()
print('=' * 70)
print('ELITE SCORE QUARTILE ANALYSIS')
print('=' * 70)
elite_data = []
for p in picks:
    es = safe_float(p.get('elite_score'))
    if es is not None:
        elite_data.append((es, p['status'], safe_float(p.get('pnl_pct')) or 0))

elite_data.sort(key=lambda x: x[0])
n = len(elite_data)
q_size = n // 4
for i in range(4):
    start = i * q_size
    end = (i + 1) * q_size if i < 3 else n
    q = elite_data[start:end]
    wr = sum(1 for _, s, _ in q if s == 'WON') / len(q)
    avg_pnl = np.mean([pnl for _, _, pnl in q])
    es_range = f'{q[0][0]:.0f}-{q[-1][0]:.0f}'
    print(f'  Q{i+1} (elite {es_range:>8}): WR={wr:.1%}, avg_pnl={avg_pnl:+.4f}, n={len(q)}')

# ============================================================
# CONFIDENCE & ML SCORE ANALYSIS
# ============================================================
print()
print('=' * 70)
print('CONFIDENCE QUARTILE ANALYSIS')
print('=' * 70)
conf_data = []
for p in picks:
    c = safe_float(p.get('confidence'))
    if c is not None:
        conf_data.append((c, p['status'], safe_float(p.get('pnl_pct')) or 0))

conf_data.sort(key=lambda x: x[0])
n = len(conf_data)
q_size = n // 4
for i in range(4):
    start = i * q_size
    end = (i + 1) * q_size if i < 3 else n
    q = conf_data[start:end]
    wr = sum(1 for _, s, _ in q if s == 'WON') / len(q)
    avg_pnl = np.mean([pnl for _, _, pnl in q])
    c_range = f'{q[0][0]:.2f}-{q[-1][0]:.2f}'
    print(f'  Q{i+1} (conf {c_range:>12}): WR={wr:.1%}, avg_pnl={avg_pnl:+.4f}, n={len(q)}')

# ============================================================
# MFE/MAE ANALYSIS (Maximum Favorable / Adverse Excursion)
# ============================================================
print()
print('=' * 70)
print('MFE/MAE ANALYSIS')
print('=' * 70)
mfe_won = [safe_float(p.get('mfe')) for p in won]
mfe_lost = [safe_float(p.get('mfe')) for p in lost]
mae_won = [safe_float(p.get('mae')) for p in won]
mae_lost = [safe_float(p.get('mae')) for p in lost]
mfe_won = [v for v in mfe_won if v is not None]
mfe_lost = [v for v in mfe_lost if v is not None]
mae_won = [v for v in mae_won if v is not None]
mae_lost = [v for v in mae_lost if v is not None]

if mfe_won and mfe_lost:
    print(f'MFE (max favorable excursion):')
    print(f'  Winners: mean={np.mean(mfe_won):.4f}, median={np.median(mfe_won):.4f}')
    print(f'  Losers:  mean={np.mean(mfe_lost):.4f}, median={np.median(mfe_lost):.4f}')
if mae_won and mae_lost:
    print(f'MAE (max adverse excursion):')
    print(f'  Winners: mean={np.mean(mae_won):.4f}, median={np.median(mae_won):.4f}')
    print(f'  Losers:  mean={np.mean(mae_lost):.4f}, median={np.median(mae_lost):.4f}')

# Save full results for later use
output = {
    'feature_rankings': {feat: data for feat, data in ranked},
    'total_picks': len(picks),
    'won': len(won),
    'lost': len(lost),
    'win_rate': round(len(won) / len(picks), 4),
}
with open('alpha_engine/data/feature_analysis_raw.json', 'w') as f:
    json.dump(output, f, indent=2)

print('\nDone. Results saved to alpha_engine/data/feature_analysis_raw.json')
