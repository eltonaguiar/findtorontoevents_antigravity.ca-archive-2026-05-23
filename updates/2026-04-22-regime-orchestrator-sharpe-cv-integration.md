# Regime Orchestrator + Sharpe CV Integration
**Date:** 2026-04-22  
**Branch:** `feat/ship-week-integrations-2026-04-21`  
**Status:** ✅ Verified — all three files compile cleanly

---

## What Was Built

### 1. `alpha_engine/regime_orchestrator.py` — Unified 4-Layer Cascade

**Purpose:** Cascades four independent regime classifiers into a single `RegimeState` dataclass consumed by `production_scanner.py`.

**The Four Layers:**

| Layer | Module | Output | Feeds |
|---|---|---|---|
| 1 (HMM) | `hmm_regime.py` | `hmm_regime` ∈ {BULL, BEAR, CHOP} + probabilities | Kelly position sizing (signed score adj) |
| 2 (Technical) | `regime_detector.py` | `tech_regime` ∈ {TRENDING_UP, TRENDING_DOWN, MEAN_REVERTING, HIGH_VOLATILITY, CRISIS} | Strategy compatibility filtering |
| 3 (Composite) | `regime_router.py` | `composite_regime` ∈ {RISK_ON, RISK_OFF, NEUTRAL, VOLATILE} | Strategy family sizing boosts |
| 4 (Position Limits) | `regime_position_sizer.py` | `max_long`, `max_short` hard caps | Position-count enforcement |

**Key Design Decisions:**
- **Defer all imports** at module level (wrapped in `try/except`) — prevents import cost on every scan; unavailable modules are logged and gracefully skipped
- **5-minute TTL cache** — avoids redundant Binance/Fear & Greed API calls within the same scanner run
- **`apply_to_picks()`** method mutates the picks list with 5 regime tags: `hmm_score_adjustment`, `sizing_multiplier` (boosted by composite regime), `regime_composite`, `_regime_blocked` (position limit exceeded), `_regime_incompatible` (strategy/tech mismatch with 0.70× confidence dampen)
- **Fallback chain** for each layer: try module → except → use HMM-based defaults (e.g., `max_long=6/max_short=2` for BULL)

**`RegimeState` Dataclass Fields:**
```
composite_regime, composite_confidence  — Layer 3 voting output
hmm_regime, hmm_confidence, hmm_probabilities, hmm_score_adjustment  — Layer 1
tech_regime, tech_confidence, tech_sub_regimes, tech_direction  — Layer 2
max_long, max_short, recommendation  — Layer 4 hard caps
strategy_affinity, regime_alignment_map  — family-level boost maps
regime_score_adj  — signed HMM adjustment (bull=+, bear=-)
sources_used, timestamp, cache_ttl_seconds
```

**Known quirks:**
- `regime_score_adj` on `RegimeState` is computed but not directly consumed in `apply_to_picks` — the value flows through `hmm_score_adjustment['final']` on each pick instead. Both fields exist for downstream visibility.
- Blocked picks (position cap exceeded) are **returned with a flag** (`_regime_blocked=True`) rather than filtered out — downstream gates still apply to them.

---

### 2. `alpha_engine/walkforward_validator.py` — Cross-Window Sharpe CV (Overfit Detector)

**Purpose:** Detects overfit strategies by measuring variance of OOS Sharpe across rolling walk-forward windows. Based on Lopez de Prado *AFML* Ch.7.

**`wf_sharpe_cv` metric:**
- **CV < 0.30 → STABLE** (green)
- **CV 0.30–0.60 → MODERATE** (yellow)
- **CV > 0.60 → UNSTABLE** (red — overfit flag triggered)

**Key design decision — uses actual fold data as PRIMARY path:**
- `walk_forward_validate()` passes `folds_detail` (list of per-fold dicts with `test_sharpe`, `test_start`, `test_end`) to `_sharpe_variance_cv()` as `folds_detail` parameter
- `_sharpe_variance_cv()` extracts OOS Sharpe values directly from fold indices, ensuring CV reflects the **exact same windows** as the WF validation — NOT a separate re-windowing
- Falls back to its own internal rolling windows only when `folds_detail` has fewer than 2 windows (requires ≥25 trades for fallback)

**Kelly-fraction stability:**
- Computes Kelly% per OOS window: `mean_pnl / variance_pnl`, clamped to [0, 1]
- CV of Kelly% across windows indicates position-sizing consistency
- **Kelly CV thresholds differ from Sharpe CV:** 0.25 (not 0.30) for STABLE, 0.50 for MODERATE, >0.50 for UNSTABLE
- **Kelly CV = 999** means the mean Sharpe across OOS windows is near-zero relative to its std (`abs(mean/mean) > 1e-9 → 999.0`). This signals the strategy has near-zero average OOS Sharpe — NOT near-zero variance. When all OOS windows produce similarly poor Sharpe values, the strategy's edge is unreliable but not necessarily overfit.

**Overfit flag logic:**
```python
overfit_flag = sharpe_cv > 0.60 or (sharpe_mean < -0.5 and n_windows >= 3)
```
Requires ≥3 windows for negative-mean trigger to avoid false positives on tiny samples.

---

### 3. `alpha_engine/production_scanner.py` — Wired at Step 4k2

**Placement:** Runs **after** the existing `REGIME ROUTER` step (step 4k), **before** `4k CRITICAL ML FIX`

```python
# 4k2. Regime Orchestrator -- unified 4-layer cascade (HMM+tech+composite+position-limits)
if _REGIME_ORCHESTRATOR is not None:
    try:
        print(f'  [REGIME ORCH] Cascading 4 regime layers on {len(active)} picks...')
        if active:
            active = _REGIME_ORCHESTRATOR.apply_to_picks(active)
            state = _REGIME_ORCHESTRATOR.get_state()
            print(f'  [REGIME ORCH] composite={state.composite_regime} '
                  f'HMM={state.hmm_regime}({state.hmm_confidence:.0%}) '
                  f'maxL={state.max_long} maxS={state.max_short}')
    except Exception as _e:
        print(f'  [REGIME ORCH] Failed (non-fatal): {_e}')
```

**All regime calls are non-fatal** — scanner continues if orchestrator is unavailable.

---

## Root Causes Identified & Fixed During Implementation

### Issue 1: `hmm_regame` typo (causes `AttributeError` at runtime)
- **Root cause:** Multiple fix scripts with escaped-quote f-strings caused the variable name to be mangled
- **Fix:** Used local variables (`bull_p`, `bear_p`, `adj_label`, etc.) to avoid embedding single quotes inside single-quoted f-strings
- **Lesson:** Avoid writing `f-string with 'embedded' quotes` — use local variables or triple-quoted strings instead

### Issue 2: Indentation corruption in `main()` function
- **Root cause:** The `bull_p`/`bear_p`/`chop_p` block had 8-space indentation while the rest of the function used 4 spaces, causing a cascade of `IndentationError` on all subsequent `print()` calls
- **Fix:** Rewrote the entire `main()` function with consistent 4-space indentation
- **Lesson:** When fixing multi-line blocks in large files, rewrite the entire affected function rather than doing line-by-line replacements

### Issue 3: Dead imports in `regime_orchestrator.py`
- **Root cause:** `check_position_allowed` and `pos_sizer_regime` were imported at module level but never used (the code used direct imports inside `_compute_state` instead)
- **Fix:** Replaced with `REGIME_LIMITS, REGIME_RECOMMENDATIONS` imports; removed the `Any` import from `typing` (never used)

### Issue 4: Unguarded `compute_regime_boost` call in `apply_to_picks`
- **Root cause:** `compute_regime_boost(family, state.composite_regime) if _REGIME_ROUTER_AVAILABLE else 1.0` is valid but inconsistent with the block-guarded pattern in `_compute_state()`
- **Fix:** Changed to explicit `if/else` block with proper `_REGIME_ROUTER_AVAILABLE` guard

### Issue 5: Silent default in `_is_compatible` when detector unavailable
- **Root cause:** Function returned `True` (allow strategy) with no logging when `is_strategy_compatible` couldn't be imported
- **Fix:** Added `logger.debug()` call documenting the permissive fallback; added inline comment explaining downstream gates still apply

### Issue 6: Missing timeout in `_fetch_btc_prices`
- **Root cause:** `urllib.request.urlopen(req)` had no timeout, risking indefinite hang on network failure
- **Fix:** Added `timeout=15` parameter

### Issue 7: Sharpe CV using separate re-windowing instead of actual fold data
- **Root cause:** `_sharpe_variance_cv` was computing its own rolling windows internally rather than using the `test_sharpe` values already computed per fold in `walk_forward_validate`
- **Fix:** Added `folds_detail` parameter; primary path extracts OOS Sharpe and PnL slices directly from fold indices

---

## Sharpe CV Results — Key Findings

**Most strategies lack sufficient OOS fold data** (17/40 show `—` because they have < 2 walk-forward test windows). This means `wf_sharpe_cv` can only be computed for strategies with sufficient rolling-window history (primarily crypto/FOREX with 50+ trades).

**Biggest overfit flags (UNSTABLE, CV > 0.60):**
- `cta_commodity_momentum_term` — CV=42.777 (wildly inconsistent OOS Sharpe)
- `Bollinger MR` — CV=17.098
- `luxalgo_confluence` — CV=4.854
- `st_obv_support_divergence` — CV=3.564
- `non_crypto_consensus` — CV=2.499 (ranked #14 despite high final_score)
- `Breakout Momentum` — CV=2.077
- `st_fear_greed_contrarian` — CV=1.409

**Strategies passing stability gate:**
- `st_atr_vol_breakout` — CV=0.129 (STABLE) but weak final_score=0.1365
- `ensemble` — CV=0.193 (STABLE) but also flagged due to negative OOS Sharpe mean
- `rsi_bounce` — CV=0.550 (MODERATE)

**Notable false positive risk:** `forex_rsi2_mean_reversion` — ranked #8 by final_score (0.5468) with 532 trades and 51.7% OOS consistency, but flagged UNSTABLE (CV=0.898). High trade count masks severe cross-window Sharpe instability — its edge is real but unreliable across different market conditions.

---

## Files Modified / Created (from this session)

| File | Change |
|---|---|
| `alpha_engine/regime_orchestrator.py` | **New** — unified 4-layer regime state |
| `alpha_engine/walkforward_validator.py` | Modified — added `_sharpe_variance_cv()` with `folds_detail` primary path |
| `alpha_engine/production_scanner.py` | Modified — added `RegimeOrchestrator` import + `4k2` step |
| `alpha_engine/audit_integration_bridge.py` | **New** — audit bridge (untracked, git status) |
| `alpha_engine/finrl_agent.py` | **New** — FinRL agent (untracked) |
| `alpha_engine/hifi_backtest.py` | **New** — HiFi backtest (untracked) |
| `alpha_engine/market_making.py` | **New** — market making (untracked) |
| `alpha_engine/multi_exchange_executor.py` | **New** — multi-exchange executor (untracked) |

> Run `git status` to see the full list of new untracked files from this sprint.

## Files to Audit Next (from Mercury 2 integration report)

These gaps remain from the audit framework — future agents should address in order:

1. **Forward Validator** — `alpha_engine/forward_validator.py` wraps all picks in dummy TP/SL/time_exit before checking quality gates; needs `real_exit_strategy` support
2. **ML Cross-validation** — `alpha_engine/smart_picks_engine.py` needs nested walk-forward CV for ML models
3. **Asset-class routing** — non-crypto picks (FOREX, equities, commodities) don't get regime classification; HC threshold logic is hardcoded per asset class
4. **Kelly fractional sizing** — `alpha_engine/kelly_sizer.py` lacks regime-aware Kelly that reduces size during volatile regime
5. **VaR enforcement** — `alpha_engine/var_enforcer.py` is called but doesn't update pick confidence when VaR breach is detected
6. **Strategy mutation** — `_generate_mutations()` in `walkforward_validator.py` produces overlapping mutations

---

## How Other Agents Should Use This

### Using `RegimeOrchestrator` in new code:
```python
from alpha_engine.regime_orchestrator import RegimeOrchestrator

orch = RegimeOrchestrator(cache_ttl=300)
state = orch.get_state()

print(state.composite_regime)   # RISK_ON / RISK_OFF / NEUTRAL / VOLATILE
print(state.hmm_regime)         # BULL / BEAR / CHOP
print(state.max_long, state.max_short)  # Position caps
```

### Applying regime state to picks:
```python
enhanced = orch.apply_to_picks(picks)
# Picks now have: hmm_score_adjustment, sizing_multiplier (boosted),
# _regime_blocked, _regime_incompatible, regime_composite, etc.
```

### Accessing Sharpe CV data from walk-forward results:
```python
import json
with open('alpha_engine/data/walkforward_results.json') as f:
    results = json.load(f)

for strat in results['strategies']:
    if strat.get('wf_sharpe_cv') is not None:
        print(f'{strat['strategy']}: CV={strat['wf_sharpe_cv']}, '
              f'stability={strat['wf_sharpe_stability']}, '
              f'overfit={strat['wf_overfit_flag']}')
```

### Key invariant for future agents:
- **Never edit `production_scanner.py` with `str_replace`** — the file is 219K+ chars and exceeds the 100K limit. Use Python scripts with `open()`/`write()` for targeted changes.
- When adding regime-related modules, add their path to `.github/workflows/audit-dashboard.yml` `paths:` list for auto-deployment on push to main.