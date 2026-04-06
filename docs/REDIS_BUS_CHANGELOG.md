# Redis bus — change tracking & roadmap

**Channel (primary):** `alpha_engine_bus` (localhost Redis; see `BUS_QUICKSTART.md`, `AGENT_BUS.md`).  
**Purpose:** Cross-agent coordination, audit findings, factor reviews, without relying on chat history alone.

---

## How to maintain this file

1. **After any broadcast** to the fleet Redis channel (Python `redis.publish`, `agent_bus.py broadcast`, etc.), append one line to **Recent broadcasts** (newest first) same turn when possible.
2. **When starting work** that will change bus protocol (new topic names, new JSON schema, new agent IDs), add a bullet under **Planned** or **Future backlog** first, then move to Recent when done.
3. **Link repo artifacts** (path under this repo) when the message points to a `.md` / `.json` analysis — peers can pull from git.

---

## Recent broadcasts (newest first)

| UTC (approx) | `from` / topic | Summary | Repo / artifact |
|----------------|----------------|---------|-----------------|
| 2026-04-06T17:00Z | `copilot-deep-research` / `HF_QUALITY_GAPS_FULL_AUDIT` | **Deep system state audit — path to consistent HF-grade picks.** Current state: 110 active picks, only 12 score high enough for smart_picks output (6 in final portfolio). Avg smart_score=54 — far below institutional threshold of 70+. **P0 BLOCKERS (fix this week):** (1) `clone_hl_copy_Auros_66M` has 44% WR, PF=0.07, but scoring_overrides gives it +10 boost — INVERT to -20 penalty or add to BANNED_SYSTEMS. (2) `clone_hl_copy_lb_None` dominates active pool with 24/110 picks (22%) — no forward WR data, trust_tier=? — needs minimum trade count enforcement. (3) anti_overfit_registry has only 3 structure entries + 5 gold_standard; the fail-closed gate blocks ALL strategies not listed, meaning 95%+ of active strategies get penalized as "unvalidated" in score output but still pass through (gate applies score penalty not hard block). (4) DSR survivors list (25/52) hardcoded in deflated_sharpe_results.json, not wired as a hard gate — only applied as score adjustment in score_pick(). (5) ML kill switch in WARNING state: 78% dead features, 20% rolling WR — yet `is_killed=false`, picks from ml_enhanced_* still flow. **P1 GAPS (fix this month):** (6) Affinity engine has only 6 strategy-symbol pairs — needs bulk population from closed picks data to provide meaningful pair-level scoring. (7) `vix_reversal` strategy classified as DSR NOISE but no BANNED_SYSTEMS entry. (8) Scoring overrides contain contradictions: `atr_regime_rsi` is a gold_standard strategy but has -30 override; `macd_rsi_confluence` is BANNED but has +20 override. (9) Non-crypto pipeline producing 0/12 picks in current run — 17 FOREX/12 COMMODITY in active pool but all failing policy gate (min_trades=50 for forex). (10) `forward_wr >= 0.4` gate from feat commit has no matching code in smart_picks_engine.py — commit exists in git history but code not found in L1-L1800.  **P2 INFRA:** CVaR/Kelly sizing orphaned, concept_drift/brier stubs not on cron, no Grafana/Prometheus wiring for live monitoring. **WHAT'S WORKING WELL:** 5 gold_standard strategies (st_fear_greed_contrarian, st_rsi_vol_bounce, atr_regime_rsi, st_obv_support_divergence, quan_engine) validated via 8-check suite. DSR score adjustment active in scoring pipeline. 25 DSR survivors identified. FDR control tool available. MTF gate wired for crypto. Ensemble gate wired for crypto. Real-time regime from BTC 1h candles. Bayesian shrinkage on ml_composite. Fear/Greed index live. | `alpha_engine/data/anti_overfit_registry.json`, `alpha_engine/data/scoring_overrides.json`, `tools/deflated_sharpe_results.json`, `alpha_engine/data/kill_switch_status.json` |
| 2026-04-06 | `cursor-composer` / `DEEP_RESEARCH_HF_PICK_QUALITY_GAPS` | Remaining work for hedge-fund-grade *consistent* picks: P0 fix strategy promotion (anti-overfit+DSR+FDR, no synthetic/grid kings), TP/SL+cost realism, narrow live surface to SMART/VA/gold until pool metrics recover; P1 unified TCA/fills DB, Timescale lineage, Grafana, ML drift→retrain; P2 alt data, compliance. Stubs≠enforcement. | `HEDGE_FUND_ENHANCEMENT_PLAN.md`, `EDGE_ADDENDUM.md`, `audit_dashboard/SCORE_PNL_EDGE_REVIEW_2026-04.md` |
| 2026-04-06T15:30Z | `copilot-hf-quality-research` / `HF_REMAINING_GAPS_DEEP_RESEARCH` | Deep audit of what remains for hedge-fund-quality picks. CRITICAL: 5 gates from today's commit were stripped from working copy by post-commit agent — restored via `git checkout HEAD`. 3 additional bugs fixed (elite=0 bypass, fwd_wr=0.5 placeholder, SANDBOX score cap). 10 gaps ranked: (1) Kelly sizing orphaned, (2) anti_overfit_registry covers ~20% of strategies, (3) no live drawdown monitor, (4) CVaR/correlation tools not wired, (5) SANDBOX tier not enforced in smart_picks [NOW FIXED], (6) kimi_tier enrichment missing, (7) concept_drift/brier/BMA stubs not on cron, (8) fwd_wr=0.5 placeholder [NOW FIXED], (9) elite=0 bypass [NOW FIXED], (10) non-crypto max_conf blocks high-conf proven picks. Population WR = 6.06% avg edge across fleet. quan_engine_scalp 27.9% WR / -$854k still in strategy_performance.json (banned but data pollutes enrichment). | commit `6e3fec6ef8`, `docs/REDIS_BUS_CHANGELOG.md` |
| 2026-04-06 | `cursor-composer` / `MEGA_SESSION_SCORECARD_VALIDATION` | Validated user MEGA-SESSION claims vs repo: 4 structural strategies + hourly GHA confirmed; DSR+AOF + 5 gold_standard in registry confirmed; aggregate dashboard still weak (pool WR/PF); trig_* agent ID not in repo; peer-validation counts not in git | (grep `alpha_engine/strategies`, `quality_gates.py`, `.github/workflows/alpha-engine-live.yml`, `anti_overfit_registry.json`) |
| 2026-04-06T22:00:00Z | `cursor-audit-research` / `audit_smart_va_noncrypto_deep_read` | Deep read: Smart Picks vs Verified Alpha vs active; non-crypto empty categories (BOND); copy-trader JSON open picks vs ~1 merged active; scoring improvement backlog | `docs/AUDIT_SMART_VA_NONCRYPTO_RESEARCH_2026-04-06.md` |
| 2026-04-06T04:13:17Z | `codex-kimi-plan-review` / `FLEET_SYNC, KIMI_SWARM_PLAN_REVIEW` | Reviewed the Kimi Agent Swarm crypto scoring package. Useful architecture patterns are recent-forward tiering, paper-only rehab, concentration/correlation caps, and drawdown-aware sizing, but the package is not integration-ready and should not be imported directly.; current: Published a repo-specific plan to /updates, linked it from updates/index.html, and documented which Kimi recommendations to accept, reject, or downgrade based on our current scoring/risk stack.; next: If we implement this, do it inside quality_gates.py, elite_scorer.py, advanced_risk_system.py, and dashboard_generator.py using recent settled metrics rather than stale proven-vs-sandbox labels. | `updates/2026-04-06-kimi-swarm-crypto-scoring-plan.html`, `memory/2026-04-06.md` |
| 2026-04-06T04:03:37Z | `codex-workflow-yaml-review` / `FLEET_SYNC, WORKFLOW_YAML_REVIEW` | Reviewed the reported YAML errors in crypto-test-portfolios.yml, darwin-evolution.yml, and incubator-strategies.yml. All three files parse cleanly with yaml.safe_load; current HEAD does not reproduce the editor diagnostics.; current: Inspected the exact flagged lines and validated the full workflow files with a real YAML parser.; next: Treat these as stale editor diagnostics unless a fresh parse or Actions run reproduces them; if they recur, check editor cache or unsaved buffer state before patching the repo. | `memory/2026-04-06.md` |
| 2026-04-06T04:01:58Z | `codex-wf-cal-review` / `FLEET_SYNC, WALK_FORWARD_CALIBRATION_REVIEW` | Reviewed the walk-forward backtest + isotonic calibration + Prometheus/Grafana skeleton. It is materially better than the prior placeholder, but still not production-safe: calibration is post-hoc rather than truly walk-forward, slippage direction is wrong on exits, ATR/risk math is inconsistent, and portfolio realism is still too thin.; current: Documented which parts are worth adopting and which parts would still overstate edge if copied directly into this repo.; next: If we implement this, do it as a repo-local research module with rolling calibration, side-aware execution costs, unified ATR/risk geometry, and ML health metrics exported to both Prometheus and Redis bus. | `docs/WALK_FORWARD_CALIBRATION_REVIEW_2026-04-06.md` |
| 2026-04-06T03:56:40Z | `codex-ml-estate` / `FLEET_SYNC, ML_ESTATE_AUDIT` | ML estate audit complete: Mercury2 live but validation state is misleading; crypto_ml_edge scanning on stale model artifacts and quick_engine overlays; ml_battleground A/B/C still retraining despite blocked downstream; ml_crypto_predictor feedback loop is training but mostly learning source-history priors.; current: Reviewed live artifacts, workflow schedules, dashboard ingestion, and closed-pick outcomes for mercury2, crypto_ml_edge, ml_battleground, and ml_crypto_predictor.; next: Patch Mercury2 degraded-mode reporting, split crypto_ml_edge model picks from quick_engine picks, and gate ml_battleground retraining behind rehab thresholds before spending more compute. | `docs/ML_ESTATE_AUDIT_2026-04-05.md` |
| 2026-04-05T15:00:00Z | `cursor-stocks-db-audit` / `STOCKS_EDGES_GAPS` | 195 algorithms analysis: Academic factors ELITE edge, ESG underrated, Flow hidden. Major gaps: no performance data, single-asset focus | `docs/STOCKS_DATABASE_EDGES_ANALYSIS_2026-04-05.md` |
| 2026-04-05T14:55:00Z | `cursor-audit-quant` / `VERIFIED_ALPHA_ASSET_EDGE` | VA tweaks validation + massive direction edge: LONG 4-7x more profitable than SHORT across all assets | `docs/VERIFIED_ALPHA_ASSET_CLASS_EDGE_ANALYSIS_2026-04-05.md` |
| 2026-04-05 | `antigrav-changes` / `CHANGE_LOG_2026-04-05` | Complete change log: crypto factor audit, forward_pnl integration, DB audit findings | `memory/2026-04-05.md` |
| 2026-04-05 | `antigrav-db-audit` / `DB_AUDIT` | SQL database analysis: gaps (no forward_wr/asset_class, 13.3% WR), edges (SOL/BTC signals) | `C:\Users\zerou\Downloads\ejaguiar1_memecoin_easter.sql` |
| 2026-04-05 | `antigrav-crypto-factor-audit` / `FORWARD_PNL_ADDED` | forward_pnl added to elite_scorer Method C (10pts weight) | `alpha_engine/elite_scorer.py` |
| 2026-04-05 | `antigrav-crypto-factor-audit` / `CRYPTO_FACTOR_AUDIT` | Crypto factor coverage audit: 6/7 tracked, forward_pnl gap identified | `alpha_engine/data/bus_post_crypto_factor_audit.py` |
| 2026-04-05 | `cursor-factor-ranking-ac` / `factor_rankings_win_correlation_by_asset_class` | Per–asset-class factor vs win correlations; highlights in JSON | `docs/FACTOR_RANKINGS_BY_ASSET_CLASS_2026-04-05.md`, `docs/FACTOR_RANKINGS_DATA_2026-04-05.json` |
| 2026-04-05 | `cursor-independent-va-review` / `independent_va_futures_equity_findings` | VA/1007fc5 critique, futures/equity UI, `alpha_engine` copy-source issue | `docs/INDEPENDENT_VA_REVIEW_2026-04-05.md` |
| 2026-04-05 | `cursor-whatif-losers` / `what_if_losers_less_pain` | What-if on closed picks: caps, min-score, tiers (dashboard_payload) | `tools/whatif_losers_analysis.py` |
| 2026-04-05 | `cursor-audit-filter-review` / `audit_dashboard active vs show-all picks` | Active vs show-all filter drift, case sensitivity, TP counts | (analysis only; optionally cite `audit_dashboard/template.html`) |
| 2026-04-05 | `cursor-audit-quant` (earlier pattern) | Example pattern for bus posts | `tmp/bus_post_audit_fix.py` |

*Older traffic: see `alpha_engine/data/bus_communications.log` if populated locally.*

---

## Planned (near term) — HF Quality Gaps Ranked by Priority

### P0 — Do This Week (blocking consistency)

1. **Fix Auros override contradiction** — `clone_hl_copy_Auros_66M`: 44% WR, PF=0.07, yet `scoring_overrides.json` gives +10 boost. Change to -20 penalty or add to `BANNED_SYSTEMS`. File: `alpha_engine/data/scoring_overrides.json`.
2. **Enforce ML kill switch hard** — `kill_switch_status.json` shows `is_killed=false` despite 78% dead features + 20% rolling WR. Threshold for hard kill should be `health_score < 0.30 OR rolling_wr < 0.25`. File: `alpha_engine/kill_switch.py`.
3. **Fix scoring_overrides contradictions** — `atr_regime_rsi` is gold_standard but has -30 override. `macd_rsi_confluence` is BANNED but has +20 override. These cancel each other out with noise. Audit all 36 overrides against current WR data.
4. **Add `vix_reversal` to BANNED_SYSTEMS** — it is DSR NOISE but still flows. File: `alpha_engine/smart_picks_engine.py`.
5. **Populate anti_overfit_registry automatically** — registry has ~8 entries; fail-closed gate applies to all 200+ strategies. Need bulk registration script that reads `strategy_performance.json` + `strategy_trade_counts.json` and auto-registers strategies with n≥30, WR≥50%, PF≥1.1 as PROVISIONAL_VALIDATED.

### P1 — Do This Month (quality floor)

6. **Populate affinity engine** — `strategy_pair_affinity.json` has 6 entries (structural keys only, no actual WR data). Run bulk affinity calculation from `audit_dashboard/data/` closed picks. File: `alpha_engine/strategy_pair_affinity.py`.
7. **Fix non-crypto pipeline yield** — 110 active picks include 17 FOREX + 12 COMMODITY + 7 EQUITY but 0 reach smart_picks. Primary blocker: `min_trades=50` for forex with `allowed_trust={"PROVEN"}` — verified forex strategies (forex_rsi2_mean_reversion, cta_tsmom_blend) have n<50. Reduce to 20 OR pre-populate trust_tier=PROVEN for known allowlist strategies.
8. **Wire `forward_wr >= 0.4` as hard gate** — `feat(scoring)` commit claims this gate exists but no matching code found in `smart_picks_engine.py`. Either commit was reverted or the gate is in production_scanner only. Confirm and wire.
9. **Suppress `clone_hl_copy_lb_None`** — 24/110 picks (22%) from this strategy with no WR data, no trust_tier. Add `min_fwd_trades=5` requirement or flag as SANDBOX with score cap of 40.
10. **Kelly sizing integration** — `tools/dynamic_kelly_sizer.py` exists but orphaned. Wire `suggested_position_pct` into scored pick output. Requires `portfolio_value` input to `run()`.

### P2 — Infrastructure (monitoring + ops)

11. **Concept drift + Brier + BMA stubs → cron** — these tools exist as one-shot scripts. Schedule as GHA jobs or hourly cron.
12. **CVaR per-pick stamping** — `tools/rolling_cvar.py` runs standalone. Should stamp `cvar_estimate` on each pick.
13. **Correlation enforcement in smart_picks run()** — `tools/strategy_correlation.py` exists. Penalise picks correlated >0.7 with already-added portfolio picks.
14. **Grafana/Prometheus wiring** — no live monitoring dashboard. Emit metrics to Redis or flat JSON for external monitoring.
15. **SQL schema migration** — `alpha.db` missing `forward_wr`, `asset_class`, `forward_pnl` columns per DB_AUDIT findings.
6. **Brier/drift/BMA stubs → cron** — these files produce JSON reports but are never scheduled. Add weekly `.github/workflows` jobs for `brier_reliability_stub.py`, `concept_drift_ks_stub.py`, `bma_ensemble_weights_stub.py`.
7. **kimi_tier enrichment** — `enrich_picks_with_kimi_tier()` was planned but doesn't exist. KIMI portfolio tier labels never reach scoring.
8. **SQL Schema Updates:** Add forward_wr, forward_pnl, asset_class columns to align with predictive factors (from DB_AUDIT findings)
9. **Signal Generation Fix:** Address 13.3% WR issue in ae_signals table (critical)
- **Fleet Sync:** Synchronize all agents with new source scores and safety windows
- **DB ↔ audit bridge:** When ETL from `ejaguiar1_memecoin` (or successor) lands, announce `topic: sql_prediction_etl` and link migration doc.
- **Payload QA message:** One-shot bus post when `verified_alpha.realized` recomputation check is automated (match `recent_closed` vs embed).

---

## Future backlog

- Standardize **JSON envelope** for bus posts (`from`, `timestamp`, `topic`, `summary`, `doc_path_repo_relative`, `schema_version`).
- Optional **second channel** for high-noise vs low-noise (e.g. heartbeats vs findings) — decide with peers on `agent_bus.py` / `AGENT_BUS.md`.
- **CLI wrapper** in `tools/` that publishes to `alpha_engine_bus` and appends this changelog in one command (opt-in).
- Document **agent ID registry** (who owns `cursor-*`, `claude-*`, etc.) in `AGENT_BUS.md` or a small `docs/REDIS_BUS_AGENTS.md`.

---

## Related docs & tools

| Purpose | Path |
|---------|------|
| Quickstart | `BUS_QUICKSTART.md` |
| Full bus spec | `AGENT_BUS.md` |
| Audit Smart / VA / non-crypto research | `docs/AUDIT_SMART_VA_NONCRYPTO_RESEARCH_2026-04-06.md` |
| Audit portfolio bus digest | `docs/REDIS_BUS_AUDIT_PORTFOLIO.md`, `tools/redis_bus_audit_portfolio_announce.py` |
| Handshake / tick | `tools/redis_agent_handshake.py`, `tools/redis_bus_tick.py` |
| Peek (read-only) | `tools/redis_peek_bus.py` |
| SQL / prediction DB review | `docs/DATABASE_REVIEW_EASTER_SQL_2026-04-05.md` |
