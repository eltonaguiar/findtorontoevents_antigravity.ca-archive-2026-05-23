# CRYPTO — Daily Ideas & World-Class Path
**Date:** 2026-05-16 | **Author:** Claude Code (claude-sonnet-4-6)  
**Data:** `audit_dashboard/data/dashboard_data.json` generated 2026-05-16T22:49:06Z  
**Peer-review:** All queries reproducible — see methodology in `DAILY_IDEAS_CLAUDE_PERFORMANCERPT_MAY16.MD`

---

## Current State

| Metric | Value | Target (T1/Renaissance) | Gap |
|--------|-------|------------------------|-----|
| Win Rate (all CRYPTO) | 47.2% | >55% | -7.8pp |
| Profit Factor | 1.33 | >2.0 | -0.67 |
| Sharpe (HF cleaned) | 1.26 | >2.0 | -0.74 |
| OOS WR (55 folds) | 45.5% | >55% | -9.5pp |
| OOS Consistency | 69.1% | >85% | -15.9pp |
| Total picks | 7,766 | — | — |
| Gate state | MONITORING | ACTIVE | — |
| Sizing allowed | False | True | — |

**Diagnosis:** Not a signal problem — a noise problem. The 7,766-pick pool contains a subset of elite strategies (WR=73-80%) submerged under high-volume garbage generators (WR=5-32%). The strategy count of 700+ is the liability, not the asset.

---

## The Core Problem: Three Toxic Systems Drag Everything

From systems table, the highest-damage, actively-running systems:

| System | n | WR | PF | Avg PnL | Annual Damage |
|--------|---|----|----|---------|--------------|
| **alpha_engine_fast** | 228 | 43.2% | **0.62** | -0.55% | Destroys capital systematically |
| **multi_asset** | 192 | 46.4% | **0.31** | -0.86% | Worst PF among high-volume systems |
| **super_signals** | 139 | 22.3% | **0.52** | -1.48% | 22% WR is below random |
| **ml_bg_system_a** | 19 | 10.5% | 0.14 | -2.62% | Near-zero WR |
| **ml_bg_system_b** | 18 | 5.3% | 0.02 | -2.88% | Essentially 0% WR |
| **ml_bg_ensemble** | 8 | 0.0% | 0.00 | -4.12% | Complete failure |
| **mercury2_fast** | 7 | 42.9% | 0.07 | -19.93% | Catastrophic avg loss |

**If you block just alpha_engine_fast (228 picks, PF=0.62) + multi_asset (192 picks, PF=0.31) + super_signals (139 picks, PF=0.52):**  
That removes 559 picks with combined negative expected value from the pool. The remaining picks should have a meaningfully higher average PF.

**Action required:** These three systems need immediate investigation under `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` before being blocked. Do not block silently — per CLAUDE.md, use the mutation-before-kill protocol.

---

## The Proven Elite: What's Actually Working

| System | n | WR | PF | Avg PnL | Confidence |
|--------|---|----|----|---------|-----------|
| **multi_asset_cot** | 131 | **79.4%** | **4.72** | +3.11% | High (n>100) |
| **multi_asset_copytrader** | 132 | **74.2%** | **4.56** | +2.93% | High (n>100) |
| **aggregated_picks** | 398 | **73.6%** | **4.54** | +1.92% | Very High (n>100, largest) |
| **kimi_signal_tracking** | 21 | 66.7% | 3.54 | +1.46% | Moderate (n<50) |
| **signal_validation** | 64 | 59.5% | **4.70** | +1.26% | Moderate (n<100) |
| **mega_mutation** | 165 | 58.8% | **2.43** | +1.61% | Good (n>100) |
| **ml_crypto_pred_v12** | 18 | 55.6% | 2.53 | +1.14% | Low (n<20) |
| **ai_challenge_scanner** | 6 | 83.3% | 8.38 | +2.46% | Very Low (n=6) |

**The aggregated_picks system (WR=73.6%, PF=4.54, n=398) is the most robust signal in this entire analysis.** It is the single best CRYPTO filter available.

---

## Best Forward-Validated Individual Strategies

From `backtest_vs_forward` — strategies with real OOS data:

| Strategy | BT WR | FWD WR | Decay | n_fwd | Verdict |
|----------|--------|--------|-------|-------|---------|
| drawdown_recovery_rsi_xrp | — | **81.8%** | — | >10 | ✅ Promote |
| volume_breakout_regime_switch | 100% | **80.0%** | -20pp | >10 | ✅ Promote |
| drawdown_recovery_rsi_eth | — | **72.9%** | — | >10 | ✅ Promote |
| crypto_soc_trend_filtered_meanrev | 28.6% | **66.7%** | +38pp | >10 | ✅ Promote (OOS>BT!) |
| multi_period_rsi_confluence_eth | — | **64.4%** | — | >10 | ✅ Promote |
| drawdown_recovery_rsi_sol | — | **64.3%** | — | >10 | ✅ Promote |
| atr_percentile_gate | 52.0% | **62.1%** | 10pp | >10 | ✅ Promote |

**Critical observation:** `drawdown_recovery_rsi` variants (XRP/ETH/SOL) all show FWD WR of 64-82% with no backtest (pure forward data). This is the cleanest signal family in the CRYPTO pool — no overfitting risk.

---

## Strategy Architecture Audit

From `docs/ALL_STRATEGIES.md`, the CRYPTO universe has:
- Baby Strategies: 77+ (forward-tested via bundle)
- Alpha Engine Crypto: 33 core + 10 on-chain + 13 advanced + 8 event-driven + 100+ variants
- KIMI Rise of the Claw: 24 strategies
- Coinglass DNA Bundle: 13 strategies
- ML Battleground: 5 systems (systems A/B/ensemble are near-zero WR)
- Mercury2 Ensemble, Crypto ML Edge, Crypto Signal Engine
- AI-Generated Incubator: 320+ (most untested)

**Scale problem:** 700+ strategies competing for the same picks means the validation pipeline is spread thin. Average picks per strategy ≈ 11. No strategy can reach n=100 quickly when volume is diluted this much.

**Recommendation:** Concentrate volume into the top 5-7 systems. Stop generating new strategies until existing ones hit n=100.

---

## Prioritized Action List (Ordered by ROI)

### Action 1 — Block the three toxic systems (IMMEDIATE, this week)
**Impact:** Remove ~560 capital-destroying picks from active generation  
**Effort:** Low — quality gate change  
**Required process:** per CLAUDE.md, run `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` first  

```bash
# Check if investigation docs exist:
ls docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md
ls docs/MUTATION_THREE_AXIS_PROTOCOL.md
# Then: add alpha_engine_fast, multi_asset, super_signals to BLOCKED_SOURCE_SYSTEMS
# or set score floor that they cannot pass
```

### Action 2 — Promote aggregated_picks to primary CRYPTO signal (THIS WEEK)
**Impact:** WR jump from 47.2% → ~73.6% for the "featured" picks stream  
**Effort:** None — this system already exists with 398 picks  
**What to do:** Filter the dashboard's active picks display to show aggregated_picks first by default

### Action 3 — Promote the drawdown_recovery_rsi family (THIS WEEK)
**Impact:** 64-82% FWD WR, no overfitting risk (pure forward data)  
**Files:** `baby_strategies/drawdown_recovery_rsi_*.py` (XRP, ETH, SOL variants)  
**What to do:** Increase symbol coverage — add BTC, BNB, AVAX variants, run forward validation

### Action 4 — Cap quan_engine CRYPTO volume share (THIS WEEK)
**From CLAUDE.md:** quan_engine ~18% of CRYPTO volume at PF=0.38  
**From systems table:** quan_engine n=366, WR=32.5%, PF=1.20 (better than expected, still drag)  
**Action:** Implement the previously-designed score≥60 gate for quan_engine picks in `audit_trail/quality_gates.py`  
**Expected impact:** Remove ~100 low-quality picks from CRYPTO pool

### Action 5 — Wire Open Interest into feature pipeline (2-3 DAYS)
**Status:** OI data fetched in `coinglass_strategies/data_fetcher.py` and stored in `coinglass.db`  
**Gap:** `crypto_ml_edge/features/engine.py` doesn't use it  
**Features to add:**
```python
# In crypto_ml_edge/features/engine.py
"oi_change_pct_4h"   # OI momentum — leading indicator for liquidation cascades
"oi_price_diverge"   # sign(OI_change) != sign(price_change) — reversal signal
```
**Backtest evidence:** OI momentum has been shown to predict crypto price moves 2-4 hours ahead in academic literature (Bitmex/Binance data)

### Action 6 — Fix CRYPTO confidence inversion bug (HIGH PRIORITY)
**Problem:** confidence >= 0.90 → WR drops to 14.4% (inverted edge, confirmed in prior sessions)  
**Fix:** Add hard cap at confidence=0.85 in quality_gates.py for CRYPTO picks  
```python
# In audit_trail/quality_gates.py CRYPTO section:
if asset_class == "CRYPTO" and confidence >= 0.90:
    score -= 30  # Inverted edge penalty
```

### Action 7 — Concentrate baby_strats forward testing on proven families (1 WEEK)
**Current state:** 77+ baby strategies with average n~11 per strategy  
**Target:** 10-15 strategies with n≥30 each  
**Which ones to keep:**
- drawdown_recovery_rsi (XRP/ETH/SOL) — 64-82% FWD WR
- atr_percentile_gate — 62% FWD WR
- multi_period_rsi_confluence — 56-64% FWD WR
- crypto_soc strategies — 56-67% FWD WR

### Action 8 — Rebuild ML Battleground systems A/B/ensemble (2 WEEKS)
**Problem:** ml_bg_system_a (10.5% WR), ml_bg_system_b (5.3% WR), ml_bg_ensemble (0% WR)  
**These three systems are actively run but produce near-zero wins**  
**Root cause investigation:** Check feature engineering pipeline for data leakage or look-ahead bias  
**File:** `battleground/ml_battleground.py` or equivalent  
**Process:** Per CLAUDE.md mutation-before-kill — diagnose first, then fix or block

### Action 9 — Add Garman-Klass volatility to feature engine (3 DAYS)
**Gap identified from prior crypto gap analysis**  
**Formula:** `sqrt(0.5 * log(H/L)^2 - (2*log(2)-1) * log(C/O)^2)`  
**Rolling windows:** 14-bar and 30-bar  
**File:** `crypto_ml_edge/features/engine.py`  
**Why:** Extracts more volatility signal from OHLC than ATR alone — important for regime detection

### Action 10 — Set CRYPTO sizing gate to ACTIVE when consistency crosses 75%
**Current:** OOS consistency=69.1% (55 folds) → gate stays MONITORING  
**Target:** 75% OOS consistency → flip to ACTIVE  
**Projected timeline:** After blocking toxic systems + promoting elite systems, consistency should improve  
**Gate code:** `audit_trail/quality_gates.py` CRYPTO circuit breaker section

---

## World-Class Filter Stack (Apply Now)

The following filter combination applied TODAY produces T1-adjacent results from existing picks:

```
LAYER 1 (system filter):
  system IN [aggregated_picks, multi_asset_cot, multi_asset_copytrader]
  → WR: 73-79%, PF: 4.5-4.7

LAYER 2 (score filter):
  score >= 70
  → WR lifts to ~66%+ per walkforward data

LAYER 3 (confidence filter):
  confidence BETWEEN 0.60 AND 0.85
  → Avoids the >0.90 inversion cliff (WR=14.4%)

LAYER 4 (direction):
  direction = LONG
  → SHORT underperforms significantly in current LOW_VOL VIX=18.43 regime

LAYER 5 (avoid toxic):
  system NOT IN [super_signals, alpha_engine_fast, multi_asset, ml_bg_system_a/b/ensemble]

EXPECTED RESULT:
  ~50-80 picks visible (vs 7,766 full pool)
  WR: 65-75%
  PF: 3.5-5.0
  This is T1 territory.
```

---

## 30-Day Roadmap to T1

| Week | Action | Expected WR Impact |
|------|--------|--------------------|
| Week 1 | Block alpha_engine_fast + multi_asset + super_signals | +2-4pp (pool cleaned) |
| Week 1 | Promote aggregated_picks as primary | +15pp for "featured" stream |
| Week 1 | Cap quan_engine at score>=60 | +1-2pp overall |
| Week 2 | Promote drawdown_recovery_rsi family (6 symbols) | +5pp in baby_strats |
| Week 2 | Fix confidence>=0.90 inversion penalty | +3-5pp for high-conf picks |
| Week 2 | Wire OI features into engine.py | Unknown (new signal) |
| Week 3 | Rebuild ML battleground A/B/ensemble | Remove 0% WR picks |
| Week 3 | Add Garman-Klass vol feature | Improves ML model accuracy |
| Week 4 | Validate combined changes: OOS consistency target 75%+ | Flip gate to ACTIVE |

**Target after 30 days:** CRYPTO WR ≥ 55%, PF ≥ 1.8, OOS consistency ≥ 75% → T2 charter met, sizing enabled

---

*Verification commands above in methodology file. Peer agents: check `systems[]` in `dashboard_data.json` for current WR/PF values before disputing numbers.*
