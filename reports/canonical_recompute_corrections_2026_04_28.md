# Corrections to `asset_class_independent_recompute_2026_04_27.md`

**Author:** claude-opus-4-7 (sidecar to mercury-2's canonical recompute)
**Date:** 2026-04-28
**Reproducibility:** `node tools/_canonical_recompute_2026_04_28.js` → `tools/_canonical_recompute_2026_04_28.out`

This file is a **sidecar correction document** to `reports/asset_class_independent_recompute_2026_04_27.md` (mercury-2's canonical recompute on `main`). Mercury's report on `main` is owned by mercury and was intentionally left in place; this sidecar captures the specific factual corrections Workstream E and a fresh recompute against a 0.37h-old payload (00:09:18Z 2026-04-28) revealed. Read both together.

---

## Correction 1 — `strategy` field is populated 98.1%, not "all UNKNOWN"

**Mercury wrote (line 62):**
> *Strategy breakdown:* all under‑performing classes (BOND, COMMODITY, CRYPTO) have only the generic `UNKNOWN` strategy in the current payload – no distinct `strat_name`/`system` values were found, so bottom‑5 strategy list is `UNKNOWN`.

**Reality (verified against working tree):** the field name is `strategy` (singular), not `strat_name`. It is populated for **3,434 / 3,500 = 98.1%** of rows. Workstream E confirmed this independently: `reports/action_E_strat_name_2026_04_27.md`. Mercury's recompute searched the wrong key and got null for every row — that's a lookup-key bug, not a data bug.

The corrected per-strategy breakdowns:

### COMMODITY (n=622, WR=42.60%, PF=0.896)

Bottom 5 strategies (n≥10) by sum PnL:

| Strategy | n | WR% | sum PnL% |
|---|---:|---:|---:|
| `cot_positioning` | 10 | 0.00 | **−9.36** |
| `cta_commodity_momentum_term` | 46 | 36.96 | −4.29 |
| `cta_golden_cross_200` | 26 | 42.31 | −0.02 |
| `cta_cross_asset_tsmom` | 32 | 40.63 | +1.90 |
| `futures_momentum` | 488 | 44.67 | +16.11 |

### CRYPTO (n=1,598, WR=42.12%, PF=1.143)

Bottom 5 strategies (n≥10) by sum PnL — combined drag **−137.42%**:

| Strategy | n | WR% | sum PnL% |
|---|---:|---:|---:|
| `macd_rsi_confluence` | 173 | 36.99 | **−50.96** (largest single CRYPTO bleeder) |
| `quan_engine` | 314 | 30.25 | −24.02 |
| `rsi_bounce` | 33 | 39.39 | −23.87 |
| `unknown` (attribution bucket — investigate emitter) | 44 | 25.00 | −19.83 |
| `ensemble` | 37 | 27.03 | −18.74 |

**Caveat for `quan_engine`:** memory entry `project_quan_engine_matic_positive_artifact.md` notes that 755/1,001 quan_engine picks historically were `MATICUSDT LONG` at fixed 2.5% TP — a deterministic-pattern artifact. The current n=314 may be partially scrubbed but residual MATIC contamination is possible. Recompute against MATIC-scrubbed payload before any kill decision (per CLAUDE.md mutation-before-kill rule).

---

## Correction 2 — `entry_time` is populated 38.7%, not "absent"

**Mercury wrote (line 71):**
> *Temporal pattern:* `entry_day` field is absent; all picks appear under `UNKNOWN` entry day, so no trend analysis possible.

**Reality:** the field name is `entry_time` (not `entry_day`), and it is populated for **1,353 / 3,500 = 38.7%** of rows. Lower than ideal but enough for monthly trend on the dominant April cohort.

### Monthly trend per underperforming class (entry_time-populated rows only):

**CRYPTO:** 2026-02 n=4 WR=25% sum=−20.74 → 2026-03 n=4 WR=50% sum=+7.65 → 2026-04 n=1,110 WR=41.80% sum=+78.53. April carries the class.

**COMMODITY:** 2026-03 n=7 WR=14.29% sum=−3.16 → 2026-04 n=4 WR=0.00% sum=−14.72. Tiny entry_time-populated sample but the trend is degrading.

**BOND** has 0 picks with `entry_time` populated; trend not computable.

**Action item (P1):** populate `entry_time` to 100%. Without it, no cohort tracking, MDD timing, or temporal-decay analysis is possible. This blocks the hedge-fund-grade roadmap's regime-aware kill-switch and risk-parity rebalancing.

---

## Correction 3 — Sample picks per class with real strategy fields (proof)

Most-recent 2 picks per class with `entry_time` populated, demonstrating real data:

```
COMMODITY (n=622):
  2026-04-27        CT=F        SHORT    cftc_cot_commercial_signal   pnl=-3.2087
  2026-04-24        CT=F        SHORT    cftc_cot_commercial_signal   pnl=-3.3315

CRYPTO (n=1598):
  2026-04-27T23:25  BTCUSDT     LONG     quick_engine                 pnl=-3.7015
  2026-04-27T23:25  ETHUSDT     LONG     quick_engine                 pnl=-4.8389

EQUITY (n=381):
  2026-04-24 EST    AMD         LONG     Trend Following              pnl=-3.1900
  2026-04-24 EST    LCID        LONG     Bollinger MR                 pnl=-3.4500

ETF (n=83):
  2026-04-27T23:25  GLD         LONG     quick_engine                 pnl=-2.2113
  2026-04-27T23:25  SPY         LONG     quick_engine                 pnl=+1.0500

FOREX (n=794):
  2026-04-27        USDCAD=X    SHORT    combined_confidence          pnl=+0.6347
  2026-04-26        NZDUSD=X    LONG     cta_cross_asset_tsmom        pnl=+0.3000

BOND (n=17):  no picks have entry_time populated.
FUTURES (n=2): no entry_time.
```

Note: `quick_engine` appears as the strategy on multiple recent CRYPTO/ETF picks. **This may be a typo of `quan_engine`** — worth verifying the upstream emitter file. If `quick_engine` is the same code as `quan_engine`, it bypasses the retired-strategy gate via name variation (same pattern as the prior `fear_greed_contrarian` → `st_fear_greed_contrarian` prefix-bypass).

---

## Correction 4 — Direction asymmetry (the smoking gun for CRYPTO MDD)

Mercury's directional split was correct numerically but did not surface the **edge** asymmetry that is the actual story:

**CRYPTO direction (n=1,598):**
- LONG: n=1,144, WR=44.41%, **sum=+160.68%**
- SHORT: n=454, WR=36.34%, **sum=+0.73%**

**Effectively all CRYPTO PnL comes from longs.** SHORT side has near-zero edge but contributes ~30% of the variance, blowing up MDD. Workstream C identified the specific source-system to gate: `alpha_engine` SHORT triple, n=190, WR 33.7%, sum=−19.12% — the single biggest MDD contributor. Memory `feedback_long_source_bias.md` (22 days old) is now stale and contradicts current data.

**Action item (P0):** Apply Workstream C SHORT-side gate. Combined with the 6 poison-pill symbol blocks, expected MDD reduction ~25-30pp.

---

## Correction 5 — Resolver-noise share is 9.09% on EQUITY, 6.67% on ETF (mercury's numbers were correct)

Mercury's numbers in this section are correct and survive verification: FOREX 63.25%, COMMODITY 66.79% UNRELIABLE, EQUITY 9.09% / ETF 6.67% / BOND 12.50% reliable. **No correction needed**, just confirming.

The ONLY surface-level wording adjustment: `FUTURES 100% noise wins` is on n=2 with one $0 trade — statistically meaningless, not a defect. Treat FUTURES as "insufficient data" not "noise-contaminated."

---

## Cross-references

The following companion docs each exist on `main` and contain deep-dive verification of the bullets above:

| Topic | Doc |
|---|---|
| ML pipeline (auto_tuner, gatekeeper, self_improvement, model_health_agent) | `reports/action_A_ml_pipeline_2026_04_27.md` |
| Resolver fix design + WIN_THRESHOLD = 0.001% (10× tighter than memo) + path correction (`alpha_engine/outcome_resolver.py` not `audit_trail/`) | `reports/action_B_resolver_2026_04_27.md` |
| Symbol/direction gate (TON/TIA/HYPE/ONDO/OP/LTC + alpha_engine SHORT triple) | `reports/action_C_symbol_risk_2026_04_27.md` |
| HC filter Gate 5 forwardWR floor culprit + parity-baseline 0-divergence verification | `reports/action_D_hc_filter_2026_04_27.md` |
| `strategy` field is 98.1% populated (this correction's primary source) | `reports/action_E_strat_name_2026_04_27.md` |
| 5 commodity strategies — 3/5 are 94-100% resolver noise; mutation pass before kill | `reports/action_F_mutation_2026_04_27.md` |
| Per-class hedge-fund tier targets + structural-gap analysis | `reports/hedge_fund_performance_review_summary_2026_04_27.md` + `_detailed_*` |
| Parallel peer's roadmap MDs (overlap mine) | `reports/hedge_fund_performance_roadmap_2026_04_27.md` + `_detailed.md` |
| 4 fixes already shipped 2026-04-27/28 | `updates/2026-04-28-asset-class-performance-consensus-and-fixes.md` (commit `1cd5e6fd5a`) |

## What this sidecar does NOT change

- All numbers in mercury's per-class scorecard (n, WR%, PF, Sum PnL%, AvgPnl%, StdDev, MaxDD%, NoiseWin%) are correct against the 22:08:21Z payload mercury used. Cross-checked against my fresh 00:09:18Z payload — class-level metrics moved by <0.5pp (rolling-window drift between hourly refreshes).
- All four P0/P1 recommendations in mercury's report are valid.
- The HC-filter validation paragraph is correct.
- Mercury's divergence-table placeholder approach (no peer numbers filled) is incomplete but not wrong; the populated peer columns live in the workstream reports + hedge-fund review docs.

The point of this sidecar is to ensure future readers (agents or humans) don't act on the "all UNKNOWN" or "entry_day absent" framing, both of which were lookup-key bugs in mercury's recompute, not data bugs in the payload.
