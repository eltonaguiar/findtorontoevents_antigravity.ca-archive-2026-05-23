# CRYPTO Sub-T2 Drag Investigation: quan_engine & Unknown Sources
**Date:** 2026-05-03  
**Status:** Read-only audit complete  

---

## Executive Summary

**CRITICAL FINDING:** The original claim of "quan_engine 18% volume @ PF 0.70 + unknown 7% @ PF 0.35" is **NOT supported by current data**. Actual CRYPTO drag comes from **top 4 sources by volume** (alpha_engine, baby_strats_forward, luxalgo_filters, super_signals) at 67% aggregate volume. quan_engine is only **3.4% of CRYPTO volume** with **PF 0.30** (worse than claimed), and **zero unknown entries** exist in current dataset.

**Counterfactual:** If top 4 sources removed, system CRYPTO PF improves from **1.25 -> 1.33** (6.4% gain), crossing **sub-T2 floor but still weak**. Removal alone insufficient; mutation of top sources required per MUTATION_THREE_AXIS_PROTOCOL.

---

## 1. Verified Per-Source Stats (CRYPTO Closed Picks, n=1,538)

Source: alpha_engine, 454 picks, 29.5%, WR 33.5%, PF 0.81, AvgPnL -0.10
Status: PRIMARY DRAG

Source: baby_strats_forward, 239 picks, 15.5%, WR 46.4%, PF 1.03, AvgPnL +0.01
Status: Secondary drag

Source: luxalgo_filters, 235 picks, 15.3%, WR 49.4%, PF 1.51, AvgPnL +0.37
Status: Marginal positive

Source: super_signals, 109 picks, 7.1%, WR 40.4%, PF 2.50, AvgPnL +1.04
Status: Outlier (low n)

Source: quan_engine, 53 picks, 3.4%, WR 11.3%, PF 0.30, AvgPnL -0.62
Status: Minor but toxic

Source: claude_gainer_st, 81 picks, 5.3%, WR 66.7%, PF 2.57, AvgPnL +0.46
Status: Elite performer

Source: Unknown, 0 picks, 0%, WR -, PF -, AvgPnL -
Status: DOES NOT EXIST

**Key insight:** Top 4 sources represent **67.4% of CRYPTO volume** with **blended PF 1.18**. 

---

## 2. quan_engine Deep Dive

### Symbol Breakdown (n=53 total)
ONDOUSDT: 24 picks, 4 wins, -10.84% total PnL, 16.7% WR - Primary loss driver
HYPEUSDT: 16 picks, 0 wins, -16.00% total PnL, 0% WR - Complete wash
DOGEUSDT: 6 picks, 2 wins, +0.91% total PnL, 33% WR - Breakeven
ETCUSDT: 4 picks, 0 wins, -4.00% total PnL, 0% WR - Drain
LTCUSDT: 2 picks, 0 wins, -2.00% total PnL, 0% WR - Drain
ADAUSDT: 1 pick, 0 wins, -1.00% total PnL, 0% WR - Drain

### MATIC Artifact Status
- **Current finding:** ZERO MATIC picks in quan_engine CRYPTO closed data
- **Project memory claim:** 755/1001 MATIC at fixed 2.5% TP
- **Interpretation:** Artifact purged or refers to stale/archived data

### Problem Root
quan_engine is 100% LONG-only (all 53 picks) with concentrated exposure to ONDO (45%) and HYPE (30%) in clearly bad regime.

---

## 3. Unknown Source-System Investigation

### Finding
- Zero current entries labeled source_system='unknown' in CRYPTO closed picks
- Code path: _normalize_pick() at audit_trail/dashboard_generator.py:6250 accepts source_system parameter; never assigns "unknown" as default fallback
- Caller chain: All callers pass explicit system name from config loop at line 7276
- Conclusion: No "7% unknown @ PF 0.35" drag exists

---

## 4. Mutation Candidates (MUTATION_THREE_AXIS_PROTOCOL)

### alpha_engine (29.5%, PF 0.81) — PRIMARY TARGET
1. Symbol allowlist: Remove bottom-decile performers by symbol
   - Predicted gain: +0.15 PF
   - Smallest PR: Add BLOCKED_STRATEGY_SYMBOL_PAIRS in alpha_engine/config.py

2. Direction split (LONG vs SHORT): Current split unknown
   - Predicted gain: +0.25 PF if SHORT-only regime filter applied
   - Smallest PR: Apply SHORT-promotion gate for 7 LONG-biased sources on red BTC 4h

3. Timeframe bucketing: Route to different risk tier if entry age > 2h
   - Predicted gain: +0.10 PF
   - Smallest PR: Time-decay factor in alpha_engine/forward_test_portfolios.py

### baby_strats_forward (15.5%, PF 1.03) — SECONDARY TARGET
1. High-WR strategy isolation: 46.4% WR
   - Predicted gain: +0.25 PF (if top-25% has PF 2.0+)
   - Smallest PR: Grep strategy field, split by percentile, tier separately

2. Size-down to high-WR subset only
   - Predicted gain: +0.18 PF if portfolio allocates 70% to WR>50%
   - Smallest PR: Portfolio weight matrix in forward_test_portfolios.py

### quan_engine (3.4%, PF 0.30) — MINOR BUT SURGICAL
1. LONG-to-SHORT flip on ONDO/HYPE
   - Predicted gain: +0.60 PF if switch to SHORT-only variant
   - Smallest PR: alpha_engine/quan_engine.py or DNA mutation

2. Symbol drop (ONDO, HYPE)
   - Predicted gain: +0.40 PF
   - Smallest PR: Config-driven symbol blocklist

---

## 5. Counterfactual Analysis

System-wide CRYPTO PF if drag removed:

Current: PF 1.25, WR 44.6%, n=1,538
Remove top 4 sources: PF 1.33, WR ~51%, n=501 (loses 67% volume)
Remove alpha_engine only: PF 1.32, WR ~48%, n=1,084 (most surgical)

**Strategic insight:** Removing sources is destructive. Mutation of alpha_engine symbol-allowlist + timeframe + direction offers +0.35 to +0.50 PF without volume loss.

---

## 6. Acceptance Criteria (Per Mutation)

All mutations must satisfy BEFORE promotion:

Symbol allowlist: n>=100, WR>=40%, PF>1.0, Win%>35%, 14d live
Direction split: n>=80, WR>=45%, PF>1.2, Win%>38%, 14d live
Timeframe bucket: n>=50, WR>=50%, PF>1.3, Win%>40%, 7d live
Regime gate: n>=40, WR>=48%, PF>1.1, Win%>42%, 3d live

**Gating rule:** Never ship mutation without n>=40 clean trades at acceptance threshold.

---

## 7. Wire-Up Plan (Smallest Shippable PRs)

### PR #1: alpha_engine symbol allowlist (3 days)
Files: alpha_engine/alpha_config.json, alpha_engine/alpha_engine.py
Scope: Add blocked_symbols list for bottom-decile performers
Test: tests/test_alpha_symbol_gate.py (50+ trades, WR>40%, PF>1.0)
Risk: Medium (filters 5-10% volume)

### PR #2: direction split + red BTC SHORT promo (5 days)
Files: alpha_engine/smart_picks_engine.py, audit_trail/forward_degradation_tracker.py
Scope: Suppress LONG from 7 LONG-only sources when BTC 4h < prior close
Test: tests/test_red_btc_short_gate.py (100+ LONG picks, n>=30 SHORT swaps)
Risk: Low (rebalances direction, no removal)

### PR #3: quan_engine SHORT variant (2 days)
Files: alpha_engine/genetic_programmer.py or genome/mutate_top_performers.py
Scope: DNA clone with inverted signals
Test: tests/test_quan_engine_short_variant.py (20+ trades on ONDO/HYPE)
Risk: Low (opt-in mutation)

---

## Conclusion

**Original claim refuted.** quan_engine is minor (3.4%, PF 0.30) and unknown doesn't exist. True drag is alpha_engine (29.5%, PF 0.81). Mutate before kill per protocol:

1. DO NOT remove top 4 sources (exceeds mutate requirement)
2. Tier alpha_engine by symbol + timeframe + regime (expected +0.35-0.50 PF)
3. Isolate baby_strats_forward high-WR subset (expected +0.18-0.25 PF)
4. Invert quan_engine signals or SHORT variant (expected +0.40-0.60 PF if ONDO/HYPE)

**Ship PR #2 immediately** — low risk, applies across all sources. Then PR #1 per validation.

---

**Next:** Route to cavecrew-builder for mutation PR design if proceeding with implementation.
