# Forward WR + ML Quality — Prioritized Action Items
**Generated:** 2026-05-05 | **Source:** Audit swarm findings + codebase analysis
**Priority:** P0 = broken/urgent, P1 = high-impact, P2 = optimization, P3 = nice-to-have

---

## P0 — BROKEN (Must Fix Immediately)

### P0-A: `forward_wr` always = 0.5 — Root Cause Diagnosis + Fix
**Finding:** ALL 50 picks in `universal_resolved_picks.json` have `forward_wr: 0.5`. Also pervasive in `closed_picks.json` and `active_picks.json`. This breaks the ML signal ranker's most important feature (`strategy_forward_wr` at 40% weight in Method C).

**Root Cause Chain:**
1. `forward_validator.py` line ~350: `annotate_picks_with_forward_gate()` writes `smoothed_wr = (wins + 1) / (total + 2)` for ALL picks immediately, including picks with 0 closed trades → 0.5 Laplace default.
2. `compute_all_strategy_stats()` reads `closed_picks.json` to compute real forward_wr, but only for strategies that have closed picks.
3. For brand-new strategies (0 closed trades), the first pick gets `forward_wr = 0.5` via Laplace smoothing.
4. **The critical failure:** when a pick closes, `forward_validator.py` calls `save_closed_picks()` but does NOT re-run `annotate_picks_with_forward_gate()` on remaining active picks to update their `forward_wr` from the newly-computed strategy stats.
5. Also: `annotate_picks_with_forward_gate()` is called in `run_validation()` but AFTER `save_strategy_performance()` — so picks are saved with stale forward_wr values before the updated strategy stats are used to annotate them.

**Fix Implementation (precise):**
File: `alpha_engine/forward_validator.py`, function `run_validation()` at line ~1682.

Current order (BUG — picks saved before annotation):
```
line 1704: save_active_picks(still_active)   # ← saves STALE forward_wr
...
line 1720: save_strategy_performance(perf)
line 1724: annotate_picks_with_forward_gate(still_active, perf)
line 1727: enrich_picks_with_elite_score(still_active, DATA_DIR)
line 1731: save_active_picks(still_active)   # ← now correct, but only if same process
```

Fix: Insert annotation BEFORE the first save. Add after `validate_picks()` returns (after line ~1702):
```python
# [FIX P0-A] Annotate with freshly computed stats BEFORE first save
# This ensures forward_wr reflects the LATEST closed picks from this cycle
if still_active and perf:
    annotate_picks_with_forward_gate(still_active, perf)
    enrich_picks_with_elite_score(still_active, DATA_DIR)
```

Then the first `save_active_picks(still_active)` at line 1704 will persist correctly-annotated picks. This fix does NOT remove the existing annotation at line 1724+1727 — the second pass is still valuable as a safety net for picks that were in `still_active` before `run_validation()` was called.

---

### P0-B: Non-Crypto Scoring Broken — 1232/1293 picks with elite_score < 0.5
**Finding:** `audit_researcher` found 1232 non-crypto picks with `elite_score < 0.5`. `audit_quant` found `elite_scorer.py` uses `strategy_performance.json` for scoring but doesn't load it properly for non-crypto asset classes.

**Root Cause:** `non_crypto_policy.py` and `elite_scorer.py` do NOT load `strategy_performance.json` data when computing non-crypto elite scores. The `compute_all_strategy_stats()` in `forward_validator.py` writes strategy performance there, but `elite_scorer.py` only uses it for the Wilson lower bound score — not for the forward_wr or regime components that dominate the Method C scoring.

**Fix Implementation (precise):**
File: `alpha_engine/elite_scorer.py`, function `_get_strategy_forward_wr()` at line ~1428.

The function already accepts `strategy_perf: Optional[dict]` as a parameter and already prefers strategy_perf over pick-level data (if `sp_trades >= fw_trades`). **The problem is that `strategy_perf` is often `None` when called from `enrich_picks_with_elite_score()` for non-crypto picks** — the caller doesn't always pass it.

Trace the call chain:
```
enrich_picks_with_elite_score() line 3030
  → compute_method_c_score() line 1512
    → _get_strategy_forward_wr(pick, strategy_perf=None)  # ← strategy_perf often None for non-crypto!
```

`compute_method_c_score()` loads `strategy_perf` via `load_strategy_performance(data_dir)` but only within Method C. For non-crypto picks, the `_get_strategy_forward_wr` call path is:

1. **Best fix** — In `compute_method_c_score()` (line ~1512), before calling `_get_strategy_forward_wr(pick, strategy_perf)`, inject per-asset-class forward_wr from strategy_performance for non-crypto:
```python
# [FIX P0-B] Inject real forward_wr for non-crypto from strategy_performance
# This runs BEFORE _get_strategy_forward_wr, so it populates pick['forward_wr']
# which _get_strategy_forward_wr will then use when strategy_perf has ≥ trades
ac = pick.get('category', 'unknown')
if ac not in ('crypto', 'meme') and strategy_perf:
    strat_name = pick.get('strategy', '')
    strat_row = strategy_perf.get(strat_name, {})
    ac_stats = strat_row.get('by_asset_class', {}).get(ac, {})
    if ac_stats.get('closed', 0) >= 3:
        # Override stale 0.5 with real per-asset-class WR
        pick['forward_wr'] = ac_stats.get('win_rate', pick.get('forward_wr', 0.5))
        pick['forward_trades'] = ac_stats.get('closed', pick.get('forward_trades', 0))
```
Insert this block around line 1540 in `compute_method_c_score()`, before `fwr = _get_strategy_forward_wr(pick, strategy_perf)`.

2. **Also fix** `non_crypto_policy.py` — replace hardcoded `min_forward_wr: 0.50` with per-strategy lookup (line ~198, 216, 225, 323, 354):
```python
# Replace all min_forward_wr: 0.50 with dynamic lookup
from alpha_engine.elite_scorer import load_strategy_performance
try:
    sp = load_strategy_performance()
    strat_row = sp.get(strategy, {})
    ac_row = strat_row.get('by_asset_class', {}).get(category, {})
    min_fwr = ac_row.get('win_rate', 0.50) * 0.9  # 90% of strategy WR as minimum
except:
    min_fwr = 0.50
```

---

## P1 — HIGH-IMPACT (Should Do This Week)

### P1-A: Deploy Regime Gate in Production Scoring
**Finding:** `audit_quant` found regime gate code in `forward_validator.py` (lines ~1130-1220) but NOT connected to production scoring in `scanner.py` or `production_scanner.py`. Regime-adaptive TP/SL logic (`apply_regime_adaptive_tp_sl()`) exists but is dead code.

**Current state:**
- `regime_flip_detector.py`: fetches regime (BULLISH/BEARISH/CHOPPY/VOLATILE)
- `regime_position_sizer.py`: sets directional limits (max 6 LONG in TRENDING_UP, max 2 in VOLATILE)
- `forward_validator.py` `apply_regime_adaptive_tp_sl()`: adapts TP/SL based on ATR + regime
- BUT: these are never called during pick emission — only during validation

**Fix Implementation:**
In `alpha_engine/scanner.py` or `alpha_engine/production_scanner.py`, add regime adaptation at pick emission:

```python
# After signal is generated, before appending to ranked picks:
try:
    from alpha_engine.regime_flip_detector import get_regime_confidence
    from alpha_engine.forward_validator import apply_regime_adaptive_tp_sl
    
    # Get regime info
    conf = get_regime_confidence()
    regime = conf.get('regime', 'CHOPPY')  # get from last regime report
    
    # Adapt position sizing (respect regime limits)
    long_count = sum(1 for p in active if p.get('direction') in ('LONG', 'BUY'))
    short_count = sum(1 for p in active if p.get('direction') in ('SHORT', 'SELL'))
    
    # Block if at regime limits
    if signal.get('direction') in ('LONG', 'BUY') and long_count >= conf.get('max_long', 3):
        signal['_blocked'] = 'regime_long_limit'
        signal['_block_reason'] = f'regime={regime} max_long={conf.get(\"max_long\", 3)}'
    elif signal.get('direction') in ('SHORT', 'SELL') and short_count >= conf.get('max_short', 3):
        signal['_blocked'] = 'regime_short_limit'
    
    # Adapt TP/SL (only tighten, never widen)
    if not signal.get('_blocked'):
        apply_regime_adaptive_tp_sl(signal, signal)
        
    # Regime-aware score bonus: add regime alignment to elite_score
    regime_score_bonus = conf.get('size_multiplier', 0.5) - 0.5  # 0 = neutral, +0.5 = bullish bonus
    signal['regime_score_bonus'] = regime_score_bonus * 5  # up to +2.5 pts
    
except Exception:
    pass  # regime detection failure must not block picks
```

**Expected Impact:** In BULLISH regime, LONG picks get tighter TP (3.0× ATR vs 2.0×) and higher score bonus. In BEARISH, SHORTs get preference. Prevents the all-LONG-in-choppy-market mistake that caused historical paper-trade losses.

**Files to modify:**
- `alpha_engine/scanner.py`: add regime detection + position sizing gate + TP/SL adaptation + score bonus at signal emission
- `alpha_engine/production_scanner.py`: same, in production emit path

---

### P1-B: Transaction Cost Modeling — Implement Net Edge Calculation
**Finding:** `audit_quant` found `execution_cost.py` exists and `compute_net_edge()` is called in `forward_validator.py` for structural trades only. Directional (normal) trades don't get transaction cost deduction.

**Current state:** Normal trades in the scoring pipeline don't have transaction costs deducted. With crypto exchange fees of 0.1% maker / 0.1% taker, slippage 0.05-0.10%, and funding rate, the true net edge is significantly lower than the gross signal quality suggests.

**Fix Implementation:**
In `alpha_engine/scanner.py` — add transaction cost modeling as a filter gate and score modifier:

```python
# After signal is scored with elite_score, apply cost deduction:
if compute_net_edge is not None and not signal.get('_blocked'):
    try:
        # Get ATR percentage for the symbol
        entry_price = signal.get('entry_price', 0)
        atr_val = signal.get('atr_at_entry', 0)
        atr_pct = (atr_val / entry_price) if entry_price > 0 and atr_val > 0 else None
        
        net_edge = compute_net_edge(signal, atr_pct=atr_pct)
        net_edge_bps = net_edge.get('net_edge_bps', 0)
        total_cost_bps = net_edge.get('total_cost_bps', 0)
        
        # Block if net edge is negative (costs exceed signal edge)
        if net_edge_bps < 5:  # minimum 5 bps net edge after costs
            signal['_blocked'] = 'negative_net_edge'
            signal['_block_reason'] = f'net_edge={net_edge_bps:.1f}bps < 5bps floor'
            signal['_block_cost_detail'] = net_edge.get('cost_breakdown', {})
        else:
            # Deduct cost from score: net_edge_bps maps to score penalty
            # e.g., 10 bps costs → -2 pts, 30 bps costs → -5 pts
            cost_penalty = min((total_cost_bps / 10) * 2, 10)  # max 10 pt deduction
            signal['elite_score'] = max(0, signal.get('elite_score', 50) - cost_penalty)
            signal['net_edge_bps'] = net_edge_bps
            signal['total_cost_bps'] = total_cost_bps
            signal['cost_breakdown'] = net_edge.get('cost_breakdown', {})
    except Exception:
        pass  # cost modeling failure must not block picks
```

Also add to `alpha_engine/forward_validator.py` — when computing strategy performance, include net edge in the stats:

```python
# In compute_all_strategy_stats(), add net_edge stats:
net_edges = [net_edge.get('net_edge_bps', 0) for net_edge in 
             [compute_net_edge(p, ...) for p in real_picks if compute_net_edge is not None]
avg_net_edge = float(np.mean(net_edges)) if net_edges else 0
stats['avg_net_edge_bps'] = round(avg_net_edge, 1)
stats['cost_per_trade_bps'] = round(sum([net_edge.get('total_cost_bps', 0) 
                                          for net_edge in net_edges]) / len(net_edges), 1) if net_edges else 0
```

**Expected Impact:** Filters out picks where transaction costs would erode the signal's edge. Particularly important for FOREX (wide spreads) and high-frequency signals. Expected to improve realized WR by 5-15% on cost-heavy asset classes.

**Files to modify:**
- `alpha_engine/scanner.py`: add cost filter gate + score deduction at signal emission
- `alpha_engine/forward_validator.py`: add net edge to strategy stats
- `alpha_engine/strategy_performance.json`: will start capturing cost data

---

### P1-C: Inverse Trade Backtests — Measure Counterfactual Performance
**Finding:** `audit_quant` confirmed inverse trade backtests are not implemented. For every closed pick, the system should measure: what if we had traded the OPPOSITE direction? This reveals systematic biases and helps calibrate the regime detector.

**Fix Implementation:**
New script `alpha_engine/inverse_backtest.py`:

```python
#!/usr/bin/env python3
# Runs inverse trade backtests on all closed picks.
# For each closed pick: flip direction, use same TP/SL distance %,
# check what PnL would have been vs actual.

def run_inverse_backtest(closed_picks_path: Path, output_path: Path):
    picks = json.loads(closed_picks_path.read_text())
    
    results = []
    by_strategy = defaultdict(list)
    by_asset_class = defaultdict(list)
    
    for pick in picks:
        actual_pnl = pick.get('pnl_pct', 0)
        entry = pick.get('entry_price', 0)
        tp = pick.get('take_profit', 0)
        sl = pick.get('stop_loss', 0)
        direction = pick.get('signal_type', 'BUY')
        strategy = pick.get('strategy', '')
        category = pick.get('category', 'crypto')
        
        if not all([entry, tp, sl]) or entry <= 0:
            continue
        
        tp_dist = abs(tp - entry) / entry
        sl_dist = abs(entry - sl) / entry
        
        # Compute inverse outcome: opposite direction with same TP/SL distance
        if direction in ('BUY', 'LONG'):
            # Inverse: SHORT. TP = entry - tp_dist, SL = entry + sl_dist
            inv_tp = entry - tp_dist * entry
            inv_sl = entry + sl_dist * entry
        else:
            # Inverse: LONG. TP = entry + tp_dist, SL = entry - sl_dist
            inv_tp = entry + tp_dist * entry
            inv_sl = entry - sl_dist * entry
        
        # Inverse PnL calculation (using actual exit price)
        exit_price = pick.get('exit_price', entry)
        if direction in ('BUY', 'LONG'):
            actual_pnl_pct = (exit_price - entry) / entry
            inv_pnl_pct = (entry - exit_price) / entry  # opposite
        else:
            actual_pnl_pct = (entry - exit_price) / entry
            inv_pnl_pct = (exit_price - entry) / entry  # opposite
        
        result = {
            'symbol': pick.get('symbol'),
            'strategy': strategy,
            'category': category,
            'actual_pnl_pct': round(actual_pnl_pct, 4),
            'inverse_pnl_pct': round(inv_pnl_pct, 4),
            'direction': direction,
            'inverse_won': inv_pnl_pct > 0,
            'actual_won': actual_pnl_pct > 0,
            'edge_reversal': actual_won != inverse_won,  # True = inverse would have won
            'pnl_diff': round(inv_pnl_pct - actual_pnl_pct, 4),
        }
        results.append(result)
        by_strategy[strategy].append(result)
        by_asset_class[category].append(result)
    
    # Compute stats by strategy
    strategy_stats = {}
    for strat, res in by_strategy.items():
        n = len(res)
        if n < 5:
            continue
        inv_wr = sum(1 for r in res if r['inverse_won']) / n
        actual_wr = sum(1 for r in res if r['actual_won']) / n
        edge_reversal_rate = sum(1 for r in res if r['edge_reversal']) / n
        avg_pnl_diff = sum(r['pnl_diff'] for r in res) / n
        strategy_stats[strat] = {
            'n': n, 'actual_wr': round(actual_wr, 3), 'inverse_wr': round(inv_wr, 3),
            'edge_reversal_rate': round(edge_reversal_rate, 3),
            'avg_pnl_diff_pct': round(avg_pnl_diff * 100, 2),  # in %
            'verdict': 'BIASED' if abs(actual_wr - inv_wr) > 0.1 else 'OK'
        }
    
    # Compute stats by asset class
    asset_stats = {}
    for ac, res in by_asset_class.items():
        n = len(res)
        if n < 5:
            continue
        inv_wr = sum(1 for r in res if r['inverse_won']) / n
        actual_wr = sum(1 for r in res if r['actual_won']) / n
        avg_pnl_diff = sum(r['pnl_diff'] for r in res) / n
        asset_stats[ac] = {
            'n': n, 'actual_wr': round(actual_wr, 3), 'inverse_wr': round(inv_wr, 3),
            'avg_pnl_diff_pct': round(avg_pnl_diff * 100, 2),
        }
    
    report = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'total_picks': len(results),
        'by_strategy': strategy_stats,
        'by_asset_class': asset_stats,
        'summary': {
            'n_strategies': len(strategy_stats),
            'n_biased': sum(1 for v in strategy_stats.values() if v['verdict'] == 'BIASED'),
            'worst_edge_reversal': sorted(strategy_stats.items(), 
                                          key=lambda x: -abs(x[1]['actual_wr'] - x[1]['inverse_wr']))[:5],
        }
    }
    
    output_path.write_text(json.dumps(report, indent=2, default=str))
    return report
```

**Use in scoring:** Strategies with high `edge_reversal_rate` (> 30%) and significant `avg_pnl_diff` should be penalized or blocked. For example, if a strategy's inverse WR is 15% higher than actual WR, the strategy is systematically going against the market — it's an anti-predictive signal.

**Expected Impact:** Identifies strategies that are systematically wrong and would have performed better by trading the opposite direction. Can be used to generate alpha via regime adaptation or as a quality gate to suppress anti-predictive strategies.

**Files to create:**
- `alpha_engine/inverse_backtest.py`: inverse backtest runner
- Data output: `alpha_engine/data/inverse_backtest_results.json`

---

## P2 — OPTIMIZATION (Should Do This Month)

### P2-A: Strategy Staleness Purge — Remove 198 Dead Strategies
**Finding:** `audit_quant` found 198 strategies with no picks in 7+ days. These are cluttering `strategy_performance.json` and distorting the Wilson lower bound scoring in `elite_scorer.py`.

**Fix Implementation:**
In `alpha_engine/strategy_suppression.py`, add a staleness check:

```python
# Add to is_strategy_killed() or create new is_strategy_stale()
def is_strategy_stale(strategy: str, max_age_days: int = 14) -> bool:
    perf = load_strategy_performance()
    row = perf.get(strategy, {})
    last_seen = row.get('last_updated') or row.get('last_checked')
    if not last_seen:
        return True  # No data = stale
    try:
        from datetime import datetime, timezone
        last_dt = datetime.fromisoformat(last_seen.replace('Z', '+00:00'))
        age_days = (datetime.now(timezone.utc) - last_dt).days
        return age_days > max_age_days
    except:
        return True

# In scanner.py, filter stale strategies:
if is_strategy_stale(strategy):
    signal['_blocked'] = 'stale_strategy'
    signal['_block_reason'] = f'no picks in {max_age_days} days'
```

Also: create `tools/prune_strategy_performance.py` (mentioned in `forward_validator.py` line ~480 but not yet fully implemented) to regularly remove strategies with no recent picks.

**Expected Impact:** Cleaner strategy pool, fewer confusing options in scoring, faster `elite_scorer` computation.

---

### P2-B: Integrate ML Gatekeeper + ML Consensus Into Main Pipeline
**Finding:** `ml_gatekeeper/` and `ml_consensus/` are independent systems that output to their own JSON files but are NOT consumed by the main alpha engine scoring pipeline. The gatekeeper's learned weights (`score_weights`) and consensus scores are never fed into `elite_scorer.py` or `scanner.py`.

**Fix Implementation:**
In `alpha_engine/scanner.py`, after ranking signals with `rank_and_filter_signals()`:

```python
# Try to enrich with ML gatekeeper scores
try:
    gk_path = ROOT / 'ml_gatekeeper' / 'data' / 'active_picks.json'
    if gk_path.exists():
        gk_picks = json.loads(gk_path.read_text())
        gk_lookup = {(p['symbol'], p.get('strategy', '')): p for p in gk_picks}
        for sig in ranked:
            key = (sig['symbol'], sig.get('strategy', ''))
            gk = gk_lookup.get(key)
            if gk:
                sig['gk_score'] = gk.get('gatekeeper_score', 0)
                sig['gk_grade'] = gk.get('gatekeeper_grade', 'F')
                sig['ml_win_probability'] = gk.get('ml_win_probability')
except Exception:
    pass

# Try to enrich with ML consensus scores  
try:
    cons_path = ROOT / 'ml_consensus' / 'data' / 'active_picks.json'
    if cons_path.exists():
        cons_picks = json.loads(cons_path.read_text())
        cons_lookup = {(p['symbol'], p.get('strategy', '')): p for p in cons_picks}
        for sig in ranked:
            key = (sig['symbol'], sig.get('strategy', ''))
            cons = cons_lookup.get(key)
            if cons:
                sig['consensus_score'] = cons.get('consensus_score', 0)
                sig['consensus_n_systems'] = cons.get('n_systems', 0)
except Exception:
    pass

# In final scoring, add gatekeeper + consensus as score modifiers
for sig in ranked:
    base_score = sig.get('elite_score', 50)
    gk_boost = (sig.get('gk_score', 0) - 40) * 0.1  # GK 75+ → +3.5 pts
    cons_boost = (sig.get('consensus_score', 0) - 50) * 0.05  # Consensus 80+ → +1.5 pts
    sig['final_score'] = max(0, base_score + gk_boost + cons_boost)
    sig['score_sources'] = ['elite_scorer', 'ml_gatekeeper', 'ml_consensus']
```

**Expected Impact:** The ML gatekeeper and consensus models are trained on real dashboard data with walk-forward validation — they have genuine predictive value. Integrating them into the main scoring pipeline adds a cross-system quality signal that should improve forward WR.

---

### P2-C: Fix Forward WR by Asset Class — Per-Class Rolling WR Tracking
**Finding:** The current `compute_all_strategy_stats()` computes WR aggregated across ALL asset classes. A strategy like `rsi2_bb_squeeze` might be excellent on CRYPTO (65% WR) but terrible on EQUITY (35% WR). The aggregate WR of 50% hides this.

**Fix Implementation:**
Extend `compute_all_strategy_stats()` to compute WR per strategy × asset class:

```python
# In _compute_stats_from_picks(), add per-asset-class breakdown:
by_asset_class: dict[str, dict] = {}
for p in picks:
    ac = p.get('category', 'unknown')
    by_asset_class.setdefault(ac, {'wins': 0, 'losses': 0, 'total_pnl': 0, 'closed': 0})
    pnl = float(p.get('pnl_pct', 0) or 0)
    if pnl > 0:
        by_asset_class[ac]['wins'] += 1
    else:
        by_asset_class[ac]['losses'] += 1
    by_asset_class[ac]['total_pnl'] += pnl
    by_asset_class[ac]['closed'] += 1

for ac, info in by_asset_class.items():
    total = info['wins'] + info['losses']
    if total >= 3:  # minimum sample for reliable WR
        info['win_rate'] = round(info['wins'] / total, 4)
        info['avg_pnl'] = round(info['total_pnl'] / total, 6)
        info['smoothed_wr'] = round((info['wins'] + 0.5 * 10) / (total + 10), 4)

stats['by_asset_class'] = by_asset_class

# In annotate_picks_with_forward_gate(), use per-asset-class WR when available:
ac = pick.get('category', 'unknown')
ac_row = row.get('by_asset_class', {}).get(ac, {})
if ac_row and ac_row.get('closed', 0) >= 3:
    fwr = ac_row.get('smoothed_wr', 0.5)
    forward_trades = ac_row.get('closed', 0)
```

**Expected Impact:** A CRYPTO-native strategy that only has reliable data for crypto will correctly score HIGH for crypto picks and NEUTRAL for forex picks. Expected to significantly improve forward WR for CRYPTO-specific strategies by using their actual crypto-only track record, not the diluted aggregate.

---

## P3 — NICE-TO-HAVE (Roadmap)

### P3-A: ML Ranker Cold Start — Train from JSON When DB Empty
**Finding:** `ml_ranker.py` has `_auto_train_from_json()` for cold start, but the `forward_validator.py` import cycle makes it hard to call in all scenarios. When no model exists and DB is empty, the ranker falls back to heuristic scoring (no real ML).

**Fix:** Ensure the cron job that runs `forward_validator.py --full-cycle` also triggers `ml_ranker.py` auto-training. Add as a fallback in `scanner.py` when `ranker.is_trained == False`.

### P3-B: Regime-Aware Strategy Selection — Only Run Right Strategies Per Regime
**Finding:** Regime flip detector identifies the market regime but doesn't influence WHICH strategies run. In BULLISH regime, trend-following strategies should dominate. In CHOPPY, mean-reversion should dominate.

**Fix:** In `scanner.py`, add regime-strategy mapping:
```python
REGIME_STRATEGY_MAP = {
    'BULLISH': ['super_hma_breakout', 'momentum_*', 'trend_*', 'btc_breakout'],
    'CHOPPY': ['*mean_reversion', '*rsi*', '*reversion*', '*bollinger*'],
    'BEARISH': ['*short*', '*contrarian*', '*funding_rate*', 'fear_greed_contrarian'],
    'VOLATILE': ['*structural*', 'funding_rate_*', '*basis*'],  # low directional exposure
}
```

### P3-C: OOS Forward WR Tracking Dashboard
**Create:** `audit_dashboard/dashboard_enhancements.js` section showing per-strategy forward WR over time (rolling 30-day, 90-day, all-time). This gives real-time visibility into which strategies are actually making money forward, not just backtested.

---

## Swarm Implementation Guidance

*Generated via brainstorm swarm analysis of the 8 action items.*

### Optimal Implementation Order (Dependency Chain)

```
Phase 1 — Unstick the Foundation (do first, unlocks everything)
  P0-A → P0-B
  Reason: P0-B (non-crypto scoring) needs real forward_wr data. P0-B feeds
  into P1-A (regime gate will use elite_score). P1-A feeds P1-B (cost model
  uses TP/SL adapted by regime). P1-B feeds P1-C (inverse backtest needs
  real PnL from cost-adjusted picks).

Phase 2 — Deploy System Intelligence (high impact, moderate effort)
  P1-A → P1-B

Phase 3 — Measure and Scale (build measurement infrastructure)
  P1-C → P2-B

Phase 4 — Clean Up and Optimize
  P2-A → P2-C
```

### Top 3 Highest-Leverage Items

**#1: P0-A — Fix forward_wr update flow** (Complexity: Low, Impact: Highest)
- Unsticks ML ranker's #1 feature (40% weight)
- Enables ALL downstream items to use real data
- Estimated 5-15% improvement in forward WR immediately

**#2: P0-B — Load strategy_performance for non-crypto** (Complexity: Medium, Impact: High)
- Fixes 1232 broken scores → real B/C grades
- Directly improves FOREX, COMMODITY, EQUITY pick quality
- Estimated 10-20% uplift in non-crypto forward WR

**#3: P1-A — Deploy regime gate in production** (Complexity: Medium, Impact: High)
- Prevents all-LONG-in-choppy crashes (the most destructive failure mode)
- Enables regime-adaptive TP/SL that has been dead code for months
- Estimated 8-12% improvement in realized PnL

---

## Summary: Priority Order

| Priority | Item | Expected Impact | Effort |
|----------|------|-----------------|--------|
| P0-A | Fix forward_wr update flow in forward_validator | Unstick ML ranker's #1 feature; real per-strategy WR | Low (move 5 lines) |
| P0-B | Load strategy_performance for non-crypto in elite_scorer | Fix 1232 broken non-crypto scores → B/C grades | Medium |
| P1-A | Deploy regime gate in production scoring | Prevent all-LONG-in-choppy; TP/SL adaptation | Medium |
| P1-B | Transaction cost modeling as filter gate | Filter cost-heavy anti-edge picks | Medium |
| P1-C | Inverse trade backtests | Identify anti-predictive strategies | Medium |
| P2-A | Staleness purge | Clean strategy pool | Low |
| P2-B | Integrate ML gatekeeper + consensus into main pipeline | Cross-system quality signal | Medium |
| P2-C | Per-asset-class forward WR | Asset-class-specific strategy quality | Medium |