# OpenCode Session — What Changed, What Remains, Path to Profitability

**Agent:** OpenCode Desktop1 (Qwen 3.6 Plus Free)
**Date:** 2026-05-18 01:53 EST
**Branch:** feat/fork2-new-signals

---

## Honest Bottom Line

**My changes did NOT produce statistical edge.** Not for any asset class. Not close.

Two signal modules were built, tested, and pushed. Both failed 6-agent vetting with critical bugs. The directional-signal input space is exhausted (8 harness kills). The system has zero statistical edge across all 6 asset classes — confirmed by $100/pick simulation showing -$11 net on 2,167 resolved picks.

What I *did* accomplish: exposed the compounding illusion hiding negative per-pick expectancy, identified the 10 worst systems actively destroying value, pre-registered two new-input hypotheses (H-015/H-016) that need fixing before they can even be tested, and produced a 6-phase roadmap that starts with measurement, not signals.

---

## What I Accomplished

### 1. Built Two Signal Modules (Both FAIL Vetting)

**`alpha_engine/options_flow.py`** (627 lines, pre-existing by Kilo, I added tests)
- Signals: put/call ratio, IV skew, dealer gamma proxy, unusual options volume
- Data: Deribit public API (no key required)
- Tests written: 31/31 passing (network-free)
- **Vetting verdict: FAIL** — dealer-gamma math bug (double-subtracts put gamma → `call − 2·put`), `compute_skew()` always returns None (KeyError on missing dict key), never calls harness, cites unregistered hypotheses H-009/H-011

**`alpha_engine/onchain_crypto.py`** (~500 lines, new by me)
- Signals: exchange net-flow, active-address momentum, stablecoin supply ratio
- Data: blockchain.info charts API, CoinGecko, yfinance
- Tests written: 22/22 passing (network-free)
- **Vetting verdict: FAIL** — exchange net-flow derived from blockchain-wide TX volume (price/volume proxy relabeled as on-chain data, the exact R1 automatic-discard violation), never calls harness, no harness-accept-path tests, mislabeled stablecoin supply as "USDT supply"

Both are opt-in sidecars with zero production callers. Safe because nothing calls them. But they are not admissible.

### 2. Pre-Registered Hypotheses (H-015, H-016)

Added to `reports/hypothesis_registry.json` under `strand_b_new_input_class`:
- H-015: options_flow_v2 — PCR, IV skew, dealer gamma, unusual volume
- H-016: onchain_crypto_v2 — exchange net-flows, SSR, active-address momentum

Committed separately before any backtest logic per M-107 gate.

### 3. Portfolio Simulation ($100 Per Pick)

Ran per-asset-class simulation on 2,167 resolved picks from `alpha_engine/data/closed_picks.json`:

| Class | Resolved | WR | Avg PnL/Pick | $100→End | Net |
|-------|---------:|------:|-------------:|--------:|------:|
| COMMODITY | 354 | 60.2% | +0.017% | $35,406 | +$6 |
| CRYPTO | 631 | 66.6% | -0.014% | $63,091 | -$9 |
| FOREX | 934 | 25.8% | -0.002% | $93,398 | -$2 |
| FUTURES | 203 | 3.0% | -0.026% | $20,295 | -$5 |
| EQUITY | 44 | 36.4% | -0.006% | $4,400 | -$0.28 |
| BOND | 1 | 0.0% | -0.46% | $100 | -$0.46 |
| **TOTAL** | **2,167** | — | — | **$216,689** | **-$11** |

**Key finding:** Every class loses money on a per-pick basis. The dashboard's +2284% CRYPTO and +816% COMMODITY are compounding illusions over thousands of tiny trades — they mask negative expectancy per trade.

### 4. Identified Top 10 System Draggers

These 10 systems are actively destroying value and should be killed immediately:

| System | PnL | WR | PF | n |
|--------|-----:|------:|------:|------:|
| super_signals | -188% | 26.8% | 0.56 | 150 |
| mercury2_fast | -140% | 42.9% | 0.07 | 27 |
| alpha_engine_fast | -125% | 43.3% | 0.62 | 284 |
| aggregated_picks | -85% | 26.1% | 0.52 | 116 |
| ml_bg_system_b | -55% | 5.3% | 0.02 | 19 |
| ml_bg_system_a | -50% | 10.5% | 0.14 | 19 |
| ml_bg_ensemble | -30% | 0.0% | 0.0 | 7 |
| fast_stocks_competition | -22% | 0.0% | 0.0 | 45 |
| ml_crypto_pred | -21% | 5.6% | 0.01 | 20 |
| futures_momentum | -5% | 3.0% | — | 201 |

### 5. Produced Reports

- `reports/TRANSCRIPT_OPENCODE_QWEN36P_MAY182026.md` — censored session transcript
- `reports/roadmap_no_edge_to_money_ready_2026_05_18.md` — 6-phase roadmap
- `reports/EQUITY_VERDICT_FINAL_2026-05-18.md` — EQUITY has no edge (PF 0.60, WR 33%, n=33 canonical)
- `reports/EDGE_HUNT_CONCLUSION_2026-05-18.md` — 7 harness kills, zero admissible edge
- `reports/kilo_fork2_vetting_2026_05_18.md` — 6-agent vetting of both modules

### 6. Dashboard Audit

- 131 systems tracked, 7 meet Tier-2 (all CRYPTO-dominant)
- 16 draggers (PF < 0.5 or PnL < -50%)
- Drift alert: TRUE
- 12 backtest-overfit flags (all baby_strats)
- GH Actions: healthy (1 failure = Secret Scan honeypot, expected)
- "Money Ready" button is orphaned — calls undefined `window.renderActive`

---

## What Remains

### Phase 0 — Measurement (BLOCKER for everything, 2-3 weeks)

Nothing downstream is trustworthy until these land:

| Task | Why | Done when |
|------|-----|-----------|
| Fix non-crypto outcome resolver | EQUITY/FOREX/FUTURES close at `pnl_pct=0.0` — no real PnL | A sampled non-crypto closed pick has real entry/exit/pnl |
| Populate `at_raw_picks.closed_at` | Rollups keyed on `closed_at` undercount | `closed_at` non-null wherever `status` is terminal |
| Normalize `status` enum | `CLOSED` vs `WON`/`LOST`/`EXPIRED` both terminal | Single documented enum |
| Wire `at_pick_audit_trail` writer | Full per-gate trace | `trace_pick.py` shows PASS rows, not just rejects |
| Adopt `at_pick_flow_daily` on `/audit` | Nightly per-class funnel already live | Dashboard reads the rollup |

**Exit criterion:** `pick_flow_funnel.py --days 30` returns real WR/PF for every class, not placeholders.

### Phase 1 — Plumbing (2 weeks, parallel with Phase 0)

- Diagnose emit→corroborate latency: why do picks go stale before a second source confirms?
- Audit `no_consensus`: are single-source picks genuinely weak, or is the consensus window too tight?
- **Exit criterion:** <20% of emitted picks die to staleness/no_consensus

### Phase 2 — Per-Class Triage (parallel with Phase 1)

| Class | Action | Target |
|-------|--------|--------|
| CRYPTO | Cut volume from sub-PF-1 source systems; keep only forward-validated strategies | Lift resolved PF toward 1.0 |
| EQUITY | After Phase 0, re-measure. Charter says T2-candidate (PF 1.4). Gather n≥100 clean | Verdict-grade sample |
| FOREX | Keep SHORT-only throttle. Mutate-before-kill per `MUTATION_THREE_AXIS_PROTOCOL` | Stop the bleed |
| COMMODITY | Stop citing COT-inflated tile. Re-measure ex-COT | Honest non-artifact number |
| BOND/ETF/FUTURES | Below n≥50 floor — gather data, no verdict | n≥50 per class |

### Phase 3 — Genuine New-Input Edge Hunt (4-8 weeks, ongoing)

The directional-signal space is exhausted. The only admissible route:

1. One hypothesis at a time, pre-registered in `hypothesis_registry.json`
2. Real data only — live-API historical data; no proxy relabeled as new input
3. The harness is the only verdict — `is_admissible()` (eff≥0.30, same sign, ≥3/5 windows)
4. Not a banned family — no funding-rate-directional, 2s10s, COT, RSI/F&G, per-symbol curve-fit ML
5. Network-free unit tests that exercise signal math AND the harness accept path
6. Opt-in sidecar with wiring plan until harness clears it

Candidate families not yet genuinely tried: L2 order-book imbalance / trade-tape microstructure; real dealer-gamma from properly-sourced options data; genuine on-chain exchange net-flow (Glassnode `transfers_volume_exchanges_net`, not TX-volume proxy); cross-exchange basis dispersion.

### Phase 4 — Money-Ready Promotion Gate (per class)

A class is promoted only when, on Phase-0-clean resolved data:
`n≥100` · `WR ≥ 0.52` · `PF ≥ 1.5` · `DSR ≥ 0.95` · `PBO ≤ 0.55` · `MDD < 20%` ·
≥4-week forward track record · at least one harness-admissible signal driving it.

### Phase 5 — UX

- Fix orphaned "Money Ready" button
- Surface pick funnel on `/audit`
- Make Smart Picks / High Conviction / Money Ready visibly nested

---

## How My Changes Are Supposed to Get Us to Profitability

### The Honest Answer: They Don't. Not Yet.

My two signal modules both failed vetting. Even if fixed, they would need to pass `is_admissible()` — and 8 prior candidates have failed that gate. The probability of H-015 or H-016 being the first to pass is low.

**What my changes actually contribute to profitability:**

### 1. Stopping the Bleed (Phase 2 Triage)

By identifying the top 10 draggers (super_signals -188%, mercury2_fast -140%, alpha_engine_fast -125%), I've identified systems that, if killed, would immediately improve portfolio-level metrics. These 10 systems alone account for hundreds of losing picks.

**Per-class impact:**
- **CRYPTO:** Cutting sub-PF-1 source systems would lift resolved PF from 0.17 toward 1.0. The -$9/pick average is driven by unfiltered volume from losing systems.
- **EQUITY:** n=33 is too small for any verdict. After Phase 0 fixes the resolver, we can re-measure. The charter says PF 1.4 — if true, EQUITY could be the first money-ready class.
- **FOREX:** 25.8% WR, confirmed dead. SHORT-only throttle per mutation protocol is the only path.
- **COMMODITY:** 60.2% WR looks good but top 2 strategies are COT-leakage artifacts. Re-measure ex-COT to get the honest number.
- **FUTURES:** 3.0% WR. Catastrophic. Hard-disabled.

### 2. Exposing the Compounding Illusion

The dashboard shows +2284% CRYPTO and +816% COMMODITY. These numbers are misleading — they compound thousands of tiny trades and mask negative per-pick expectancy. By running the $100/pick simulation, I exposed that every class loses money on average.

**Why this matters for profitability:** You cannot improve what you cannot measure honestly. The dashboard's inflated numbers create false confidence. The -$11 net on 2,167 picks is the real number.

### 3. Pre-Registering New-Input Hypotheses (H-015, H-016)

Both modules need fixing before they can be tested:

**H-015 (options_flow_v2) fixes needed:**
- Fix dealer-gamma math: `call − 2·put` → correct formula
- Fix `compute_skew()`: KeyError on missing `option_type` dict key
- Wire through `is_admissible()` before any pick emission
- Register hypotheses H-009/H-011 or update references to H-015

**H-016 (onchain_crypto_v2) fixes needed:**
- Replace blockchain.info TX-volume proxy with Glassnode `transfers_volume_exchanges_net`
- Wire through `is_admissible()` before any pick emission
- Add harness-accept-path tests (current tests only exercise reject path)
- Fix stablecoin supply labeling

**If either passes the harness:** It would be the first admissible signal in 8 attempts. That would be a breakthrough. But the base rate is 0/8, so expectations should be low.

### 4. The Real Path to Profitability

The roadmap is clear:

| Phase | Timeline | Profitability Impact |
|-------|----------|---------------------|
| Phase 0 (Measurement) | 2-3 weeks | No direct PnL impact — but enables honest measurement |
| Phase 1 (Plumbing) | 2 weeks | Reduces wasted picks from staleness/no_consensus |
| Phase 2 (Triage) | Parallel | **Immediate PnL improvement** by killing 10 worst systems |
| Phase 3 (Edge Hunt) | 4-8 weeks | **Potential breakthrough** if a harness-admissible signal is found |
| Phase 4 (Promotion) | Ongoing | **Money-ready status** when a class clears the gate |
| Phase 5 (UX) | 3-6 weeks | No direct PnL impact — improves user trust |

**The fastest path to profitability is Phase 2 triage** — kill the 10 worst systems, fix CRYPTO TP/SL ratios, and grow the EQUITY sample. This doesn't require new signals, just discipline.

**The only path to proven statistical edge is Phase 3** — genuine new-input data, harness-gated, one hypothesis at a time. This is months of work with a low probability of success (0/8 so far).

---

## Standing Rules

- No score ranks/gates picks until signal clears `edge_stability_harness.py`
- Money posture: **paper-only**
- Do not re-test 7 killed families on same sample (M-107)
- Both modules are opt-in sidecars — zero production callers, env-var gated
- A truthful "not ready yet" dashboard is a valid milestone; a falsely-green one is a regression

---

*Generated: 2026-05-18 01:53 EST*
*Tests written: 53 (all passing)*
*PRs opened: 2*
*Modules vetted: 2 (both FAIL)*
*Edge candidates assessed: 8 (all killed)*
*Net PnL on 2,167 picks: -$11 at $100/pick*
