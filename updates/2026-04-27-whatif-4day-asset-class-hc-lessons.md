# What-If: 4-Day Asset-Class Profitability + HC-Filter Lessons — 2026-04-27

> **Window:** 2026-04-24T00:00Z → 2026-04-28T00:00Z (4 calendar days, UTC).
> **Source:** `audit_dashboard/data/dashboard_data.json` &rarr; `picks.recent_closed`.
> **Sample:** 865 rows in window (24 skipped: missing/unparseable `closed_at`).
> Per-trade pnl_pct capped at &plusmn;500% before aggregation.

## TL;DR

If we'd traded every pick generated in the last 4 days, we would have been **marginally profitable**: **n=865 WR=40.8% PF=1.12 sumPnL=+63.0%** (avg +0.073% per trade, median &minus;0.20% — i.e., the average is rescued by a fat right tail). Three of four days were green; **2026-04-27 alone bled &minus;107.2% PnL on 216 picks** and dragged the window's PF from ~1.5 to ~1.1. **CRYPTO carries the book** (n=789, +61.6% PnL); the small non-crypto cohorts (FOREX/EQUITY/COMMODITY/ETF) are mostly noise. **The current HC filter passed only 12/865 (1.4%)** — too small to call actionable, but those 12 cleared **WR 83.3% / PF 6.45 / +34.4% PnL** — directionally consistent with the prior 2026-04-23 65.3% counterfactual. Two source-systems carried the window: **kimi_riseoftheclaw** (n=34, +77.3%) and **luxalgo_filters** (n=78, +28.7%); both are HC-filter rejected because their stamped fwd_wr is below 70%.

## 4-Day Overall

| metric | value |
| --- | --- |
| n_closed | 865 |
| wins / losses / flat | 351 / 509 / 5 |
| WR (decided) | 40.8% |
| PF | 1.12 |
| sum_pnl_pct (capped) | +63.03% |
| avg / median per trade | +0.073% / &minus;0.196% |
| best / worst single | +12.96% / &minus;12.29% |

**Per-day rollup (all-class):**

| day (UTC) | n | WR | PF | sum_pnl |
| --- | --- | --- | --- | --- |
| 2026-04-24 | 101 | 48.5% | 1.55 | +46.81% |
| 2026-04-25 | 267 | 41.4% | 1.46 | +61.41% |
| 2026-04-26 | 281 | 42.1% | 1.69 | +61.98% |
| **2026-04-27** | **216** | **34.9%** | **0.50** | **&minus;107.17%** |

## Per-Asset-Class Table

| asset_class | n | WR | PF | sum_pnl | avg | best | worst | W/L/F |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| CRYPTO | 789 | 40.1% | 1.13 | +61.64% | +0.078% | +11.59% | &minus;12.29% | 316 / 472 / 1 |
| COMMODITY | 37 | 48.6% | 0.01 | &minus;6.52% | &minus;0.176% | +0.01% | &minus;3.33% | 17 / 18 / 2 |
| EQUITY | 23 | 43.5% | 1.01 | +0.22% | +0.010% | +12.96% | &minus;4.49% | 10 / 13 / 0 |
| FOREX | 11 | 44.4% | 4.89 | +1.93% | +0.175% | +0.75% | &minus;0.49% | 4 / 5 / 2 |
| ETF | 5 | 80.0% | 354.5 | +5.76% | +1.152% | +2.96% | &minus;0.02% | 4 / 1 / 0 |
| FUTURES | 0 | — | — | — | — | — | — | — |
| BOND | 0 | — | — | — | — | — | — | — |

> **Caveats:** EQUITY/FOREX/ETF/COMMODITY are all **n &lt; 40 in window — small-sample, exploratory only**. FUTURES and BOND produced **zero** closed-with-pnl rows in the 4-day window. **The COMMODITY PF=0.01 anomaly** is real: 17 outcome=WIN rows sum to only +0.05% gross profit (TP-trim micro-wins) while 18 losses sum to &minus;6.57% — the outcome enum disagrees with realized PnL.

## Top Producers in Window — asset_class &times; source_system

| asset_class | source_system | n | WR | PF | sum_pnl |
| --- | --- | ---: | ---: | ---: | ---: |
| CRYPTO | alpha_engine | 396 | 35.4% | 1.09 | +13.35% |
| CRYPTO | rapid_fire | 81 | 38.3% | 0.63 | **&minus;43.06%** |
| CRYPTO | baby_strats_forward | 79 | 52.6% | 1.32 | +5.98% |
| CRYPTO | luxalgo_filters | 78 | 51.3% | 1.53 | **+28.68%** |
| COMMODITY | multi_asset_copytrader | 37 | 48.6% | 0.01 | &minus;6.52% |
| CRYPTO | dna_winner_picks | 27 | 44.4% | 1.46 | +9.01% |
| CRYPTO | quan_engine | 20 | **0.0%** | 0.00 | **&minus;20.00%** |
| CRYPTO | kimi_riseoftheclaw | 14 | 78.6% | 4.87 | **+40.88%** |
| EQUITY | kimi_riseoftheclaw | 13 | 69.2% | 3.77 | **+30.37%** |
| CRYPTO | mercury2 | 16 | 37.5% | 0.85 | &minus;2.17% |
| CRYPTO | super_signals | 17 | 35.3% | 0.97 | &minus;0.64% |
| CRYPTO | signal_validation | 14 | 57.1% | 2.05 | +9.83% |

## Top Producers in Window — asset_class &times; strategy (n &ge; 10)

**Biggest winners:**

| asset_class | strategy | n | WR | PF | sum_pnl |
| --- | --- | ---: | ---: | ---: | ---: |
| CRYPTO | luxalgo_confluence | 78 | 51.3% | 1.53 | +28.68% |
| CRYPTO | claude_ml_moderate_mut | 20 | 55.0% | 1.92 | +12.51% |
| CRYPTO | MeanReversionBB | 11 | 63.6% | 2.63 | +11.12% |
| CRYPTO | atr_percentile_gate | 22 | 95.5% | 13.51 | +9.27% |

**Biggest bleeders:**

| asset_class | strategy | n | WR | PF | sum_pnl |
| --- | --- | ---: | ---: | ---: | ---: |
| CRYPTO | macd_rsi_confluence | 82 | 35.4% | 0.73 | **&minus;30.48%** |
| CRYPTO | rsi_bounce | 22 | 36.4% | 0.27 | **&minus;30.33%** |
| CRYPTO | quan_engine | 314 | 30.3% | 0.66 | **&minus;24.02%** |
| CRYPTO | unknown | 29 | 17.2% | 0.77 | &minus;6.10% |

**The 2026-04-27 wipeout** was concentrated in `rapid_fire` (n=81 in window: 65 `macd_rsi_confluence` + 16 `rsi_bounce` — the two top bleeders) and `quan_engine` (n=20, all 0% WR — 15 of them ONDOUSDT alone, the same single-symbol fixed-target pattern flagged in `project_quan_engine_matic_positive_artifact.md`).

## HC-Filter Performance Check (4-day window)

Heuristic for "HC pass" mirrors `evaluateHcGates1to9` in `audit_dashboard/hc_filter.js`: `score &ge; scoreFloor[asset_class]`, `trust_tier &notin; {SANDBOX, UNPROVEN, PROBATION, DEMOTED}`, `elite_grade &notin; {D, F}`, `strat_fwd_wr &ge; 0.70` (0.65 for FOREX with fwd_n&lt;20), `strat_fwd_trades &ge; 5` (2 for COMMODITY/FUTURES/BOND/ETF). Independent-consensus and corr-pair gates are skipped (closed-pick rows don't carry full source_systems context).

| cohort | n | WR | PF | sum_pnl | avg |
| --- | ---: | ---: | ---: | ---: | ---: |
| HC PASS | 12 | **83.3%** | **6.45** | **+34.41%** | **+2.867%** |
| HC FAIL | 853 | 40.2% | 1.06 | +28.62% | +0.034% |

**Per asset class:**

| asset_class | HC PASS (n / WR / PF / pnl) | HC FAIL (n / WR / PF / pnl) |
| --- | --- | --- |
| CRYPTO | **8 / 87.5% / 8.64 / +28.33%** | 781 / 39.6% / 1.07 / +33.31% |
| COMMODITY | 0 / — | 37 / 48.6% / 0.01 / &minus;6.52% |
| EQUITY | 2 / 50.0% / 1.43 / +1.12% | 21 / 42.9% / 0.98 / &minus;0.90% |
| FOREX | 0 / — | 11 / 44.4% / 4.89 / +1.93% |
| ETF | 2 / 100% / inf / +4.96% | 3 / 66.7% / 50.3 / +0.80% |

**Reading:**
- HC PASS cohort directionally validates the filter (PF 6.45 vs 1.06) — but **n=12 is small-sample, not actionable on its own**; treat as another data point on top of the 2026-04-23 n=75 / 65.3% counterfactual.
- HC PASS rate of **1.4%** in window is even more restrictive than the 2.1% baseline measured 2026-04-23. The 70% fwd_wr floor (raised by PR #368) is doing the bulk of the gating; combined with the elite_grade D/F hard-block in `quality_gates.py:3648`, very little can pass.
- **CRYPTO HC PASS n=8** carried +28.3% PnL with one in-window peak above the median window WR by ~47pp — preliminary signal the filter is selecting the right CRYPTO cohort.
- **COMMODITY/FOREX both got 0 HC-pass rows** despite producing 48 in-window picks. The current configuration is effectively "non-crypto = off."

**HC PASS vs FAIL by source-system (n &ge; 20 total):**

| source_system | HC PASS | HC FAIL |
| --- | --- | --- |
| alpha_engine | n=2 100% +6.0% | n=398 35% PF 1.02 +3.5% |
| rapid_fire | n=0 | **n=81 38% PF 0.63 &minus;43.1%** |
| baby_strats_forward | n=0 | n=79 53% PF 1.32 +6.0% |
| luxalgo_filters | n=0 | **n=78 51% PF 1.53 +28.7%** |
| multi_asset_copytrader | n=0 | n=42 45% PF 0.01 &minus;6.5% |
| kimi_riseoftheclaw | n=4 75% +6.1% | **n=30 73% PF 4.66 +71.2%** |
| dna_winner_picks | n=0 | n=27 44% PF 1.46 +9.0% |
| quan_engine | n=0 | n=20 0% &minus;20.0% |

The HC filter correctly excludes `rapid_fire` and `quan_engine` (the two biggest bleeders). It also excludes `luxalgo_filters` (+28.7%) and **most of `kimi_riseoftheclaw` (+71.2% on the rejected n=30 alone — biggest single source contribution in window)**. The rejection reasons:
- `luxalgo_filters`: stamped `strat_fwd_wr=44%` uniformly with `strat_fwd_trades=992` &mdash; misses the 70% floor, even though realized 4-day WR was 51%.
- `kimi_riseoftheclaw`: `trust_tier=UNTRUSTED` for 34/34 rows + score &lt; 55 floor for many CRYPTO rows. The `UNTRUSTED` tier is **not** in the blacklist, so trust isn't the gate; the score floor is.

## Lessons Learned

1. **The HC filter's directional edge looks intact in window** (n=12 PASS @ WR 83% / PF 6.5) but is operating in a near-zero-pass regime (1.4% pass rate). The risk is no longer "HC pass picks lose money"; it's "almost nothing passes, so HC isn't surfacing the actually-profitable cohorts."
2. **Two of the top four producers in window (luxalgo_filters, kimi_riseoftheclaw) are HC-rejected on stamped historical metrics that are pessimistic vs realized 4-day performance.** The filter is leaving money on the table, not just being conservative.
3. **`rapid_fire` should be hard-blocked at the source level for CRYPTO**, not just down-weighted via score floor. n=81, &minus;43% PnL, PF 0.63 in 4 days. It is the single biggest contributor to the 2026-04-27 disaster.
4. **`quan_engine` reproduces the MATIC-style ghost-row pattern** — 15/20 of its in-window picks are ONDOUSDT, all 0% WR, all losses. Twin to the artifact already documented in `project_quan_engine_matic_positive_artifact.md`. Symbol-concentration on a single 0%-WR ticker should hard-reject.
5. **COMMODITY closed picks have a TP-vs-realized-PnL mismatch** — `outcome=WIN` with realized pnl_pct &asymp; 0.003% per win means TP triggers on micro-moves while SL takes whole percent losses. The class is technically 49% WR but PF 0.01. Either fix the resolver, or stop reporting commodity WR.
6. **Per-day variance dwarfs per-class signal at this sample size.** 04-27 alone moved the window from solidly green to barely-green. Asset-class breakdowns under n=40 in 4 days are noise, not edge.

## Suggested HC-Filter Tweaks

Each tweak is a *suggestion* for a separate code PR after review. Tied to in-window numbers; cite-only.

| # | tweak | file:line | rationale (4-day data) | expected impact |
| --- | --- | --- | --- | --- |
| 1 | **Hard-block `rapid_fire` for CRYPTO at active gate** (add to `BLOCKED_ASSET_SOURCE_PAIRS` or `BLOCKED_SOURCE_SYSTEMS`) | `audit_trail/quality_gates.py:4028` | n=81 / 38.3% WR / PF 0.63 / **&minus;43.1% PnL** in window — the single biggest bleeder. Both top-2 strategies in the bleeders table (`macd_rsi_confluence` and `rsi_bounce`) are rapid_fire. | Removes the largest single contribution to 2026-04-27's &minus;107% day; recovers ~+43% on a 4-day window with ~9% pass-rate cost |
| 2 | **Drop the score &ge; 55 CRYPTO floor for `kimi_riseoftheclaw`** (add to `_NC_SCORE_EXEMPT_SOURCES` &mdash; or a new crypto-side exemption) | `audit_trail/quality_gates.py:3932` | Rejected n=30 of kimi rows would have netted **+71.2% PnL at 73% WR / PF 4.66** in window. Source uses its own scoring pipeline (sc=40-55) that doesn't roll up the same way as alpha_engine. Mirror of the multi_asset_copytrader exemption already in `_NC_SCORE_EXEMPT_SOURCES`. | Adds ~30 picks/4d at high realized PF; sample-size note: should re-validate on 14d before promotion |
| 3 | **Symbol-concentration kill-switch for `quan_engine`**: if &gt;60% of in-window picks for a source are a single symbol AND that symbol has &lt;25% WR on n&ge;10, hard-reject the source for that symbol | `audit_trail/quality_gates.py` near line 3989 (`sym_track_wr` block) | quan_engine in window: 15/20 = 75% ONDOUSDT, all 0% WR. Twin to the documented MATIC ghost (`feedback/project_quan_engine_matic_positive_artifact.md`). | Removes ~&minus;20% PnL contribution; generic to future single-symbol grinder bugs |
| 4 | **Lower `forwardWRMinPct` floor from 70 &rarr; 60 specifically when `strat_fwd_trades &ge; 500`** (high-evidence cohorts shouldn't need a 70%+ ceiling) | `config/hc_gate_params.json:11` and `audit_dashboard/hc_filter.js:339-346` | `luxalgo_filters` is rejected solely on stamped fwd_wr=44% with fwd_n=992 — but its realized 4-day WR is 51% and it printed +28.7% PnL. The 70% floor was calibrated for low-evidence cohorts where overfit-fwd_wr could mislead. With n=992 there's no overfit room. | Adds luxalgo's +28.7% / 4d and likely a handful of similar high-evidence sources to the HC pool; keep score &amp; trust gates intact so this stays restrictive |

> **Caveat on all four tweaks:** these are 4-day-window observations on a 865-row sample. None of them clear the n &ge; 100 / 14-day bar that should gate any code change. Treat as "next-PR investigation list", not "ready-to-merge."

## Methodology

- **Source:** `audit_dashboard/data/dashboard_data.json` &rarr; `picks.recent_closed[]`. Pulled fresh from `origin/main` at run time.
- **Window filter:** `closed_at` &isin; `[2026-04-24T00:00Z, 2026-04-28T00:00Z)`. Tolerant parser handles `Z`, `+00:00`, `EST`/`UTC` suffixes, and naive timestamps (assumed UTC). 24 rows skipped due to missing/unparseable `closed_at`.
- **Outcome:** `outcome` field first (`WIN/LOSS/FLAT`), `status` second, `pnl_pct &gt; 0.05%` &rarr; WIN / `&lt; &minus;0.05%` &rarr; LOSS as fallback.
- **PnL cap:** &plusmn;500% per trade before sum/PF (defangs outliers).
- **PF:** `sum(pnl_pct &gt; 0) / sum(|pnl_pct &lt; 0|)`. `inf` printed when no losses; ratio carried but not interpreted as edge below n=20.
- **MEME &rarr; CRYPTO** for asset-class roll-up (consistent with prior what-if entries).
- **HC heuristic:** see *HC-Filter Performance Check* section. Independent-consensus + corr-pair gates skipped — closed-pick rows lack the inputs.

## Caveats

1. **Non-crypto cohorts are all small-sample.** EQUITY (n=23), FOREX (n=11), ETF (n=5), COMMODITY (n=37). Treat their tables as exploratory; don't quote class WRs as headlines.
2. **No FUTURES or BOND closed-with-pnl rows in window.** Per the 2026-04-23 synthesis, this is a long-standing pipeline issue, not a 4-day artifact.
3. **24 rows** dropped on bad `closed_at`. Spot-checked: not asset-class-correlated, no policy implication.
4. **HC heuristic is incomplete.** It does not enforce independent-consensus (gate 8) or correlation-pair registry (gate 9) — both raise the bar further. So the **real** HC PASS cohort would be at most equal to, and likely smaller than, n=12 above.
5. **Per-trade pnl cap of &plusmn;500%** was not actually triggered (best +12.96%, worst &minus;12.29% in window) — kept for parity with prior reports.
6. **PnL excludes fees, slippage, funding** — realized returns would be incrementally worse.
7. **Tweaks #1 and #2 are partially redundant** with the score floor exemption story (`_SCORE_FLOOR_EXEMPT_SOURCES`); they're listed separately because the active-gate hard-block for `rapid_fire` is the higher-leverage move; the kimi exemption is the lower-leverage but easier-to-revert one.

---

*Generated 2026-04-27 from a 4-day window on `dashboard_data.json` (865 closed picks). Twin doc to `updates/2026-04-23-whatif-trading-analysis-final.md` and `updates/2026-04-23-whatif-asset-class-hc-filter-synthesis.md`.*
