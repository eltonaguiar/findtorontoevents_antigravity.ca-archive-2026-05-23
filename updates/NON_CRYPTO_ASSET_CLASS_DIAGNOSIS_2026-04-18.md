# Non-Crypto Asset Class Diagnosis & Remediation Plan

**Date:** 2026-04-18  
**Scope:** Commodities, Futures, ETFs, Bonds (zero active picks); Forex, Equities/Stocks (low WR / profit factor)  
**Status:** Diagnosis complete — NO FIXES APPLIED (per user instruction)

---

## Executive Summary

The alpha_engine has **5 independent gate layers** that collectively block non-crypto picks from reaching active status. The root cause is a **systemic Catch-22**: strategies need forward validation data to pass quality gates, but quality gates block picks before any validation data can accumulate. This is compounded by asset-class-specific parameter misalignment (TP/SL caps vs R:R gates) and overly aggressive hard-blocks on entire categories.

| Asset Class | Active Picks | Root Cause | Severity |
|-------------|-------------|------------|----------|
| Equity/Stock | 0 | **Hard-blocked at Gate 0** | 🔴 Critical |
| Commodity | 0 | **Hard-blocked at Gate 0** | 🔴 Critical |
| Bond | 0 | Catch-22 + confidence cap + R:R squeeze | 🟠 High |
| ETF | 0 | Catch-22 + pre-gate penalty + R:R squeeze | 🟠 High |
| Futures | 0 | Catch-22 + pre-gate penalty + R:R squeeze | 🟠 High |
| Forex | Low | Confidence cap at 0.58 + algo probation gate | 🟡 Medium |

---

## Root Cause #1: Gate 0 Hard-Block on Equity/Stock/Commodity (CRITICAL)

**Location:** `alpha_engine/production_scanner.py` → `apply_quality_gates()` → Gate 0

```python
_BLOCKED_CATEGORIES = {"equity", "stock", "commodity"}
if category in _BLOCKED_CATEGORIES:
    reject_reason = ("[NON-CRYPTO BLOCK] {category} picks disabled — "
                     "0-19% forward WR. Crypto-only mode active.")
```

**Impact:** Every single equity, stock, and commodity pick is rejected at the FIRST quality gate before any other check runs. No picks from these categories can ever become active, regardless of strategy quality or signal strength.

**Historical Context:** This block was added as an emergency measure when equity WR was 31.8% and commodity WR was 19%. It was the correct short-term fix but creates a permanent deadlock — these categories can never recover because no data can accumulate to prove improvement.

**Why this is wrong now:**
- New ETF/futures/bond strategies (added 2026-04-07) were never tested because they're blocked before first run
- Bond strategies were relaxed (2026-04-18) but can't generate any signals to validate the relaxations
- The `equity` category blocks ETF picks too (since ETF is classified as "equity" in some codepaths — see `normalize_asset_category()` which maps "etf" → "equity")

---

## Root Cause #2: The Validation Catch-22 (CRITICAL)

The system has a circular dependency that makes it impossible for new non-crypto strategies to prove themselves:

```
Strategy needs forward_wr >= 0.40-0.50 with min_forward_trades >= 2-50
         ↓ (to pass non_crypto_policy)
But forward data requires picks to be generated and tracked
         ↓ (to accumulate trades)
But picks are blocked by quality gates BEFORE tracking
         ↓ (Gates 0, 1, 8, 9)
So forward data never accumulates
         ↓
So strategy never passes the policy
         ↓
LOOP → No picks ever generated
```

**Affected codepaths:**
1. `non_crypto_policy.py` → `evaluate_non_crypto_candidate()`: most strategies have `allow_without_forward=False`
2. `production_scanner.py` → Gate 8 (Algo Probation): requires 10+ closed trades at >= 45% WR
3. `production_scanner.py` → Gate 6: blocks unvalidated strategies with conf < 0.80

**Why this matters:** Even if Gate 0 is lifted, the Catch-22 means most non-crypto strategies will still be blocked by the validation requirement. A two-step fix is needed.

---

## Root Cause #3: Confidence Cap Squeeze (HIGH)

**Location:** `alpha_engine/non_crypto_quality_gate.py`

All unvalidated non-crypto strategies have confidence capped at **0.58**:

```python
def forex_conf_cap(conf, strategy):
    if strategy in _FOREX_VALIDATED_STRATEGIES:  # empty set!
        return min(conf, 0.78)
    return min(conf, 0.58)  # ← ALL strategies hit this

def equity_conf_cap(conf, strategy):
    # Same: 0.58 cap for all unvalidated

def bond_conf_cap(conf, strategy):
    # Same: 0.58 cap for all unvalidated
```

**The squeeze:** Gate 1 requires `confidence >= 0.55`. A cap of 0.58 leaves only a **0.03 margin** before a pick is rejected. Any additional penalty (VIX adjustment, drawdown penalty, pre-gate category penalty) will push it below 0.55.

**Penalty stack example for a bond pick:**
1. Base confidence: 0.65 (strategy output)
2. Bond conf cap: → 0.58
3. Pre-gate penalty (-0.03 for "bond" category): → 0.55
4. VIX confidence adjustment (VIX=22): → 0.55 * 0.85 = 0.4675
5. **Result: REJECTED** at Gate 1 (0.47 < 0.55)

Even without VIX, the margin is razor-thin. With any VIX > 20, virtually all non-crypto picks fail.

---

## Root Cause #4: R:R Gate vs TP/SL Cap Misalignment (HIGH)

**Location:** `production_scanner.py` Gate 9 + `non_crypto_policy.py` TP/SL caps

Gate 9 requires **R:R >= 1.2**, but the TP/SL percentage caps produce maximum achievable R:R values that barely meet this threshold:

| Asset Class | Max TP% | Max SL% | Max R:R | Gate R:R | Margin |
|-------------|---------|---------|---------|----------|--------|
| Forex | 0.5% | 0.4% | 1.25 | 1.20 | **0.05** |
| Bond | 3.0% | 2.0% | 1.50 | 1.20 | 0.30 |
| Commodity | 3.0% | 2.0% | 1.50 | 1.20 | 0.30 |
| Futures | 3.0% | 2.0% | 1.50 | 1.20 | 0.30 |
| ETF | 5.0% | 3.0% | 1.67 | 1.20 | 0.47 |

**The forex problem:** With max R:R of 1.25 vs a 1.20 gate, any ATR-based TP/SL calculation that doesn't perfectly maximize the cap will fail. The 0.05 margin means even minor rounding or ATR variations produce R:R < 1.20 → rejected.

Additionally, `production_scanner.py` has its own TP/SL caps in `cap_tp_targets()`:
```python
TP_CAP_FOREX = 0.003    # 0.3% — DIFFERENT from non_crypto_policy's 0.5%!
SL_CAP_FOREX = 0.002    # 0.2% — DIFFERENT from non_crypto_policy's 0.4%!
```

**This is a conflict.** `non_crypto_policy.py` sets forex caps at 0.5%/0.4% but `production_scanner.py` overrides them to 0.3%/0.2%. With the scanner's tighter caps, max forex R:R = 0.3/0.2 = 1.5 — but the effective TP/SL after BOTH caps are applied is even smaller, often producing R:R < 1.0.

---

## Root Cause #5: Algo Probation Gate Blocks New Strategies (MEDIUM)

**Location:** `production_scanner.py` → Gate 8

```python
# All algorithmic (non-copy, non-ML) strategies require:
if gate_conf < 0.80:  # REJECT
    ...
# AND 10+ closed trades at >= 45% WR
```

New non-crypto strategies (ETF, futures, bond) are ALL algorithmic and have zero forward trades. Gate 8 requires `conf >= 0.80` for strategies without a proven track record. But the confidence caps (Root Cause #3) limit them to 0.58 max. **0.58 < 0.80 → always rejected.**

Even the "boosted" non-crypto strategies in production_scanner only get 1.15-1.3x score boost (to the ml_composite ranking, not to confidence), which doesn't help pass the confidence gate.

---

## Root Cause #6: Strategy Parameter Over-Restriction (MEDIUM)

### Bond Strategies (`bond_strategies.py`)

Recent relaxations (2026-04-18) address prior over-restriction but are untested:

| Parameter | Before | After | Status |
|-----------|--------|-------|--------|
| `bond_yield_momentum` trend filter | Fresh crossover only (5 bars) OR RSI > 60/< 40 | Any ongoing trend alignment | Relaxed but unvalidated |
| `bond_duration_rotation` data requirement | 210 bars (10mo) | 120 bars (6mo) | Relaxed but unvalidated |
| `bond_duration_rotation` momentum gate | best_mom > 0 (strictly positive) | best_mom >= -0.02 (allow slight negative) | Relaxed but unvalidated |
| `bond_mean_reversion` volume threshold | vol_ratio > 1.2 | vol_ratio > 0.9 | Relaxed but unvalidated |
| R:R floor (all bond strategies) | 1.20 | 1.0 | Relaxed but unvalidated |

**Problem:** These relaxations are correct in direction but can't be validated because picks are still blocked by Gates 0/8.

### Commodity Strategies (`commodities_strategies.py`)

- CL=F (Crude Oil) removed from scanning after 3.8% WR on 26 trades
- Remaining commodity symbols have strategies but are hard-blocked at Gate 0
- No commodity strategy has accumulated enough forward trades to pass probation

### ETF Strategies (`etf_strategies.py`)

- 4 new strategies added 2026-04-07 (dual_momentum, sector_momentum, risk_parity_rotation, trend_following)
- All have `allow_without_forward=True` in non_crypto_policy
- But still blocked by production_scanner quality gates (pre-gate penalty + Gate 8 + Gate 9)

### Futures Strategies (`futures_strategies.py`)

- 4 new strategies added 2026-04-07 (tsmom, connors_rsi2, cross_asset_momentum, vol_regime_breakout)
- All have `allow_without_forward=True`
- Same blockage as ETF strategies

---

## Root Cause #7: Forex-Specific Low WR Issues (MEDIUM)

**Current performance:** PF 0.53, WR 33.9%, -18.17% PnL on 131 trades

**Contributing factors (partially fixed):**

1. **Silent gate bypass bugs** (FIXED 2026-04-07):
   - `equity_macro_gate()` returned `(True, "bypassed")` when SPY data unavailable → allowed all equity longs during bear markets
   - `forex_macro_gate()` had same bypass → now returns `(False, ...)` (safe default)

2. **Anti-predictive confidence band** (FIXED 2026-04-07):
   - Confidence 0.6-0.7 had 23.3% WR (worst band)
   - Unvalidated forex caps were at 0.65-0.70 → inside the bad band
   - Now capped at 0.58 (below bad band) — but this creates the squeeze problem (Root Cause #3)

3. **VIX hard-block docstring/code mismatch** (FIXED 2026-04-07):
   - Docstring said "VIX > 30 → 0.00" but code returned 0.30
   - Now properly returns 0.20 for VIX 30-40, 0.00 for VIX > 40

4. **Remaining unfixed issues:**
   - `forex_rsi2_mean_reversion` has PF 3.69 but requires min_confidence 0.74 (above the 0.58 cap → impossible to pass)
   - `INVERSE_PENDING_STRATEGIES` includes `forex_logistic_direction` (0% WR, 100% SL rate) — confidence halved, but should be hard-blocked
   - `PROBATION_STRATEGIES` includes 7 forex strategies — paper-trade only until 50+ trades at 40%+ WR, but paper trades don't count toward Gate 8's "closed_picks" requirement

---

## Root Cause #8: Equity-Specific Low WR Issues (HIGH)

**Current performance:** PF 0.63, WR 31.8%, -617% PnL on 762 trades

**Historical causes (now fixed but data still poisoned):**
1. Equity longs fired during bear-market phases (SPY < 200d SMA) — NOW FIXED via `equity_macro_gate()`
2. No VIX gating — NOW FIXED via `vix_confidence_adj()` and `vix_hard_block_gate()`
3. Confidence 0.6-0.7 anti-predictive band — NOW FIXED via cap at 0.58

**Remaining problem:** The 762-trade history with 31.8% WR is used by Gates 8 and 10 to block new equity picks. Even though the root causes are fixed, the poisoned historical data makes the gates reject everything. The hard-block at Gate 0 prevents any new (potentially better) equity picks from being generated to dilute the bad historical average.

---

## Fix Plan (Prioritized)

### Phase 1: Unblock Data Accumulation (P0 — Do First)

**Fix 1.1: Replace Gate 0 hard-block with per-strategy gate**
- Remove `_BLOCKED_CATEGORIES = {"equity", "stock", "commodity"}`
- Instead, check individual strategy forward_wr on a per-strategy basis
- Allow strategies with `allow_without_forward=True` (ETF, futures) to pass through
- Block only strategies with proven negative expectancy (15+ trades, WR < 25%, avg_pnl < -0.005)
- **Risk:** Some bad equity/commodity picks may go through — mitigated by all other gates still being active
- **Expected impact:** ETF, futures, and new equity strategies can start generating picks

**Fix 1.2: Add "probation mode" for new non-crypto strategies**
- Create a `NON_CRYPTO_PROBATION_MODE` flag in production_scanner
- When a strategy has < 5 forward trades, allow it through with:
  - Position size capped at 50% of normal
  - "PROBATION" tag in pick metadata for dashboard visibility
  - Auto-expire after 14 days (faster feedback loop)
- After 5 trades accumulate, normal quality gates apply
- **Risk:** Small capital exposure to unvalidated strategies — acceptable for data collection
- **Expected impact:** All non-crypto strategies can start accumulating forward data

**Fix 1.3: Harmonize TP/SL caps between production_scanner and non_crypto_policy**
- `production_scanner.py` has TP_CAP_FOREX=0.003, SL_CAP_FOREX=0.002
- `non_crypto_policy.py` has forex caps at (0.005, 0.004)
- These CONFLICT — scanner's tighter caps override policy's intent
- Standardize to the policy values (0.5%/0.4% for forex) since they were calibrated more recently
- **Risk:** Wider forex TP/SL may lead to larger losses on bad trades — mitigated by other gates
- **Expected impact:** Forex R:R improves from ~1.0-1.25 to ~1.25, passing Gate 9

### Phase 2: Fix Confidence Squeeze (P1)

**Fix 2.1: Create a confidence "validation ramp" for non-crypto strategies**
- Instead of flat 0.58 cap for all unvalidated strategies, use a ramp:
  - 0-5 forward trades: cap at 0.58 (current)
  - 5-20 forward trades with WR >= 35%: cap at 0.65
  - 20-50 forward trades with WR >= 40%: cap at 0.72
  - 50+ forward trades with WR >= 45%: cap at 0.80 (validated)
- This incentivizes data accumulation and gradually unlocks higher confidence
- **Risk:** None — cap is still conservative at each stage
- **Expected impact:** Non-crypto strategies that accumulate good data naturally progress to higher confidence

**Fix 2.2: Remove the pre-gate penalty for futures/ETF/bond**
- The 0.03 penalty was a precautionary measure but combined with the 0.58 cap, it's lethal
- These categories already have the confidence cap — double-penalizing is unnecessary
- **Risk:** Minimal — the 0.58 cap is still the binding constraint
- **Expected impact:** Futures/ETF/bond picks get 0.03 more confidence margin (0.58 vs 0.55 gate)

**Fix 2.3: Exempt non-crypto strategies from Algo Probation Gate 8 (initial period)**
- For the first 10 forward trades, non-crypto strategies should bypass Gate 8
- After 10 trades, Gate 8 applies normally (but by then, the strategy has a track record)
- **Risk:** First 10 picks from new strategies are unproven — mitigated by position size cap (Fix 1.2)
- **Expected impact:** New non-crypto strategies can enter the market

### Phase 3: Fix R:R Gate for Non-Crypto (P1)

**Fix 3.1: Add asset-class-specific R:R gate thresholds**
- Gate 9 currently requires R:R >= 1.2 for ALL asset classes
- Forex with 0.5%/0.4% caps can barely achieve 1.25
- Add lower R:R thresholds for tight-cap asset classes:
  - Forex: R:R >= 1.0 (realistic given 0.5%/0.4% caps)
  - Bond: R:R >= 1.0 (recently relaxed in bond_strategies.py)
  - Commodity/Futures: R:R >= 1.0
  - ETF: R:R >= 1.2 (can achieve this with 5%/3% caps)
  - Crypto: R:R >= 1.5 (existing, high-vol asset class can afford it)
- **Risk:** Lower R:R means worse risk-adjusted returns — but 0 picks at R:R 1.2 is worse than some picks at R:R 1.0
- **Expected impact:** Non-crypto picks pass R:R gate instead of being rejected

**Fix 3.2: Ensure TP/SL clamping preserves minimum R:R**
- When `cap_tp_targets()` or `clamp_non_crypto_tp_sl()` clamps values, check the resulting R:R
- If R:R falls below the asset-class minimum, adjust SL to maintain it
- This prevents the clamping functions from inadvertently creating R:R < 1.0 picks
- **Risk:** Could widen SL beyond intended — add a maximum SL expansion cap
- **Expected impact:** All non-crypto picks that survive clamping have valid R:R

### Phase 4: Fix Specific Strategy Issues (P2)

**Fix 4.1: Validate bond strategy relaxations**
- The 2026-04-18 relaxations (trend filter, data requirement, volume threshold, R:R floor) are untested
- Run a backtest or paper-trade session specifically on bond strategies with the new parameters
- If WR improves to > 35%, proceed; if not, iterate on parameters
- **Risk:** Relaxations may produce too many low-quality signals — monitor closely
- **Expected impact:** Bond strategies generate more signals with relaxed filters

**Fix 4.2: Fix forex_rsi2_mean_reversion confidence requirement**
- This strategy has PF 3.69 but requires min_confidence 0.74
- With the 0.58 cap, it can never pass
- Change the strategy to output a base confidence of 0.58 and let validation data raise it through the ramp
- Or create a "validated_forex_rsi2" entry in `_FOREX_VALIDATED_STRATEGIES` once it has 10+ trades
- **Risk:** If PF 3.69 was on a small/unrepresentative sample, could be overfit — validate first
- **Expected impact:** Best-performing forex strategy can actually generate picks

**Fix 4.3: Hard-block proven toxic strategies instead of confidence-halving**
- `forex_logistic_direction`: 0% WR, 100% SL rate → hard-block, don't just halve confidence
- `community_london_breakout_v2_forex`: 0% WR on 6 trades → hard-block
- `yahoo_analyst_consensus`: 0/5 → already hard-blocked at 0.50 cap, but should be removed from active scanning
- **Risk:** None — these strategies have zero edge
- **Expected impact:** No wasted compute on strategies that will never produce good picks

### Phase 5: Fix Historical Data Poisoning (P2)

**Fix 5.1: Add a "data cutoff" for equity historical performance**
- The 762-trade equity history with 31.8% WR includes trades from before the macro gate fixes
- Add a cutoff date (2026-04-07, when the bug fixes were applied) so that only post-fix trades count toward Gate 8/10 decisions
- This allows the fixed strategies to be evaluated on their current merit, not poisoned history
- **Risk:** Small sample size initially — but that's better than using known-bad data
- **Expected impact:** Equity strategies can pass validation gates based on post-fix performance

**Fix 5.2: Reset forward_wr for strategies after major bug fixes**
- When a gate bypass bug is fixed (like the equity_macro_gate bypass), the strategy's forward_wr should be recalculated from post-fix trades only
- Add a `forward_wr_cutoff_date` to strategy_performance entries
- **Risk:** Loss of historical context — mitigated by keeping full history in a separate field
- **Expected impact:** Fixed strategies get a fair evaluation

---

## Gate-by-Gate Blockage Matrix

This table shows which gates block each asset class, and which fixes unblock them:

| Gate | Equity | Commodity | Bond | ETF | Futures | Forex | Fix |
|------|--------|-----------|------|-----|---------|-------|-----|
| Gate 0: Category Block | 🔴 BLOCK | 🔴 BLOCK | ✅ Pass | ✅ Pass | ✅ Pass | ✅ Pass | Fix 1.1 |
| Gate 1: Conf Floor (0.55) | N/A (blocked) | N/A | 🟡 Squeeze | 🟡 Squeeze | 🟡 Squeeze | 🟡 Squeeze | Fix 2.2 |
| Gate 3: Forex WR Gate | N/A | N/A | N/A | N/A | N/A | 🟡 Check | Already passing |
| Gate 8: Algo Probation | N/A | N/A | 🔴 BLOCK | 🔴 BLOCK | 🔴 BLOCK | 🟠 Risk | Fix 2.3 |
| Gate 9: R:R >= 1.2 | N/A | N/A | 🟡 Tight | ✅ OK | 🟡 Tight | 🔴 BLOCK | Fix 3.1 |
| Conf Cap (0.58) | N/A | N/A | 🔴 BLOCK | 🔴 BLOCK | 🔴 BLOCK | 🟠 Tight | Fix 2.1 |
| Pre-gate Penalty | N/A | N/A | 🟡 -0.03 | 🟡 -0.03 | 🟡 -0.03 | N/A | Fix 2.2 |
| Non-crypto Policy | N/A | N/A | 🟠 Catch-22 | 🟠 Catch-22 | 🟠 Catch-22 | 🟠 Catch-22 | Fix 1.2 |

**Legend:** 🔴 = always blocked, 🟠 = often blocked, 🟡 = sometimes blocked, ✅ = passes, N/A = blocked upstream

---

## Expected Outcomes After Fixes

| Asset Class | Current Active Picks | Expected After Phase 1-2 | Expected After Phase 3-5 | Target WR |
|-------------|---------------------|--------------------------|--------------------------|-----------|
| Equity | 0 | 2-5 | 5-10 | 40%+ |
| Commodity | 0 | 1-3 | 3-5 | 35%+ |
| Bond | 0 | 1-3 | 3-6 | 40%+ |
| ETF | 0 | 2-5 | 5-10 | 45%+ |
| Futures | 0 | 1-3 | 3-6 | 40%+ |
| Forex | ~3 | 5-8 | 8-15 | 40%+ |

---

## Files to Modify (When Implementing Fixes)

| File | Fixes | Priority |
|------|-------|----------|
| `alpha_engine/production_scanner.py` | Fix 1.1 (Gate 0), Fix 1.3 (TP/SL caps), Fix 2.3 (Gate 8 exempt), Fix 3.1 (R:R thresholds) | P0-P1 |
| `alpha_engine/non_crypto_quality_gate.py` | Fix 2.1 (confidence ramp), Fix 4.2 (forex_rsi2) | P1-P2 |
| `alpha_engine/non_crypto_policy.py` | Fix 1.2 (probation mode), Fix 3.2 (R:R preservation) | P0-P1 |
| `alpha_engine/bond_strategies.py` | Fix 4.1 (validate relaxations) | P2 |
| `alpha_engine/forward_validator.py` | Fix 5.1 (data cutoff), Fix 5.2 (WR reset) | P2 |

---

## Appendix: Code References

### Gate 0 Hard-Block
- File: `alpha_engine/production_scanner.py`
- Function: `apply_quality_gates()`
- Line: `_BLOCKED_CATEGORIES = {"equity", "stock", "commodity"}`

### Confidence Caps
- File: `alpha_engine/non_crypto_quality_gate.py`
- Functions: `forex_conf_cap()`, `equity_conf_cap()`, `bond_conf_cap()`
- All return `min(conf, 0.58)` for unvalidated strategies

### TP/SL Cap Conflict
- `non_crypto_policy.py`: forex = (0.005, 0.004) — 0.5% TP, 0.4% SL
- `production_scanner.py`: TP_CAP_FOREX=0.003, SL_CAP_FOREX=0.002 — 0.3% TP, 0.2% SL
- Scanner's tighter caps override policy's calibrated values

### Algo Probation Gate
- File: `alpha_engine/production_scanner.py`
- Function: `apply_quality_gates()` → Gate 8
- Requires conf >= 0.80 for algorithmic strategies without 10+ trades at 45%+ WR

### R:R Gate
- File: `alpha_engine/production_scanner.py`
- Function: `apply_quality_gates()` → Gate 9
- Requires R:R >= 1.2 for all asset classes (no per-category adjustment)

### Validation Catch-22
- `non_crypto_policy.py`: `min_forward_trades` 2-50, `allow_without_forward=False` for most
- `production_scanner.py` Gate 6: blocks unvalidated with conf < 0.80
- `production_scanner.py` Gate 8: requires 10+ closed trades at 45%+ WR
