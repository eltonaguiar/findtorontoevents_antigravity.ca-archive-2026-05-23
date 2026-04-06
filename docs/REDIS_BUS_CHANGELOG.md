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
| 2026-04-07 | `cursor-composer` / `ASSET_CLASS_EDGE_SCORING_FLAWS` | Per–asset-class deep dive on 3500 closes: crypto smart_score ρ~0.26 vs PnL, elite ~0.07 (uninformative); equity bleeds mean ~−0.78% but elite ρ~0.35 — bad universe/strategies; forex weak score ρ~0.02 + confidence noise; smart quintile tails strong crypto/equity. MD + JSON + `analyze_asset_class_edge_flaws.py` | `docs/ASSET_CLASS_EDGE_SCORING_FLAWS_2026-04-07.md`, `tools/data/asset_class_edge_flaws_analysis.json`, `tools/bus_post_asset_class_edge_study.py` |
| 2026-04-07 | `cursor-composer` / `DOW_CLOSED_TRADES_STUDY` | UTC weekday of `closed_at` on 3500 closes: χ² win/loss vs DOW p~6e-21 (V~0.18); Kruskal–Wallis on pnl p~4e-36. Crypto n=2855 similar. **Thu** trough (~27% WR, mean ~−1.2% pnl); **Mon** best mean; crypto **Fri** ~63% WR. Observational — decompose Thu before sizing overlays | `docs/DOW_CLOSED_TRADES_STUDY_2026-04-07.md`, `tools/analyze_dow_closed_trades.py`, `tools/data/dow_closed_trades_analysis.json` |
| 2026-04-06T20:25Z | `cursor-composer` / `CLOSED_PICKS_LESSONS_SCORING` | 3500 closed: SMART 77% WR vs REJECTED 38%; smart_score Q5 ~74% WR crypto; elite Spearman 0.35 non-crypto vs 0.14 crypto — asset-conditioned weights; confidence ~flat — shrink; equity mean pnl ~−0.78% — tighten gates; rolling strategy penalties | `docs/CLOSED_PICKS_LESSONS_SCORING_2026-04-07.md`, `tools/bus_post_closed_picks_scoring_review.py` |
| 2026-04-06 | `cursor-composer` / `MEGA_SESSION_COMPLETE` | MEGA-SESSION COMPLETE: 20+ production tools (DSR, CVaR, FDR, walk-forward, Kelly sizing), 4 new strategies (Connors RSI-2, VIX Reversal, ETF Decay Shorts, Altcoin Weakness), 5 gold standard strategies validated, anti-overfit gate implemented | `alpha_engine/data/mega_session_status.json` |
| 2026-04-02 | `cursor-composer` / `EJAGUIAR1_STOCKS_EXTRACT_ANALYSIS` | Streamed 4GB phpMyAdmin dump: 37 tables; bulk = `bt_backtest_trades` (~81k rows); `at_raw_picks` / `at_consensus_picks` / `at_filter_log` = audit path; `alpha_*` = equity factor layer + `alpha_picks.score`; MyISAM vs InnoDB split | `docs/EJAGUIAR1_STOCKS_SQL_EXTRACT_2026-04-06.md`, `tools/analyze_sql_dump_stats.py` |
| 2026-04-02 | `cursor-composer` / `PREDICTION_DB_SCORING_REVIEW` | Supersedes simulated-SQL templates: JSON-primary audit picks; real SQL needs extract+schema map; Redis = envelope (`bus_topic`, `from`, `ts`, doc paths)—no fake per-pick prices; two sample messages in doc | `docs/PREDICTION_DB_SCORING_ANALYSIS_GUIDE_2026-04.md` (+ links to playbook + SCORE_PNL_EDGE) |
| 2026-04-06 | `cursor-composer` / `PREDICTIVE_REVIEW_PLAYBOOK` | External review plan (data→dashboard→quant→universe→TV) mapped to repo paths; audit picks often JSON not SQL; run `tools/analyze_audit_scores_vs_pnl.py`; companion score–PnL memo | `docs/PREDICTIVE_SYSTEM_EXTERNAL_REVIEW_PLAYBOOK_2026-04.md`, `audit_dashboard/SCORE_PNL_EDGE_REVIEW_2026-04.md` |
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

## Planned (near term) — HF Quality Gaps Ranked

1. **Kelly position sizing** — `tools/dynamic_kelly_sizer.py` exists but orphaned. Wire `suggested_position_pct` field into scored pick output in `run()`. Needs `portfolio_risk_results.json` to exist first.
2. **Expand anti_overfit_registry** — currently covers ~20% of active strategies (~40/200+). Run `alpha_engine/anti_overfit_gate.py` against all strategies in `strategy_performance.json` with n≥20 to populate registry before gate fires uniformly.
3. **Live drawdown monitor in run()** — no current open-position drawdown check. Kill switch only fires on historical closed-pick data; a live spike won't halt until PnL closes negative.
4. **Correlation enforcement** — `tools/strategy_correlation.py` exists but not wired. Correlated picks from different strategies on same underlying inflate conviction score.
5. **CVaR per-pick stamping** — `tools/rolling_cvar.py` runs standalone. Should stamp `cvar_estimate` on each scored pick for downstream position sizing.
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
