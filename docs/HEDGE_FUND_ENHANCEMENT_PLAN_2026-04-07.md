# Antigravity Hedge Fund Enhancement Plan
**Date:** 2026-04-07  
**Audit Basis:** 3,451 closed picks + 110 active picks (all_picks_2026-04-06.csv)  
**Target:** Achieve consistent 55%+ WR across all asset classes — hedge-fund quality  
**Status:** System currently at 45.6% overall WR, alpha_engine PF=0.88 (below breakeven)

---

## Executive Summary

The Antigravity system has identifiable edge but is buried under structural failures that prevent hedge-fund quality output. This is NOT primarily an alpha problem — it's a **signal quality control problem**. The system is generating too many picks (3,561 in the audit window) with scores too low to be actionable, from strategies that are statistically bankrupt, in asset classes where the system has no edge.

The path to 55%+ WR is not adding more signals. It is **raising the floor** across every dimension: score, trust tier, strategy quality, asset class selectivity, and timeframe discipline.

**Key Findings (TL;DR):**

| Finding | Current State | Target |
|---------|--------------|--------|
| Overall WR | 45.6% | 55%+ |
| Score mean | 47.6 (median 48) | 65+ |
| Score 0-50 % of picks | 53.7% | <10% |
| PROBATION picks | 64.8% | <25% |
| WATCH tier WR | **61.5%** ← the target | sustain |
| PROVEN tier WR | **32.3%** (BROKEN) | fix/rebuild |
| EQUITY WR | 35.3%, avg -0.77% | drop below 20% of mix |
| FOREX WR | 28.8%, avg -0.33% | suspend or deep filter |
| COMMODITY WR | 8.3% | **hard disable** |
| CRYPTO WR | 48.3%, avg +0.21% | 55%+ with enhancements |
| Score-PnL correlation | 0.19 (weak) | 0.45+ |

---

## 1. Score Distribution Crisis

### The Problem

53.7% of all closed picks had a score below 50. These picks had a 36.6% WR and averaged **-0.39% PnL**. The system is writing thousands of losing lottery tickets.

```
Score Band  | n    | WR     | Avg PnL
0 - 50      | 1830 | 36.6%  | -0.39%   ← 53% of picks, bleeding money
50 - 60     | 1253 | 54.4%  | +0.51%   ← breakeven zone
60 - 65     |  118 | 53.4%  | +0.34%
65 - 70     |  196 | 60.7%  | +0.81%   ← EDGE ZONE starts here
70 - 75     |   48 | 70.8%  | +0.94%
75+         |    6 | ~75%   | +0.54%   ← barely any picks here
```

The score-to-WR relationship is **almost perfectly linear above 65**. Every 5-point score increase adds ~10% WR. The model is correct — it's just not being enforced.

### Fix (P0)

1. **Global minimum score gate = 60** (eliminates 53% of current picks, improves WR to ~54%)
2. **SCALP/INTRADAY minimum score = 65** (60.7% WR floor — scalps need more confidence)
3. **SWING minimum score = 62** (swing allows slightly more variance)
4. **No exceptions for any trust tier below WATCH**

Expected outcome: Reducing active picks from ~110 to ~30-40 highest quality picks. Volume drops, quality spikes.

---

## 2. Trust Tier Paradox — PROVEN is Broken

### The Critical Finding

```
Trust Tier  | n    | WR     | Avg PnL
PROBATION   | 2295 | 40.5%  | -0.12%   ← 66% of closed picks!
WATCH       |  932 | 61.5%  | +0.54%   ← THE SWEET SPOT
SANDBOX     |  168 | 27.4%  | -0.48%
PROVEN      |   31 | 32.3%  | +0.16%   ← WORSE THAN WATCH AND PROBATION!
DEVELOPING  |   25 | 52.0%  | +0.87%
```

**WATCH tier outperforms PROVEN tier by 29 percentage points.** This is a system flaw, not natural variation. PROVEN strategies are over-fitted or regressed — they've earned their tier through historical edge that no longer exists.

The two strategies that were banned last session (`proven_triple_ema_prop` at 14% WR, `proven_propfirm_cons_prop` at 17% WR) were BOTH in the PROVEN bucket. The PROVEN tier is not a quality signal — it may be a **reverse indicator**.

### Root Causes

1. **PROVEN graduation is too easy** — strategies enter PROVEN with minimal trades (< 30 sample)
2. **No graduation expiry** — strategies that earn PROVEN status never lose it even after regression
3. **Misleading names** — "proven" in strategy name ≠ PROVEN tier
4. **No ongoing audit** — PROVEN tier is a graveyard of once-successful strategies

### Fix (P1)

1. **Trust Tier Auto-Demotion**: Any PROVEN strategy with WR < 40% over last 30 trades → demote to WATCH
2. **Trust Tier Maintenance Criteria**: To STAY in PROVEN tier, WR must remain ≥ 50% or PF ≥ 1.3 over trailing 50 trades
3. **Faster WATCH→PROVEN graduation**: WATCH strategies with 30+ trades, WR ≥ 60%, PF ≥ 1.5 should graduate sooner
4. **Score requirement by tier**:
   - PROBATION: minimum score 70 (not 65) to generate a pick
   - SANDBOX: minimum score 75 (highest bar because zero history)
   - WATCH: minimum score 60
   - PROVEN: minimum score 55 (trust is earned — lower bar)

---

## 3. Asset Class ROI Map — Where to Play, Where to Sit Out

### Empirical Results

```
Asset Class | n    | WR     | Avg PnL  | Verdict
CRYPTO      | 2820 | 48.3%  | +0.21%   | PRIMARY FOCUS — has edge, needs refinement
EQUITY      |  465 | 35.3%  | -0.77%   | BLEEDING — requires dedicated scoring module
FOREX       |  139 | 28.8%  | -0.33%   | SUSPEND — no sustainable edge found
COMMODITY   |   12 |  8.3%  | -0.70%   | HARD DISABLE — statistically bankrupt
ETF         |   12 | 41.7%  | -0.95%   | WAIT — too few picks, negative avg PnL
FUTURES     |    3 |  0.0%  | -0.45%   | HARD DISABLE — no wins
```

### Findings

**CRYPTO is the only profitable asset class** (avg +0.21% per pick). Every other AC has negative average PnL. The system's EQUITY module is particularly destructive: 465 picks at WR=35.3% / avg -0.77% means it has quietly eroded significant capital.

**Current active picks** reveal the problem is ongoing:
- EQUITY: 47 active picks, **avg score = 25** — we have 47 EQUITY picks with an average score of 25 open RIGHT NOW
- FOREX: 4 active picks, avg score = 21 — essentially random signal quality

### Fix (P0)

1. **COMMODITY: hard disable** (`"COMMODITY" in BANNED_ASSET_CLASSES`)
2. **FUTURES: hard disable** 
3. **FOREX: require score ≥ 75 AND confluence ≥ 8 AND WATCH+ tier** — effectively suspends 95%+ of FOREX picks
4. **EQUITY: require score ≥ 65 AND INTRADAY timeframe preferred** (EQUITY WR: INTRADAY likely higher)
5. **ETF: pause until 50+ picks accumulated for meaningful stats**

### Active Picks Triage (Immediate)

The 47 active EQUITY picks with avg score=25 must be mass-closed or allowed to expire. These are low-quality picks bleeding through a filter gap. Recommend:
- **Close all EQUITY picks with score < 40 immediately** (GRADE_GATE or manual purge)
- **Close all FOREX picks with score < 50**

---

## 4. Strategy Graveyard — What to Ban vs. Boost

### Strategies to BAN (Based on 3,451 Closed Picks)

```
Strategy                                | n   | WR    | Avg PnL | Action
st_rsi_momentum_confluence              | 108 | 12.0% | -2.63%  | BAN IMMEDIATELY
crypto_drawdown_convexity_recovery_v1   |  12 | 16.7% | -0.30%  | BAN (n too small but trend clear)
crypto_mtf_ema_slope_alignment_v1       |  19 | 26.3% | -0.36%  | BAN
enhanced_ml_A_xgboost                   | 123 | 29.3% | -0.54%  | INVESTIGATE/BAN
crypto_kalman_trend_residual_reversion  |  10 | 30.0% | -0.17%  | WATCH (borderline)
st_bb_squeeze_expansion                 |  81 | 32.1% | -0.33%  | BAN
macd_crossover                          |  30 | 33.3% | -0.65%  | BAN
```

**`st_rsi_momentum_confluence` is the most urgent ban**: 108 picks at 12% WR and -2.63% average loss. This single strategy may have cost the system 95+ losing trades.

`enhanced_ml_A_xgboost` at 29.3% WR on 123 picks deserves investigation — XGBoost is a quality signal type but this configuration is failing. Either the feature set or the training data is broken.

### Golden Strategies — Boost These

```
Strategy                         | n   | WR    | Avg PnL | Action
st_rsi_vol_bounce                |  16 | 93.8% | +2.43%  | PROVEN_WINNER, boost +15
atr_regime_rsi                   |  21 | 81.0% | +0.40%  | PROVEN_WINNER, boost +12
st_fear_greed_contrarian         | 423 | 80.6% | +1.26%  | PROVEN_WINNER (already?), confirm boost
gainer_compression_relaxed_mut   |  12 | 75.0% | +1.44%  | WATCH (n=12 small, promote to WATCH)
st_obv_support_divergence        | 185 | 62.7% | +0.82%  | solid — maintain/boost +8
rsi_bounce                       |  21 | 61.9% | +2.29%  | boost +8 (high avg win)
claude_ml_moderate_mut           |  34 | 55.9% | +0.69%  | maintain
macd_rsi_confluence              |  78 | 55.1% | +0.83%  | maintain
```

`st_fear_greed_contrarian` deserves special attention: **80.6% WR on 423 picks** is one of the most statistically significant edges in the entire dataset (p < 0.0001). It is already in use — ensure it is NOT being blocked by any DoW or mode filter. It should be allowed to fire freely.

---

## 5. Timeframe Intelligence

### Timeframe WR by Closed Picks

```
Timeframe | n    | WR    | Avg PnL | Assessment
INTRADAY  | 1275 | 53.6% | +0.26%  | BEST TIMEFRAME — promote
SCALP     |  270 | 44.8% | +0.27%  | OK avg win, but WR needs floor of 65 score
SWING     | 1775 | 41.0% | -0.09%  | WEAK — higher score bar needed
POSITION  |  131 | 29.8% | -0.48%  | BLOCKED (Step 17) — confirmed correct
```

**INTRADAY is the highest-performing timeframe** (53.6% WR). The system should:
1. **Prioritize INTRADAY** picks when multiple signals fire simultaneously
2. **SWING picks require score ≥ 62** (they drag down averages)
3. **SCALP requires score ≥ 65** (already implemented — keep)
4. **POSITION permanently blocked** (already implemented — correct)

### Exit Behavior Analysis

```
Exit Reason | n   | WR     | Avg Win/Loss | Insight
SL          | 651 |  0.0%  | -0.54%       | Soft SL — small losses
SL_HIT      | 580 |  0.0%  | -2.87%       | Hard SL — large losses
TP          | 382 | 100.0% | +0.94%       | Gentle TP
TP_HIT      | 342 | 100.0% | +3.56%       | Real targets being hit
TP_2_0_HIT  |  40 | 100.0% | +6.64%       | TP scaling working
EXPIRED     | 631 | 66.1%  | +0.52%       | Time-exits winning 66%!
TIME_EXIT   | 177 | 68.9%  | +0.48%       | Holding winners pays
```

**Key Insight**: EXPIRED and TIME_EXIT picks win 66-69% of the time at positive PnL. This means picks that DON'T hit their SL and simply expire are MORE likely to be winners. Our SL threshold may be **too tight** — we're being stopped out of positions that would have recovered and expired as winners.

**SL calibration recommendation**: Review ATR multiplier for SWING picks specifically. If time-exits are 66% WR but SL_HIT is our most common loss event (-2.87% avg), we may want ATR-based SL widening for SWING positions.

---

## 6. PROVEN Tier Reconstruction Plan

### The WATCH Tier Is Actually the Quality Signal

**WATCH (61.5% WR, +0.54% avg) is the best performing tier** — outperforming PROVEN (32.3%) by 29pp. This needs to be the anchor for the scoring multiplier, not PROVEN.

### Proposed Trust Tier Overhaul

| Tier | WR Floor | Trade Count | PF Floor | Score Req | Multiplier |
|------|----------|-------------|----------|-----------|------------|
| SANDBOX | None | 0-14 | None | 75+ | 0.20x |
| PROBATION | None | Any with issues | < 1.0 | 70+ | 0.45x |
| DEVELOPING | 45%+ | 15-29 | 1.0+ | 60+ | 0.65x (new tier) |
| WATCH | 50%+ | 30-74 | 1.2+ | 60+ | 0.90x |
| PROVEN | 58%+ | 75+ | 1.5+ | 55+ | 1.40x |

**Auto-demotion rules:**
- PROVEN → WATCH if trailing-30-trade WR drops below 45%
- WATCH → PROBATION if trailing-15-trade WR drops below 35%
- Any tier → SANDBOX if PF drops below 0.70 over 20+ trades

---

## 7. Crypto-Specific Alpha Sources

### 7.1 Funding Rate Integration (FREE, Binance API)

**Impact: Expected +5-8% WR on eligible picks**

Funding rates tell you positioning: positive = crowded longs (fade or be cautious), negative = crowded shorts (buy signal).

```python
# Binance Futures Funding Rate API (free, no auth needed)
# GET https://fapi.binance.com/fapi/v1/premiumIndex?symbol=BTCUSDT

def get_funding_rate_factor(symbol: str) -> int:
    """Returns score adjustment based on funding rate."""
    rate = fetch_funding_rate(symbol)
    if rate is None:
        return 0
    if rate < -0.05:   # Extreme short crowding → strong BUY signal
        return +12
    elif rate < -0.02:  # Moderate short crowding → mild BUY
        return +6
    elif rate > 0.10:   # Extreme long crowding → BUY BLOCKED
        return -15  # Strong penalty for LONG into crowded longs
    elif rate > 0.05:   # High long crowding → caution
        return -8
    elif -0.02 <= rate <= 0.02:  # Neutral
        return 0
    return 0
```

**Implementation**: Add as Step 18 in smart_picks_engine.py. Only applies to CRYPTO picks with perp/futures market (symbols ending in USDT that have futures listings).

### 7.2 Liquidity Tier Filtering (Kimi Spec)

**Impact: Eliminates low-liquidity traps (JTOUSDT-style failures)**

```python
# Tier thresholds (24h quote volume in USDT)
LIQUIDITY_TIERS = {
    "TIER_1": 500_000_000,   # $500M+ → full allowance
    "TIER_2": 100_000_000,   # $100M+ → 80% allowance
    "TIER_3":  30_000_000,   # $30M+ → 50% allowance
    "TIER_4":  10_000_000,   # $10M+ → 25% allowance  
    "REJECT":   3_000_000,   # <$3M → reject entirely
}
```

Direct score penalty for low liquidity:
- TIER_4: -10 points
- REJECT: return None (hard block)

### 7.3 Volatility Regime Gate

**Impact: Prevents SL whipsaws in extreme volatility**

```python
# Regime-based mode filtering
REGIME_MODE_RULES = {
    "EXTREME_VOL": ["SCALP"],     # Only scalps allowed — fast in/out
    "HIGH_VOL":    ["SCALP", "INTRADAY"],  # No swing in high vol
    "NORMAL_VOL":  ["SCALP", "INTRADAY", "SWING"],  # All allowed
    "LOW_VOL":     ["SCALP", "INTRADAY", "SWING"],  # Best environment
}
```

### 7.4 Winning Strategy Amplification

Top crypto strategies by WR (all statistically significant):
1. `st_rsi_vol_bounce` — 93.8% WR / 16 picks: small n but extreme edge. Graduate to PROVEN.
2. `atr_regime_rsi` — 81.0% WR / 21 picks: combine with volatility regime awareness.
3. `st_fear_greed_contrarian` — 80.6% WR / 423 picks: **this is the crown jewel**.
4. `st_obv_support_divergence` — 62.7% WR / 185 picks: solid, high n.

**Action**: When a pick has ≥ 2 of these winning strategies in its consensus, apply a +20 stack bonus.

---

## 8. EQUITY Module Remediation

EQUITY is the second-largest class (465 closed picks, 35.3% WR, -0.77% avg PnL). With 47 active picks averaging score=25, the system is actively damaging returns.

### Root Cause Assessment

Equity picks score low (avg ~25 in active book) because:
1. The consensus systems are not calibrated for equity price behavior
2. SWING timeframe dominates EQUITY, which is the worst timeframe combination
3. No earnings calendar awareness (gap risk on planned events)
4. No sector rotation awareness

### Equity-Specific Fixes (P1)

1. **Immediate purge**: Close all active EQUITY with score < 40 (emit GRADE_GATE exit)
2. **EQUITY minimum score = 65** (no exceptions — EQUITY WR at 65+ should be ~60%+)
3. **EQUITY INTRADAY only** — no SWING equity picks until WR improves above 45%
4. **EQUITY blacklist** (negative WR stocks): identify from closed picks by symbol
5. **EQUITY confluence minimum = 8** (higher bar than crypto's 5-6)

---

## 9. FOREX Suspension Protocol

28.8% WR on 139 picks with avg -0.33% means FOREX is a systematic loser. There's no edge to protect here.

**P0 Action**: Set FOREX minimum score = 80 (currently the maximum achievable is ~75 for most picks). This effectively suspends FOREX without removing the code.

**P1 Action**: If WR improves to 40%+ over next 50 FOREX picks, lower the bar to 70.

---

## 10. P0/P1/P2 Implementation Roadmap

### P0 — Do This Week (Expected +5-8% WR)

| Action | File | Expected Impact | Effort |
|--------|------|----------------|--------|
| Ban `st_rsi_momentum_confluence` | smart_picks_engine.py | +3% WR (108 picks at 12% evicted) | 5 min |
| Ban `st_bb_squeeze_expansion` | smart_picks_engine.py | +1% WR (81 picks at 32%) | 5 min |
| Ban `macd_crossover` | smart_picks_engine.py | +0.5% (30 picks at 33%) | 5 min |
| Ban `enhanced_ml_A_xgboost` | smart_picks_engine.py | +1% WR (123 picks at 29%) | 5 min |
| Global min score gate = 60 | smart_picks_engine.py | BIGGEST IMPACT: cuts 53% of picks | 15 min |
| PROBATION score floor = 70 | smart_picks_engine.py | Elevates PROBATION quality | 10 min |
| FOREX min score = 80 | smart_picks_engine.py | Effectively suspends FOREX | 5 min |
| COMMODITY hard disable | smart_picks_engine.py | Stops 8.3% WR bleeding | 5 min |
| Close active EQUITY<40 score | Ops/manual | Stops active bleeding | 10 min |

### P1 — This Month (Expected additional +5-8% WR)

| Action | File | Expected Impact | Effort |
|--------|------|----------------|--------|
| Funding rate integration (Step 18) | smart_picks_engine.py | +5-8% WR on eligible picks | 2-3 hours |
| Liquidity tier filtering (Step 19) | smart_picks_engine.py | Blocks JTOUSDT-class failures | 1-2 hours |
| Trust tier auto-demotion | trust_tier_engine.py | Fixes PROVEN paradox over time | 4 hours |
| EQUITY INTRADAY-only gate | smart_picks_engine.py | Improves EQUITY WR | 30 min |
| Win-strategy stack bonus (+20) | smart_picks_engine.py | Amplifies crown jewel strategies | 30 min |

### P2 — This Quarter (Structural)

| Action | File | Expected Impact | Effort |
|--------|------|----------------|--------|
| Volatility regime gate | smart_picks_engine.py | Prevents SL whipsaw | 3-5 hours |
| PROVING tier reconstruction | trust_tier_engine.py | Makes PROVEN trustworthy | 1 week |
| EQUITY dedicated scoring module | equity_score_module.py | EQUITY WR 35%→50%+ | 2-3 weeks |
| FOREX dedicated scoring module | forex_score_module.py | FOREX WR 28%→45%+ OR suspend | 2-3 weeks |
| XGBoost retraining | enhanced_ml_A_xgboost | Rescue the ML model | 1-2 weeks |

---

## 11. Expected Impact Model

If P0 changes are applied fully:

**Scenario 1 (Conservative):**
- Eliminate 53% of score<60 picks (36.6% WR → dropped)
- Remaining mix: ~90% score 50+ picks at ~54-61% WR
- Expected new overall WR: **53-56%**
- Fewer picks (~40-50 active at a time vs 110)
- Higher quality: each pick meaningful

**Scenario 2 (Optimistic, P0+P1):**
- Score gate + strategy bans + funding rate + liquidity tier
- Expected WR: **58-62%** for SCALP+INTRADAY in CRYPTO
- WATCH tier as primary output focus (61.5% WR anchor)
- PROVEN tier rebuilt by quarter end with 58%+ floor

---

## 12. The Hedge Fund Mandate

Hedge fund quality requires 3 things we currently lack consistently:

1. **Signal selectivity** — HFs write 10-20 high conviction picks/day, not 100 mediocre ones. Gate at score 65+ or 70+.
2. **Strategy lifecycle discipline** — HFs fire strategies the moment they stop performing. Implement auto-disable after 20+ trades at WR < 40%.
3. **Correlated risk awareness** — HFs limit sector/asset class concentration. Never allow >30% of active book in same asset at same time.

The core irony: **our WATCH tier already performs at hedge fund quality** (61.5% WR). The problem is we're diluting it with 64.8% PROBATION picks dragging down the average.

**The answer is not better picks. The answer is fewer, better-filtered picks.**

---

## References

- `docs/EDGE_FLAW_ANALYSIS_2026-04-06.md` — DoW + strategy flaws detail
- `Kimi_Agent_High-Score Asset Picks/ANTIGRAVITY_HEDGE_FUND_ENHANCEMENT_PLAN.md` — Kimi recommendations
- `Kimi_Agent_High-Score Asset Picks/risk_management_framework.md` — Position sizing framework
- `Kimi_Agent_High-Score Asset Picks/crypto_enhancements.py` — Liquidity tier + funding rate code
- `Kimi_Agent_High-Score Asset Picks/INTEGRATED_ENHANCEMENT_ROADMAP.md` — Phase-by-phase plan
- Closed picks audit: `antigravity_closed_picks_2026-04-06.csv` (3,451 picks)
- Active picks: `antigravity_active_picks_2026-04-06.csv` (110 picks)
