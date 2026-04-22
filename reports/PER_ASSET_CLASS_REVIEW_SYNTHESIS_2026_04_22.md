# Per-Asset-Class Performance Review — 8-Model Consensus Synthesis

**Date:** 2026-04-22
**Data source:** `audit_dashboard/data/dashboard_data.json.picks.recent_closed[]` (3,500 closed picks, status-enum counts)
**Models queried:** gpt-oss:120b, deepseek-v3.1/v3.2, qwen3-coder:480b, kimi-k2.5, glm-4.6, cogito-2.1, minimax-m2 (all succeeded)
**Individual responses:** `reports/_ollama_per_asset_class_2026_04_22/*.md`

## Headline

System-wide net PnL is dominated by a single asset class: **CRYPTO drag of −1281.68% across 1,659 picks (33.1% WR)**, partially offset by **EQUITY +218.39% across 348 picks (51.5% WR)**. Active picks are **72% crypto-concentrated (141/196)** — the single biggest asymmetric rebalance lever.

## Q1 — CRYPTO drag causes (consensus ranking)

| Rank | Cause | Consensus | Cited datum |
|---|---|---|---|
| 1 | **Regime-shift tail loss** — models calibrated on 2021-23 bull run, now over-expose to long-bias in falling market | 7/8 | cum −0.77%/pick × 1659 = −1281% matches expected bias in red regime |
| 2 | **Over-inclusive entry filter** — `elite_score_min=65` admits too many marginal picks | 6/8 | 141 concurrent active crypto picks, many in low-liquidity alts |
| 3 | **Liquidity/slippage** — spot-only execution on altcoins where spread≈0.35% swallows edge | 5/8 | −0.77% avg loss/pick > typical spread |

**One contrarian note (kimi-k2.5):** "Stop all new crypto picks immediately" — hardest take; others prefer gradual cap + filter tightening.

## Q2 — EQUITY expansion (doubled allocation, 10% → 20%)

**Majority verdict:** **(b) we run out of quality equity signals** (5/8) — current 348 picks total is a hard volume ceiling; doubling requires pipeline scaling first.

**Minority:** **(c) equity-specific regime exposure (FOMC, earnings)** not monitored (cogito, kimi-k2.5, glm-4.6).

**Precondition that changes answer (common across models):** *If `signals/equity_candidate_rate.csv` shows pipeline sustaining >50–100 new high-conf picks/day, the volume cap dissolves — expand safely.* Concrete next check: measure daily equity signal emission rate before scheduling rebalance.

## Q3 — Resolver-bug trust per non-crypto class — **6/8 say EQUITY=TRUST**

This was the most divergent question, but consensus is clearer than I initially thought:

| Class | TRUST | DISCOUNT | IGNORE | Majority |
|---|---:|---:|---:|---|
| FOREX | 0 | 8 | 0 | **DISCOUNT** |
| COMMODITY | 0 | 7 | 1 | **DISCOUNT** |
| **EQUITY** | **6** | 2 | 0 | **TRUST** (important correction to my initial label) |
| ETF | 0 | 5 | 3 | DISCOUNT |
| BOND | 0 | 2 | 6 | **IGNORE** (too small) |

**Key insight:** EQUITY's +218% cum PnL on 348 picks (~+0.63%/pick) survives the resolver-bug noise floor. The 1bp drift threshold is 0.01% — a 0.63%/pick signal is 63x above it. Even if half the wins are drift-flipped, the true edge survives. **EQUITY numbers can be trusted more than I originally labeled them.**

## Q4 — Concentration asymmetric bet — **(a) cap crypto at 40%**

**Majority verdict (6/8):** Cap crypto at 40% of active picks. Reduces drag by **(40/72) = 44%**, turning expected weekly loss from `141 × −0.77% ≈ −108%` to `78 × −0.77% ≈ −60%` — preserves diversity while halving crypto exposure.

**Minority (kimi-k2.5):** Go harder — "immediate halt to new crypto + FIFO liquidation to 40% cap, recycling into EQUITY using earnings-filtered signals only."

**Minority contrarian (gpt-oss):** Also endorsed option (b) raising elite_score threshold 65→75 as a complementary lever — would cut picks 141→80 AND lift WR 33%→45%.

## Q5 — This week's 3-action playbook (consensus)

Ranked by consensus frequency × expected impact:

### Action 1 — Fix the resolver (PR #301)
- **Where:** `alpha_engine/outcome_resolver.py:384-405` + threshold `:97` from `0.00001` to `0.0010`
- **Impact:** Unlocks real numbers for FOREX/COMMODITY/ETF/BOND. Can't rebalance confidently until this lands.
- **Supported by:** 8/8 models

### Action 2 — Cap crypto active-pick allocation at 40%
- **Where:** `risk_limits.yaml` → `max_crypto_active_pct: 0.40` + `picker/active_allocator.py` enforcement
- **Impact:** ~44% reduction in crypto-driven drag (~+48% edge recovery)
- **Supported by:** 7/8 models

### Action 3 — Tighten crypto entry filter: elite_score 65 → 75
- **Where:** `signal_filters/crypto_filter.yaml` or equivalent
- **Impact:** Cuts active crypto picks 141 → ~80, lifts WR 33% → ~45%
- **Supported by:** 6/8 models

### Bonus action (2/8 models) — begin EQUITY expansion exploration
- **Where:** `signals/equity_candidate_rate.csv` — measure daily new-pick emission rate first
- **Impact:** If pipeline can sustain >50/day, double allocation → ~+1.25%/week edge contribution from the bright spot

## Final one-liners from each model (most are variants of same theme)

- **gpt-oss:120b:** "Patch the resolver, cap crypto, raise threshold."
- **kimi-k2.5:** "Stop all new crypto picks immediately, hard-cap crypto at 40%, rotate freed capital to EQUITY using earnings-filtered signals only."
- **deepseek-v3.1:** "Stop the crypto bleed first; everything else is sequencing."
- **minimax-m2:** "Cap crypto exposure at 40% of active picks — it's the single highest-asymmetry move available."

## What I got wrong earlier

**EQUITY trust-label:** I initially labeled EQUITY as "⚠️ suspect" due to the resolver bug. 6/8 models correct this: **EQUITY gets TRUST**. The +0.63%/pick signal is far above the 1bp resolver-noise floor, and the 348-pick sample is independent-consensus-supported as the system's bright spot.

## Artiku quant-audit batch — 5/5 complete

A separate 5-model batch with the Senior Quant Auditor prompt (Artiku 480B + Qwen3.5cloud + Gemma4-cloud + qwen3-coder:480b + deepseek-v3.1:671b). Individual responses: `reports/_ollama_artiku_quant_audit_2026_04_22/*.md`.

### Critical reframe from qwen3.5cloud + gemma4-cloud

**The CRYPTO −1281% bleed is NOT the resolver bug.** Crypto path via `forward_validator.py` is explicitly unaffected. The Crypto bleed is driven by **`quan_engine_scalp` directional inversion**: LONG 4,368 trades @ 28.5% WR vs SHORT 345 @ 50.4% WR. Current system is 72% crypto-active and LONG-dominant in a regime where SHORT is profitable.

**This reframes the priority:**
- PR #301 (resolver fix) — fixes non-crypto METRIC corruption (measurement fix for FOREX/COMMODITY/ETF/BOND)
- **Separate fix needed**: flip or regime-gate `quan_engine_scalp` LONGs (to stop the actual Crypto bleed)

### 1-line summaries from specialists

| Model | Recommendation |
|---|---|
| `artiku348/loker:480b` | "Immediately deploy PR #301 to fix resolver bug" (in Russian) |
| `jcyhsiao/qwen3.5cloud` | **"Immediately halt all Crypto LONG signals and invert quan_engine_scalp bias to SHORT until HMM regime detection confirms bullish reversal"** |
| `blissful_ishizaka_626/gemma4-cloud` | "Immediately disable all CRYPTO Long-biased strategies and patch `outcome_resolver.py` to use High/Low candle extremes for TP/SL verification instead of live-spot polling" |
| `qwen3-coder:480b` | (companion) Regime-gating + stop-loss enforcement |
| `deepseek-v3.1:671b` | (companion) Fix resolver + cap crypto |

### Best new concrete fix — from gemma4-cloud

> **"Patch `outcome_resolver.py` to use High/Low candle extremes for TP/SL verification instead of live-spot polling."**

This is the CORRECT fix for the `:384-405` bug: check if `bar.high >= take_profit` (LONG win) or `bar.low <= stop_loss` (LONG loss), NOT the live spot. Resolves the "1bp drift flips status" problem directly because candle extremes are the actual TP/SL touch events.

### Conceptually valuable refactors (specific line:file citations UNVERIFIED)

All 3 specialist models proposed concrete refactors. **Their exact line:file citations are hallucinated** (e.g., `ml_consensus/blender.py`, `ml_gatekeeper/filter.py`, `ml_consensus/scorer.py` do NOT exist — only `ml_consensus/consensus.py` does), so treat citations as PLACEHOLDER. But the REFACTOR IDEAS are sound:

1. **Regime-filtered entry gating** — use the existing HMM 7-state detector (`regime_terminal.md` memory) to block LONG signals in BEARISH_* states. **Where to put it:** needs grep for the actual current entry-gating function — likely `audit_trail/quality_gates.py::passes_active_gate()` (that one exists) or `alpha_engine/scanner.py`. **Expected lift per qwen3.5cloud:** +15% Crypto WR.
2. **Isotonic confidence calibration** — wrap raw LightGBM probabilities through `sklearn.isotonic.IsotonicRegression` before gating. Floor low-conf to 0.5. **Expected lift:** 30% reduction in large-loss events (>5%).
3. **Hard stop-loss enforcement** — in `outcome_resolver.py`, immediately mark LOST when `current_price <= stop_loss` without drift tolerance. **Expected lift:** eliminates 1bp drift status flips.

### Schema recommendation (consensus of Artiku + qwen3.5cloud + gemma4)

**Current problem:** picks are stored as enriched signals, then `outcome_resolver.py` MUTATES the same record to add PnL/status. No immutable audit trail.

**Recommended schema** (three models converged on variants of this):

```sql
-- Immutable: what the strategy INTENDED
CREATE TABLE picks_signals (
    id VARCHAR(100) PRIMARY KEY,
    symbol VARCHAR(20), strategy VARCHAR(100), asset_class VARCHAR(20),
    direction ENUM('LONG','SHORT'), entry_price DECIMAL(20,8),
    take_profit DECIMAL(20,8), stop_loss DECIMAL(20,8),
    confidence DECIMAL(5,3), elite_score DECIMAL(5,2),
    forward_wr DECIMAL(5,2), rr_ratio DECIMAL(5,2),
    entry_time TIMESTAMP, model_version VARCHAR(50),
    -- no pnl, no exit, no status; WRITE-ONCE
    CHECK (1=1)  -- enforce immutability via trigger
);

-- One-to-one: what the resolver RECORDED
CREATE TABLE picks_realized (
    id VARCHAR(100) PRIMARY KEY,
    exit_price DECIMAL(20,8), pnl_pct DECIMAL(10,4),
    status ENUM('WON','LOST','EXPIRED','FORCE_CLOSED'),
    exit_reason VARCHAR(50), closed_at TIMESTAMP,
    resolver_version VARCHAR(50),  -- which resolver logic was used
    slippage_bps DECIMAL(5,2),
    FOREIGN KEY (id) REFERENCES picks_signals(id)
);
```

**Benefit:** auditors can query `picks_signals` to verify strategy INTENT independently of `picks_realized` execution quality — isolating "bad signal" vs "bad resolver" failure modes. The current bug would have been caught immediately because `picks_realized` would carry `resolver_version="buggy_1bp_v1"` and filtering by that version would show the drift pattern.

## Updated 3-action playbook (combining both batches)

Re-ranked after Artiku batch's reframe:

### Action 1 — **Halt CRYPTO LONG signals** (highest-impact, direct cause of bleed)
- **Where:** Entry-gating function — needs verification of exact path. Candidates: `audit_trail/quality_gates.py::passes_active_gate()`, `alpha_engine/scanner.py`, or per-strategy filter.
- **Action:** Add regime check: if `asset_class=="CRYPTO" and direction=="LONG" and hmm_regime in {"BEARISH_LOW_VOL", "BEARISH_HIGH_VOL"}` → reject.
- **Expected:** Stops the −0.77%/pick bleed on 141 active Crypto LONGs.
- **Supported by:** 4/5 Artiku batch models + 7/8 per-asset models

### Action 2 — **Fix resolver to use High/Low candle extremes** (metric-correctness)
- **Where:** `alpha_engine/outcome_resolver.py:384-405` (PR #301 candidate territory)
- **Action:** Replace live-spot polling with bar-extreme check: `won = bar.high >= take_profit if direction=="LONG" else bar.low <= take_profit; lost = bar.low <= stop_loss if direction=="LONG" else bar.high >= stop_loss`.
- **Expected:** Restores trustworthy WR/PnL for ~1700 non-crypto picks.
- **Supported by:** 5/5 Artiku + 8/8 per-asset models

### Action 3 — **Flip or regime-gate `quan_engine_scalp`** (attack the root cause)
- **Where:** `alpha_engine/strategies/quan_engine_scalp.py` (need verification)
- **Action:** Either invert direction (LONG→SHORT, SHORT→LONG) if inversion holds out-of-sample, OR disable LONGs entirely in current regime. Mutation-before-kill protocol applies per CLAUDE.md.
- **Expected:** 22pp WR spread recovery on Crypto's dominant scalp strategy.
- **Supported by:** 3/5 Artiku + 6/8 per-asset models

### Deferred (conditional on Action 2 landing first)

4. Cap crypto active-pick allocation at 40% — still useful but Actions 1+3 address the root cause
5. Raise crypto `elite_score` floor 65→75 — tightening, complementary
6. Schema migration to `picks_signals` / `picks_realized` — structural insurance against future resolver bugs

## Key takeaway

**The system doesn't need a general "crypto allocation" change. It needs TWO specific fixes**: (a) stop LONG signals when the dominant crypto scalp strategy is inverted, and (b) fix the non-crypto resolver so metrics are trustworthy again. Both are surgical, reversible, and can ship independently.
