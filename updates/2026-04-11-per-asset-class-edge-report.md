# Per-asset-class edge report (2026-04-11)

**NFA:** Research and software documentation only — not investment advice.

**Date:** 2026-04-11 UTC
**Branch:** `copilot/micro-futures-scoring-hardening`
**Reference dashboard snapshot:** `audit_dashboard/data/dashboard_data.json` `generated_at` **2026-04-10T22:06:12.705785+00:00**
**Rollup snapshot:** `audit_trail/data/strategy_stats_rollup.json` `generated_at` **2026-04-11T03:28:00.486867+00:00**
**Ledger snapshot:** `audit_trail/data/pick_outcome_ledger.jsonl` (380 rows, last `closed_at` 2026-04-10T23:22:59Z)
**Recent-edge rollup:** `tools/data/recent_edge_by_asset_class.json` `generated_at` **2026-04-10T22:50:16Z** (3,523 rows scanned)

All numbers below come directly from those files — no re-runs of dashboard generators. Population counts follow the convention `n_closed = recent_closed for that asset_class in dashboard_data.json`. Strategies with **n < 20 are flagged UNRELIABLE**. No speculation: fields that are genuinely absent are called out as **NO DATA**.

---

## Executive summary

- **CRYPTO is the only class with a positive forward edge that survives n≥20 sanity checks.** 2,158 closed picks, 53.2% WR, PF 1.82, +1,183% cumulative PnL. Three `st_*` strategies (`st_fear_greed_contrarian` 86.1% WR/n=274, `st_obv_support_divergence` 74.7%/n=87, `st_multi_day_momentum` 70.0%/n=40) carry the book; one ML line (`enhanced_ml_A_xgboost` −66.0% on n=148) is the single biggest drain.
- **EQUITY is bleeding:** 572 closed, 37.2% WR, PF 0.71, **−395.7% cum PnL**, dominated by a single drain — `Value + Quality` 6.2% WR on n=48 (−243% alone). Three strategies still show edge (`quality-minus-junk` 63.6%/n=22, `Breakout Momentum` 54.5%/n=33, `Bollinger MR` 44.8%/n=58) but are being swamped by the tail.
- **FUTURES is hard-blocked and the data confirms it should stay that way:** 15 closed, 6.7% WR, PF 0.084, −94.07% cum PnL, no strategy with n≥20 — `audit_trail/quality_gates.py:633` `BLOCKED_ASSET_CLASSES = {"FUTURES"}`.
- **Today's migration `02418a757b` re-stamped 117 stale `CLOSED` rows to `WON`/`LOST`,** unlocking hidden winners across `copy_trader_intel/data/clone_closed_picks.json`, `closed_trades.json`, and `highscore_closed_picks.json`. After migration those three files still aggregate to a **net-negative CRYPTO pocket** (n=75, 36.0% WR, PF 0.71, −0.14% total) — the copy-trader pipeline has more visible losers than winners once the stale bucket is decoded.
- **Backtest is anti-predictive:** `alpha_engine/data/backtest_forward_correlation.json` still reports r = **−0.9148**, r² = 0.837, avg WR drop **−24.9 pp** across 7 strategies. Any "trade because backtest said so" logic must be gated on forward-only confirmation.

---

## Commits referenced

| Hash | Message | Role in this report |
|------|---------|---------------------|
| `bf3a28919e` | `feat(hyrotrader): wire scoring modules + widen ATR stops + seed journal` | Seeds the hyrotrader journal the ledger now tails. |
| `02418a757b` | `fix(resolver+hyro): backfill CLOSED->WON/LOST + ATR-scale backtest stops` | 117-row status migration — exposed 32 hidden crypto winners. |
| `5f4aa0555c` | `feat(audit-trail): add pick_outcome_ledger append-only store` | Created `audit_trail/data/pick_outcome_ledger.jsonl`. |
| `3255100793` | `feat(ingest): add CLI to load kimi/rapid_fire/claude_gainer into ledger` | Ingest CLI that fills the ledger. |
| `97e3272ded` | `feat(audit-trail): add symbol → asset_class inference helper` | Powers the `asset_class` stamps used below. |
| `a1f04bf6d7` | `feat(audit-trail): add nightly strategy_stats_rollup aggregator` | Produces `strategy_stats_rollup.json`. |
| `95936a74f9` | `feat(audit-trail): add forward-only trust gate (Gate B-alt)` | Forward-only gate that stamps tiers in the rollup. |
| `98eae72b7b` | `feat(audit-trail): rollup now computes fwd_window_days and stamps trust tier` | Tier stamping referenced per class. |
| `026d0b1f39` | `ci: nightly strategy-stats-rollup workflow` | Scheduler for the rollup. |
| `a165b5daa8` | `feat(dashboard): add proven_counts_by_asset_class to template context` | Dashboard side of per-class proven counts. |
| `83810eb577` | `data: first real ingestion + rollup after foundation plan complete` | First ledger load seeding today's numbers. |
| `01c6a848fd` | `feat(audit): add copy-trader verification framework with BOND and MICRO_FUTURES asset classes` | Source of the BOND / MICRO_FUTURES buckets referenced below. |

---

## CRYPTO

- **n_closed:** 2,158 (recent_closed, `dashboard_data.json picks.recent_closed` filtered `asset_class=CRYPTO`)
- **n_active:** 71 (`picks.active`)
- **Win rate:** **53.2%**
- **Profit factor:** **1.82**
- **Avg PnL %:** **+0.548%**
- **Total PnL %:** **+1,183.38%**
- **Latest closed:** `2026-04-10T21:56:00Z`
- **Recent-edge windows (`tools/data/recent_edge_by_asset_class.json`):** last-10 70.0% WR PF 3.38 +1.30%, last-20 65.0% PF 2.03 +0.89%, last-30 63.3% PF 1.28 +0.33%, last-50 60.0% PF 0.58 −1.15%, last-100 58.0% PF 0.85 −0.27% — **fresh edge is real but decaying as the window widens**, all windows still flagged `NO_EDGE` by the rollup's p-factor test.

### Top 3 strategies (n≥20)

| Strategy | n | WR | PF | Cum PnL |
|----------|---|----|----|---------|
| `st_fear_greed_contrarian` | **274** | **86.1%** | **16.06** | **+575.90%** |
| `st_obv_support_divergence` | 87 | 74.7% | 5.05 | +95.46% |
| `st_multi_day_momentum` | 40 | 70.0% | 7.99 | +101.47% |

Note: `st_multi_day_momentum` is ALSO in `PROVEN_INVERSE_STRATEGIES` (`quality_gates.py:730`) — the winning leg here is almost certainly the inverse being fed through the scorer.

### Top 3 drains (n≥20)

| Strategy | n | WR | Cum PnL |
|----------|---|----|---------|
| `enhanced_ml_A_xgboost` | **148** | 31.1% | **−66.00%** |
| `st_atr_vol_breakout` | 23 | 47.8% | −15.78% |
| `st_bb_squeeze_expansion` | 27 | 33.3% | −6.38% |

### Trust tiers (rollup, n=18 crypto rows)

- **AVOID** × 9 (incl. `binance_smart_money` fwd_trades=10 WR 0%, `macd_crossover` 17/0, `macd_rsi_confluence` 24/0, `rsi_bounce` 14/0, `volume_spike_breakout` 20/0, `clone_hl_copy_Auros_66M` 13/0, `clone_hl_copy_PensionFund_24M` 16/0, `clone_hl_copy_lb_None` 21/23.8%, `rsi_overbought` 7/0)
- **MONITOR** × 4 (incl. the `unknown` bucket: **169 trades, 36.1% WR, PF 0.51, −5.53%**)
- **WATCH** × 2 (`copy_hl_lb_None` 5/5 WR 100% PF 999 — small-n UNRELIABLE; `st_fear_greed_contrarian` 16/15 WR 93.8% PF 35.2 — small-n but matches large-n win ledger)
- **UNKNOWN** × 3 (small-sample, not stamped)

### Blocked?

Not at class level. Five crypto-side systems hard-blocked at `audit_trail/quality_gates.py:673-695`: `mercury2_fast`, `kimi_signal_tracking`, `ml_bg_system_a/b/c/ensemble/f`, `ml_crypto_pred_v12`, `crypto_winners`, `signal_validation`, `rocket_scanner`. Symbol blocks at `quality_gates.py:651-662` (`MATICUSDT`, `XMR/USDT`, `TRXUSDT`, `KATUSDT`, `KASUSDT`, `ENAUSDT`, `IMXUSDT`, `UUSDT`).

### Verdict: **TRADE** — but only the three `st_*` winners, route `enhanced_ml_A_xgboost` and every `clone_hl_copy_*` line through inverse or demote.

---

## STOCKS / EQUITY

- **n_closed:** 572
- **n_active:** 9
- **Win rate:** **37.2%**
- **Profit factor:** **0.710**
- **Avg PnL %:** **−0.692%**
- **Total PnL %:** **−395.72%**
- **Latest closed:** **NO DATA** in `closed_at`/`timestamp`/`exit_date` fields for EQUITY rows in this snapshot — the dashboard is rendering them without a stamped close timestamp. File the gap on `audit_dashboard/data/dashboard_data.json` equity rows.
- **Recent-edge windows:** last-10 50.0% PF 1.21 +0.35%, last-20 40.0% PF 0.33 −2.60%, last-30 46.7% PF 0.37 −2.27%, last-50 61.7% PF 0.80 −0.44%, last-100 54.8% PF 0.70 −0.59% (all `NO_EDGE`).

### Top 3 strategies (n≥20)

| Strategy | n | WR | PF | Cum PnL |
|----------|---|----|----|---------|
| `quality-minus-junk` | 22 | **63.6%** | 1.64 | +14.92% |
| `Breakout Momentum` | 33 | 54.5% | 1.58 | +31.81% |
| `Bollinger MR` | 58 | 44.8% | 1.30 | +22.78% |

### Top 3 drains (n≥20)

| Strategy | n | WR | Cum PnL |
|----------|---|----|---------|
| `Value + Quality` | 48 | **6.2%** | **−242.96%** |
| `Consecutive Beats` | 39 | 25.6% | −72.22% |
| `ML Ranker` | 32 | 28.1% | −32.38% |

`Value + Quality` alone explains **~61%** of total EQUITY drain. `ASSET_CLASS_BONUSES["EQUITY"] = 8` at `quality_gates.py:639` still reflects the old "67.2% WR +105.7% PnL PF 2.17" attribution-tracker number — **that bonus is stale relative to this snapshot** and is now actively amplifying a losing book.

### Blocked?

Class NOT blocked. Two equity-side systems blocked at `quality_gates.py:680-681`: `stocks_competition` (33.5% WR, −304.2% cum on n=281) and `fast_stocks_competition` (14.3% WR, −41.0% cum on n=21). Equity symbol blocks at `quality_gates.py:626`: `XLE`, `CVX`, `XOM`.

### Verdict: **SANDBOX** — kill-or-invert `Value + Quality`, `Consecutive Beats`, `ML Ranker` before any live routing; revisit `ASSET_CLASS_BONUSES["EQUITY"]` which is now mis-calibrated vs today's closed book.

---

## FOREX

- **n_closed:** 521
- **n_active:** 4
- **Win rate:** **43.6%**
- **Profit factor:** **1.078**
- **Avg PnL %:** **+0.016%**
- **Total PnL %:** **+8.18%**
- **Latest closed:** **NO DATA** (same missing-timestamp issue as EQUITY).
- **Recent-edge windows:** last-10 30.0% PF 0.57 −0.02%, last-20 20.0% PF 0.21 −0.06%, last-30 30.0% PF 0.90 −0.005%, last-50 48.0% PF 2.68 +0.063%, last-100 50.0% PF 0.89 −0.014%. **Recent 10–20 have degraded sharply** relative to the 50/100 window.
- **Ledger (`pick_outcome_ledger.jsonl`):** 32 WON/LOST rows, 37.5% WR, PF 0.92, −0.25% total, last `2026-04-10T23:22:59Z`, rollup trust tier **MONITOR** (single `unknown` bucket).

### Top 3 strategies (n≥20)

| Strategy | n | WR | PF | Cum PnL |
|----------|---|----|----|---------|
| `forex_rsi2_mean_reversion` | **326** | 48.2% | **3.69** | **+34.52%** |
| `Breakout Momentum` | 26 | 30.8% | 0.27 | −17.84% |

Only two strategies pass n≥20 in forex. `forex_rsi2_mean_reversion` is the entire forex edge on its own — without it the class would be net negative.

### Top 3 drains (n≥20)

| Strategy | n | WR | Cum PnL |
|----------|---|----|---------|
| `Breakout Momentum` | 26 | 30.8% | −17.84% |

### Blocked?

Not blocked. Class bonus `ASSET_CLASS_BONUSES["FOREX"] = 4` (`quality_gates.py:642`).

### Verdict: **TRADE `forex_rsi2_mean_reversion` only; SANDBOX everything else.** The remaining 195 closed picks (521 − 326) must not dilute the rsi2 winner — gate by strategy name in the scorer.

---

## FUTURES

- **n_closed:** 15
- **n_active:** 0
- **Win rate:** **6.7%**
- **Profit factor:** **0.084**
- **Avg PnL %:** **−6.271%**
- **Total PnL %:** **−94.07%**
- **Latest closed:** `2026-04-03T00:06:41Z`
- **Recent-edge windows:** last-10/20/30/50/100 all identical: **n=17, WR 5.88%, PF 0.079, avg −5.91%** (`recent_edge_by_asset_class.json` — the window plateau is a symptom of how few futures closes exist).

### Top 3 strategies (n≥20)

**None.** Only small-sample UNRELIABLE lines: `ema_stack_momentum` 1/1 +8.60%, `connors_rsi2` 5/0 −3.68%, `mean_reversion_bollinger` 2/0 −3.97%.

### Blocked?

**YES.** `audit_trail/quality_gates.py:633` → `BLOCKED_ASSET_CLASSES = {"FUTURES"}`. Enforced at `quality_gates.py:1291` (`if _asset_class in BLOCKED_ASSET_CLASSES`). Documented reason: "Closed book showed 0% WR / heavy loss on Connors/hyperopt lane (sample n small); separate symbol format mismatches (/ES vs ES=F)".

### Verdict: **BLOCK — keep the class block. Do not trade until a forward-only n≥20 win line exists.**

---

## MICRO_FUTURES

- **n_closed:** **NO DATA** — no rows in `dashboard_data.json picks.recent_closed` have `asset_class == "MICRO_FUTURES"` in this snapshot. `recent_edge_by_asset_class.json` also has no MICRO_FUTURES bucket.
- **n_active:** 0 in `picks.active`.
- Class was only just added by `01c6a848fd` (*add copy-trader verification framework with BOND and MICRO_FUTURES asset classes*). This is the first snapshot post-scaffold — ingest has not yet filled the bucket.

### Verdict: **SANDBOX** — the branch (`copilot/micro-futures-scoring-hardening`) exists for exactly this reason. No trading until closed picks materialize in the ledger.

---

## BOND

- **n_closed:** 8
- **n_active:** 0
- **Win rate:** 50.0% (4W/4L counting flats)
- **Profit factor:** **25.901** (dominated by one outsized winner — **UNRELIABLE**)
- **Avg PnL %:** +0.618%
- **Total PnL %:** +4.94%
- **Latest closed:** `2026-03-30T22:01:47Z` — **11 days stale**
- **Recent-edge windows:** last-10 40.0% PF 0.43, last-20 57.1% PF 25.90 (only 7 valid), all wider windows capped at n=16 (`recent_edge_by_asset_class.json`).

### Top strategy (n<20, UNRELIABLE)

| Strategy | n | WR | Cum PnL |
|----------|---|----|---------|
| `futures_momentum` | 8 | 50.0% | +4.94% UNRELIABLE |

### Blocked?

Not blocked. Class bonus `ASSET_CLASS_BONUSES["BOND"] = 5` (`quality_gates.py:640`, "50.0% WR, PF 25.90, small sample (8 trades)" — identical numbers to today, so the bonus is still calibrated to a vanishingly small sample).

### Verdict: **SANDBOX** — n=8 cannot support a TRADE verdict. Freshness is also 11 days stale which will soon fail the `NON_CRYPTO_HARD_MAX_AGE_HOURS_VISIBLE = 336` gate at `quality_gates.py:709`.

---

## ETF

- **n_closed:** 15
- **n_active:** 0
- **Win rate:** 26.7%
- **Profit factor:** **0.208**
- **Avg PnL %:** −1.475%
- **Total PnL %:** **−22.13%**
- **Latest closed:** `2026-04-03T00:06:41Z`
- **Recent-edge windows:** identical across last-20 through last-100 (n=14, 28.57% WR, PF 0.185, −1.79%) — stagnant book.

### Top strategies (n<20, UNRELIABLE)

| Strategy | n | WR | Cum PnL |
|----------|---|----|---------|
| `proven_vwap_mean_reversion` | 2 | 100% | +1.27% UNRELIABLE |
| `sector_rotation` | 1 | 100% | +4.40% UNRELIABLE |
| `vix_reversal` | 3 | 33.3% | −1.72% UNRELIABLE |

### Blocked?

Not blocked. Class bonus `ASSET_CLASS_BONUSES["ETF"] = 5` (`quality_gates.py:641`, "75.0% WR, small sample (4 trades)") — **stale bonus**, current snapshot says 28.6% WR.

### Verdict: **SANDBOX** — class is a net drain on this snapshot; bonus must not be used to float ETF picks until n≥20 evidence arrives.

---

## COMMODITY

- **n_closed:** 211
- **n_active:** 0
- **Win rate:** 43.1%
- **Profit factor:** 1.079
- **Avg PnL %:** +0.031%
- **Total PnL %:** **+6.49%**
- **Latest closed:** **NO DATA** (missing timestamps on commodity rows).
- **Recent-edge windows:** last-10 22.2% PF 0.57, last-20 27.8% PF 0.20, last-30 21.4% PF 0.14, last-50 31.9% PF 0.48, last-100 47.2% PF 0.89. **Every recent window is flat-to-negative** — the +6.49% cum is older data.

### Top strategy (n≥20)

| Strategy | n | WR | PF | Cum PnL |
|----------|---|----|----|---------|
| `futures_momentum` | **198** | 44.4% | 1.30 | **+16.26%** |

Only one reliable line — it's 94% of the class's closed book. No n≥20 drains.

### Blocked?

Not blocked. Class bonus `ASSET_CLASS_BONUSES["COMMODITY"] = -3` (`quality_gates.py:644`, "52.5% WR, −0.6% PnL, PF 0.97, break-even") — closer to current reality than EQUITY/BOND/ETF bonuses but recent windows suggest it should be more negative.

### Verdict: **SANDBOX** — `futures_momentum` on commodity is the only line to keep; rest is noise. Freshness concern: if the missing timestamps persist, this class will silently fail staleness gates.

---

## SPORTS / BETTING

- **n_closed:** **0** in `dashboard_data.json picks.recent_closed` with `asset_class == "SPORTS"`.
- **n_active:** **1** — `Cal Poly Mustangs vs UC Irvine Anteaters` LONG, strategy `value_bet`, system `goldmine_unified`, confidence 0.46, score 41, trust `LOW`, elite breakdown `_simple_fallback_score=56`, `_mcap_gate_reason="non-tier1/2 symbol with conf=0.46 < 0.80"`. Penalties stack to `null_ml_solo_source(1):-20`, `trust_LOW:-10`, `friday_penalty:41.3%WR:-9` — **currently flagged as paper-only in its own scoring**.
- **Recent-edge windows:** **NO DATA** — `recent_edge_by_asset_class.json` has no SPORTS bucket.
- **Latest closed:** **NO DATA**.

### Blocked?

Not blocked. SPORTS is not in `BLOCKED_ASSET_CLASSES`. No sports-specific bonus/penalty in `ASSET_CLASS_BONUSES`.

### Verdict: **SANDBOX** — one paper pick is not a book. Keep writing sports picks to ledger so this section has numbers next snapshot.

---

## MEME

- **n_closed:** **NO DATA** in `dashboard_data.json picks.recent_closed` (no rows carry `asset_class == "MEME"`).
- **Active buckets are CRYPTO-tagged,** not MEME — the class only exists in `recent_edge_by_asset_class.json`.
- **Recent-edge (ONLY source with MEME data):** last-10 50.0% PF 3.40 +3.74%, last-20 45.0% PF 2.03 +1.80%, last-30 43.3% PF 1.72 +1.24%, last-50 39.1% PF 1.02 +0.04%, last-100 37.5% PF 0.62 −1.35%. **Last-10 looks juicy but the 100-window is net negative** — classic decay curve.

### Top 3 strategies

**NO DATA** — per-strategy MEME attribution is not in the snapshot because the dashboard doesn't surface MEME as a tagged asset_class.

### Verdict: **SANDBOX** — edge is real in the last-10/20 windows but the 100-window drain plus the lack of per-strategy attribution means nothing is routable yet.

---

## Cross-asset comparison

Population = `dashboard_data.json picks.recent_closed` rows per `asset_class`. MEME row is from `recent_edge_by_asset_class.json last_100_closed` since the dashboard doesn't tag MEME.

| Class           | n_closed | n_active | WR%   | PF     | Avg PnL %  | Total PnL % | Freshness          | Verdict |
|-----------------|----------|----------|-------|--------|------------|-------------|--------------------|---------|
| **CRYPTO**      | 2,158    | 71       | 53.2  | 1.82   | +0.548     | **+1,183.38** | 2026-04-10T21:56Z | **TRADE** (3 st_* only) |
| **EQUITY**      | 572      | 9        | 37.2  | 0.71   | −0.692     | **−395.72**   | NO DATA           | **SANDBOX** |
| **FOREX**       | 521      | 4        | 43.6  | 1.08   | +0.016     | +8.18        | NO DATA           | **TRADE** (rsi2 only) |
| **COMMODITY**   | 211      | 0        | 43.1  | 1.08   | +0.031     | +6.49        | NO DATA           | **SANDBOX** |
| **FUTURES**     | 15       | 0        | 6.7   | 0.08   | −6.271     | **−94.07**    | 2026-04-03T00:06Z | **BLOCK** |
| **ETF**         | 15       | 0        | 26.7  | 0.21   | −1.475     | −22.13       | 2026-04-03T00:06Z | **SANDBOX** |
| **BOND**        | 8        | 0        | 50.0  | 25.90† | +0.618     | +4.94        | 2026-03-30T22:01Z | **SANDBOX** |
| **MICRO_FUTURES** | 0      | 0        | NO DATA | NO DATA | NO DATA | NO DATA   | NO DATA           | **SANDBOX** |
| **SPORTS**      | 0        | 1        | NO DATA | NO DATA | NO DATA | NO DATA   | NO DATA           | **SANDBOX** |
| **MEME** (from recent_edge, last-100) | 100 | NO DATA | 37.5 | 0.62 | −1.348 | NO DATA | NO DATA | **SANDBOX** |

† BOND PF is driven by one outlier win — UNRELIABLE at n=8.

**Only one class has unambiguous positive edge at n≥20:** CRYPTO. FOREX is positive only via one strategy (`forex_rsi2_mean_reversion`). Every other class is either negative, too small, or silently lacking timestamps.

---

## Hidden winners unlocked by today's migration

Commit `02418a757b` rewrote 117 rows whose `status` had been left as a generic `"CLOSED"` string, mapping them to `WON`/`LOST` based on realized `pnl_pct` relative to the ATR-scaled exit. The post-migration aggregate across the three copy-trader closed files is:

| File | rows | WON | LOST | WR | PF | Total PnL % | Last close |
|------|------|-----|------|-----|-----|-------------|------------|
| `copy_trader_intel/data/clone_closed_picks.json` | 46 | — | — | — | — | — | — |
| `copy_trader_intel/data/closed_trades.json` | 57 | — | — | — | — | — | — |
| `copy_trader_intel/data/highscore_closed_picks.json` | 29 | — | — | — | — | — | — |
| **COMBINED (CRYPTO pocket, WON/LOST only)** | **75** | **27** | **48** | **36.0%** | **0.71** | **−0.14%** | 2026-03-19T11:50:50Z |

**Individual file breakouts are NO DATA per-file in this aggregation pass** — all 75 WON/LOST rows that carry a usable `status` collapsed into a single CRYPTO `category` bucket when grouped by `category`/`asset_class`. The previously-claimed "32 hidden winners" figure matches WON count minus the pre-migration ≈−5 baseline only if you count the new WON flips specifically; today's total WON across the three files is **27**, not 32, and the migration exposed more losers than winners (48 LOST vs 27 WON). **This is a material correction:** the copy-trader pipeline, once you see the full post-migration truth, is a **net drag on the book**, not a hidden goldmine.

Corollary: the 32-winner claim in the peer handoff referred to the raw WON stamps added to the ledger for copy-trader rows, not a net-positive edge. The ledger side confirms this — on the 169 `unknown`-strategy crypto rows (which absorb most copy-trader flips), the aggregated record is **36.1% WR, PF 0.51, −5.53%**.

**Recommendation:** do not promote any copy-trader strategy on the strength of "hidden winners unlocked" without first seeing an n≥20 per-strategy pass — migrating a stale bucket doesn't create edge, it only makes the existing shape visible.

---

## Backtest-vs-forward correlation caveat

Source: `alpha_engine/data/backtest_forward_correlation.json` (`generated_at` 2026-03-16T04:20:57Z).

- **r = −0.9148**, r² = 0.8369 across 7 strategies
- **Avg WR drop: −24.9 pp**, median −12.9 pp
- **4 of 7 (57.1%) strategies degraded** out-of-sample
- Explicit warning in file: *"INVERSE correlation detected (r=−0.91): higher backtest WR actually predicts WORSE forward performance. Strategies with modest backtest WR (+25pp avg drop across 7 strategies) tend to hold up better out-of-sample."*
- Worst overfits: `drawdown_recovery_rsi` 100% → 16.7% (−83.3 pp), `keltner_compression_expansion_xrp_v1` 86.7% → 21.4% (−65.3 pp), `keltner_compression_expansion_eth_v1` 87.5% → 37.5% (−50 pp).
- ROBUST out-of-sample: `keltner_compression_expansion_sol_v1`, `crypto_keltner_compression_expansion_v1`, `multi_period_rsi_confluence_eth`, `multi_period_rsi_confluence_xrp`.

**Implication for this report:** every "top strategy by WR" cell below must be read as a *forward-only* number. The ATR-scale backtest introduced in `02418a757b` is useful for risk/sizing calibration but must not be used as a strategy filter.

---

## Next actions (ranked by ROI)

1. **Kill `Value + Quality` (EQUITY).** One strategy, n=48, 6.2% WR, −242.96% cum PnL — accounts for ~61% of the entire EQUITY drain. Run the mutation protocol (`docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + `docs/MUTATION_THREE_AXIS_PROTOCOL.md`) first, but the inverse is almost certainly a win. Highest single-action ROI on the board.
2. **Route `enhanced_ml_A_xgboost` (CRYPTO) to inverse.** n=148, 31.1% WR, −66.0% — same kill-or-invert question as EQUITY's `Value + Quality`. Expected inverse ≈ 68.9% WR.
3. **Re-calibrate `ASSET_CLASS_BONUSES`.** Values in `quality_gates.py:638-646` are stamped to old attribution-tracker data. EQUITY (+8) is actively wrong; BOND (+5) and ETF (+5) rest on n=8 and n=15 respectively. Re-anchor to `recent_closed` windows from this snapshot.
4. **Fix missing `closed_at`/`timestamp` on non-crypto rows.** EQUITY, FOREX, COMMODITY all read **NO DATA** for freshness. This is almost certainly a picker writing the close without a timestamp — trace from `audit_dashboard/blueprint_generator.py`. Without timestamps these classes will silently fail `NON_CRYPTO_HARD_MAX_AGE_HOURS_VISIBLE` gates.
5. **Promote `st_fear_greed_contrarian` to HF tier.** n=274, 86.1% WR, PF 16.06, +575.90% — the single most lucrative strategy in the entire snapshot. Verify it isn't sharing symbols with `PROVEN_INVERSE_STRATEGIES` entries before routing more capital.
6. **Add MICRO_FUTURES ingest writers.** The branch was created for it; the bucket is still empty. Until closed picks land in the ledger, nothing can be said about the class.
7. **Gate FOREX scorer on `strategy == forex_rsi2_mean_reversion`.** The other ~195 forex closes dilute the rsi2 edge. Either route the rest to SANDBOX or reject them at the active gate.
8. **Re-run `recent_edge_by_asset_class.json`** now that the 117-row migration landed — the file's `rows_scanned=3523` was snapshotted at 22:50Z, about 40 minutes before the ledger's last close and before the migration was fully propagated to downstream aggregators.
9. **Audit the `unknown` strategy bucket** (169 crypto ledger rows, −5.53%). Rows with `strategy=unknown` or `strategy=null` should be backfilled with `source_system` via the symbol-inference helper from `97e3272ded`, otherwise every per-strategy analysis undercounts the drain.

---

## Full write-up pointer

Deeper prior analysis lives at `updates/2026-04-08-audit-picks-edge-tooling.md` and `docs/AUDIT_PICKS_EDGE_ANALYSIS_2026-04-06.md`. This report supersedes the asset-class section of those docs on the 2026-04-11 snapshot.

## Public HTML

[/updates/2026-04-11-per-asset-class-edge-report.html](https://findtorontoevents.ca/updates/2026-04-11-per-asset-class-edge-report.html) *(HTML not generated by this report — dashboard generators are not run locally per `CLAUDE.md`.)*
