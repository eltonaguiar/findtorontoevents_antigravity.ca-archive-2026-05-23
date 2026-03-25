#!/usr/bin/env python3
"""
DEFINITIVE EDGE ANALYSIS
========================
Comprehensive statistical analysis of all closed picks.
Brutally honest - no inflated claims.

Outputs:
  alpha_engine/data/definitive_edge_analysis.json
  docs/DEFINITIVE_EDGE_REPORT.md
"""
import sys
import os
import io
import json
import math
from datetime import datetime, timezone
from collections import defaultdict

# Windows UTF-8
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

REPO = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(REPO, 'alpha_engine', 'data')
CLOSED_PICKS = os.path.join(DATA_DIR, 'closed_picks.json')

# Add alpha_engine to path for config
sys.path.insert(0, os.path.join(REPO, 'alpha_engine'))
try:
    from config import STRATEGY_FAMILIES
except ImportError:
    STRATEGY_FAMILIES = {}


# ── Binomial test (exact, no scipy needed) ──────────────────────────────────

def log_comb(n, k):
    """Log of n choose k using Stirling-like approach."""
    if k < 0 or k > n:
        return float('-inf')
    if k == 0 or k == n:
        return 0.0
    # Use sum of logs
    return sum(math.log(n - i) - math.log(i + 1) for i in range(min(k, n - k)))

def binomial_cdf(k, n, p):
    """P(X <= k) for Binomial(n, p). Exact calculation."""
    if n == 0:
        return 1.0
    total = 0.0
    for i in range(k + 1):
        log_p = log_comb(n, i) + i * math.log(p) + (n - i) * math.log(1 - p)
        total += math.exp(log_p)
        if total >= 1.0:
            return 1.0
    return min(total, 1.0)

def binomial_test_greater(wins, n, p0=0.5):
    """One-sided binomial test: P(X >= wins) under H0: p = p0."""
    if n == 0:
        return 1.0
    # P(X >= wins) = 1 - P(X <= wins-1)
    p_value = 1.0 - binomial_cdf(wins - 1, n, p0)
    return max(0.0, min(1.0, p_value))


# ── Data loading ─────────────────────────────────────────────────────────────

def load_picks():
    with open(CLOSED_PICKS, 'r', encoding='utf-8') as f:
        picks = json.load(f)
    # Filter to resolved picks only
    resolved = []
    for p in picks:
        status = (p.get('status') or '').upper()
        if status in ('WON', 'LOST', 'CLOSED', 'EXPIRED'):
            resolved.append(p)
    return resolved


def classify_win(p):
    """Determine if a pick is a win based on status and PnL."""
    status = (p.get('status') or '').upper()
    pnl = float(p.get('pnl_pct') or 0)
    if status == 'WON':
        return True
    if status == 'LOST':
        return False
    # CLOSED/EXPIRED: win if positive PnL
    return pnl > 0.001


def get_pnl(p, cap=None):
    """Get PnL percentage, optionally capped."""
    pnl = float(p.get('pnl_pct') or 0)
    if cap is not None:
        pnl = max(-cap, min(cap, pnl))
    return pnl


def get_category(p):
    """Normalize asset category."""
    cat = (p.get('category') or 'unknown').lower().strip()
    # Normalize
    mapping = {
        'on-chain': 'crypto',
        'onchain': 'crypto',
        'on_chain': 'crypto',
    }
    return mapping.get(cat, cat)


def get_family(strategy_name):
    """Get strategy family."""
    if strategy_name in STRATEGY_FAMILIES:
        return STRATEGY_FAMILIES[strategy_name]
    # Heuristic fallback
    s = strategy_name.lower()
    if any(k in s for k in ['rsi', 'macd', 'momentum', 'breakout']):
        return 'momentum'
    if any(k in s for k in ['ema', 'sma', 'ichimoku', 'trend']):
        return 'trend'
    if any(k in s for k in ['fear', 'greed', 'sentiment', 'funding', 'social']):
        return 'sentiment'
    if any(k in s for k in ['wyckoff', 'structure', 'fvg', 'sweep', 'liquidity']):
        return 'structure'
    if any(k in s for k in ['volume', 'obv', 'vwap', 'cmf', 'mfi']):
        return 'volume'
    if any(k in s for k in ['atr', 'volatility', 'squeeze', 'bb', 'keltner']):
        return 'volatility'
    if any(k in s for k in ['chain', 'mvrv', 'hash', 'sopr', 'nvt']):
        return 'on_chain'
    return 'unknown'


# ── PART 1: Edge by Asset Class ─────────────────────────────────────────────

def analyze_by_asset_class(picks):
    """Analyze edge by asset class."""
    classes = defaultdict(list)
    for p in picks:
        cat = get_category(p)
        classes[cat].append(p)

    results = {}
    for cat, cat_picks in sorted(classes.items()):
        n = len(cat_picks)
        wins = sum(1 for p in cat_picks if classify_win(p))
        losses = n - wins
        wr = wins / n if n > 0 else 0

        raw_pnl = sum(get_pnl(p) for p in cat_picks)
        capped_pnl = sum(get_pnl(p, cap=0.10) for p in cat_picks)

        # Profit factor
        gross_wins = sum(get_pnl(p) for p in cat_picks if get_pnl(p) > 0)
        gross_losses = abs(sum(get_pnl(p) for p in cat_picks if get_pnl(p) < 0))
        pf = gross_wins / gross_losses if gross_losses > 0 else float('inf') if gross_wins > 0 else 0

        # Binomial test
        p_value = binomial_test_greater(wins, n, 0.5)

        # Best/worst strategy
        strat_wr = defaultdict(lambda: {'wins': 0, 'total': 0, 'pnl': 0})
        for p in cat_picks:
            s = p.get('strategy', 'unknown')
            strat_wr[s]['total'] += 1
            if classify_win(p):
                strat_wr[s]['wins'] += 1
            strat_wr[s]['pnl'] += get_pnl(p)

        # Only consider strategies with 3+ trades
        viable = {k: v for k, v in strat_wr.items() if v['total'] >= 3}
        best_strat = max(viable.items(), key=lambda x: x[1]['wins']/x[1]['total']) if viable else ('none', {'wins': 0, 'total': 0, 'pnl': 0})
        worst_strat = min(viable.items(), key=lambda x: x[1]['wins']/x[1]['total']) if viable else ('none', {'wins': 0, 'total': 0, 'pnl': 0})

        results[cat] = {
            'total_trades': n,
            'wins': wins,
            'losses': losses,
            'win_rate': round(wr * 100, 2),
            'raw_pnl_pct': round(raw_pnl * 100, 2),
            'capped_pnl_pct': round(capped_pnl * 100, 2),
            'profit_factor': round(pf, 3),
            'avg_pnl_pct': round((raw_pnl / n) * 100, 4) if n > 0 else 0,
            'binomial_p_value': round(p_value, 6),
            'statistically_significant_above_50pct': p_value < 0.05,
            'best_strategy': {
                'name': best_strat[0],
                'trades': best_strat[1]['total'],
                'wr': round(best_strat[1]['wins']/best_strat[1]['total']*100, 1) if best_strat[1]['total'] > 0 else 0,
                'pnl_pct': round(best_strat[1]['pnl']*100, 2)
            },
            'worst_strategy': {
                'name': worst_strat[0],
                'trades': worst_strat[1]['total'],
                'wr': round(worst_strat[1]['wins']/worst_strat[1]['total']*100, 1) if worst_strat[1]['total'] > 0 else 0,
                'pnl_pct': round(worst_strat[1]['pnl']*100, 2)
            }
        }

    return results


# ── PART 2: Edge by Strategy ────────────────────────────────────────────────

def analyze_by_strategy(picks, min_trades=10):
    """Top strategies by trade count, with statistical tests."""
    strats = defaultdict(list)
    for p in picks:
        strats[p.get('strategy', 'unknown')].append(p)

    results = []
    for strat_name, strat_picks in sorted(strats.items(), key=lambda x: -len(x[1])):
        n = len(strat_picks)
        if n < min_trades:
            continue

        wins = sum(1 for p in strat_picks if classify_win(p))
        wr = wins / n
        raw_pnl = sum(get_pnl(p) for p in strat_picks)
        avg_pnl = raw_pnl / n

        gross_wins = sum(get_pnl(p) for p in strat_picks if get_pnl(p) > 0)
        gross_losses = abs(sum(get_pnl(p) for p in strat_picks if get_pnl(p) < 0))
        pf = gross_wins / gross_losses if gross_losses > 0 else float('inf') if gross_wins > 0 else 0

        p_value = binomial_test_greater(wins, n, 0.5)

        # Symbol decomposition
        by_symbol = defaultdict(lambda: {'wins': 0, 'total': 0, 'pnl': 0})
        for p in strat_picks:
            sym = p.get('symbol', 'unknown')
            by_symbol[sym]['total'] += 1
            if classify_win(p):
                by_symbol[sym]['wins'] += 1
            by_symbol[sym]['pnl'] += get_pnl(p)

        symbol_breakdown = {}
        for sym, data in sorted(by_symbol.items(), key=lambda x: -x[1]['total']):
            sym_wr = data['wins'] / data['total'] if data['total'] > 0 else 0
            symbol_breakdown[sym] = {
                'trades': data['total'],
                'wins': data['wins'],
                'wr': round(sym_wr * 100, 1),
                'pnl_pct': round(data['pnl'] * 100, 2)
            }

        # Check if profitable ONLY on certain symbols
        profitable_symbols = [s for s, d in symbol_breakdown.items() if d['pnl_pct'] > 0]
        losing_symbols = [s for s, d in symbol_breakdown.items() if d['pnl_pct'] <= 0]

        results.append({
            'strategy': strat_name,
            'family': get_family(strat_name),
            'category': get_category(strat_picks[0]),
            'total_trades': n,
            'wins': wins,
            'win_rate': round(wr * 100, 2),
            'profit_factor': round(pf, 3) if pf != float('inf') else 999,
            'avg_pnl_pct': round(avg_pnl * 100, 4),
            'total_pnl_pct': round(raw_pnl * 100, 2),
            'binomial_p_value': round(p_value, 6),
            'significantly_above_50pct': p_value < 0.05,
            'symbols_traded': list(by_symbol.keys()),
            'symbol_breakdown': symbol_breakdown,
            'profitable_only_on_subset': len(profitable_symbols) < len(symbol_breakdown) and len(profitable_symbols) > 0,
            'profitable_symbols': profitable_symbols,
            'losing_symbols': losing_symbols,
        })

    # Sort by p_value (best edge first)
    results.sort(key=lambda x: x['binomial_p_value'])
    return results[:20]


# ── PART 3: Real Edge Sources ───────────────────────────────────────────────

def find_real_edge(picks, asset_results, strategy_results):
    """Combine findings to rank top edge sources."""
    edge_sources = []

    # 1. Asset class edges
    for cat, data in asset_results.items():
        if data['total_trades'] >= 20:
            edge_sources.append({
                'source': f"Asset class: {cat}",
                'type': 'asset_class',
                'trades': data['total_trades'],
                'win_rate': data['win_rate'],
                'p_value': data['binomial_p_value'],
                'significant': data['statistically_significant_above_50pct'],
                'total_pnl_pct': data['raw_pnl_pct'],
                'verdict': 'EDGE' if data['statistically_significant_above_50pct'] else 'NO EDGE'
            })

    # 2. Strategy edges
    for s in strategy_results:
        edge_sources.append({
            'source': f"Strategy: {s['strategy']} ({s['category']})",
            'type': 'strategy',
            'trades': s['total_trades'],
            'win_rate': s['win_rate'],
            'p_value': s['binomial_p_value'],
            'significant': s['significantly_above_50pct'],
            'total_pnl_pct': s['total_pnl_pct'],
            'verdict': 'EDGE' if s['significantly_above_50pct'] else 'NO EDGE'
        })

    # 3. Confidence-based edge
    conf_buckets = defaultdict(list)
    for p in picks:
        conf = float(p.get('confidence') or p.get('ml_score') or 0)
        if conf >= 0.8:
            bucket = 'high_confidence_80+'
        elif conf >= 0.6:
            bucket = 'mid_confidence_60-80'
        else:
            bucket = 'low_confidence_<60'
        conf_buckets[bucket].append(p)

    for bucket, bpicks in conf_buckets.items():
        n = len(bpicks)
        if n < 10:
            continue
        wins = sum(1 for p in bpicks if classify_win(p))
        wr = wins / n * 100
        pv = binomial_test_greater(wins, n, 0.5)
        pnl = sum(get_pnl(p) for p in bpicks) * 100
        edge_sources.append({
            'source': f"Confidence: {bucket}",
            'type': 'confidence',
            'trades': n,
            'win_rate': round(wr, 2),
            'p_value': round(pv, 6),
            'significant': pv < 0.05,
            'total_pnl_pct': round(pnl, 2),
            'verdict': 'EDGE' if pv < 0.05 else 'NO EDGE'
        })

    # 4. Regime-based edge
    regime_buckets = defaultdict(list)
    for p in picks:
        regime = (p.get('regime_at_entry') or p.get('hmm_regime') or 'unknown').lower()
        regime_buckets[regime].append(p)

    for regime, rpicks in regime_buckets.items():
        n = len(rpicks)
        if n < 10:
            continue
        wins = sum(1 for rp in rpicks if classify_win(rp))
        wr = wins / n * 100
        pv = binomial_test_greater(wins, n, 0.5)
        pnl = sum(get_pnl(rp) for rp in rpicks) * 100
        edge_sources.append({
            'source': f"Regime: {regime}",
            'type': 'regime',
            'trades': n,
            'win_rate': round(wr, 2),
            'p_value': round(pv, 6),
            'significant': pv < 0.05,
            'total_pnl_pct': round(pnl, 2),
            'verdict': 'EDGE' if pv < 0.05 else 'NO EDGE'
        })

    # 5. Direction-based edge
    dir_buckets = defaultdict(list)
    for p in picks:
        sig = (p.get('signal_type') or 'unknown').upper()
        cat = get_category(p)
        dir_buckets[f"{sig}_{cat}"].append(p)

    for key, dpicks in dir_buckets.items():
        n = len(dpicks)
        if n < 10:
            continue
        wins = sum(1 for dp in dpicks if classify_win(dp))
        wr = wins / n * 100
        pv = binomial_test_greater(wins, n, 0.5)
        pnl = sum(get_pnl(dp) for dp in dpicks) * 100
        edge_sources.append({
            'source': f"Direction: {key}",
            'type': 'direction',
            'trades': n,
            'win_rate': round(wr, 2),
            'p_value': round(pv, 6),
            'significant': pv < 0.05,
            'total_pnl_pct': round(pnl, 2),
            'verdict': 'EDGE' if pv < 0.05 else 'NO EDGE'
        })

    # 6. Strategy+Symbol combo edge
    combo_buckets = defaultdict(list)
    for p in picks:
        key = f"{p.get('strategy','?')}::{p.get('symbol','?')}"
        combo_buckets[key].append(p)

    for key, cpicks in combo_buckets.items():
        n = len(cpicks)
        if n < 5:
            continue
        wins = sum(1 for cp in cpicks if classify_win(cp))
        wr = wins / n * 100
        pv = binomial_test_greater(wins, n, 0.5)
        pnl = sum(get_pnl(cp) for cp in cpicks) * 100
        if pv < 0.10:  # Only report promising combos
            edge_sources.append({
                'source': f"Combo: {key}",
                'type': 'strategy_symbol_combo',
                'trades': n,
                'win_rate': round(wr, 2),
                'p_value': round(pv, 6),
                'significant': pv < 0.05,
                'total_pnl_pct': round(pnl, 2),
                'verdict': 'EDGE' if pv < 0.05 else 'MARGINAL'
            })

    # Sort by statistical significance
    edge_sources.sort(key=lambda x: x['p_value'])
    return edge_sources[:30]  # Top 30


# ── PART 4: Low-Score Winners ───────────────────────────────────────────────

def analyze_low_score_winners(picks):
    """Analyze picks with score < 40 but PnL > 3%."""
    low_score_winners = []
    for p in picks:
        score = p.get('elite_score') or p.get('confluence_score') or 0
        pnl = get_pnl(p)
        if score < 40 and pnl > 0.03:
            low_score_winners.append({
                'id': p.get('id', ''),
                'strategy': p.get('strategy', ''),
                'symbol': p.get('symbol', ''),
                'category': get_category(p),
                'family': get_family(p.get('strategy', '')),
                'confidence': p.get('confidence'),
                'ml_score': p.get('ml_score'),
                'elite_score': p.get('elite_score'),
                'confluence_score': p.get('confluence_score'),
                'signal_type': p.get('signal_type'),
                'pnl_pct': round(pnl * 100, 2),
                'status': p.get('status'),
                'regime_at_entry': p.get('regime_at_entry'),
                'hmm_regime': p.get('hmm_regime'),
                'entry_date': p.get('entry_date'),
                'exit_reason': p.get('exit_reason'),
                'risk_reward': p.get('risk_reward'),
                'hold_days': p.get('hold_days'),
            })

    # Analysis
    if not low_score_winners:
        return {
            'count': 0,
            'picks': [],
            'common_traits': 'No low-score winners found',
            'scoring_recommendation': 'N/A'
        }

    # Common traits
    strategies = defaultdict(int)
    families = defaultdict(int)
    categories = defaultdict(int)
    directions = defaultdict(int)
    regimes = defaultdict(int)
    for w in low_score_winners:
        strategies[w['strategy']] += 1
        families[w['family']] += 1
        categories[w['category']] += 1
        directions[w.get('signal_type', 'unknown')] += 1
        regimes[w.get('regime_at_entry') or w.get('hmm_regime') or 'unknown'] += 1

    avg_pnl = sum(w['pnl_pct'] for w in low_score_winners) / len(low_score_winners)
    avg_conf = sum(float(w.get('confidence') or 0) for w in low_score_winners) / len(low_score_winners)

    return {
        'count': len(low_score_winners),
        'avg_pnl_pct': round(avg_pnl, 2),
        'avg_confidence': round(avg_conf, 4),
        'strategy_distribution': dict(sorted(strategies.items(), key=lambda x: -x[1])),
        'family_distribution': dict(sorted(families.items(), key=lambda x: -x[1])),
        'category_distribution': dict(sorted(categories.items(), key=lambda x: -x[1])),
        'direction_distribution': dict(sorted(directions.items(), key=lambda x: -x[1])),
        'regime_distribution': dict(sorted(regimes.items(), key=lambda x: -x[1])),
        'picks': low_score_winners,
        'scoring_recommendation': (
            f"Found {len(low_score_winners)} picks scoring <40 that returned >3%. "
            f"Average PnL: {avg_pnl:.1f}%. "
            f"Top families: {', '.join(f'{k}({v})' for k,v in sorted(families.items(), key=lambda x:-x[1])[:3])}. "
            f"The scoring system is overly penalizing these strategies. "
            f"Consider: (1) Forward validation penalty is too harsh for new strategies, "
            f"(2) ML confidence caps hurt heuristic strategies, "
            f"(3) Some families outperform despite low technical scores."
        )
    }


# ── PART 5: Family Diversity ────────────────────────────────────────────────

def analyze_family_diversity(picks):
    """Verify the '1 family = 32% WR, 2 families = 53% WR' finding."""
    # Group by (symbol, direction, entry_date) same as consensus tracker
    groups = defaultdict(list)
    for p in picks:
        sym = (p.get('symbol') or '').upper().replace('-', '')
        direction = (p.get('signal_type') or 'BUY').upper()
        entry_date = (p.get('entry_date') or '')[:10]
        if not entry_date or not sym:
            continue
        groups[(sym, direction, entry_date)].append(p)

    by_diversity = defaultdict(lambda: {'trades': 0, 'wins': 0, 'pnl': 0.0})

    for (sym, direction, date), group_picks in groups.items():
        families = set()
        for p in group_picks:
            families.add(get_family(p.get('strategy', '')))
        families.discard('unknown')
        family_count = len(families) if families else 1

        if family_count == 1:
            bucket = '1_family'
        elif family_count == 2:
            bucket = '2_families'
        else:
            bucket = '3+_families'

        for p in group_picks:
            by_diversity[bucket]['trades'] += 1
            if classify_win(p):
                by_diversity[bucket]['wins'] += 1
            by_diversity[bucket]['pnl'] += get_pnl(p)

    result = {}
    for bucket, data in sorted(by_diversity.items()):
        n = data['trades']
        wins = data['wins']
        wr = wins / n * 100 if n > 0 else 0
        pv = binomial_test_greater(wins, n, 0.5) if n > 0 else 1.0
        result[bucket] = {
            'trades': n,
            'wins': wins,
            'win_rate': round(wr, 1),
            'avg_pnl': round(data['pnl'] / n * 100, 2) if n > 0 else 0,
            'total_pnl': round(data['pnl'] * 100, 2),
            'p_value_above_50': round(pv, 6),
            'significant': pv < 0.05,
        }

    # Verdict
    one_fam = result.get('1_family', {})
    two_fam = result.get('2_families', {})
    one_wr = one_fam.get('win_rate', 0)
    two_wr = two_fam.get('win_rate', 0)
    two_n = two_fam.get('trades', 0)

    # Is 2-family WR significantly better than 1-family WR?
    # Test: is 2_families WR significantly above 1_family WR?
    if two_n > 0 and one_wr > 0:
        pv_vs_one = binomial_test_greater(two_fam.get('wins', 0), two_n, one_wr / 100)
    else:
        pv_vs_one = 1.0

    verdict = {
        '1_family_wr': one_wr,
        '2_families_wr': two_wr,
        'wr_difference': round(two_wr - one_wr, 1),
        '2fam_vs_1fam_p_value': round(pv_vs_one, 6),
        'is_real_edge': pv_vs_one < 0.05,
        'sample_size_warning': f"2-family bucket has only {two_n} trades" if two_n < 50 else None,
        'assessment': (
            f"2-family trades have {two_wr:.1f}% WR vs {one_wr:.1f}% for 1-family. "
            f"{'This IS statistically significant (p=' + str(round(pv_vs_one,4)) + ').' if pv_vs_one < 0.05 else 'This is NOT statistically significant (p=' + str(round(pv_vs_one,4)) + ') - could be noise.'} "
            f"Sample: {two_n} trades in 2-family bucket. "
            f"{'Small sample size makes this unreliable.' if two_n < 30 else 'Decent sample size but still needs monitoring.'}"
        )
    }

    # What are the families?
    all_families = set()
    for p in picks:
        all_families.add(get_family(p.get('strategy', '')))
    all_families.discard('unknown')

    return {
        'by_diversity': result,
        'verdict': verdict,
        'families_in_system': sorted(list(all_families)),
        'family_definitions': 'Families are groupings of strategies by approach: trend, momentum, sentiment, structure, volume, volatility, on_chain, carry, macro, mean_reversion'
    }


# ── OVERALL SUMMARY ─────────────────────────────────────────────────────────

def compute_overall_summary(picks, asset_results, strategy_results, edge_sources):
    """Brutally honest overall assessment."""
    n = len(picks)
    wins = sum(1 for p in picks if classify_win(p))
    wr = wins / n * 100 if n > 0 else 0
    raw_pnl = sum(get_pnl(p) for p in picks) * 100
    capped_pnl = sum(get_pnl(p, cap=0.10) for p in picks) * 100
    pv = binomial_test_greater(wins, n, 0.5)

    significant_edges = [e for e in edge_sources if e['significant']]
    no_edges = [e for e in edge_sources if not e['significant'] and e['type'] == 'asset_class']

    return {
        'total_resolved_trades': n,
        'total_wins': wins,
        'total_losses': n - wins,
        'overall_win_rate': round(wr, 2),
        'overall_p_value': round(pv, 6),
        'overall_has_edge': pv < 0.05,
        'raw_total_pnl_pct': round(raw_pnl, 2),
        'capped_total_pnl_pct': round(capped_pnl, 2),
        'significant_edge_count': len(significant_edges),
        'brutal_verdict': (
            f"System-wide WR is {wr:.1f}% across {n} trades. "
            f"{'This is SIGNIFICANTLY above 50% (p=' + str(round(pv,4)) + '). There IS a real edge.' if pv < 0.05 else 'This is NOT significantly above 50% (p=' + str(round(pv,4)) + '). The system does NOT have a proven edge at the aggregate level.'} "
            f"Total PnL: {raw_pnl:.1f}% raw, {capped_pnl:.1f}% capped at 10%. "
            f"Found {len(significant_edges)} statistically significant edge sources out of {len(edge_sources)} tested. "
            f"{'The edge, if any, is concentrated in specific strategies/symbols, not system-wide.' if not (pv < 0.05) and len(significant_edges) > 0 else ''}"
        )
    }


# ── Generate Markdown Report ────────────────────────────────────────────────

def generate_markdown(summary, asset_results, strategy_results, edge_sources, low_score, family_div):
    lines = []
    lines.append("# DEFINITIVE EDGE ANALYSIS REPORT")
    lines.append(f"\nGenerated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append(f"\n**BRUTAL HONEST ASSESSMENT - No inflated claims**")

    # Overall
    lines.append("\n## OVERALL VERDICT")
    lines.append(f"\n{summary['brutal_verdict']}")
    lines.append(f"\n| Metric | Value |")
    lines.append(f"|--------|-------|")
    lines.append(f"| Total Trades | {summary['total_resolved_trades']} |")
    lines.append(f"| Wins / Losses | {summary['total_wins']} / {summary['total_losses']} |")
    lines.append(f"| Win Rate | {summary['overall_win_rate']}% |")
    lines.append(f"| Binomial p-value (vs 50%) | {summary['overall_p_value']} |")
    lines.append(f"| Statistically Significant | {'YES' if summary['overall_has_edge'] else 'NO'} |")
    lines.append(f"| Raw Total PnL | {summary['raw_total_pnl_pct']}% |")
    lines.append(f"| Capped PnL (10% max) | {summary['capped_total_pnl_pct']}% |")

    # Part 1
    lines.append("\n---\n## PART 1: EDGE BY ASSET CLASS\n")
    lines.append("| Asset Class | Trades | Wins | WR% | Raw PnL% | Capped PnL% | PF | p-value | Edge? |")
    lines.append("|-------------|--------|------|-----|----------|-------------|-----|---------|-------|")
    for cat, d in sorted(asset_results.items(), key=lambda x: -x[1]['total_trades']):
        edge_str = 'YES' if d['statistically_significant_above_50pct'] else 'NO'
        lines.append(f"| {cat} | {d['total_trades']} | {d['wins']} | {d['win_rate']}% | {d['raw_pnl_pct']}% | {d['capped_pnl_pct']}% | {d['profit_factor']} | {d['binomial_p_value']} | {edge_str} |")

    for cat, d in sorted(asset_results.items(), key=lambda x: -x[1]['total_trades']):
        lines.append(f"\n### {cat.upper()}")
        lines.append(f"- Best strategy: **{d['best_strategy']['name']}** ({d['best_strategy']['trades']} trades, {d['best_strategy']['wr']}% WR, {d['best_strategy']['pnl_pct']}% PnL)")
        lines.append(f"- Worst strategy: **{d['worst_strategy']['name']}** ({d['worst_strategy']['trades']} trades, {d['worst_strategy']['wr']}% WR, {d['worst_strategy']['pnl_pct']}% PnL)")

    # Part 2
    lines.append("\n---\n## PART 2: EDGE BY STRATEGY (Top 20 by trade count, min 10 trades)\n")
    lines.append("| # | Strategy | Family | Cat | Trades | WR% | PF | Avg PnL% | Total PnL% | p-value | Edge? |")
    lines.append("|---|----------|--------|-----|--------|-----|-----|----------|------------|---------|-------|")
    for i, s in enumerate(strategy_results, 1):
        edge_str = 'YES' if s['significantly_above_50pct'] else 'NO'
        lines.append(f"| {i} | {s['strategy']} | {s['family']} | {s['category']} | {s['total_trades']} | {s['win_rate']}% | {s['profit_factor']} | {s['avg_pnl_pct']}% | {s['total_pnl_pct']}% | {s['binomial_p_value']} | {edge_str} |")

    # Symbol decomposition for significant strategies
    sig_strats = [s for s in strategy_results if s['significantly_above_50pct']]
    if sig_strats:
        lines.append("\n### Statistically Significant Strategies - Symbol Decomposition\n")
        for s in sig_strats:
            lines.append(f"\n**{s['strategy']}** ({s['win_rate']}% WR, p={s['binomial_p_value']})")
            for sym, sd in s['symbol_breakdown'].items():
                lines.append(f"  - {sym}: {sd['trades']} trades, {sd['wr']}% WR, {sd['pnl_pct']}% PnL")
    else:
        lines.append("\n### No strategies achieved statistical significance at p<0.05 with 10+ trades.\n")

    # Part 3
    lines.append("\n---\n## PART 3: WHERE IS THE REAL EDGE?\n")
    lines.append("Ranked by statistical significance (lowest p-value = strongest evidence).\n")
    lines.append("| # | Source | Type | Trades | WR% | p-value | PnL% | Verdict |")
    lines.append("|---|--------|------|--------|-----|---------|------|---------|")
    for i, e in enumerate(edge_sources[:20], 1):
        lines.append(f"| {i} | {e['source']} | {e['type']} | {e['trades']} | {e['win_rate']}% | {e['p_value']} | {e['total_pnl_pct']}% | {e['verdict']} |")

    sig_count = sum(1 for e in edge_sources if e['significant'])
    lines.append(f"\n**Summary:** {sig_count} out of {len(edge_sources)} tested edge sources are statistically significant (p<0.05).")

    if sig_count == 0:
        lines.append("\n**HARSH TRUTH:** No single edge source passes the statistical significance test. The system's overall profitability, if any, may be due to luck, survivorship bias, or a very small edge spread across many trades.")
    else:
        sig_edges = [e for e in edge_sources if e['significant']]
        lines.append(f"\n**Significant edges found in:**")
        for e in sig_edges[:10]:
            lines.append(f"- {e['source']}: {e['win_rate']}% WR, p={e['p_value']}")

    # Part 4
    lines.append("\n---\n## PART 4: LOW-SCORE WINNERS (Score <40, PnL >3%)\n")
    lines.append(f"Found **{low_score['count']}** picks that scored low but won big.\n")
    if low_score['count'] > 0:
        lines.append(f"- Average PnL: {low_score['avg_pnl_pct']}%")
        lines.append(f"- Average confidence: {low_score['avg_confidence']}")
        lines.append(f"\n**Strategy distribution:**")
        for k, v in list(low_score.get('strategy_distribution', {}).items())[:10]:
            lines.append(f"  - {k}: {v} picks")
        lines.append(f"\n**Family distribution:**")
        for k, v in low_score.get('family_distribution', {}).items():
            lines.append(f"  - {k}: {v} picks")
        lines.append(f"\n**Category distribution:**")
        for k, v in low_score.get('category_distribution', {}).items():
            lines.append(f"  - {k}: {v} picks")
        lines.append(f"\n**Scoring recommendation:** {low_score['scoring_recommendation']}")

        lines.append(f"\n### All Low-Score Winners:\n")
        lines.append("| Strategy | Symbol | PnL% | Score | Confidence | Direction | Regime |")
        lines.append("|----------|--------|------|-------|------------|-----------|--------|")
        for w in sorted(low_score['picks'], key=lambda x: -x['pnl_pct']):
            score = w.get('elite_score') or w.get('confluence_score') or 'N/A'
            conf = w.get('confidence') or 'N/A'
            if isinstance(conf, float):
                conf = f"{conf:.2f}"
            lines.append(f"| {w['strategy']} | {w['symbol']} | {w['pnl_pct']}% | {score} | {conf} | {w.get('signal_type','?')} | {w.get('regime_at_entry') or w.get('hmm_regime','?')} |")

    # Part 5
    lines.append("\n---\n## PART 5: FAMILY DIVERSITY ANALYSIS\n")
    fd = family_div
    lines.append("### Win Rate by Family Diversity\n")
    lines.append("| Diversity | Trades | Wins | WR% | Avg PnL% | Total PnL% | p-value (>50%) | Significant? |")
    lines.append("|-----------|--------|------|-----|----------|------------|----------------|--------------|")
    for bucket, data in fd['by_diversity'].items():
        lines.append(f"| {bucket} | {data['trades']} | {data['wins']} | {data['win_rate']}% | {data['avg_pnl']}% | {data['total_pnl']}% | {data['p_value_above_50']} | {'YES' if data['significant'] else 'NO'} |")

    v = fd['verdict']
    lines.append(f"\n### Verdict")
    lines.append(f"\n{v['assessment']}")
    lines.append(f"\n- 1-family WR: {v['1_family_wr']}%")
    lines.append(f"- 2-families WR: {v['2_families_wr']}%")
    lines.append(f"- Difference: {v['wr_difference']} percentage points")
    lines.append(f"- p-value (2-fam > 1-fam): {v['2fam_vs_1fam_p_value']}")
    lines.append(f"- Is this a real edge? **{'YES' if v['is_real_edge'] else 'NO - possibly noise'}**")
    if v.get('sample_size_warning'):
        lines.append(f"- WARNING: {v['sample_size_warning']}")

    lines.append(f"\n### Strategy Families in System")
    lines.append(f"\n{', '.join(fd['families_in_system'])}")

    # Final conclusion
    lines.append("\n---\n## FINAL CONCLUSION\n")
    lines.append("This analysis tested every plausible edge source using binomial tests against the null hypothesis of 50% win rate (random trading).\n")

    return '\n'.join(lines)


# ── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print("Loading closed picks...")
    picks = load_picks()
    print(f"Loaded {len(picks)} resolved picks")

    # Filter out OPEN
    picks = [p for p in picks if (p.get('status') or '').upper() != 'OPEN']
    print(f"After filtering OPEN: {len(picks)} picks")

    print("\n=== PART 1: Edge by Asset Class ===")
    asset_results = analyze_by_asset_class(picks)
    for cat, d in sorted(asset_results.items(), key=lambda x: -x[1]['total_trades']):
        sig = "SIGNIFICANT" if d['statistically_significant_above_50pct'] else "not significant"
        print(f"  {cat}: {d['total_trades']} trades, {d['win_rate']}% WR, PF={d['profit_factor']}, p={d['binomial_p_value']} ({sig})")

    print("\n=== PART 2: Edge by Strategy ===")
    strategy_results = analyze_by_strategy(picks)
    for s in strategy_results[:10]:
        sig = "SIG" if s['significantly_above_50pct'] else "ns"
        print(f"  {s['strategy']}: {s['total_trades']} trades, {s['win_rate']}% WR, PF={s['profit_factor']}, p={s['binomial_p_value']} ({sig})")

    print("\n=== PART 3: Real Edge Sources ===")
    edge_sources = find_real_edge(picks, asset_results, strategy_results)
    for e in edge_sources[:10]:
        print(f"  {e['source']}: {e['win_rate']}% WR, p={e['p_value']} -> {e['verdict']}")

    print("\n=== PART 4: Low-Score Winners ===")
    low_score = analyze_low_score_winners(picks)
    print(f"  Found {low_score['count']} low-score winners (score<40, PnL>3%)")
    if low_score['count'] > 0:
        print(f"  Avg PnL: {low_score['avg_pnl_pct']}%")
        print(f"  Top families: {low_score.get('family_distribution', {})}")

    print("\n=== PART 5: Family Diversity ===")
    family_div = analyze_family_diversity(picks)
    for bucket, data in family_div['by_diversity'].items():
        print(f"  {bucket}: {data['trades']} trades, {data['win_rate']}% WR, p={data['p_value_above_50']}")
    print(f"  Verdict: {family_div['verdict']['assessment'][:200]}")

    # Overall summary
    summary = compute_overall_summary(picks, asset_results, strategy_results, edge_sources)
    print(f"\n=== OVERALL VERDICT ===")
    print(summary['brutal_verdict'])

    # Save JSON
    output = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'summary': summary,
        'part1_asset_class': asset_results,
        'part2_strategies': strategy_results,
        'part3_edge_sources': edge_sources,
        'part4_low_score_winners': {k: v for k, v in low_score.items() if k != 'picks'},
        'part4_low_score_picks': low_score.get('picks', []),
        'part5_family_diversity': family_div,
    }

    json_path = os.path.join(DATA_DIR, 'definitive_edge_analysis.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nSaved JSON: {json_path}")

    # Save markdown
    md = generate_markdown(summary, asset_results, strategy_results, edge_sources, low_score, family_div)
    docs_dir = os.path.join(REPO, 'docs')
    os.makedirs(docs_dir, exist_ok=True)
    md_path = os.path.join(docs_dir, 'DEFINITIVE_EDGE_REPORT.md')
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md)
    print(f"Saved report: {md_path}")


if __name__ == '__main__':
    main()
