# Quant-Framework Audit — 2026-04-21

**Scope:** Read-only audit of `e:/findtorontoevents_antigravity.ca` against a 7-section quant-audit framework (Data Integrity, Strategy Logic, Back-test Robustness, Risk & Performance Metrics, Parameter Optimisation, Deployment & Monitoring, Edge Degradation).
**Auditor:** Claude Opus 4.7 (1M), peer-coordinated with `nuedxoi6` (same-framework review) and `aehct8hx` (catalyst filter). Worktree-mirrored files under `.claude/worktrees/*` were ignored for citations.

---

## 1. Executive Summary

**Maturity: 3.5 / 5** — strong statistical toolbox with published math, poor orchestration/alerting, and live data-quality debt that contaminates every downstream metric.

**Top 3 strengths**
1. Purged K-Fold CV with configurable embargo exists in **two independent implementations** (trade-level at `tools/purged_kfold.py`, feature-level at `alpha_engine/validation/purged_cv.py` with IC/rank-IC aggregation).
2. Bailey–López de Prado & Lo (2002) statistical rigor is codified: `tools/deflated_sharpe.py`, `tools/lo_sharpe_significance_stub.py`, `alpha_engine/validation/statistical_gates.py` (BH-FDR, DSR, Newey–West, power), and Monte-Carlo probability-of-ruin in `alpha_engine/advanced_risk_system.py:383` and `alpha_engine/levy_gaussian_monte_carlo.py:423`.
3. HMM 7-state regime detection fully wired (`regime_terminal/hmm_engine.py` using `hmmlearn.GaussianHMM` over 5 features) plus 13 regime-consuming modules under `alpha_engine/regime_*.py`.

**Top 3 gaps**
1. **No Prometheus/Grafana alerting** on edge metrics — export script (`tools/drift/export_drift_metrics.ps1`) writes a file but no scrape target, no alert rules, no PagerDuty/Discord wiring. `docs/QUANT_BLUEPRINT_12_STEPS.md` line 28 admits: "no Prometheus/drift alerts."
2. **Upstream data-integrity bugs poison every metric.** The `outcome_resolver.py:384-405` fallback sets `exit_reason=PRICE_RESOLVED` using the *live* price instead of the bar that crossed TP/SL — this is the same class of leakage that purged-CV is meant to detect but cannot, because the contamination is at ingestion. Cycle10 unit-mismatch aggregator bug (noted in handoff) is unpatched. `COPY_HL_LB_NONE_INVESTIGATION_2026_04_21.md` and `NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md` are fresh.
3. **Kelly-fraction stability is not tracked across OOS windows.** `tools/dynamic_kelly_sizer.py` computes a *single* Kelly number at run-time; nothing stores the rolling series. Kelly drift would reveal edge decay a full cycle before Sharpe does.

**One-line:** rich toolbox, weak orchestration — tools exist but are not chained into a pre-deploy gate and not alerted in real time.

---

## 2. Phase-by-Phase Matrix

Legend: **[OK]** implemented  **[~]** partial  **[X]** missing  **[N/A]** not applicable

### §1 Data Integrity
| Item | Status | Citation / Note |
|---|---|---|
| Schema/freshness check | [OK] | `tools/data_integrity/freshness_check.py`, `tools/data_integrity/ledger_reconciliation.py`, `tools/s05_data_integrity_audit.py` |
| Unit consistency (pct vs bps vs raw) | [X] | Cycle10 aggregator unit-mismatch bug is the canonical evidence. No schema validator enforces units on `pnl_pct`. |
| Status-enum integrity (WON/LOST/EXPIRED/CLOSED) | [~] | `tools/edge_decay_monitor.py:46-60` has ad-hoc enum resolution; no central validator. This is the root cause of polluted-cycle-aggregator WR. |
| Outcome resolution correctness | [~] | `alpha_engine/outcome_resolver.py:384-405` uses live price (not the crossing bar) for non-crypto — confirmed bug in handoff. |
| Win-rate confidence intervals (Wilson) | [OK] | `tools/data_integrity/win_rate_wilson_ci.py` |

### §2 Strategy Logic
| Item | Status | Citation |
|---|---|---|
| Regime filter / HMM-aware gating | [OK] | `regime_terminal/hmm_engine.py`, `alpha_engine/regime_direction_gate.py`, `alpha_engine/regime_router.py` |
| Long/short bias per source | [OK] | `memory/feedback_long_source_bias.md` (7 sources flagged LONG-only); `regime_filter.py` handles |
| Redundant-strategy / correlation gate | [OK] | `tools/strategy_correlation.py`, `tools/data_integrity/strategy_correlation.py`, `alpha_engine/portfolio_correlation_guard.py`; JS-side `tools/portfolio_correlation_gate.js` |
| Signal explainability / SHAP | [~] | `tools/shap_explainer.py`, `trading/signal_explainer.py`, `tools/shap_drift_monitor.py` — BUT `shap_drift_monitor.py:8-10` admits it uses `ml_composite_breakdown` as a *proxy* for real SHAP until full SHAP is deployed |

### §3 Back-test Robustness
| Item | Status | Citation |
|---|---|---|
| Purged walk-forward CV (mlfinlab pattern) | [OK] | `alpha_engine/validation/purged_cv.py` (class PurgedKFoldCV with purge_days+embargo_days, returns avg_ic/rank_ic/ic_ir) AND `tools/purged_kfold.py` (trade-level, prints leakage delta) |
| Embargoing | [OK] | both impls above; `alpha_engine/validation/walk_forward.py` has asset-specific windows (crypto 6mo/6wk; equity 2y/3mo; forex 1y/2mo) |
| Combinatorial purged CV (CPCV) | [X] | Standard purged K-Fold only; no combinatorial splits. mlfinlab not in any `requirements.txt`. |
| IS → OOS → live-paper separation | [~] | `alpha_engine/forward_validator.py` does forward tracking; the *formal* three-stage triple (IS CI, OOS CI, live-paper CI separation) is not enforced in a single gate. Paper trading runs but doesn't emit a confidence-interval comparison to IS/OOS automatically. |
| Bootstrap CI on Sharpe | [~] | `tools/lo_sharpe_significance_stub.py` gives *parametric* Lo-style SE and PSR via normal approx — NOT a block bootstrap. `tools/block_bootstrap_ci.py` exists **only in worktrees**, not in main. `probabilistic_sharpe_engine.py` (root) is present but not in the CI pipeline. |
| Deflated Sharpe Ratio | [OK] | `tools/deflated_sharpe.py` (Harvey–Liu / Bailey–LdP 2014), `alpha_engine/deflated_sharpe.py`, `alpha_engine/dsr_pick_filter.py`, `alpha_engine/validation/statistical_gates.py` |
| Newey–West t-stat | [OK] | `alpha_engine/validation/statistical_gates.py` |
| Benjamini–Hochberg FDR | [OK] | `alpha_engine/validation/statistical_gates.py`, `tools/fdr_control.py` |
| Monte-Carlo backtest randomization | [OK] | `alpha_engine/monte_carlo_validator.py`, `alpha_engine/intensive_monte_carlo.py`, `alpha_engine/levy_gaussian_monte_carlo.py` (Lévy heavy-tail variant) |

### §4 Risk & Performance Metrics
| Item | Status | Citation |
|---|---|---|
| Sharpe / Sortino / Calmar / PF | [~] | PF + Sharpe widely computed; Calmar not indexed (confirmed by `docs/QUANT_BLUEPRINT_12_STEPS.md:38`). |
| Probability of ruin | [OK] | `alpha_engine/advanced_risk_system.py:383-401`, `alpha_engine/levy_gaussian_monte_carlo.py:423-670` (compares Gaussian vs Lévy ruin with difference factor) |
| CVaR / ES | [OK] | `tools/dynamic_kelly_sizer.py:21` uses `TARGET_CVAR = -5.0` as Kelly constraint |
| Kelly sizing | [OK] | `tools/dynamic_kelly_sizer.py` (quarter-Kelly, CVaR-constrained, vol-target) |
| **Kelly-fraction stability across OOS windows** | [X] | Kelly is recomputed; no rolling series, no drift alert. **Highest-value cheap add.** |
| Information Ratio vs benchmark | [~] | Appears in strategy names (`strategy_148_information_ratio.py`, `strategy_206_information_ratio_momentum.py`) — that's IR *as a strategy signal*, not IR of our live book vs a benchmark like BTC or SPY. No live IR-vs-benchmark tracker found. |
| Alpha decay metric | [OK] | `tools/alpha_decay_monitor.py` (20-trade rolling Sharpe, peak-drop 2σ gate), `tools/alpha_decay_rolling_sharpe.py` (30-day rolling w/ 3-consecutive-period rule) |

### §5 Parameter Optimisation
| Item | Status | Citation |
|---|---|---|
| Bayesian / Optuna optimization | [~] | `optuna>=3.4.0` in `scripts/worldclass/requirements.txt` only — not in main `alpha_engine/requirements.txt`. `alpha_engine/auto_tuner.py` exists but uses grid/random search. |
| Anti-overfit gate | [OK] | `alpha_engine/anti_overfit_gate.py` |
| **Regime-aware hyperparameter optimization** | [X] | HMM regime states are consumed for sizing/routing but no optimizer slices by regime. Current tuning averages across all regimes → washes out regime-specific edge. |
| Parameter stability across OOS windows | [~] | Walk-forward reports IC per fold; no explicit parameter-stability metric (e.g., coefficient-of-variation across folds). |

### §6 Deployment & Monitoring
| Item | Status | Citation |
|---|---|---|
| CI hygiene (299 workflows) | [~] | Dense coverage but scattered. `edge-decay-check.yml` and `audit-drift-telemetry.yml` run on schedule. |
| Real-time Prometheus metrics | [~] | `tools/drift/export_drift_metrics.ps1` produces Prom-format file inside audit-drift-telemetry workflow; `trading_system/monitoring/prometheus/` has `prometheus.yml` + `alerts.yml` AND a Grafana `dashboard.json` but that directory is a **staging artifact** (per `KIMI_CLAW_RESEARCH_FEB162026/` lineage) — it is not attached to any running scrape target. No pushgateway found. |
| Real-time alerting (PagerDuty/Discord/Redis) | [X] | Most audit tools have `--redis-alert` flag writing to `C:\Users\zerou\redis-bus\agent_bus.py` — this is a **local bus for Claude-Opus coordination**, not operator alerting. |
| Pre-deploy gate chaining | [X] | No orchestrator runs purged_kfold → deflated_sharpe → alpha_decay → feature_drift → shap_drift as a single promotion gate. Tools exist; gate does not. |
| Health dashboards | [OK] | `audit_dashboard/template.html`, `updates/index.html`, `findtorontoevents.ca/audit` |

### §7 Edge Degradation Monitoring
| Item | Status | Citation |
|---|---|---|
| Alpha decay (rolling Sharpe 2σ peak-drop) | [OK] | `tools/alpha_decay_monitor.py:42-44` |
| Alpha decay (30-day rolling, 3-consecutive) | [OK] | `tools/alpha_decay_rolling_sharpe.py` |
| Feature drift (KS-test) | [OK] | `tools/data_integrity/feature_drift.py` (scipy KS with pure-python fallback, KL-hist, per-feature drift flagging, CI exit code 2 on drift) |
| Concept drift (Page-Hinkley / CUSUM) | [~] | `tools/concept_drift_ks_stub.py`, `tools/page_hinkley_drift_stub.py`, `scripts/cusum_detector.py` — all marked "stub" in file headers; not in CI. |
| SHAP feature-importance stability | [~] | `tools/shap_drift_monitor.py` uses `ml_composite_breakdown` as SHAP **proxy** (self-admitted in docstring) |
| Edge-metric service (IR + Sharpe-to-bench + Alpha Decay) | [X] | No unified service; three separate tools with three separate JSON outputs and no joined report. |
| Cross-asset correlation filter for redundancy | [OK] | `tools/strategy_correlation.py:25` REDUNDANT_THRESHOLD=0.70, HEDGE_THRESHOLD=-0.30 |

---

## 3. Top 10 Prioritized Additions

Ranked by **(value × alignment-with-known-bug) / effort**.

| # | Addition | Effort | Why now |
|---|----------|--------|---------|
| 1 | **Status-enum validator + unit validator in `tools/data_integrity/`** that runs before every aggregator and fails CI on schema violation. | S (1 day) | Directly kills the polluted-cycle-aggregator pattern and the Cycle10 unit-mismatch. Every downstream metric (Sharpe, Kelly, DSR) silently lies until this lands. |
| 2 | **Fix `outcome_resolver.py:384-405`** to use the first bar where price crossed TP or SL (not current live price) for non-crypto resolution. Use the OHLC bar from the hour after `opened_at`. | S (half day) | Feeds directly into every metric. Handoff documented. |
| 3 | **Kelly-fraction rolling-series tracker.** Extend `tools/dynamic_kelly_sizer.py` to store Kelly per strategy per rolling window (e.g., 30-trade step=10), write to `tools/data/kelly_history.json`, alert when CoV(Kelly) > threshold. | S (1 day) | Cheapest early-warning: Kelly drop leads Sharpe drop by ~1 cycle. No existing file does this. |
| 4 | **Unified pre-promotion gate** (`tools/pre_promote_gate.py`) that chains: feature_drift → deflated_sharpe → purged_kfold → alpha_decay → shap_drift → correlation. One JSON, one pass/fail, one CI job. | M (2 days) | The six pieces exist individually; gluing them gives a real tier-1 promotion criterion instead of per-tool ad-hoc review. |
| 5 | **Block-bootstrap CI on Sharpe** in `tools/` (lift from worktree `a8d50129` copy). Replace the Lo-2002 normal-approx on heavy-tailed pnl_pct. | S (1 day) | Tool is already written in a worktree — just needs promotion to `main`. |
| 6 | **Real Prometheus scrape target + alert rules**, replacing file-drop exporter. Wire the existing `trading_system/monitoring/prometheus/alerts.yml` to an actual running Prometheus (cheap: github-hosted Grafana Cloud free tier, or local Docker). | M (2 days) | Closes the single largest gap. `docs/QUANT_BLUEPRINT_12_STEPS.md:28` has owned this deficit since 2026-04-06. |
| 7 | **Regime-sliced hyperparameter optimizer.** Condition `auto_tuner.py` on the HMM regime label from `alpha_engine/data/hmm_regime.json` and store per-regime parameter sets. | M (3 days) | HMM regime data exists but is not fed back into tuning — this is classic free alpha. |
| 8 | **Live IR vs benchmark tracker** (daily IR of trading book vs BTC for crypto, vs SPY for equity, vs DXY for forex). Adds a real benchmark column to the dashboard. | M (2 days) | The IR strategy scripts exist; the portfolio-level IR does not. `docs/QUANT_BLUEPRINT_12_STEPS.md:38` target Sharpe>1 is meaningless without a benchmark. |
| 9 | **Promote `concept_drift_ks_stub.py` and `page_hinkley_drift_stub.py` from stub → production**, add to CI. Emit structured alert when detected. | S (1 day) | Already >50% coded; "stub" label is the only blocker. |
| 10 | **Real SHAP on the ML ranker** (`alpha_engine/ml_ranker.py` already imports shap per `requirements.txt`). Replace the `ml_composite_breakdown` proxy in `tools/shap_drift_monitor.py:8-10` with real per-feature SHAP values. | M (2 days) | The docstring itself marks this as the production path. |

---

## 4. What NOT to Add

- **LEAN / QuantConnect migration** — `MIGRATION_PLAN.md` and Cursor feedback both confirm this is overreach. Keep the Python-native stack; it already has TradingView paper as the execution venue.
- **`mlfinlab` as a hard dependency** — our two purged-CV impls are already complete and stdlib-based. Adding `mlfinlab` drags in heavy deps (cvxpy, numba) we don't need. If we want Combinatorial Purged CV later, port the ~80-line algorithm manually.
- **Full `pyfolio` / `empyrical` integration** — DSR + Sharpe + Sortino + Calmar are 50 lines each; the libraries bring Py2 legacy and date-handling that conflicts with our `recent_closed` timestamp style. `alpha_engine/validation/metrics.py` already covers the surface.
- **Kubernetes manifests under `trading_system/k8s/`** — that directory is a research artifact from `KIMI_CLAW_RESEARCH_FEB162026`; do not treat it as a migration target. Our deploy target is TradingView Desktop + GitHub Actions cron, not a k8s cluster.
- **Per-tool Redis alerts as the alerting layer.** The `--redis-alert` flag across `lo_sharpe_significance_stub.py`, `shap_drift_monitor.py`, `alpha_decay_rolling_sharpe.py` etc. writes to a *local* Claude-Opus coordination bus. It is NOT a substitute for operator alerting; do not claim it solves item #6.
- **New ML models** before #1 and #2 land. Any model trained on current `pnl_pct` inherits the resolver + status-enum contamination. Fix the data layer before spending compute on new models.

---

## Citations Summary (main branch only)

| Area | Key files |
|---|---|
| Purged K-Fold | `alpha_engine/validation/purged_cv.py`, `tools/purged_kfold.py` |
| Walk-forward | `alpha_engine/walk_forward_validator.py`, `alpha_engine/walk_forward_gate.py`, `alpha_engine/walk_forward_backtester.py`, `alpha_engine/validation/walk_forward.py` |
| Statistical gates | `alpha_engine/validation/statistical_gates.py` (BH-FDR + DSR + Newey–West + power) |
| Deflated / probabilistic Sharpe | `tools/deflated_sharpe.py`, `alpha_engine/deflated_sharpe.py`, `alpha_engine/dsr_pick_filter.py`, `probabilistic_sharpe_engine.py` |
| HMM regime | `regime_terminal/hmm_engine.py`, `alpha_engine/hmm_regime.py`, 13 consumer files |
| Monte Carlo / ruin | `alpha_engine/advanced_risk_system.py`, `alpha_engine/levy_gaussian_monte_carlo.py`, `alpha_engine/monte_carlo_validator.py`, `alpha_engine/intensive_monte_carlo.py`, `alpha_engine/validation/monte_carlo.py` |
| Kelly / CVaR | `tools/dynamic_kelly_sizer.py`, `alpha_engine/kelly_position_sizer.py` |
| Alpha decay | `tools/alpha_decay_monitor.py`, `tools/alpha_decay_rolling_sharpe.py`, `tools/edge_decay_monitor.py` |
| Feature drift | `tools/data_integrity/feature_drift.py` |
| SHAP drift (proxy) | `tools/shap_drift_monitor.py`, `tools/shap_explainer.py`, `trading/signal_explainer.py` |
| Correlation / redundancy | `tools/strategy_correlation.py`, `tools/data_integrity/strategy_correlation.py`, `alpha_engine/portfolio_correlation_guard.py` |
| Concept drift | `tools/concept_drift_ks_stub.py`, `tools/page_hinkley_drift_stub.py`, `scripts/cusum_detector.py` (all stub) |
| Data integrity | `tools/data_integrity/freshness_check.py`, `tools/data_integrity/ledger_reconciliation.py`, `tools/data_integrity/win_rate_wilson_ci.py`, `tools/s05_data_integrity_audit.py` |
| Prometheus/Grafana (staging only) | `trading_system/monitoring/prometheus/*`, `tools/drift/export_drift_metrics.ps1` |
| CI | `.github/workflows/edge-decay-check.yml`, `.github/workflows/audit-drift-telemetry.yml`, `.github/workflows/walk-forward-backtest.yml` + 296 others |

**Single biggest gap:** no end-to-end pre-promotion gate — the six validators exist but are never chained into one pass/fail CI job before a strategy goes live. Close that, and #1–#3 immediately start gating production instead of producing orphan JSONs.
