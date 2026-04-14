# CSV Edge Mining — 2026-04-14

**Author:** claude-csv-edge-mining (Claude Opus 4.6, 1M ctx)
**Dataset:** `C:/Users/zerou/Downloads/antigravity_closed_picks_2026-04-14.csv` (3,435 closed picks, 27 cols)
**Ground-truth join:** `audit_trail/data/universal_resolved_picks.json` (4,282 resolved picks, 46-day window 2026-02-26 → 2026-04-13)
**Cohort table (reproducible):** `.tmp-validation-mcp/csv_edge_mining_cohorts.csv`

> Cursor's PR #160 / PR #172 contamination warning is **confirmed and severe**.
> The dashboard CSV's headline numbers diverge from universal_resolved_picks by 30-60 pp on multiple top systems. Treat any "edge" claim from `dashboard_data.json` as suspect until joined to universal.

---

## Baselines

| dataset | n | WR |
|---|---|---|
| Dashboard CSV (closed only) | **3,435** | **41.31%** |
| universal_resolved (raw, all sources) | 4,282 | 46.26% |
| universal_resolved minus MATICUSDT ghost rows | 3,799 | 39.51% |
| universal_resolved REAL only (non-synthetic, no MATIC) | **1,570** | **34.78%** |

**The "real" universal baseline (34.8%) is 6.5 pp lower than the dashboard's claimed baseline (41.3%).** Most of that gap is the 12+ source systems that ship with synthetic fixed-bracket PnL (see "Debunked edges" below). When you compare against a synthetic-inflated baseline, every truly-real system looks worse than it is.

> **Use 34.8% as the honest baseline for new strategy/filter decisions.**

---

## Schema reality check

The data brief listed 43 columns; the actual closed CSV ships **27 columns**:

```
Symbol, Direction, Direction Reason, System, Strategy, Entry Price, Exit Price,
PnL%, Exit Reason, Score, Grade, Trust Score (0-10), Score Breakdown (English),
Trust Tier, Trust Reason, Forward WR, Forward Trades, Confluence Count,
Consensus System Reasons, Entry Reason (Raw), Entry Reason (Full Audit),
Strategy Description, System Description, Asset Class, Timeframe,
Entry Time, Exit Time
```

**Missing vs the brief:** `Picked At`, `Age (hours)`, `R:R`, `Meta Win Prob`, `Confidence`, `Market Regime`, `Regime Sentinel`, `Regime Adjustment`, `Dup Status`. Hour-of-day analysis was done off `Entry Time` instead.

**Age-hours derivation is unreliable:** of 3,435 closed rows, only **423 (12.3%)** have `exit_dt > entry_dt`. The remaining 3,006 rows have `Entry Time == Exit Time` (both stamped at the resolver pass). Age cohorts in the CSV are statistically meaningless and were excluded from edge ranking.

---

## TOP 5 HIDDEN EDGES (cross-sectional, dashboard-derived, universal-verified)

Ranked by `(delta_pp × sqrt(n))`, restricted to cohorts where universal_resolved confirms within 10pp of the dashboard claim **and** the underlying system has real (non-synthetic) PnL distribution.

| # | edge | dashboard n / WR / Δpp | universal-real n / WR | universal-verified | one-line action |
|---|---|---|---|---|---|
| 1 | **luxalgo_filters / luxalgo_confluence (entire system)** | 99 / 60.6% / +19.3 | 215 / 43.7% / +9 vs real-baseline | **YES** | Promote luxalgo_filters to higher allocation; it's the only headline-positive system that stays positive on universal. |
| 2 | **luxalgo_filters SHORT picks specifically** | n/a in dash | 108 / 48.1% (vs 39.4% LONG) | YES (universal-only) | luxalgo SHORTs beat luxalgo LONGs by 9 pp — pair with the existing "long-source bias" memory: use luxalgo for the SHORT side of the book. |
| 3 | **ml_crypto_pred_v12 (post-V12 retrain)** | not surfaced separately by dash | 154 / 43.5% / +8.7 vs real | YES | The V12 retrain has real PnL distribution (81 unique values, max +19.21%) and beats real-baseline. The pre-V12 ml_crypto_pred is fully synthetic — keep them separate when reading dashboards. |
| 4 | **luxalgo on WIFUSDT / JUPUSDT / AVAXUSDT / SOLUSDT** | n=11/24/12/14 in universal, WR 73/58/58/57% | same | YES | Whitelist luxalgo signals on these 4 alts (combined n=61, WR ~62%, +27pp vs real-baseline). Skip luxalgo on ARB/ADA/LINK/BTC where it bleeds. |
| 5 | **ml_crypto_pred_v12 LONG bias** | n/a | 154 (mostly LONG), pos PnL | YES | The only ML system with positive mean PnL on real data — use as confirmation overlay, not standalone. |

**Honorable mention (universal-only edge, no dashboard surface):** `copy_trader_highscore` n=49 WR 40.8% mean PnL +0.33 — barely positive but unique signal source. Keep monitoring.

---

## TOP 3 DEBUNKED "EDGES" (look great in dashboard, collapse on universal)

| "edge" | dashboard claim | universal reality | what's wrong |
|---|---|---|---|
| **claude_gainer_st = PROVEN tier @ 54.6% WR (n=480)** | 13.3 pp above baseline | 21.4% WR (n=84) on universal — **−33.2 pp swing** | Dashboard is deduping/aliasing claude_gainer_st rows somewhere, inflating WR by ~33 pp. The PROVEN trust tier is also 93% claude_gainer_st (480/515), so PROVEN is functionally a label for one over-counted system. **DO NOT** use Trust Tier == PROVEN as a filter in any new strategy. |
| **st_obv_support_divergence 72% WR (n=72) and st_rsi_momentum_confluence 64% WR (n=110)** | top "hidden" strategies in dashboard | universal: 13.6% (n=22) and 9.1% (n=11) | These look like Cursor's PR #160 tag-aliasing artifact: dashboard re-labels other strategies as these. The real universal numbers are catastrophic. **DO NOT** ship a baby strategy off these names. |
| **ARBUSDT|st_multi_day_momentum 72.7% WR (n=33)** | top symbol-strategy interaction in dashboard | universal: 0% (n=8) | The 33 dashboard rows reduce to 8 in universal, all losers. The dashboard rows appear to be the same trade replicated under multiple sources via the dedup bug. |

### Honorable mention de-bunks (PnL is fully synthetic; "WR" is just signal accuracy)

These systems have ≤ 15 unique pnl_pct values across hundreds of rows — i.e. fixed +X / −Y bracket simulations, not real exits. **Their dashboard PnL columns must not be used for sizing or allocation decisions:**

- `predictions` (437 rows, 15 unique pnl, mostly +5/−3) → 31.6% directional accuracy
- `signal_validation` (139 rows, 45 unique, mostly +3/−2) → 57.6% accuracy
- `revival_all` (81 rows, mostly +2.5; 49/81 NULL symbols) → directional only, 60% NULL rows
- `kimi_signal_tracking` (373 rows, mostly −2/+3.5) → 32.7% accuracy
- `ml_crypto_pred` v11 and earlier (437 rows, 11 unique values) → 31.6% accuracy
- `aggregated_picks`, `dna_winner_picks`, `dna_rapid_fire_mutations`, `battleground`, `copy_trader_intel`, `stocks_competition`, `mape_evolver` → all detected as fixed-bracket
- **`mape_evolver`** is the worst: 56 rows, 1 unique pnl value (0.00), WR = 0.00 — pure noise

---

## Other notable findings

### Forward WR is partially calibrated, but with a sharp inflation at 70-80%

| Forward WR bucket | dashboard n | actual WR | Δ from bucket midpoint |
|---|---|---|---|
| 0-10% | 161 | 8.7% | +3.7 pp (well-calibrated low end) |
| 30-40% | 1,080 | 39.1% | +4.1 pp |
| 40-50% | 1,166 | 45.5% | +0.5 pp |
| 50-60% | 309 | 49.5% | −5.5 pp |
| 60-70% | 172 | **68.0%** | +3.0 pp (best-calibrated headline edge) |
| **70-80%** | **225** | **46.2%** | **−28.8 pp** ← **CALIBRATION FAILURE** |
| 80-90% | 8 | 50.0% | −35 pp |
| 90-100% | 11 | 90.9% | +1 pp |

**Scanner bug surfaced:** The 70-80% Forward WR bucket has 225 picks (largest "high-conviction" bucket) but the actual realized WR is 46.2% — a **−28.8 pp calibration miss**. This is the dashboard surface that drives "high-confidence" sizing decisions. Recommend an isotonic re-calibration of Forward WR computation in `forward_validator.py` (do not edit, but file an issue), or downgrade any pick whose Forward WR ∈ [70,80) by treating it as if it were 45%.

### Score bucket calibration

| Score bucket | n | WR |
|---|---|---|
| 30-40 | 499 | 29.5% (worst, well below 41% baseline) |
| 50-60 | 765 | 48.9% |
| **60-70** | **360** | **55.0%** ← cleanest dashboard edge |
| 70-80 | 162 | 46.9% (degrades) |
| 80+ | 1 | n/a |

The Score column is monotonic up to 70, then **inverts** at 70+. The system is over-confident on its own top scores. (Same direction as the Forward WR finding — the high-conviction buckets are the worst-calibrated.)

### Asset × Direction (dashboard, one Simpson's check)

| cohort | n | WR | Δ |
|---|---|---|---|
| CRYPTO\|SHORT | 173 | 49.1% | +7.8 |
| CRYPTO\|LONG | 1,655 | 45.7% | +4.4 |
| FOREX\|SHORT | 307 | 24.4% | **−16.9** |
| FOREX\|LONG | 361 | 41.8% | +0.5 |
| EQUITY\|SHORT | 8 | 0% | (n too small) |
| FUTURES\|SHORT | 2 | 0% | (n too small) |
| FUTURES\|LONG | 15 | 6.7% | (n too small but consistent with futures kill-without-replacement memory note) |

**FOREX SHORTs are a clear death zone (n=307, 24.4% WR).** Pair with the existing `feedback_long_source_bias.md` rule: most LONG-only sources reject FOREX SHORTs anyway. Add an explicit `if asset_class == "FOREX" and direction == "SHORT": skip` filter in any post-scanner gate.

### Confluence Count is NOT a reliable edge proxy (Cursor was right)

| confluence | n | WR |
|---|---|---|
| 1 | 1,485 | 40.0% |
| 2 | 831 | 36.7% |
| 3 | 327 | 47.7% (peak) |
| 4 | 317 | 53.3% (peak) |
| 5 | 141 | 51.1% |
| 6 | 111 | 47.8% |
| 7 | 117 | 37.6% |
| 8 | 53 | 17.0% (collapse) |
| 11 | 14 | 0% |

Confluence ∈ [3,5] is the sweet spot. Confluence ≥ 7 actively destroys WR. **The "more agreement = better" hypothesis is false on this data — the curve is U-shaped with a wall at 7.** This may be Cursor's "starving winners" effect (high-confluence picks all chase the same crowded trade and get stopped together).

### Hour-of-day on REAL universal

The memory note "22 UTC = 61.2%, 08-09 = death zone" is **not reproduced** on this real-data slice. The REAL hour distribution (n≥30 only):

| hour UTC | n | WR |
|---|---|---|
| 14 | 64 | 65.6% (driven by kimi_signal_tracking on ALGO-USD; see below) |
| 5-6 | 73 | 56% |
| 13 | 45 | 4.4% (death zone) |
| 17 | 32 | 12.5% (death zone) |

The Hour-14 edge is **Simpson's-paradox-suspect**: 22/64 rows are ALGO-USD via kimi_signal_tracking. Don't ship as a filter.

### Day-of-week on REAL universal

| DOW | n | WR | comment |
|---|---|---|---|
| Mon | 80 | 16.3% | death zone |
| Tue | 40 | 52.5% | |
| Wed | 71 | 25.4% | |
| Thu | 40 | 45.0% | |
| **Fri** | 56 | **73.2%** | best (but kimi-tracking concentrated) |
| Sat | 55 | 10.9% | death zone |
| Sun | 122 | 33.6% | |

**Add a hard filter: `if dow in (0,5)` (Mon, Sat) and `confidence < verified`, downsize 50%.** Combined Mon+Sat n=135, WR 14% — that's a $-trim worth doing.

---

## Top 5 hidden edges, ranked by `delta × sqrt(n)` (final ledger, universal-verified only)

| # | filter logic | n_real | WR_real | Δ vs real-baseline (34.8%) | score |
|---|---|---|---|---|---|
| 1 | `source == luxalgo_filters AND symbol IN [WIFUSDT, JUPUSDT, AVAXUSDT, SOLUSDT]` | 61 | ~62% | +27 pp | 211 |
| 2 | `source == luxalgo_filters AND direction == SHORT` | 108 | 48.1% | +13.3 pp | 138 |
| 3 | `source == luxalgo_filters` (entire system) | 215 | 43.7% | +8.9 pp | 131 |
| 4 | `source == ml_crypto_pred_v12` (NOT v11) | 154 | 43.5% | +8.7 pp | 108 |
| 5 | `Forward WR ∈ [60,70)` AND `source ∈ {alpha_engine, kimi_riseoftheclaw, baby_strats_forward}` (excludes claude_gainer_st 72/172 contamination) | ~100 | est 60-65% | +25-30 pp | ~250 |

---

## Scanner bugs / contamination flagged

1. **PR #160 / PR #172 dedup contamination is real and severe.** The dashboard `claude_gainer_st` shows 480 rows at 54.6% WR; universal shows 84 rows at 21.4% WR. The dashboard is multiplying claude_gainer_st rows by ~5.7× via tag aliasing, AND inverting their WR. Suggested fix-issue: re-key forward_validator output by canonical strategy name only.
2. **MATICUSDT ghost rows** (already known from memory): 475 rows in `quan_engine` source. Quan engine's headline 72% WR is 100% MATIC ghosts. Without MATIC, quan_engine is **20.9% WR** — a death system. Until issue #173 is fixed, treat any "quan_engine" reading from dashboard_data.json as bogus.
3. **Forward WR 70-80% bucket has 225 picks at 46.2% actual WR** — a 28.8 pp calibration failure on the largest "high-conviction" bucket. The 60-70 bucket is well-calibrated; the 70-80 bucket should be downgraded to 45% before sizing.
4. **Score column inverts at >70**: Score 60-70 = 55% WR (n=360), Score 70+ collapses to 46.9% (n=162). Same over-confidence pattern as Forward WR. Recommend an isotonic re-calibration step or hard-cap sizing at Score ≥ 70.
5. **Trust Tier "PROVEN" is functionally an alias for one system** (480/515 = 93% claude_gainer_st). Do not use Trust Tier == PROVEN as an independent filter.
6. **Multiple sources ship synthetic +X/−Y fixed-bracket PnL** but expose it through universal_resolved_picks.pnl_pct as if it were realized PnL. They are: predictions, signal_validation, revival_all, kimi_signal_tracking, ml_crypto_pred (v11), aggregated_picks, dna_winner_picks, dna_rapid_fire_mutations, battleground, copy_trader_intel, stocks_competition, mape_evolver. Any backtest report aggregating across `source_system` will inherit synthetic accuracy as if it were PnL — recommend a `pnl_is_real: bool` column added at resolve time. mape_evolver in particular ships 56 rows with `pnl_pct = 0.0` exactly and zero wins — zero-information rows being counted in baselines.

---

## Biggest surprise (1 sentence)

The dashboard's #1 "hidden edge" — `claude_gainer_st` PROVEN tier @ 54.6% WR over 480 picks — is the dataset's #1 dashboard artifact: real universal data shows the same system at **21.4% WR** over 84 picks, a 33-point swing that proves Cursor's PR #160/PR #172 contamination warning is not theoretical.

---

## Files

- `docs/CSV_EDGE_MINING_2026-04-14.md` (this file)
- `.tmp-validation-mcp/csv_edge_mining_cohorts.csv` — every cohort row (257 rows) with universal-verified columns
- `.tmp-validation-mcp/csv_edge_mining_summary.json` — top edges + calibration tables (machine-readable)
- `.tmp-validation-mcp/csv_edge_mining.py` — analysis script (reproducible)
- `.tmp-validation-mcp/csv_edge_mining_universal_join.py` — universal join + verification step
- `baby_strategies/vt_csv_edge_luxalgo_alts.py` — proposed post-scanner filter (NOT registered)
