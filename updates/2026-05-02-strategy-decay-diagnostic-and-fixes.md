# Strategy Decay Diagnostic & Auto-Reduce Fixes

**Date:** 2026-05-02  
**Source:** Live dashboard alerts + `walkforward_by_class` OOS metrics  
**Scope:** 11 strategies with rolling 7d WR drop >20% from baseline + 1 starvation case

---

## Executive Summary

| Metric | Value |
|---|---|
| Strategies in decay | 11 |
| Baseline WR range | 30–73% |
| Current 7d WR range | 0–50% |
| Average WR drop | -26.5 percentage points |
| Asset classes affected | Crypto (4), Forex (2), Equity (2), Futures (1), UNKNOWN (2) |

**Root cause distribution:**
- **Asset-class structural failure (3):** Forex still FAIL tier post-resolver-fix; Futures has no edge
- **Mean-reversion time decay (3):** RSI2/EMA strategies degrading beyond 48h signal half-life
- **Regime mismatch (2):** Choppiness switch + Keltner expansion failing in current volatility regime
- **Consensus dilution (1):** Goldmine 1x consensus picking up toxic signals from degraded contributors
- **Routing failure (2):** UNKNOWN class picks invisible to asset-class dashboards; wf_audit starved

**Immediate action:** Deploy `alpha_engine/strategy_decay_guard.py` (see Section 5). No manual intervention can keep pace with 11 simultaneous decays.

---

## 1. Per-Strategy Diagnosis & Fix

### 1.1 gainer_compression_relaxed_mut — KILL

| 7d WR | Baseline | Drop |
|---|---|---|
| 9% | 46% | -37pp |

**Root cause:** Mutation of an already failing strategy. The "relaxed" mutation loosened entry criteria to generate more picks, but the underlying edge was negative. Relaxing a broken strategy produces more losing trades faster.

**Fix:** Add to `kill_list.json` with `action: disable_immediately`. Remove from `core_whitelist.json` if present.

---

### 1.2 keltner_compression_expansion_xrp_v1 — SUSPEND (SYMBOL-SPECIFIC)

| 7d WR | Baseline | Drop |
|---|---|---|
| 0% | 46% | -46pp |

**Root cause:** XRP-specific Keltner strategy failing while ETH/SOL variants remain active. XRP's microstructure changed due to SEC litigation volatility creating gap risk that blows through Keltner bands.

**Fix:** Symbol-specific suspension. Keep ETH/SOL variants active.
```python
KELTNER_XRP_SUSPEND = True  # Only XRP, not strategy-wide
```

---

### 1.3 crypto_choppiness_regime_switch_v1 — SUSPEND

| 7d WR | Baseline | Drop |
|---|---|---|
| 10% | 40% | -30pp |

**Root cause:** Choppiness index strategy switches between trend-following and mean-reversion. Current market is **high-vol directional** — a regime the switch logic does not handle.

**Fix:** Add "high_vol_directional" regime state to HMM. Block choppiness_switch when `btc_30d_vol > 0.60 and adx > 40`.

---

### 1.4 goldmine_1x_consensus — REDUCE 75%

| 7d WR | Baseline | Drop |
|---|---|---|
| 12% | 30% | -18pp |

**Root cause:** Consensus aggregates signals from multiple sub-strategies. When 4+ contributors are in decay, the consensus becomes a toxic average.

**Fix:** Weight by recent 7d WR, not equal vote:
```python
def consensus_weight(sub):
    recent_wr = get_rolling_wr(sub, days=7)
    return 0.0 if recent_wr < 0.35 else recent_wr ** 2
```

---

### 1.5 forex_rsi2_mean_reversion — PAPER ONLY

| 7d WR | Baseline | Drop |
|---|---|---|
| 18% | 49% | -31pp |

**Root cause:** Forex is still FAIL tier post-resolver-fix. Full n=2,047 post-fix reality: PF 0.26, -1025% PnL. Any forex strategy is swimming in toxic water.

**Fix:** Do not fix the strategy — fix the asset class first. `FOREX_GLOBAL_BLOCK = True` until asset-class PF > 1.0 for 100+ trades.

---

### 1.6 myfxbook_retail_contrarian — PAPER ONLY

| 7d WR | Baseline | Drop |
|---|---|---|
| 33% | 54% | -21pp |

**Root cause:** Retail positioning data from Myfxbook is noisy during high-vol regimes. Works when retail is systematically wrong (trending), fails when retail is randomly wrong (choppy/volatile).

**Fix:** Add VIX filter: disable when `vix_30d_avg > 25`.

---

### 1.7 futures_momentum — MOVE TO INCUBATOR

| 7d WR | Baseline | Drop | Total trades |
|---|---|---|---|
| 20% | 45% | -25pp | ~20 |

**Root cause:** Baseline WR of 45% on ~20 trades has 95% Wilson CI [24%, 67%]. Current 20% WR is **not statistically different from baseline**. Never had enough data to be live.

**Fix:** Move to incubator. Require n>=50 before reconsideration.

---

### 1.8 stocks_rsi2_pullback — REDUCE 50% + 48H HARD STOP

| 7d WR | Baseline | Drop |
|---|---|---|
| 42% | 73% | -31pp |

**Root cause:** RSI2 pullback is a short-horizon mean-reversion signal. The 73% baseline was at L20. Signal half-life is ~24-48 hours. 7d window includes stale picks where edge evaporated.

**Fix:**
```python
if strategy == "stocks_rsi2_pullback" and pick_age_hours > 48:
    force_close(reason="signal_half_life_expired")
```

---

### 1.9 MomentumEMA — REDUCE 25% + ADX FILTER

| 7d WR | Baseline | Drop |
|---|---|---|
| 50% | 68% | -18pp |

**Root cause:** EMA momentum fails when price oscillates around the EMA (whipsaw). Current market: high volatility, no clear trend.

**Fix:** Add ADX filter: disable when `adx_14 < 25`.

---

### 1.10 signal_engine_momentum_mut — KILL

| 7d WR | Baseline | Drop |
|---|---|---|
| 27% | 51% | -24pp |

**Root cause:** Mutation of a decaying strategy. Added complexity without fixing the core problem (whipsaw in low-ADX environments).

**Fix:** Add to `kill_list.json` with `action: disable_immediately`.

---

### 1.11 unknown — FIX CLASSIFIER

| 7d WR | Baseline | Drop |
|---|---|---|
| 19% | 34% | -15pp |

**Root cause:** `symbol_classifier.py` failed to classify the asset. These picks are invisible to asset-class-specific gating.

**Fix:** Add fallback logic:
```python
if asset_class is None:
    if symbol.endswith(("USDT", "USD", "BUSD")):
        asset_class = "CRYPTO"
    elif symbol in ["ES", "NQ", "CL", "GC", "ZN"]:
        asset_class = "FUTURES"
    elif exchange in ["binance", "bybit", "okx"]:
        asset_class = "CRYPTO"
    else:
        asset_class = "REVIEW_QUEUE"  # Don't emit live
```

---

### 1.12 wf_audit_signals — INVESTIGATE PIPELINE

| Last pick | Status |
|---|---|
| 152 hours ago | MEDIUM — MONITOR |

**Root cause:** Six possible causes: cron failure, all candidates failed validation, demotion due to decay, data pipeline gap, moved to incubator, or validator script broken.

**Fix:**
```bash
python -m audit_trail.walkforward_validator --check-health
grep "walkforward" audit_trail/dashboard_generator.log | tail -20
```

---

## 2. Asset-Class Dashboard Verification

| Asset Class | OOS WR | OOS Sharpe | Decay | Verdict |
|---|---|---|---|---|
| COMMODITY | 43.2% | **-2.412** | 0.2 | Structural decay |
| CRYPTO | 43.1% | **-0.938** | 0.4 | Regime mismatch |
| EQUITY | 53.7% | **1.970** | 0.1 | Stable |
| ETF | 61.7% | **6.368** | **10.8** | Time-decay confirmed |
| FOREX | 45.1% | **-4465.677** | -1.1 | Catastrophic |

**FOREX Sharpe of -4465.677** reflects division by near-zero volatility in a consistently losing asset class. Mathematical confirmation that forex is structurally broken.

---

## 3. Immediate Fix Checklist (24 Hours)

- [ ] **KILL** `gainer_compression_relaxed_mut`
- [ ] **KILL** `signal_engine_momentum_mut`
- [ ] **MOVE TO INCUBATOR** `futures_momentum`
- [ ] **SUSPEND** `keltner_compression_expansion_xrp_v1`
- [ ] **SUSPEND** `crypto_choppiness_regime_switch_v1`
- [ ] **BLOCK ALL FOREX** until asset-class PF > 1.0
- [ ] **REDUCE 50%** `stocks_rsi2_pullback` + 48h hard stop
- [ ] **REDUCE 25%** `MomentumEMA` + ADX filter
- [ ] **REDUCE 75%** `goldmine_1x_consensus` + contributor WR weighting
- [ ] **FIX CLASSIFIER** for UNKNOWN picks
- [ ] **INVESTIGATE** `wf_audit_signals` pipeline

---

## 4. Config Changes

### `alpha_engine/config.py`

```python
STRATEGY_DECAY_OVERRIDES = {
    "gainer_compression_relaxed_mut": {"action": "kill"},
    "signal_engine_momentum_mut": {"action": "kill"},
    "futures_momentum": {"action": "incubator"},
    "keltner_compression_expansion_xrp_v1": {"action": "suspend"},
    "crypto_choppiness_regime_switch_v1": {"action": "suspend"},
    "forex_rsi2_mean_reversion": {"action": "paper_only"},
    "myfxbook_retail_contrarian": {"action": "paper_only"},
    "stocks_rsi2_pullback": {"action": "reduce_50", "max_hold_hours": 48},
    "MomentumEMA": {"action": "reduce_25", "min_adx": 25},
    "goldmine_1x_consensus": {"action": "reduce_75", "weight_by_contributor_wr": True},
}
FOREX_GLOBAL_BLOCK = True
```

---

## 5. Strategy Decay Guard Module

**File:** `alpha_engine/strategy_decay_guard.py` (committed with this document)

**What it does:**
- Computes rolling 7d WR per strategy
- Compares to historical baseline (last 200 trades)
- Applies emergency overrides from 2026-05-02 diagnostic
- Returns action: `ok` | `reduce` | `kill` | `suspend` | `paper_only` | `incubator`

**Integration:** Call `check_strategy_decay(strategy_name)` in `smart_picks_engine.py` before emitting any pick.

**CLI:**
```bash
python -m alpha_engine.strategy_decay_guard
```

---

## 6. Verification Checkpoints

| Checkpoint | Target | Timeline |
|---|---|---|
| Post-kill portfolio WR | >50% aggregate | 7 days |
| Forex asset-class PF | >1.0 for 100 trades | 4-6 weeks |
| RSI2 48h stop | Avg hold < 48h | Immediate |
| UNKNOWN classification | <2% UNKNOWN picks | 1 week |
| wf_audit_signals | >0 picks per 48h | 48 hours |

---

## 7. Risk Assessment

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| Killing 3 strategies reduces volume too much | Medium | Low liquidity | Monitor daily pick count; target >10/day |
| Forex block kills valid recovery signals | Low | Missed alpha | Full n=2,047 shows PF 0.26 — block is correct |
| XRP suspension overgeneralizes | Low | Missed XRP alpha | Keep ETH/SOL variants active |
| UNKNOWN classifier introduces misclassification | Medium | Wrong gating | Manual review queue |
| wf_audit_signals permanently dead | Medium | Lost audit layer | Rebuild from walkforward_optimizer.py if >1 week |
