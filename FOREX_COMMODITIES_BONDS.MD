# FOREX / COMMODITIES / BONDS Recovery Plan

**Date:** 2026-05-03  
**Primary baseline:** `audit_dashboard/data/dashboard_data.json`  
**Window diagnostics:** `reports/HOURLY_AUDIT_04Z.md`  
**FOREX investigation:** `reports/FOREX_RESCUE_CONSOLIDATED_2026_05_03.md`  
**Prior remediation notes:** `FOREX_FIXES_2026-03-26.md`  
**Policy constraint:** Rehabilitation-first pipeline from `MEMORY.md`
**Prepared for:** Repository-wide asset-class recovery and execution planning request (May 2026).
---

## 1. Executive Summary

The non-crypto book is not uniformly broken. It has one crisis, one unstable winner, and one promising but unproven sleeve.

### Current State

| Asset Class | Status | PF | WR | Resolved n | Total PnL % | Verdict |
|---|---:|---:|---:|---:|---:|---|
| **FOREX** | stressed | **0.27** | 46.4% | 1169 | **-986.30%** | **P0 rescue** |
| **COMMODITY** | stable | **1.78** | 46.9% | 750 | **+167.19%** | **P1 stabilize recency** |
| **BOND** | thin_sample | **1.72** | 55.6% | 18 | **+3.41%** | **P1 scale with guardrails** |

### Window Diagnostics

| Asset Class | 7d PF | 30d PF | Read |
|---|---:|---:|---|
| **FOREX** | 0.44 | 0.80 | Still structurally below floor |
| **COMMODITY** | 1.18 | 0.81 | Long-run edge exists, recent drift is real |
| **BOND** | n/a | n/a | No statistical authority yet |

### Bottom Line

- **FOREX is the emergency.** The single highest-leverage fix is the JPY corruption-filter false-positive issue. That fix alone can move FOREX from catastrophic to borderline viable. After that, the class must be repaired strategy by strategy through the rehabilitation pipeline.
- **COMMODITIES are not failing; they are drifting.** The class has real long-run edge, but recent degradation means contributor quality and regime handling are too loose.
- **BONDS are not underperforming; they are under-sampled.** The task is not rescue. The task is controlled evidence generation.

---

## 2. Root Cause Analysis by Asset Class

## FOREX — P0 Rescue

### What is Broken
FOREX is the only class with sufficient sample size to call the current state unacceptable. PF 0.27 over 1169 resolved trades is not noise. It is a class-level failure.

### Primary Root Cause: Corruption Filter is Rejecting Valid JPY Winners
From `reports/FOREX_RESCUE_CONSOLIDATED_2026_05_03.md`:

- 44% of FOREX recent closed trades are JPY pairs.
- `_pnl_pct_looks_corrupt()` in `audit_trail/dashboard_generator.py:4163-4240` flags legitimate JPY outcomes as corrupt because the logic confuses pip-scale moves with percent-scale reporting.
- Current thresholds:
  - `_PNL_PCT_CORRUPT_MIN_REPORTED = 20.0`
  - `_PNL_PCT_CORRUPT_MAX_IMPLIED = 1.0`
  - `_PNL_PCT_CORRUPT_DIVERGENCE = 10.0`
- JPY pairs naturally produce very large reported/implied divergence ratios under this logic.

> ⚠️ **[PEER REVIEW PENDING]** This claim requires validation from `dashboard_generator.py:4163-4240`. The PF recovery estimate (~1.15-1.25) is theoretical until peer-acknowledged. NO CODE CHANGE until peer validation is complete.

> **Verification checkpoint:** Read `_pnl_pct_looks_corrupt()`, confirm JPY false-positive rate, validate the 10x → 50x threshold change is safe.

This is the highest-leverage item in the entire plan.

### Secondary Root Cause: Deeply Toxic Strategy Tails
The worst contributors are already identified:

- `forex_copy_trader` — WR 2.2%
- `cta_replicator` — WR 8.3%
- `non_crypto_consensus` — WR 0%

These are not mild underperformers. They are class poison. They must enter structured rehabilitation immediately. They are not to be blindly killed; they must move through the six-stage rehabilitation pipeline.

### Tertiary Root Cause: Symbol Mix is Contaminated
Winning pairs and losing pairs are not mixed evenly.

**Winners:**
- USDCAD — 62%+ WR, PF 2.8+
- USDCHF — 62%+ WR, PF 2.8+
- GBPUSD — 63%+ WR, PF 2.6+
- USDJPY — 54% WR, PF 1.58

**Losers:**
- EURJPY — 0% WR, PF 0.12
- GBPJPY — 0% WR, PF 0.12
- AUDJPY — 0% WR, PF 0.12
- CADJPY — PF 0.75

This is a clean sign that the class needs **pair-level allowlists/denylists**, not generic FOREX-wide treatment.

### Additional Operating Flaws (from `FOREX_FIXES_2026-03-26.md`)

- Session timing is wrong; too much Asian-session-only exposure
- TP/SL is too wide for FX microstructure
- Session-aware entry gating is missing
- Tighter TP/SL required: **0.5% TP / 0.3% SL**
- Several toxic legacy strategies already blocked:
  - `volume_spike_breakout`
  - `MomentumEMA`
  - `macd_crossover`
  - `kimi_signal_tracking`

### Strategic Conclusion
FOREX is not one problem. It is a stack:
1. Bad accounting/filtering
2. Toxic strategy tails
3. Contaminated pair mix
4. Weak session discipline
5. Poor risk template fit

The order matters. Fix the measurement distortion first. Then rehabilitate the strategy layer.

---

## COMMODITIES — P1 Stabilization

### What is Broken
COMMODITIES are profitable long-run but weak in the recent window.

- Long-run PF: **1.78**
- 30d PF: **0.81**
- 7d PF: **1.18**

This is not a broken asset class. It is an unstable one. The edge exists, but the recent deployment mix is too loose.

### Root Cause 1: Mixed Contributor Quality
The class likely combines:
- Strong dedicated commodity logic
- Generic multi-asset systems
- Copy-trader spillover
- Possibly regime-insensitive entries

That mixture is enough to preserve long-run profitability while still damaging the recent window.

### Root Cause 2: Regime Sensitivity
The prior analysis points to weak performance on both long and short splits in the recent slice. That means this is not a simple direction bias problem. It is a **regime adaptation problem**.

The class needs:
- Volatility-conditioned sizing
- Trend-state awareness
- Stronger entry suppression in choppy environments
- Contributor-level attribution so drift is caught before the class PF rolls over

### Root Cause 3: Attribution is Not Operational Enough
The class needs a rolling contributor table showing:
- Strategy
- Symbol
- Direction
- Source
- Recent PF
- Recent WR
- Recent exit-reason mix

Without this, the class remains “stable until suddenly not.”

### Strategic Conclusion
COMMODITIES do not need emergency surgery. They need tighter governance:
1. Isolate recent drag contributors
2. Adapt sizing by regime
3. Rehabilitate weak contributors before they can pull the class below 1.0 again

---

## BONDS — P1 Scale-Up With Guardrails

### What is Broken
BONDS are not statistically proven.

- PF 1.72
- WR 55.6%
- Resolved n = 18

This is below the evidence threshold by a wide margin. The current problem is **sample insufficiency**, not negative expectancy.

### Root Cause 1: Too Little Throughput
The class is not generating enough observations to establish durability. Any current performance reading is fragile.

### Root Cause 2: Probable Dependency on Spillover Systems
With such a small sample, bond picks may be coming from broad multi-asset systems rather than dedicated fixed-income logic. That makes the current PF hard to trust.

**Throughput Analysis Required:**

Before setting the n≥100 gate, calculate:

```
Current weekly BOND signal rate: [MEASURE FROM RECENT DATA]
Weeks to reach n=100: 100 / weekly_rate

If weekly_rate < 1.5:
  → n≥100 is unrealistic in 90-day window
  → Adjust gate to: n≥50 with PF≥1.5, WR≥55%
  → Add infrastructure change: increase candidate generation

If weekly_rate >= 1.5:
  → n≥100 gate is achievable
  → Track weekly toward target
```

**Expand throughput via:**
- TLT/IEF/SHY/BND/AGG/LQD/HYG/JNK symbol coverage
- Yield-curve event triggers (steepener/flattener setups)
- Macro-driven duration adjustments
- Flight-to-safety cross-asset filters

### Root Cause 3: No Explicit Bond Expansion Plan
The class needs more candidate generation across:
- Duration proxies
- Treasury ETFs
- Yield-curve steepener/flattening logic
- Macro event triggers
- Flight-to-safety setups
- Risk-off cross-asset filters

### Strategic Conclusion
BONDS should not be sized up. They should be deliberately expanded under strict evidence rules until they cross the minimum-validity gate.

---

## 3. Recovery Principles

These principles govern the whole plan.

1. **Fix the truth source before fixing the strategy layer.**  
   A class with distorted accounting cannot be diagnosed correctly.

2. **Rehabilitation before removal.**  
   Every underperformer must go through the 6-stage rehabilitation pipeline:
   - Cross-symbol
   - Cross-asset
   - Inverse
   - Mutation
   - Regime
   - Crossover

3. **Shadow-first promotion.**  
   No major change goes directly live. All repairs and new variants run in shadow mode first.

4. **Pair-level and strategy-level control beats class-level blunt force.**  
   FOREX is not one monolith. COMMODITIES are not one monolith. BONDS must not be inferred from mixed-system spillover.

5. **Evidence gates override narrative.**  
   No promotion without minimum n, PF, WR, and drawdown thresholds.

---

## 4. Target Gates

### FOREX
- **Tier-3 recovery gate:** PF >= 1.20, WR >= 48%, n >= 100 clean post-change closed trades
- **Tier-2 candidate gate:** PF >= 1.50, WR >= 50%, n >= 100, MDD <= 20%

### COMMODITIES
- **Stability gate:** 30d PF >= 1.20 and 7d PF >= 1.05 for **2 consecutive audit cycles**

### BONDS
- **Validity gate:** n >= 100 with PF >= 1.40 and WR >= 50% before any size increase

---

## 5. Three-Phase Execution Plan

## Phase I — Days 0-30: Measurement Repair and Containment

### FOREX

1. **Fix the JPY corruption filter**
   - Peer-review `_pnl_pct_looks_corrupt()` in `audit_trail/dashboard_generator.py`
   - Validate the proposed divergence threshold change from **10x to 50x**
   - Run controlled historical A/B backfill:
     - Baseline current filter
     - Candidate relaxed JPY-safe filter
   - Produce diff by:
     - Pair
     - Source
     - Strategy
     - WR
     - PF
     - False-positive re-admission risk

2. **Freeze one canonical FOREX truth source**
   - Daily report must include:
     - PF / WR / n
     - Strategy attribution
     - Symbol attribution
     - Exit reason mix
     - Accepted vs rejected rows from corruption filter
   - All downstream decisions must use the same numbers.

3. **Immediate rehabilitation intake for worst strategies**
   - Put `forex_copy_trader`, `cta_replicator`, and `non_crypto_consensus` into stage 1 of rehab.
   - First rehab axes:
     - Cross-symbol: exclude toxic JPY crosses
     - Inverse: test direction inversion
     - Regime: only run in liquid, trend-valid sessions
     - Mutation: TP/SL and timeframe variants

4. **Tighten risk template**
   - Set default FOREX TP/SL template to **0.5% / 0.3%**
   - Enforce session-aware entry gating
   - Restrict low-liquidity entry windows
   - Add max hold / expiry logic where appropriate

5. **Promote proven FOREX contributors in shadow ranking**
   - `signal_validation`
   - `super_signals`
   These become anchor strategies for rescue benchmarking.

### COMMODITIES

1. Build rolling 7d / 30d strategy attribution
2. Rank recent drag contributors by:
   - PF
   - Total loss contribution
   - Stop-loss share
   - Chop-regime failure rate
3. Tag each contributor as:
   - Keep
   - Rehab
   - Monitor

### BONDS

1. Add minimum-sample warning everywhere BOND metrics appear
2. Build candidate expansion list:
   - TLT / IEF / SHY / BND / AGG / LQD / HYG / JNK
   - Yield-curve event triggers
   - Macro-driven duration setups
3. Keep live sizing frozen until evidence threshold improves

---

## Phase II — Days 31-60: Strategy Repair and Controlled Expansion

### FOREX

1. **Run full rehabilitation pipeline on worst offenders**
   - Cross-symbol
   - Cross-asset analog testing
   - Inverse logic
   - Parameter mutation
   - Regime-conditioned deployment
   - Crossover with stronger parent components

2. **Build pair-specific operating model**
   - Promote majors with proven edge:
     - USDCAD
     - USDCHF
     - GBPUSD
     - USDJPY
   - Quarantine toxic crosses during rehab:
     - EURJPY
     - GBPJPY
     - AUDJPY
     - Weak CADJPY variants
   - No pair may contribute more than 25% of class loss during rehab window.

3. **Shadow-launch new FOREX strategies**
   Recommended additions from research:
   - `alpha_engine/strategies/forex_cb_event_fade.py`
   - `alpha_engine/strategies/forex_momentum_majors.py`
   - `alpha_engine/strategies/forex_dxy_regime_counter.py`
   - `alpha_engine/strategies/forex_tokyo_open_breakout.py`
   - `alpha_engine/strategies/forex_risk_parity_overlay.py`

   Acceptance gate per strategy:
   - n >= 50
   - WR >= 48%
   - PF >= 1.20
   - MDD <= 25%
   - No single pair > 40% of loss

4. **Re-rank strategy weights**
   - Cut capital allocation to unrecovered rehab variants
   - Shift shadow priority toward proven and near-proven variants only

### COMMODITIES

1. **Apply regime-based position sizing**
   - Reduce size in high-chop / low-follow-through environments
   - Allow full size only in confirmed trend or clean mean-reversion environments
2. **Mutate weak contributors**
   - Symbol set
   - Entry timing
   - Direction split
   - Hold period
   - Stop template
3. **Separate dedicated commodity logic from generic multi-asset spillover**
   Commodity class must be auditable on its own terms.

### BONDS

1. **Launch bond evidence-generation sprint**
   - Expand symbol coverage
   - Expand macro event logic
   - Test dedicated bond-only variants
2. **Keep risk conservative**
   - Small size
   - Capped simultaneous exposure
   - No size increase before validity gate
3. **Track source purity**
   Separate true bond strategies from multi-asset incidental picks.

---

## Phase III — Days 61-90: Promotion, Policy, and Automation

### FOREX

1. Re-measure class after filter fix + rehab cycle
2. Promote only if Tier-3 or Tier-2 gates are achieved
3. If still sub-floor after corrected accounting and rehab, hard-quarantine specific failing variants, not the whole class, unless class PF remains below 1.0 with clean data

### COMMODITIES

1. Lock in any contributor mix that restores:
   - 30d PF >= 1.20
   - 7d PF >= 1.05
   for two consecutive cycles
2. Auto-downgrade recurring drag contributors back into rehab

### BONDS

1. Decide if the class qualifies for controlled scale-up
2. If validity gate is not met, keep in incubation and continue evidence generation
3. If validity gate is met, allow modest size increase with ongoing monitoring

### Cross-Asset Policy Codification

1. Add class-level alerts:
   - PF < 1.0 over rolling 30d
   - WR drop > 8 percentage points vs prior 30d
   - Top-1 strategy contributes > 40% of class losses
2. Auto-open investigation template including:
   - Asset class
   - Strategy
   - Symbol
   - Direction
   - Timeframe
   - Source
   - Exit reason
   - Regime snapshot
3. Add evidence-quality labels:
   - Proven
   - Promising
   - Thin sample
   - Under rehabilitation
   - Quarantined

---

## 6. Concrete Work Queue

**Note:** All dates are relative to plan approval. Owner assignments marked as TBD — assign to responsible agent before execution.

## P0 — Must Execute First (Week 1-2)

| # | Task | Owner | Target Date | Dependencies |
|---|------|-------|-------------|--------------|
| 1 | **[PEER REVIEW] Validate JPY corruption filter** — read `dashboard_generator.py:4163-4240`, confirm false-positive rate, vote on 10x → 50x threshold change | TBD | +3 days | None |
| 2 | **FOREX canonical daily class-health artifact** — create automated markdown report with PF/WR/n, strategy/symbol attribution, exit-reason mix | TBD | +7 days | #1 |
| 3 | **FOREX rehab intake** — put `forex_copy_trader`, `cta_replicator`, `non_crypto_consensus` into Stage 1 (cross-symbol + inverse mutation) | TBD | +7 days | #2 |
| 4 | **FOREX session filter + TP/SL enforcement** — implement 0.5%/0.3% TP/SL, session-aware entry gating, max hold logic | TBD | +10 days | None |
| 5 | **FOREX pair-level allowlist/denylist** — USDCAD/USDCHF/GBPUSD/USDJPY ALLOW; EURJPY/GBPJPY/AUDJPY DENY in shadow | TBD | +14 days | #3 |

**Rehab Stage Targets:**
- `forex_copy_trader` (WR 2.2%) → Stage 1: cross-symbol (exclude JPY)
- `cta_replicator` (WR 8.3%) → Stage 1: inverse direction test
- `non_crypto_consensus` (WR 0%) → Stage 1: regime-only deployment

## P1 — Execute After P0 (Week 3-6)

| # | Task | Owner | Target Date | Dependencies |
|---|------|-------|-------------|--------------|
| 6 | **COMMODITY 30d drag attribution report** — rank contributors by PF/loss contribution/stop-loss share | TBD | +21 days | None |
| 7 | **COMMODITY regime-based sizing implementation** — see regime detection spec below | TBD | +30 days | #6 |
| 8 | **BOND throughput analysis** — measure current weekly signal rate, calculate realistic n-at-90-days, adjust gate if needed | TBD | +21 days | None |
| 9 | **BOND source-purity labeling** — tag picks as "dedicated bond" vs "multi-asset spillover" | TBD | +25 days | #8 |
| 10 | **Shadow-launch 5 new FOREX strategies** — see strategy table below, behind `FOREX_NEW_STRATEGIES_ENABLED` flag | TBD | +35 days | #1 + #5 |

### COMMODITY Regime Detection Spec

Implement volatility-conditioned position sizing using:

```python
# Regime thresholds (to be validated against historical data)
REGIME_BULL = {
    'adx_min': 25,          # Confirmed trend
    'atr_pct_max': 0.015,   # Normal volatility
    'vix_max': 20,          # Low fear
}
REGIME_CHOP = {
    'adx_max': 18,          # Sideways market
    'atr_pct_min': 0.008,   # Low movement
}

def get_position_size_multiplier(regime: dict) -> float:
    if regime['adx'] >= REGIME_BULL['adx_min']:
        return 1.0          # Full size in trend
    elif regime['adx'] <= REGIME_CHOP['adx_max']:
        return 0.5          # Half size in chop
    else:
        return 0.75         # Three-quarter in transition
```

### FOREX New Strategy Files

| Strategy | File | Target WR | Target PF | Max MDD |
|----------|------|-----------|-----------|---------|
| BoJ Decision Fade | `alpha_engine/strategies/forex_cb_event_fade.py` | 65% | 1.5 | 20% |
| High-Momentum Majors | `alpha_engine/strategies/forex_momentum_majors.py` | 52% | 1.2 | 25% |
| DXY Regime Counter | `alpha_engine/strategies/forex_dxy_regime_counter.py` | 54% | 1.2 | 25% |
| Tokyo Open Liquidity | `alpha_engine/strategies/forex_tokyo_open_breakout.py` | 56% | 1.2 | 25% |
| Risk-Parity Overlay | `alpha_engine/strategies/forex_risk_parity_overlay.py` | 50% | 1.2 | 25% |

**Acceptance gate:** n≥50, WR≥48%, PF≥1.20, MDD≤25%, no pair >40% of loss

## P2 — Hardening and Automation (Week 7-12)

| # | Task | Owner | Target Date | Dependencies |
|---|------|-------|-------------|--------------|
| 11 | **Asset-class alert automation** — PF<1.0 over 30d, WR drop>8pp, top-1>40% class losses | TBD | +60 days | #2 |
| 12 | **Evidence-quality dashboard labeling** — Proven/Promising/Thin-Sample/Rehab/Quarantined | TBD | +60 days | #2 |
| 13 | **Weekly markdown scorecard** — baseline vs current vs shadow delta | TBD | +45 days | #2 |
| 14 | **Loss concentration monitor** — alert when pair>25% or strategy>40% of losses | TBD | +55 days | #5 |
| 15 | **Class-level policy codification** — formalize promotion/quarantine rules | TBD | +75 days | #11 |

---

### Non-JPY FOREX Pair Strategy

The corruption filter fix addresses JPY pairs. Non-JPY majors need separate treatment:

**Working (maintain):**
- USDCAD — 62%+ WR, PF 2.8+
- USDCHF — 62%+ WR, PF 2.8+
- GBPUSD — 63%+ WR, PF 2.6+

**Needs attention:**
- EURUSD, AUDUSD, NZDUSD — not catastrophic but below optimal; assign to mutation pipeline
- USDJPY — already works at 54% WR/PF 1.58; scale up with more signals

**Action:** Exclude non-JPY pairs from rehab quarantine; keep them in the active pool but track closely.

---

## 7. Risk and Control Framework

### Key Risks

| Risk | Description | Control |
|------|-------------|---------|
| **False recovery** | Accounting fix makes class look healed before strategy layer is repaired | Report pre-fix and post-fix metrics separately; require clean post-change sample gates before promotion |
| **Over-pruning** | Blindly killing underperformers violates policy and destroys recoverable edge | Mandatory six-stage rehab pathway; parent cannot retire until replacement proves better |
| **Reintroducing corrupt data** | Relaxing JPY filter could let actual bad data back in | Pair-specific A/B diff review; manual inspection of re-admitted rows; peer signoff before merge |
| **Commodity edge decay** | Strong long-run PF can hide live drift until class breaks | 7d/30d contributor attribution; regime-aware sizing; contributor downgrade triggers |
| **Bond overconfidence** | n=18 can produce false confidence | No size increase before n >= 100; thin-sample warnings everywhere |
| **Concentration risk** | One strategy or pair dominates losses | Alert when top-1 > 40% of class losses; alert when one pair > 25% of rehab-window loss |

---

## 8. Reporting Requirements

A daily markdown artifact must exist for all three classes with:

- PF
- WR
- Resolved n
- 7d PF / 30d PF
- Top 5 loss-contributing strategies
- Top 5 symbols by losses
- Exit-reason mix
- Data-quality flags
- Sample-quality label
- Current rehab / quarantine status

A weekly review must compare:
- Baseline before change
- Current live
- Shadow variants
- Variance by strategy
- Variance by symbol
- Whether gates are moving closer or farther away

---

## 9. Decision Rules

### FOREX
- Do not size up until Tier-3 gate is met
- Do not declare recovery from accounting fix alone
- Prefer proven majors over toxic cross pairs during rehab
- Promote new strategies only from shadow mode

### COMMODITIES
- Keep class active while long-run edge remains intact
- Demote contributors, not the entire class, unless 30d PF remains below 1.0 after rehab
- Use regime-conditioned sizing as default policy, not optional tuning

### BONDS
- Treat all current success as provisional
- Expand breadth, not size
- Prove persistence before promotion

---

## 10. Definition of Done

This recovery plan is complete only when all of the following are true:

### FOREX
- [ ] JPY corruption-filter issue is peer-reviewed, corrected, and re-measured
- [ ] FOREX reaches at least **Tier-3**:
  - PF >= 1.20
  - WR >= 48%
  - n >= 100 clean post-change closed trades
- [ ] Worst offenders have completed rehab cycle and either:
  - Produced a promotable mutation, or
  - Been formally retired after evidence-based failure

### COMMODITIES
- [ ] 30d PF >= 1.20 and 7d PF >= 1.05 for **two consecutive audit cycles**
- [ ] Contributor attribution is live and used operationally
- [ ] Regime-based sizing is active in production

### BONDS
- [ ] n >= 100
- [ ] PF >= 1.40
- [ ] WR >= 50%
- [ ] Source purity is known
- [ ] No size increase occurs before the gate is met

### Cross-Asset Governance
- [ ] Daily per-class diagnostics are the single decision source
- [ ] Alert automation is active
- [ ] Evidence-quality labels are visible
- [ ] Promotion and quarantine decisions are rules-based, not ad hoc

---

## Final Directive

The plan is simple:

- **FOREX:** Repair the truth source, then rehabilitate the strategy stack aggressively.
- **COMMODITIES:** Stop recent drift with contributor attribution and regime-based sizing.
- **BONDS:** Expand carefully until the sample is real.

The first move is not optional: **fix and validate the FOREX JPY corruption filter.** That is the highest-return action in the non-crypto book. Everything else follows from a clean ledger.

---

*Generated 2026-05-03 | Based on dashboard_data.json (2026-05-03T03:17:44Z), HOURLY_AUDIT_04Z.md, and FOREX_RESCUE_CONSOLIDATED_2026_05_03.md*