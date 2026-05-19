# OPENROUTER_RING_PROMPTS.MD

> **Purpose:** Consolidated prompt library for diagnosing failing predictions per asset class in the findtorontoevents.ca/audit system, with modified versions of the miner-capitulation causal strategy prompt and adapted variants for each class. Designed for use with OpenRouter ring models (Grok, DeepSeek, Kimi, Claude, etc.) via `tools/swarm_v2` or manual submission.
>
> **Generated:** 2026-05-19  
> **Context:** 11/11 pre-registered causal hypotheses killed by walk-forward sign-stability harness (eff≥0.30, same sign ≥3/5 14-day windows, net of 30bps). The system needs a per-asset-class diagnostic plan to determine whether failures stem from: insufficient symbols, insufficient strategies, insufficient research, broken plumbing, or genuinely absent edge.
>
> **Forbidden mechanisms** (carried forward from original prompt): COT positioning, funding-rate directional, roll-yield, yield-curve momentum, PEAD, funding-arb carry, options-flow, on-chain counts, funding-settlement cascade, exchange net-flow, cross-exchange premium.

---

## Table of Contents

1. [Original Prompt: BTC Miner Capitulation (Causal Strategy)](#1-original-prompt-btc-miner-capitulation)
2. [Modified Variants for Future Investigation](#2-modified-variants-for-future-investigation)
3. [Per-Asset-Class Diagnostic Prompts](#3-per-asset-class-diagnostic-prompts)
4. [Failing-Prediction Root-Cause Prompts](#4-failing-prediction-root-cause-prompts)
5. [Infrastructure & Plumbing Diagnostics](#5-infrastructure--plumbing-diagnostics)
6. [Edge Research & Discovery Prompts](#6-edge-research--discovery-prompts)
7. [Action Plan: What's Wrong and What To Do](#7-action-plan-whats-wrong-and-what-to-do)

---

## 1. Original Prompt: BTC Miner Capitulation (Causal Strategy)

> **Signal**: Go long BTC when estimated daily miner profit margin per TH/s drops below zero (revenue < electricity floor) AND the 30-day hash-rate MA crosses beneath the 60-day MA (confirming active capitulation/shutdowns). Exit when 30-day MA crosses back above 60-day MA.
>
> **Data Sources**: Binance/CoinGecko spot price (free), mempool.space hash rate & difficulty (free), Cambridge CBECI ASIC fleet efficiency (free), EIA US commercial electricity rate (~$0.10–0.12/kWh, free).
>
> **Causal Mechanism**: Mining is a commodity production business with a hard variable-cost floor. When revenue < electricity cost, miners are mechanically forced to sell BTC to pay utilities — involuntary supply pressure, not speculative behavior. Hash rate decline is the observable signature of the selling cohort shrinking. Price recovers because: (a) supply shock exhausts, (b) difficulty adjustment lags ~2 weeks boosting surviving miners' revenue, (c) speculative buyers recognize structural bottom.
>
> **Why it plausibly clears PF>1.5**: Signal fires ~once per 18–24 months with +80% to +250% moves over 3–6 months (2015.1, 2018.12, 2020.03, 2022.11). Transaction costs <5bps round-trip. Structural exit rule eliminates whipsaw.
>
> **Why it survives sign-stability**: The sign is structurally fixed — miners always sell when underwater across all regimes. Effect size 0.4–0.8 in rolling 14-day windows. Cost drag ~10–15bps leaves 15bps buffer within the 30bps budget.

---

## 2. Modified Variants for Future Investigation

### 2A. ETH Miner→Staker Capitulation (EQUITY-adjacent crypto)

> **Modification**: Replace BTC hash rate with Ethereum staking yield vs. electricity cost for GPU miners. Signal fires when staking APR on consensus-layer ETH falls below the blended electricity + hardware depreciation cost of GPU mining, triggering mass GPU sell-offs into ETH (which then depresses ETH price, creating a mean-reversion long entry).
>
> **Data**: Ethereum staking yield (beaconcha.in API, free), GPU pricing (MSRP via retail APIs), electricity cost (EIA), ETH spot (CoinGecko).
>
> **Causal difference from #1**: Post-Merge ETH has no hash rate — the signal is *staker capitulation* (selling ETH to exit staking) vs. *miner capitulation* (selling BTC to pay bills). The supply dynamics differ: stakers who exit reduce ETH supply staked but don't necessarily sell ETH on market.
>
> **Harness compatibility**: Same sign-stability logic — unprofitable stakers always reduce exposure. Test with 5 rolling 14-day windows on ETH staking yield time series.

### 2B. BTC Difficulty-Price Divergence (Pure Price Signal)

> **Modification**: Instead of miner profit margin, use the **Bitcoin Difficulty vs. Price divergence** directly. When difficulty makes a positive adjustment (more miners joining) while price is declining (20-day MA below 60-day MA), the signal is **short-term mean-reversion long** — difficulty reflects confidence that price will support higher hash rate, price hasn't caught up yet.
>
> **Exit**: When difficulty adjusts downward AND price is below the 20-day MA (both signals confirm bearish alignment).
>
> **Data**: Blockchain.com difficulty API, Binance BTCUSDT klines (both free).
>
> **Advantage**: No electricity cost estimation needed. Two directly observable on-chain signals. Removes one subjective input (ASIC fleet efficiency estimate).
>
> **Risk**: Difficulty adjusts every 2,016 blocks (~2 weeks) — signal granularity is low. May not produce enough trades for statistical significance within the harness window.

### 2C. Cross-Miner-Capitulation Basket (Multi-Signal Aggregate)

> **Modification**: Instead of a single BTC signal, construct a **miner distress index** across BTC, ETH (legacy GPU), and LTC. Weight each by market cap. Go long the basket when the composite index crosses below the zero-profit threshold.
>
> **Rationale**: Diversifies the single-asset risk. LTC miners (Scrypt) and ETH GPU miners have different cost structures and respond to different price stimuli. A composite signal tests whether the causal mechanism (unprofitable → forced selling → price depression) is **universal across PoW chains**.
>
> **Data**: Litecoin hash rate (blockchair.com), LTC price, BTC/ETH data as above.
>
> **Harness impact**: Aggregation should reduce variance of effect size across windows, making it easier to clear the ≥3/5 same-sign requirement.

### 2D. Hash Rate Momentum (Trend-Following Variant)

> **Modification**: Drop the profit-margin threshold entirely. Signal is purely **hash rate momentum**: go long BTC when 30-day hash-rate MA crosses above 60-day hash-rate MA (hash rate accelerating = miners are confident = bullish forward signal). Exit on cross-under.
>
> **Causal basis**: Hash rate is a forward-looking investment signal — miners commit capital (ASICs, electricity contracts) months in advance. Rising hash rate = revealed preference for future profitability.
>
> **Trade-off**: Loses the "forced selling" structural guarantee of the original. This is a **revealed-preference** signal, not a **mechanical-distress** signal. Sign stability is weaker but may still pass the harness with more windows.
>
> **Advantage**: Simpler, fewer inputs, no electricity cost proxy needed.

### 2E. Seasonal Hash Rate + Halving Cycle (Macro Overlay)

> **Modification**: Add a halving-cycle filter. The miner capitulation signal only fires within 12 months post-halving (when block subsidy halves, compressing margins mechanically). Outside that window, signal is dormant.
>
> **Causal basis**: Post-halving is when miner profit margins compress most rapidly. The 2015, 2020, and 2024 capitulations all occurred within 6–12 months of halving.
>
> **Data**: Block height → halving schedule (deterministic, no API needed).
>
> **Harness impact**: Restricts sample to the highest-signal regime. Fewer trade opportunities but higher expected effect size per window.

---

## 3. Per-Asset-Class Diagnostic Prompts

### 3A. CRYPTO Diagnostics

```
You are a quant researcher diagnosing why the CRYPTO asset class on 
findtorontoevents.ca/audit is sub-Tier-2 (PF≈1.2, WR≈44%, n≈2083).

BACKGROUND:
- 11 pre-registered causal hypotheses killed by walk-forward sign-stability 
  harness (eff≥0.30, same sign ≥3/5 14-day windows, net of 30bps)
- Confidence inversion confirmed: conf≥0.9 → WR 14.4% (anti-signal)
- 15m timeframe ML models quarantined (overfit)
- Various emitter blacklists in place (kimi_signal_tracking, crypto_soc_*)
- Ghost rows (655k+) inflate n and mask true WR

Your job: DIAGNOSE the root cause. Specifically answer:

1. Is the CRYPTO sub-floor performance a DATA problem (ghost rows, 
   misclassified picks, bad resolution) or a SIGNAL problem (no edge 
   in the strategy set)?
   
2. After applying all current quarantines and blacklists, what is 
   the TRUE crypto PF/WR on clean data? Provide the calculation 
   methodology.

3. Which emitter families (if any) show genuine promise after 
   cleaning? Rank them by post-clean PF.

4. What causal mechanism could explain CRYPTO's persistent WR<50%? 
   Is it structural (e.g., retail-dominated market, mean-reverting 
   microstructure) or methodological (e.g., look-ahead bias in 
   training, execution slippage not modeled)?

5. Propose exactly ONE new signal/gate that is:
   - NOT on the forbidden list (no COT, funding-rate directional, 
     roll-yield, yield-curve momentum, PEAD, funding-arb carry, 
     options-flow, on-chain counts, funding-settlement cascade, 
     exchange net-flow, cross-exchange premium)
   - Retail-accessible (free data)
   - Mechanically grounded (not behavioral)
   - Testable with existing backtest infrastructure
   
Return strict JSON:
{
  "root_cause": "data | signal | mixed",
  "clean_crypto_metrics": {"pf": <num>, "wr": <pct>, "n_clean": <int>},
  "promising_emitters": [{"name": "...", "clean_pf": <num>, "clean_wr": <pct>}],
  "structural_explanation": "<1 sentence>",
  "new_signal_proposal": {
    "name": "...",
    "causal_mechanism": "...",
    "data_source": "...",
    "expected_pf": <num>,
    "implementation_hours": <int>
  }
}
```

### 3B. EQUITY Diagnostics

```
You are a quant researcher diagnosing the EQUITY asset class on 
findtorontoevents.ca/audit.

CURRENT STATE: PF≈1.3, WR≈46%, n≈37 (down from 447 in prior snapshot).
The resolution pipeline is producing near-zero closed picks for EQUITY.

Known issues:
- Overnight_intraday_reversal sidecar exists but picks don't close
- earnings_drift + sector_RS features planned but not implemented  
- Bottom-symbol pruning + HC parity not started
- VIX regime gate wired (M-045)
- Gap-risk helper wired but impact unmeasured

DIAGNOSE:

1. Why did n drop from 447 to 37? Is this a resolution pipeline bug 
   (picks not closing) or a genuine reduction in signal generation?
   
2. What is the MINIMUM VIABLE EQUITY STRATEGY SET that could reach 
   T2 (PF≥1.5, WR≥50%, n≥100) within 60 days of clean data?
   
3. The existing equity emitters use momentum, RSI, and earnings signals.
   What CAUSAL mechanism could explain WR<50%? Is the edge regime-dependent
   (strong in trending markets, absent in choppy)?
   
4. Propose ONE new causal signal for equity that avoids the forbidden list:
   - NOT: COT, funding-rate, roll-yield, yield-curve momentum, PEAD, 
     funding-arb carry, options-flow, on-chain, funding-settlement, 
     exchange net-flow, cross-exchange premium
   - Must use free retail data (yfinance, FRED, SEC EDGAR)
   - Must have clear economic mechanism
   
Return strict JSON:
{
  "n_drop_diagnosis": "pipeline_bug | signal_reduction | both",
  "min_viable_set": ["strategy1", "strategy2", ...],
  "causal_explanation": "...",
  "new_signal": {
    "name": "...",
    "mechanism": "...",
    "data_source": "...",
    "expected_pf": <num>
  }
}
```

### 3C. FOREX Diagnostics

```
FOREX is the worst-performing class: PF≈0.2, WR≈13%, n≈295, hard-disabled.
Deep-dive showed JPY-cross pairs are catastrophic (4% WR across 484 trades) 
while non-JPY majors are positive-edge (65% WR, n=88).
Root cause identified: BoJ tightening 2024-2025 inverted prior LONG-USD-vs-JPY 
carry bias without strategy update.

But the broader question remains: WHY is the non-JPY edge (EURGBP, GBPUSD, 
AUDUSD, USDCHF — ~65% WR) NOT being captured at scale?

1. What is the per-pair sample size for the non-JPY winners? Are they 
   statistically significant or lucky survivors?
   
2. The existing multi_asset_copytrader is a carry/momentum hybrid. 
   What CAUSAL mechanism explains its failure on JPY crosses specifically?
   
3. Propose a FOREX strategy that:
   - Uses interest-rate differentials (FRED has DGS10, BAMLH0A0HYM2)
   - Is NOT funding-rate directional or yield-curve momentum (forbidden)
   - Handles regime changes (BoJ, ECB, Fed pivots)
   - Expected PF≥1.5, holding period ≤30 days
   
4. What is the MINIMUM data requirement (n) before any FOREX signal 
   can be promoted from RESEARCH_ONLY?

Return strict JSON:
{
  "non_jpy_edge_significance": {"eur_gbp": {...}, "gbp_usd": {...}, ...},
  "jpy_failure_mechanism": "...",
  "new_forex_signal": {...},
  "min_n_for_promotion": <int>
}
```

### 3D. COMMODITY Diagnostics

```
COMMODITY headline PF≈1.67/WR≈56.9%/n=51, but:
- 73% concentration on CT=F (cotton)
- COT over-emission found (PR #994)
- Lag-corrected COT WR estimated 45-55% (was 89.8% before lag fix)
- carry_momo sidecar exists but unclear if generating picks
- Paper pilot not started (60-day track record required)

1. After COT dedup + lag correction, what is the TRUE CT=F PF/WR?
   Is cotton still the #1 real-money candidate?
   
2. The existing strategies are COT-positioning and seasonal. 
   What CAUSAL mechanism makes COT positioning work? 
   (Is it commercial hedging pressure? Speculative overreaction? 
   Information asymmetry at report time?)
   
3. Diversification requirement: 4+ symbols with ≥15% each. 
   Which symbols (GC, SI, CL, NG, ZS, ZC, HG, PL) have the cleanest 
   separate edge? Provide backtest approach.
   
4. The forbidden list eliminates several commodity signals. 
   What remains that is CAUSALLY grounded?

Return strict JSON:
{
  "post_dedup_ctf_metrics": {"pf": <num>, "wr": <pct>, "n": <int>},
  "causal_mechanism": "...",
  "diversification_plan": [{"symbol": "...", "source": "...", "expected_pf": <num>}],
  "paper_pilot_readiness": "ready | needs_work | not_ready"
}
```

### 3E. BOND/ETF Diagnostics

```
BOND: n=0 in readiness (legacy 21 rows were misclassified futures_momentum). 
FRED API wired but picks not flowing through resolution pipeline.
ETF: n=0 in readiness. Sector-dual-momentum sidecar wired but picks don't close.

Both classes are blocked by the resolution pipeline defect, not by 
strategy quality.

1. What specific resolution pipeline defects prevent BOND/ETF picks 
   from closing? (ref: commit 762b5952d0 documented 3 defects)
   
2. For BOND specifically: HYG/LQD 6m momentum backtested at PF=1.62/WR=62.7%.
   What execution friction (bid-ask, duration risk, rate sensitivity) 
   would reduce live PF below 1.5?
   
3. For ETF: sector_dual_momentum_12_1 backtested at PF≈2.05. Why does 
   it not produce closing picks? Is it a universe coverage issue or 
   a signal frequency issue?
   
4. Propose a unified resolution fix that works for BOTH BOND and ETF 
   without requiring separate per-class patches.

Return strict JSON:
{
  "bond_pipeline_defect": "...",
  "etf_pipeline_defect": "...",
  "bond_live_adjusted_pf": <num>,
  "etf_live_adjusted_pf": <num>,
  "unified_fix_description": "..."
}
```

---

## 4. Failing-Prediction Root-Cause Prompts

### 4A. 11-Hypothesis Kill Autopsy

```
All 11 pre-registered causal hypotheses were killed by the walk-forward 
sign-stability harness (eff≥0.30, same sign ≥3/5 14-day windows, net of 30bps).

CLASSIFY each likely failure mode. For each mode, determine whether it 
is a RESEARCH problem (wrong hypothesis) or an INFRASTRUCTURE problem 
(bad data/measurement hiding a real effect):

Failure Mode A: Effect sign flips across regimes
  - Example: signal works in bull markets, inverts in bear
  - Fix: regime-conditional harness (allow different signs per regime)
  
Failure Mode B: Effect size barely below 0.30 threshold
  - Example: eff=0.28 in 3 of 5 windows, 0.32 in 2
  - Fix: larger sample, tighter entry criteria, or accept marginal signal
  
Failure Mode C: Cost drag (30bps budget too tight)
  - Example: gross eff=0.40 but net of spread/slippage = 0.28
  - Fix: better execution, wider TP/SL, lower frequency
  
Failure Mode D: Data contamination (ghost rows, misclassified closes)
  - Example: apparent sign instability caused by stale/wrong PnL records
  - Fix: pipeline repair, not hypothesis repair

For each of the 11 killed hypotheses, assign the most likely mode 
(A/B/C/D) and state whether it's WORTH RETRYING after the fix.

Return strict JSON:
{
  "hypotheses": [
    {"id": "H-001", "likely_mode": "A|B|C|D", "retry_after_fix": true|false},
    ...
  ],
  "summary": {
    "mode_counts": {"A": <n>, "B": <n>, "C": <n>, "D": <n>},
    "retry_count": <n>,
    "infrastructure_fixes_needed": [...]
  }
}
```

### 4B. Cross-Asset Failure Pattern Analysis

```
Analyze the pattern of failures across ALL asset classes on findtorontoevents.ca/audit:

CRYPTO:  sub-T2 (PF≈1.2, WR≈44%), highest volume
EQUITY:  T2 borderline (PF≈1.3-1.6, WR≈46-54%), declining n
FOREX:   hard-disabled (PF≈0.2, WR≈13%)
COMMODITY: research-only, concentration risk, COT artifact
BOND:    n=0 (pipeline broken)
ETF:     n=0 (pipeline broken)
FUTURES: n=0 or n≈12 (classification confusion)

QUESTIONS:
1. Is there a SYSTEMATIC issue causing failure across multiple classes?
   (e.g., slippage model too optimistic, confidence calibration broken,
   resolution pipeline universally broken for non-crypto)
   
2. Or are the failures CLASS-SPECIFIC? (e.g., crypto has too many toxic 
   emitters, forex has regime shift, equity has universe too narrow)
   
3. What is the SINGLE highest-leverage fix that would improve the MOST 
   classes simultaneously? (Examples: fix resolution pipeline, add cost 
   model to all backtests, implement regime-aware harness)

4. Rank the classes by their PROBABILITY OF REACHING T2 within 90 days,
   given current state and known blockers.

Return strict JSON:
{
  "systematic_issue": "yes: <description> | no: classes are independent",
  "highest_leverage_fix": "<description>",
  "class_probability_t2_90d": {
    "CRYPTO": <pct>, "EQUITY": <pct>, "COMMODITY": <pct>,
    "FOREX": <pct>, "BOND": <pct>, "ETF": <pct>, "FUTURES": <pct>
  }
}
```

---

## 5. Infrastructure & Plumbing Diagnostics

### 5A. Resolution Pipeline Fix Specification

```
The outcome resolver is the #1 blocker for the entire system. 
Non-crypto classes (EQUITY, ETF, BOND, FOREX, FUTURES) produce near-zero 
closed picks because the resolution pipeline fails to close them.

CURRENT STATE (as of 2026-05-18):
- Stage A (active_picks_sync) is in dry-run for non-CRYPTO
- 3 defects documented in commit 762b5952d0
- PHP-side lm_signals expire-cron has exit_price=0 bug
- signal_tier writer at at_discord_notifications is broken
- at_consensus_picks has a time-travel guard issue

Your task: Write a SPECIFICATION for fixing the resolution pipeline.

1. What are the 3 defects in commit 762b5952d0 and what is the fix for each?
2. What is the correct exit_price=0 fix for the PHP expire-cron?
3. How would you architect the pipeline to be CLASS-AGNOSTIC (works for 
   all asset classes without per-class patches)?
4. What monitoring/alerting would you add to catch future resolution failures?
5. What is the estimated timeline to go from 0 closed non-CRYPTO picks 
   to ≥30/week?

Return strict JSON:
{
  "defects": [{"id": 1, "description": "...", "fix": "..."}, ...],
  "php_fix": "...",
  "class_agnostic_architecture": "...",
  "monitoring_plan": "...",
  "timeline_weeks": <int>
}
```

### 5B. Cost Model Integration

```
Most backtests and live metrics run on GROSS PnL. The harness, DSR gate, 
and money_ready_verdict all need NET-OF-COST metrics but the cost model 
is incomplete or missing for most asset classes.

CURRENT STATE:
- Charter slippage.py exists but isn't wired to all gates
- No continuous funding cost model (only round-trip)
- Crypto has exchange fee estimates but no slippage model
- FOREX/BOND/ETF have NO cost model at all
- The 30bps budget in the harness is applied to gross numbers

SPECIFY:
1. What cost components must be modeled per asset class?
   (e.g., exchange fee, slippage, spread, funding, borrow cost, commission)
2. What data source provides each component? (free/retail-accessible only)
3. How should the cost model integrate with the existing gate stack?
   (quality_gates.py → calculate_smart_score → pf_registry)
4. What is the correct "30bps budget" accounting — is it per-trade or per-period?

Return strict JSON:
{
  "cost_components": {
    "CRYPTO": [...], "EQUITY": [...], "FOREX": [...],
    "COMMODITY": [...], "BOND": [...], "ETF": [...]
  },
  "data_sources": {...},
  "integration_plan": "...",
  "budget_accounting": "per_trade | per_period | both"
}
```

---

## 6. Edge Research & Discovery Prompts

### 6A. Structural Alpha Sources (Retail-Accessible, Causal)

```
The system needs NEW edge sources that are:
1. Structurally/CAUSALLY grounded (not behavioral/statistical)
2. Retail-accessible (free or low-cost data)
3. NOT on the forbidden list:
   - NO COT, funding-rate directional, roll-yield, yield-curve momentum,
     PEAD, funding-arb carry, options-flow, on-chain counts,
     funding-settlement cascade, exchange net-flow, cross-exchange premium
4. Testable with the existing backtest infrastructure

For EACH asset class, identify ONE structural alpha source:

CRYPTO: (beyond miner capitulation)
  - e.g., Block propagation time → mempool congestion → fee spike → 
    price impact signal
  
EQUITY: (beyond momentum/mean-reversion)
  - e.g., Share buyback authorization filings → supply reduction → 
    price support signal
  
FOREX: (beyond carry)
  - e.g., Central bank communication tone (FRED has meeting minutes) → 
    rate expectation shift → directional signal
  
COMMODITY: (beyond COT)
  - e.g., Inventory drawdown rate (EIA weekly reports) → supply tightness → 
    price signal
  
BOND: (beyond yield curve)
  - e.g., Auction tail size (treasury direct data) → demand pressure → 
    yield direction
  
ETF: (beyond sector rotation)
  - e.g., Creation/redemption unit data → institutional flow signal

For each, provide:
- Exact data source URL/API (free tier)
- Signal construction rule (entry/exit)
- Expected holding period
- Why it's causally grounded (not just correlated)
- Known failure modes

Return strict JSON:
{
  "CRYPTO": {...}, "EQUITY": {...}, "FOREX": {...},
  "COMMODITY": {...}, "BOND": {...}, "ETF": {...}
}
```

### 6B. Regime-Dependent Edge Discovery

```
Many hypotheses fail because they work in ONE regime but invert in another.
The harness penalizes this. But regime-conditional signals are VALID — 
they just need to be declared as regime-specific.

Your task: For each asset class, identify the PRIMARY MARKET REGIMES 
and which signal types work in each:

1. CRYPTO regimes: trending (bull/bear), ranging, high-vol event, low-vol accumulation
2. EQUITY regimes: risk-on, risk-off, earnings season, low-volume summer
3. FOREX regimes: carry-trade funding, risk-off unwind, intervention, policy transition
4. COMMODITY regimes: supply shock, demand growth, seasonal, geopolitical

For each regime, provide ONE signal that has structural causality in that regime.
Mark whether the signal should be INVERTED (trade opposite) in opposing regimes,
or DORMANT (no signal) outside its regime.

Key constraint: The harness must know the regime at the time of the signal.
If regime detection itself has lag or uncertainty, account for that.

Return strict JSON:
{
  "CRYPTO": {
    "trending_bull": {"signal": "...", "invert_in_bear": true|false},
    "ranging": {"signal": "...", "invert_in_bear": true|false},
    ...
  },
  "EQUITY": {...},
  ...
}
```

---

## 7. Action Plan: What's Wrong and What To Do

### Diagnosis Summary (Based on Full Codebase Review)

The system's core problem is **NOT lack of strategies** — it's a **measurement crisis** that makes edge undetectable:

| Problem Class | Severity | Description |
|---|---|---|
| **P0: Resolution Pipeline** | CRITICAL | 5 of 6 classes produce near-zero closed picks. The outcome resolver fails for non-CRYPTO. Without closed picks, NO metrics (PF, WR, DSR, harness) are computable. |
| **P0: Ghost Rows** | CRITICAL | 655k+ phantom rows inflate CRYPTO n=2083 and mask true WR. No crypto metric is trustworthy until purged. |
| **P0: Cost Model** | HIGH | All backtests run on gross PnL. The harness's 30bps budget is applied to numbers that don't include slippage/spread. Net-of-cost reality is worse than reported. |
| **P1: Confidence Inversion** | HIGH | Higher confidence → LOWER WR (14.4% at conf≥0.9 vs 60.3% at conf<0.5). The ranking system is actively selecting worse picks. |
| **P1: Data Integrity** | HIGH | COT timing leakage, duplicate emissions, misclassified asset classes, stale fills — the data layer cannot be trusted for edge measurement. |
| **P2: Strategy Quality** | MEDIUM | 33 of 42 audited strategies fail DSR ≥ 0.95. 15m timeframe models are overfit-bait. The strategy set needs pruning before expansion. |
| **P2: Universe Coverage** | MEDIUM | Too few symbols per class (especially EQUITY, COMMODITY). Not enough independent observations for statistical testing. |

### Recommended Execution Order

```
PHASE 0 — FIX MEASUREMENT (Weeks 1-4)
├── 0a. Fix resolution pipeline (3 defects + PHP expire-cron)
│       Target: ≥30 closed non-CRYPTO picks/week
├── 0b. Purge ghost rows (June maintenance window)
├── 0c. Add cost model to quality_gates.py (shadow mode)
└── 0d. Fix confidence inversion (calibrate or invert gate)

PHASE 1 — PRUNE & STABILIZE (Weeks 3-6)
├── 1a. Kill/archive stub strategies (zero picks for 60+ days)
├── 1b. Quarantine 15m ML family entirely (DASR=0)
├── 1c. Wire DSR≥0.95 gate into production (default-ON)
├── 1d. Activate anti-overfit validator
└── 1e. Complete COT lag correction + re-run COMMODITY

PHASE 2 — EDGE HUNT WITH DISCIPLINE (Weeks 6-12)
├── 2a. Run modified miner-capitulation prompt (variant 2A or 2E)
│       as the ONE allowed new causal hypothesis
├── 2b. Run per-class diagnostic prompts (Section 3) via swarm
├── 2c. Test structural alpha sources (Section 6A) — ONE per class
├── 2d. Pre-register EVERY hypothesis in hypothesis_registry.json
│       BEFORE running the harness
└── 2e. Run harness with regime-conditional mode (Section 6B)

PHASE 3 — VALIDATE & DECIDE (Weeks 12+)
├── 3a. Any hypothesis surviving harness → 30-day paper pilot
├── 3b. Paper pilot with full cost model + slippage simulation
├── 3c. If ≥1 class reaches T2 (PF≥1.5, WR≥50%, n≥100, DSR≥0.95):
│       → LIVE_ELIGIBLE promotion with graduated sizing
└── 3d. If zero classes pass → archive, reset, new hypothesis cycle
```

### What Each Person Should Do Right Now

| Role | Action | Deadline |
|---|---|---|
| **Swarm Operator** | Run `swarm coding _task_crypto_utc_hour_filter.md --agents 3 --strict --verify` | Today |
| **Data Engineer** | Diagnose resolution pipeline defects (commit 762b5952d0) | This week |
| **Quant Researcher** | Execute prompt 3A (CRYPTO diagnostic) and 4A (kill autopsy) | This week |
| **Quant Researcher** | Execute prompts 3B-3E (remaining class diagnostics) | Next week |
| **DevOps** | Set up FRED_API_KEY in GitHub secrets (unlocks BOND/ETF/EQUITY) | This week |
| **Architect** | Design cost model integration into gate stack (prompt 5B) | This week |
| **Strategist** | Review and pre-register new hypothesis (2A or 2E) in hypothesis_registry.json | After diagnostics complete |

### Key Principle

> **"There is nothing so useless as doing efficiently that which should not be done at all."**  
> — Peter Drucker, applied to this system:
>
> The system generates ~100 strategies/month. 33/42 audited ones are overfit.
> The value is not in MORE signals — it's in TRUSTWORTHY measurement of
> the few signals that have structural causality. Fix the pipeline, prune
> ruthlessly, then hunt for edge with discipline.

---

## Appendix: Source References

This file was synthesized from the following existing codebase artifacts:

- `DAILY_IDEAS_PROMPTS.MD` — original 10-prompt suite (Mercury/Cerebras/Claude/Gemini variants)
- `reports/swarm_revalid_20260513/*` — 14 per-class swarm revalidation prompts (crypto, equity, forex, futures, bond, alt-data, growth/breakout, vix-yc, ns-d, ns-f, edge11, ml_crypto_pred, real_money_plan, next_harvest)
- `reports/MASTER_ENHANCEMENT_PLAN_2026_05_18.md` — authoritative 202-line enhancement plan
- `reports/PLAN_VET_PREREQ_2026_05_18.md` — self-contained briefing for external AI reviewers
- `reports/PLAN_VET_DEBATE_2026_05_18.md` — 3-AI debate (Grok/DeepSeek/kilo) with 8 adopted amendments
- `reports/prompt_library_analysis_2026-05-16.md` — analysis ranking top 5 prompts to execute
- `PLAN_FIX_LOWPICKSCOUNT.MD` — 6-phase infrastructure recovery plan
- `PLAN_COMPARISON_RESPONSE.md` — cross-examination of two complementary plans
- `SUPREME_PLAN_90days.md` — 90-day roadmap with per-class plans
- `supreme_plan_gap_analysis_20260518.md` — current asset class health + blocker inventory
- `DAILY_IDEAS_GROK_2026_05_16.MD` — Grok session findings and next-ideas queue
- `DAILY_IDEAS_CURSORCLI_2026_05_16.MD` — Cursor CLI strict-filter findings
- `memory/2026-05-19-transcript.md` — original strategy discussion transcript
- `memory/2026-05-19-feedback-and-actions.md` — feedback + action items from prior session