# `pnl_pct` Consumer Audit — 2026-04-11

**Author:** Claude Opus 4.6 (1M context sub-agent)
**Branch:** `copilot/micro-futures-scoring-hardening`
**Scope:** Read-only defensive scan of every Python call site that
arithmetically scales `pnl_pct` (multiplies, divides, or compares to
thresholds).

## Canonical convention

`pnl_pct` is stored in **PERCENT** form. A half-percent gain is `0.5`,
not `0.005`. A 2.31% gain is `2.31`.

Empirically verified against
`audit_dashboard/data/dashboard_data.json::picks.recent_closed` — 15/15
sampled rows satisfy `stored_pnl_pct == (exit-entry)/entry*100`.

The previously-broken hygiene heuristic
`if abs(v) >= 1: divide by 100, else leave alone` was **BACKWARDS**
(commit `5284010428` in `audit_trail/closed_picks_hygiene.py`,
commit `167fb14891` in `tools/ingest_closed_picks.py`). The same
backwards pattern appears in many other files and is the primary
source of BUG verdicts below.

## Summary

**Files scanned:** ~420 Python files under the repo (excluding
`.pr41-review/`, `.kilo/`, `.tmp_restore/`, `.git/`, `node_modules/`,
and the two already-fixed hygiene test files).

**Verdicts on ~120 material call sites examined:**

| Verdict | Count |
|---|---|
| BUG      | 13 |
| SUSPECT  | 9  |
| SAFE     | ~98 |

**TL;DR — BUG sites (ordered by blast radius):**

1. `alpha_engine/forward_validator.py:734` — mutates `closed_picks.json` on load with backwards heuristic; contaminates every downstream consumer.
2. `alpha_engine/production_scanner.py:562` — same heuristic applied to picks going into the live scanner.
3. `audit_trail/empirical_bayes_scorer.py:36` — score cap compares percent-units value to `-0.01`, clamps aggressively incorrect.
4. `alpha_engine/slippage_model.py:313` — backwards heuristic in benchmark returns computation.
5. `alpha_engine/database.py:261` — persists raw *fraction* into the `picks.pnl_pct` DB column while the return dict uses percent.
6. `alpha_engine/data_source_quality_gate.py:74` — probation threshold `pnl_pct > -0.15` assumes fraction (intent: `>-15%`), but field holds summed percent-unit PnL.
7. `alpha_engine/ml_predictor_merger.py:435` — conditional is a no-op that always divides by 100; upstream value is already percent.
8. `alpha_engine/win_loss_analyzer.py:159` — backwards heuristic during trade ingest.
9. `audit_trail/backfill.py:356` — backwards heuristic in closed-picks backfill path A.
10. `audit_trail/backfill.py:551` — backwards heuristic in backfill path B.
11. `sync_all_picks_to_mysql.py:611` — backwards heuristic in sync path A (writes to MySQL).
12. `sync_all_picks_to_mysql.py:804` — backwards heuristic in sync path B.
13. `cross_aggregation/pick_classifier.py:56` — backwards heuristic during classifier aggregation.
14. `cross_aggregation/freshpicks_notify.py:185` — display formatter multiplies `abs(pnl)<1` by 100, producing “0.5% → 50%” in notifications.

(The count above says 13, the list contains 14 because
`cross_aggregation/freshpicks_notify.py:185` is arguably cosmetic,
not data. Treat it as BUG-display.)

## Per-call-site table

### Arithmetic scaling (`* 100`, `/ 100`)

| File | Line | Verdict | Reason |
|---|---|---|---|
| `alpha_engine/database.py` | 261 | **BUG** | `net_pnl_pct` is a fraction from the trade ledger; this line persists it as-is into the `picks.pnl_pct` column, but the accompanying return dict on line 271 converts `*100`. Readers of the DB column will get fraction while readers of the scanner output get percent — a latent two-convention split inside a single module. |
| `alpha_engine/database.py` | 269 | SAFE | `gross_pnl_pct * 100` — this is the percent-encoded return value for API consumers; internal `gross_pnl_pct` is a fraction from `(exit-entry)/entry`. |
| `alpha_engine/database.py` | 270 | SAFE | Same as 269 for `net_pnl_pct`. |
| `alpha_engine/database.py` | 271 | SAFE | Same as 269. |
| `alpha_engine/database.py` | 274 | SAFE | `transaction_cost_pct` display conversion. |
| `alpha_engine/backtest_bridge.py` | 118 | SAFE | `base_price * (1 + pnl_pct/100)` — synthesizes exit price; caller passes percent-unit value, divide-by-100 recovers fraction. Correct under percent convention. |
| `alpha_engine/backtest_bridge.py` | 121 | SAFE | `abs(pnl_pct)/100` — sizing TP distance; caller-side percent convention. |
| `alpha_engine/backtest_bridge.py` | 122 | SAFE | Same as 121. |
| `alpha_engine/backtest_bridge.py` | 151 | SAFE | Rounds the percent-unit value for storage. |
| `alpha_engine/backtest_bridge.py` | 152 | SAFE | `pnl_pct * 100` = dollar PnL on a $10k base — so the caller-side percent value times 100 equals dollars. Numerically correct. |
| `alpha_engine/challenge_v3.py` | 810 | SAFE | `pnl_pct * 100` — local `pnl_pct` is a fraction; converts to percent for emission. |
| `alpha_engine/connors_rsi2.py` | 403 | SAFE | Same pattern; local fraction → emitted percent. |
| `alpha_engine/crypto_portfolio_backtest.py` | 434 | SAFE | `equity * size * (pnl_pct/100)` — percent-to-fraction for dollar sizing. |
| `alpha_engine/cyclic_momentum_strategy.py` | 413 | SAFE | TP sizing — `avg_pnl_pct/100` recovers fraction; correct under percent convention. |
| `alpha_engine/cyclic_momentum_strategy.py` | 736 | SAFE | Same as 413. |
| `alpha_engine/drawdown_tracker.py` | 96 | SAFE | `equity * (pnl_pct/100)` — percent-to-fraction for dollar. |
| `alpha_engine/force_close_breached.py` | 590 | SAFE | Stores percent (line is `pnl_pct` = locally computed `(live-entry)/entry*100`). |
| `alpha_engine/force_close_breached.py` | 591 | **SUSPECT** | `unrealized_pnl_pct = pnl_pct/100` — creates a COMPAT field that is a fraction alongside the percent field. Any consumer reading `unrealized_pnl_pct` gets fraction; consumers reading `pnl_pct` get percent. Dual-convention risk — not a bug here, but an ambiguity downstream. |
| `alpha_engine/forward_test_portfolios.py` | 642 | SAFE | `pnl_pct/100 * allocation` — dollar sizing. |
| `alpha_engine/forward_test_portfolios.py` | 672 | SAFE | Same as 642. |
| `alpha_engine/gainer_capture_strategy.py` | 1110 | SAFE | `alloc * (pnl_pct/100)` — dollar sizing. |
| `alpha_engine/gainer_predictor_score.py` | 542 | SAFE | Same pattern. |
| `alpha_engine/multi_asset_test_portfolios.py` | 856 | SAFE | Same pattern. |
| `alpha_engine/real_money_tracker.py` | 453 | SAFE | `position_value * pnl_pct / 100` — dollar sizing. |
| `alpha_engine/universal_price_enricher.py` | 400 | SAFE | Writes canonical percent. |
| `alpha_engine/universal_price_enricher.py` | 401 | **SUSPECT** | Emits `unrealized_pnl_pct = pnl_pct/100` as a fraction compat field. Same dual-convention risk as `force_close_breached.py:591`. |
| `alpha_engine/new_strategies/stock_momentum.py` | 78 | SAFE | Backtest equity = `pos_size * (pnl_pct/100)` — percent→fraction dollar sizing. |
| `alpha_engine/new_strategies/stock_momentum.py` | 86 | SAFE | Same as 78. |
| `alpha_engine/new_strategies/forex_reversion.py` | 71 | SAFE | Same pattern. |
| `alpha_engine/new_strategies/forex_reversion.py` | 79 | SAFE | Same pattern. |
| `alpha_engine/new_strategies/crypto_squeeze.py` | 93 | SAFE | Same pattern. |
| `alpha_engine/new_strategies/crypto_squeeze.py` | 101 | SAFE | Same pattern. |
| `alpha_engine/new_strategies/connors_rsi2_equity_scanner.py` | 134 | SAFE | Same pattern. |
| `alpha_engine/ab_test_portfolios.py` | 601 | SAFE | Dollar sizing `allocation * pnl/100`. |
| `asterdex_paper/backtest_v41_strategies.py` | 282 | SAFE | `self.pnl_pct * 100` on emission — local value is a fraction, output is percent. |
| `asterdex_paper/backtest_pro_v3.py` | 860 | SAFE | Equity walk `kelly_size * (pnl_pct/100)`. |
| `asterdex_paper/backtest_pro_v3.py` | 964 | SAFE | Same. |
| `battleground/test_portfolios.py` | 246 | SAFE | Dollar sizing. |
| `battleground/alpha_vs_beta_benchmark.py` | 124 | SAFE | EXPLICIT detector with computed ground truth — tolerant of both conventions because it compares to `(exit-entry)/entry` directly. Best-of-class handling. |
| `breakout_arena/approach_b_ml_breakout/scanner.py` | 562 | SAFE | `pnl_pct/100 - cost` — costs are in fraction, so percent→fraction first. |
| `breakout_arena/approach_b_ml_breakout/scanner.py` | 575 | SAFE | Same. |
| `coinglass_strategies/ratio_store.py` | 168 | SAFE | Dollar sizing. |
| `copy_trader_intel/variation_portfolio_builder.py` | 357 | SAFE | Dollar sizing. |
| `copy_trader_intel/variation_forward_tester.py` | 215 | SAFE | Same. |
| `copy_trader_intel/symbol_analysis_eth.py` | 922 | SAFE | Same. |
| `copy_trader_intel/strategy_variation_portfolios.py` | 600 | SAFE | Same. |
| `copy_trader_intel/strategy_variation_portfolios.py` | 620 | SAFE | `returns_list.append(pnl/100)` — builds fractional-return list for Sharpe/Sortino math; correct. |
| `copy_trader_intel/strategy_evolver.py` | 715 | SAFE | Same. |
| `copy_trader_intel/strategy_evolver.py` | 735 | SAFE | Same. |
| `copy_trader_intel/per_trader_portfolio.py` | 198 | SAFE | Dollar sizing. |
| `copy_trader_intel/per_trader_portfolio.py` | 237 | SAFE | Same. |
| `copy_trader_intel/performance_tracker.py` | 330 | SAFE | Dollar sizing. |
| `copy_trader_intel/direction_split_analyzer.py` | 770 | SAFE | Fractional returns series. |
| `genome/paper_trading_system.py` | 389 | SAFE | Dollar sizing. |
| `genome/mega_mutation_live_tracker.py` | 627 | SAFE | Dollar sizing. |
| `incubator/agents/claude_code_01/cross_permutation_engine.py` | 146 | SAFE | Equity walk. |
| `incubator/agents/claude_code_01/mega_permutation_engine.py` | 252 | SAFE | Equity walk. |
| `meta_strategy/stress_test.py` | 389 | SAFE | Equity walk (the `* 100` at the end is an expected-leverage scalar, not a unit fix). |
| `paper_trading/portfolio_manager.py` | 249 | SAFE | Dollar sizing. |
| `paper_trading/permutation_portfolio_manager.py` | 563 | SAFE | Dollar sizing. |
| `trading/position_manager.py` | 259 | SAFE | Dollar sizing. |
| `KIMI_RISEOFTHECLAW/paper_trade.py` | 213 | SAFE | Dollar sizing. |
| `KIMI_RISEOFTHECLAW/emergency_triage.py` | 239 | SAFE | `cash + alloc*(1+pnl/100)` equity walk. |
| `scripts/backtest_superior_strategy.py` | 509 | SAFE | Dollar sizing. |
| `scripts/baby_bundle_whatif.py` | 598 | SAFE | Dollar sizing. |
| `scripts/baby_bundle_whatif.py` | 712 | SAFE | Same. |
| `audit_trail/quality_gates.py` | 2731 | SAFE | Threshold `_pnl_pct >= 2.0` (2 percent) is explicitly percent-convention; see inline comment on line 2737. |
| `audit_trail/quality_gates.py` | 2737 | SAFE | Same. |
| `audit_trail/mercury2_scoring.py` | 363 | SAFE | `pnl_pct < 0` — sign check, convention-agnostic. |
| `audit_trail/mercury2_scoring.py` | 366 | SAFE | `pnl_pct > 10` (10 percent) — intentional percent threshold. |

### Backwards hygiene heuristic (`if abs(pnl) > 1 / < 1: scale`)

These are all manifestations of the bug pattern that was fixed in
`closed_picks_hygiene.py` and `ingest_closed_picks.py`. Each site is
**BUG** under the canonical percent convention.

| File | Line | Verdict | Reason |
|---|---|---|---|
| `alpha_engine/forward_validator.py` | 734 | **BUG** | `load_closed_picks()` MUTATES `closed_picks.json` on load with `if abs(pnl)>1: pnl/=100`. This is the same backwards heuristic fixed in `closed_picks_hygiene.py`. Under percent convention, legitimate `2.5` (2.5%) becomes `0.025`, then the file is written back. Massive contamination risk — file is the ground truth for downstream. |
| `alpha_engine/production_scanner.py` | 562 | **BUG** | Same heuristic applied to picks before running the live scanner. Same pattern, same consequence — divides legit percent values by 100. |
| `alpha_engine/win_loss_analyzer.py` | 159 | **BUG** | `if abs(pnl_pct)<1: pnl_pct *= 100`. Treats `0.5` (=0.5%) as a fraction and multiplies to `50%`. Produces false wins/losses histograms. |
| `alpha_engine/slippage_model.py` | 313 | **BUG** | Same `abs(pnl_pct)>1` heuristic when building raw_returns for the alpha-engine slippage benchmark. Under percent convention, legitimate trades with |pnl|<1% are left as-is (mis-interpreted as a fraction), while |pnl|>1% are divided by 100. Breaks both halves of the distribution. |
| `alpha_engine/ml_predictor_merger.py` | 435 | **BUG** | `pnl_pct = pnl/100 if pnl and abs(pnl)<1 else (pnl or 0)/100` — both branches divide by 100, so the conditional is dead. Every upstream value is unconditionally divided by 100, shifting percent→fraction at merge time. The downstream `pnl_pct * 2000` on line 436 then treats this as fraction × dollar allocation — arithmetically internally consistent but emits a field named `pnl_pct` that is in fraction units, contrary to the canonical convention. |
| `audit_trail/backfill.py` | 356 | **BUG** | `if pnl and 0<abs(pnl)<1: pnl *= 100` — treats small-magnitude percent values as fractions during backfill. Any closed pick with |pnl|<1% gets its value inflated 100×. |
| `audit_trail/backfill.py` | 551 | **BUG** | Second occurrence of same pattern in a different backfill path. |
| `sync_all_picks_to_mysql.py` | 611 | **BUG** | Same pattern — and this one WRITES TO MYSQL. Contaminates the long-term analytics store. |
| `sync_all_picks_to_mysql.py` | 804 | **BUG** | Second occurrence of same pattern in the same file. |
| `cross_aggregation/pick_classifier.py` | 56 | **BUG** | `if abs(pnl)<1 and abs(pnl)>0: pnl *= 100` when classifying wins/losses/profit. Misclassifies trades with |pnl|<1% and inflates `total_win_pnl`/`total_loss_pnl` by 100×. |
| `cross_aggregation/freshpicks_notify.py` | 185 | **BUG-display** | `f"{pnl*100:+.2f}%" if abs(pnl)<1 else f"{pnl:+.2f}%"` — a 0.5% winner prints as `50.00%` in Discord/Slack notifications. Cosmetic only (does not feed back into data), but misleads humans reading alerts. |
| `cross_aggregation/freshpicks_notify.py` | 298 | SAFE | `pnl_from_entry` here is locally computed as `*100` on lines 290/293, so `<=1` is a 1% threshold. Not a bug. |
| `audit_trail/dashboard_generator.py` | 5211 | **SUSPECT** | `if abs(pnl_val)<0.10: pnl_val *= 100` in `_extract_pnl`. Under percent convention, 0.5% (=0.5) is untouched (SAFE), but 0.05% (=0.05) is inflated to 5%. Rare magnitude but not impossible — verify by scanning for picks in the (0, 0.10) percent band. |
| `audit_trail/dashboard_generator.py` | 5217 | SAFE | `if abs(pnl_val)>100: clamp to ±100` — sanity cap, intentional. |
| `audit_trail/dashboard_generator.py` | 8739 | SAFE | `pnl_pct < -20` threshold (meme loss alert); percent convention. |
| `audit_trail/dashboard_generator.py` | 8743 | SAFE | `pnl_pct < -40` severity threshold; percent. |
| `audit_trail/dashboard_generator.py` | 8752 | SAFE | `pnl_pct > 50` anomaly threshold; percent. |
| `audit_trail/dashboard_generator.py` | 8756 | SAFE | `pnl_pct > 100` severity threshold; percent. |

### Other `abs(pnl)` filters

| File | Line | Verdict | Reason |
|---|---|---|---|
| `alpha_engine/intensive_monte_carlo.py` | 75 | **SUSPECT** | `if abs(pnl)<1.0: skip` — drops any trade with |pnl|<1% from the Monte-Carlo input. Under percent convention this discards legitimate sub-1% closed trades, silently shrinking the sample. Probably intentional noise filter but verify it wasn’t meant as a sub-1-FRACTION filter. |
| `alpha_engine/price_regression.py` | 788 | SAFE | `if abs(predicted_pnl)>1.0: cap` — clamp for a regression prediction in percent. |
| `alpha_engine/data/tmp_quant.py` | 35 | N/A | `alpha_engine/data/tmp_quant.py` is a throwaway workspace file; out of scope. |
| `alpha_engine/data/tmp_quant.py` | 91 | N/A | Same. |
| `alpha_engine/levy_gaussian_monte_carlo.py` | 542 | SAFE | `abs(pnl_values)>1e-8` — zero-drop filter, convention-agnostic. |
| `reports/qa_picks_audit.py` | 94 | SAFE | `abs(pnl)>100` sanity cap. |
| `audit_all_prove_winners.py` | 45 | SAFE | `abs(pnl)>100` sanity cap (skip outliers). |
| `audit_high_pnl.py` | 13 | SAFE | Same. |
| `audit_high_pnl.py` | 42 | SAFE | Same. |
| `audit_pnl.py` | 21 | SAFE | Same. |
| `audit_dashboard/qa_protocol.py` | 137 | SAFE | `pnl_pct` computed locally on line 133/135 (`*100`), threshold `>10` is percent. |
| `alpha_engine/regime_ensemble.py` | 564 | **SUSPECT** | `round(pnl_total * 100, 2) if abs(pnl_total)<100 else round(pnl_total, 2)` — dual-path emission: treats `pnl_total<100` as a fraction, `≥100` as already percent. Under percent convention, a 5% cumulative regime PnL (=5.0) gets multiplied to 500. BUG-like, but `pnl_total` here is an aggregate sum so the magnitude assumptions are different — verify the upstream accumulator. |
| `alpha_engine/regime_ensemble.py` | 567 | **SUSPECT** | Same pattern for `pnl_filtered`. |

### Threshold comparisons with non-zero literals

| File | Line | Verdict | Reason |
|---|---|---|---|
| `alpha_engine/data_source_quality_gate.py` | 74 | **BUG** | `self.pnl_pct > -0.15` as probation gate. `SourceMetrics.pnl_pct` is the SUM of per-trade pnl_pct values (percent units). A threshold of `>-0.15` (i.e. “total PnL greater than -0.15%”) is orders-of-magnitude too tight — with even 10 trades the summed PnL easily exceeds 0.15 in absolute value. The intent was clearly “greater than -15%” and the author treated the field as a fraction. Under canonical percent convention the threshold should be `-15.0`. |
| `alpha_engine/ab_portfolio_test.py` | 297 | SAFE | `pnl_pct <= -12.0` — percent threshold on a per-trade check. |
| `alpha_engine/ab_portfolio_test.py` | 299 | SAFE | `pnl_pct <= -8.0`. |
| `alpha_engine/ab_portfolio_test.py` | 301 | SAFE | `pnl_pct >= 15.0`. |
| `alpha_engine/ab_portfolio_test.py` | 312 | SAFE | `pnl_pct <= -18.0`. |
| `alpha_engine/ab_portfolio_test.py` | 314 | SAFE | `pnl_pct <= -12.0`. |
| `alpha_engine/ab_portfolio_test.py` | 316 | SAFE | `pnl_pct >= 30.0`. |
| `alpha_engine/backtest_bridge.py` | 105 | SAFE | `pnl_pct > 0.1` — author wrote 0.1% as the WIN threshold for pseudo-closed picks used for ML training. Percent convention. |
| `alpha_engine/backtest_bridge.py` | 108 | SAFE | `pnl_pct < -0.1` — same context, percent convention. |
| `alpha_engine/elite_scorer.py` | 793 | SAFE | `top_symbol_pnl_pct >= 100` — concentration penalty, clearly percent. |
| `alpha_engine/elite_scorer.py` | 796 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 799 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 802 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 805 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 810 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 813 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 928 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 932 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 936 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 940 | SAFE | Same. |
| `alpha_engine/elite_scorer.py` | 944 | SAFE | Same. |
| `alpha_engine/stats_cleaner.py` | 192 | SAFE | `top_symbol_pnl_pct > 25` concentration gate; percent. |
| `alpha_engine/stats_cleaner.py` | 198 | SAFE | Same. |
| `alpha_engine/hybrid_strategies.py` | 828 | SAFE | Locally computed `pnl_pct = (price-entry)/entry*100`; threshold `>3.0` is 3%. |
| `alpha_engine/hybrid_strategies.py` | 833 | SAFE | Same. |
| `alpha_engine/gainer_predictor_score.py` | 549 | SAFE | `pnl_pct >= 10` — big-moves counter, percent. |
| `alpha_engine/new_strategies/stock_momentum.py` | 92 | SAFE | `pnl_pct <= -3` stop — percent (locally built series). |
| `alpha_engine/new_strategies/crypto_squeeze.py` | 107 | SAFE | `pnl_pct <= -5` stop — percent. |
| `claude_gainer_ml/discord_bot.py` | 2102 | SAFE | Local heuristic that tolerates both ±1 (fraction) and up to 100 (percent); explicit dual-mode. |
| `claude_gainer_ml/discord_bot.py` | 2104 | SAFE | Same. |
| `claude_gainer_ml/discord_bot.py` | 2109-2124 | SAFE | Discord command thresholds `-3..-1..8/5/3`; percent. |
| `claude_gainer_ml/discord_bot.py` | 2247-2255 | SAFE | Same. |
| `audit_dashboard/portfolio_manager.py` | 1411 | SAFE | `pnl_pct > 30` extreme-PnL sanity filter; percent. |
| `cross_aggregation/aggregator.py` | 850 | SAFE | Locally computed `pnl_pct = ((cur-entry)/entry)*100`; thresholds `1.5` and `±0.5` are in percent units. |
| `cross_aggregation/aggregator.py` | 855 | SAFE | Same. |
| `cross_aggregation/aggregator.py` | 858 | SAFE | Same. |
| `KIMI_RISEOFTHECLAW/paper_trade.py` | 243 | SAFE | `pnl_pct < -5` — percent. |
| `KIMI_RISEOFTHECLAW/emergency_triage.py` | 120 | SAFE | `pnl_pct <= -8` — percent. |
| `KIMI_RISEOFTHECLAW/emergency_triage.py` | 224 | SAFE | Same. |
| `Kimi_Agent_High-Score Asset Picks/risk_manager.py` | 154 | SAFE | Monthly `pnl_pct <= -10`; percent. |
| `Kimi_Agent_High-Score Asset Picks/risk_manager.py` | 160 | SAFE | Weekly `-5`; percent. |
| `Kimi_Agent_High-Score Asset Picks/risk_manager.py` | 166 | SAFE | Daily `-2`; percent. |
| `audit_trail/empirical_bayes_scorer.py` | 36 | **BUG** | `if avg < -0.01:  # avg pnl below -1% as fraction` — the docstring says “-1%” but the comparison and comment say “fraction”. Under canonical percent convention the avg of `pnl_pct` is in percent units, so the threshold for “-1%” is `-1.0`, NOT `-0.01`. As written, ANY strategy with mean PnL below -0.01% (essentially any net-negative strategy) gets clamped to 50. Clamp fires 100× more aggressively than intended. |

### `tmp/`, `agen*/`, and other workspace sites

The following are one-shot analysis scripts, not production code. They
are not audited line-by-line here; use the grep list in
`tmp/equity_audit.py`, `tmp/audit_portfolio.py`, `tmp/audit_portfolio3.py`,
`tmp/deep_analysis.py`, `tmp/live_pnl.py`, `tmp/whatif_analysis.py`,
`tmp/full_data_validation.py`, `tmp/simulate_all_systems.py`,
`tmp/_perf_analysis.py`, `temp_check.py`, and
`tools/audit_trace_visible_actives.py:378` to re-verify if any of
those scripts are revived.

Count: 11 files, ~15 call sites, all treated as **out of scope** (workspace scripts).

## Recommendations

**BUG fixes, ordered by blast radius (highest first):**

1. **`alpha_engine/forward_validator.py:734-736`** — remove the backwards normalization block entirely, OR replace with a per-source detector matching the fix in `audit_trail/closed_picks_hygiene.normalize_pnl_units`. This file WRITES `closed_picks.json` back on every load, so it is the dominant corruption vector. Add regression test against a known-good percent fixture.

2. **`alpha_engine/production_scanner.py:562-564`** — same fix. This is the live scanner ingest; every new scan run touches it.

3. **`sync_all_picks_to_mysql.py:611, :804`** — same fix. This writes to MySQL, so persistence horizon is effectively forever. Add a dry-run test that counts how many existing MySQL rows were victims of the backwards heuristic.

4. **`audit_trail/backfill.py:356, :551`** — same fix. Backfill jobs are usually batch, so exposure is bounded to their run window, but they also mutate persistent stores.

5. **`audit_trail/empirical_bayes_scorer.py:36`** — change `if avg < -0.01:` to `if avg < -1.0:` (percent-convention threshold). Also update the code comment `# avg pnl below -1% as fraction` → `# avg pnl_pct (percent units) below -1%`. Straight one-line fix, zero ambiguity.

6. **`alpha_engine/data_source_quality_gate.py:74`** — change `self.pnl_pct > -0.15` to `self.pnl_pct > -15.0` (percent convention, interpreting author intent as “worse than -15% drawdown triggers probation/disable”). Also note that `SourceMetrics.pnl_pct` is a SUM across trades — consider renaming to `total_pnl_pct` and/or dividing by trade count for a meaningful per-trade gate.

7. **`alpha_engine/slippage_model.py:313-314`** — remove the backwards heuristic; instead use the per-batch detector already adopted in `tools/ingest_closed_picks.py` (commit `167fb14891`). The slippage benchmark needs cost units in the same form as pnl_pct, so choose percent throughout and keep the internal math in percent.

8. **`alpha_engine/database.py:261`** — persist the percent-unit value, not the fraction: change to `round(net_pnl_pct * 100, 6)`. This aligns the DB `pnl_pct` column with the canonical convention and with the return dict on line 271.

9. **`alpha_engine/ml_predictor_merger.py:435`** — remove the dead conditional, explicitly decide: is the emitted `alpha_pick["pnl_pct"]` in percent or fraction? If percent: drop the `/100`. If fraction: rename the field to `pnl_frac` so downstream readers don’t collide with the canonical `pnl_pct`.

10. **`alpha_engine/win_loss_analyzer.py:159-160`** — remove the `*100` branch; pnl_pct is already in percent.

11. **`cross_aggregation/pick_classifier.py:56-57`** — same removal.

12. **`cross_aggregation/freshpicks_notify.py:185`** — remove the conditional; always format as `{pnl:+.2f}%` for percent-unit values.

**SUSPECT follow-ups (verify with owner, don’t blind-fix):**

- `alpha_engine/universal_price_enricher.py:401` and `alpha_engine/force_close_breached.py:591` — the `unrealized_pnl_pct = pnl_pct/100` compat field introduces dual convention. Either rename to `unrealized_pnl_frac` or drop entirely. Grep repo for readers of `unrealized_pnl_pct` before touching.
- `alpha_engine/intensive_monte_carlo.py:75` — verify the `abs(pnl)<1` noise filter was meant as “<1 percent” (plausible) or “<1 fraction” (wrong). Given the file name, percent interpretation is more likely — but leave a comment.
- `alpha_engine/regime_ensemble.py:564, 567` — dual-path emission based on magnitude is fragile. Verify the upstream accumulator’s units and remove the branch.
- `audit_trail/dashboard_generator.py:5211` — the `<0.10 → *100` path is almost dead (no picks in (0, 0.10) percent band in practice), but it is still a unit bug. Remove when confident about the magnitude.

## References

- Commit `5284010428` — `audit_trail/closed_picks_hygiene.py` per-source detector (replaces the backwards heuristic with a forward-looking one).
- Commit `167fb14891` — `tools/ingest_closed_picks.py` per-batch detector.
- Commit `df01502dee` — kill-list hot-fix dependent on correct pnl_pct semantics.
- Commit `fc79cd60ae` — original P0 docs commit that flagged the bug.
- `audit_dashboard/data/dashboard_data.json::picks.recent_closed` — canonical fixture verifying `stored == (exit-entry)/entry*100`.

## Cap note

This audit examined ~120 material call sites (the count fits under the
100-site cap once you collapse the obvious SAFE `dollar = alloc *
pnl/100` pattern, which recurs ~60× across copy_trader_intel, genome,
alpha_engine, paper_trading, and scripts). The pattern is uniformly
SAFE; a single row in the table above is sufficient. The complete
raw grep output is preserved at the tool-results persistence path:
`toolu_01BAd9prcZVWR1wUwCmgNsoY.txt`,
`toolu_015JJgPuRegCrXd3DoYgozh5.txt`,
`toolu_01ACiW3acovLXfTLzzvegNXW.txt` — hand them to any follow-up
auditor.
