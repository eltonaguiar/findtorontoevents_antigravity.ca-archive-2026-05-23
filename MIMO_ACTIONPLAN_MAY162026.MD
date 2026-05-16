# MIMO ACTION PLAN — May 16, 2026

**Generated:** 2026-05-16T04:00Z  
**Source:** Cross-validated against live `main` branch (commit `4a67e6d7b6`) + 4 parallel codebase audits  
**Repo:** `eltonaguiar/findtorontoevents_antigravity.ca`

---

## Executive Summary

Cross-referenced all 4 daily_ideas files (`ghcopilot_auto`, `nvidia`, `Kilocode_laguna`, `KimiCode`) against the live codebase. Of **28 unique action items** identified across the files, **12 are already done**, **1 is deprecated**, **1 is partially done**, and **14 remain actionable**.

Additionally, audited **18 platform categories** (data ingestion, feature engineering, model training, model registry, model serving, drift detection, backtesting, explainability, security, compliance, auth/RBAC, UI/UX, observability, IaC, testing, cost/performance, backup/DR, documentation) against the live codebase. This produced **22 additional action items** across all priority levels.

**Total: 7 PRs (from daily_ideas) + 22 platform action items = 29 items across 4 execution weeks.**

### Execution Status (Updated 2026-05-16 05:30 UTC)

| PR | Status | Notes |
|----|--------|-------|
| PR1: mysql-sync hardening | **DONE** | Committed to main (`a09bb16648`). Silent fail removed, 3-retry loop added. |
| PR2: trading_picks indexes | **DONE** | Committed to main (`e4d3c1e00e`). 5 composite indexes added. |
| PR3: at_pick_outcomes table | **DONE** | Already in `mysql_schema.sql:271-285` (prior commit). Resolver wiring in `47b5f56272`. |
| PR4: Secret name consistency | **DONE** | Commit `8f41015a51` (comment update) + `dcb1c4aa98` (Python tools + 4 workflows fully wired). |
| PR5: env_check.py + docs | **DONE** | Committed to main (`aaceb87bc9`). Script + setup docs created. |
| PR6: Remove deprecated thresholds | **DONE** | File already deleted in prior commit. |
| PR7: FOREX duplicate gate | **DONE** | Gate is clean (no duplicate, no fail-open). No changes needed. |

**All 7 daily_ideas PRs are resolved. 4 GitHub PRs (#1096-1099) were opened then closed as redundant (changes landed via direct commits).**

---

## Validation Matrix

| # | Action Item | Source File(s) | Status | Evidence |
|---|------------|---------------|--------|----------|
| 1 | mysql-trading-sync.yml silent fail removal | KimiCode, Kilocode | **DONE** | Commit `a09bb16648` — retry loop + hardcoded password removed |
| 2 | at_pick_outcomes table | KimiCode | **DONE** | Commit `47b5f56272` — table in schema + resolver wired |
| 3 | Composite indexes on trading_picks | KimiCode | **DONE** | Commit `e4d3c1e00e` — 5 composite indexes added |
| 4 | ejaguiar1_backtests DB split | KimiCode, Kilocode | **DONE** | `mysql_client.py:47-62` + 2 workflows |
| 5 | FOREX_HARD_DISABLE | Kilocode | **DONE** (defect: duplicate gate) | `config.py:270` |
| 6 | CRYPTO hour filter | Kilocode | **DONE** | `score_booster.py:538-566` + 3 modules |
| 7 | Prediction anomaly detector | KimiCode | **DONE** | 693 lines, 5 modules, JSON output |
| 8 | mysql_client.py connection pool | KimiCode | **DONE** | Queue pool, retry, backoff |
| 9 | DB_PASS_BACKTESTS in workflows | KimiCode | **DONE** | 3 workflows + mysql_client.py |
| 10 | per_asset_thresholds.json deprecation | KimiCode | **DEPRECATED** | Zero readers, replaced by `hf_quality_gates.json` |
| 11 | PR #1030 / money_ready_filter.js | KimiCode | **PARTIAL** | File exists, PR #1030 CLOSED not merged |
| 12 | db_health_check | Kilocode | **DONE** | `tools/db_health_check.py` (527 lines) |
| 13 | env_check.py | KimiCode | **DONE** | Commit `aaceb87bc9` — `tools/env_check.py` created |
| 14 | docs/MYSQL_ENV_SETUP.md | KimiCode | **DONE** | Commit `aaceb87bc9` — `docs/MYSQL_ENV_SETUP.md` created |
| 15 | db-freshness-guardian.yml | KimiCode | **DONE** | Hourly, RED/YELLOW/GREEN thresholds |
| 16 | cross-db-audit.yml | KimiCode | **DONE** | Daily orphan strategy detection |
| 17 | no-stale-db-passwords.yml | KimiCode | **DONE** | PR-blocking, checks 2 hardcoded passwords |
| 18 | prediction-quality-tracker | KimiCode | **DONE** (JSON, not MySQL) | Hourly, commits `prediction_quality_history.json` |
| 19 | outcome-resolver.yml | KimiCode | **DONE** | Hourly, resolves TP/SL/time exits |
| 20 | walkforward-gate.yml | KimiCode | **DONE** | PR-blocking, diff-aware |
| 21 | secret-scan.yml | KimiCode | **DONE** | Gitleaks on PR + push |
| 22 | PR guardrails (composite) | KimiCode | **DONE** | 6 workflows cover credentials/conflicts/tests |
| 23 | FOREX blocklist MySQL trigger | Kilocode | **NOT DONE** | `tools/block/` and `tools/admin/` don't exist |
| 24 | PEAD equity wiring | Kilocode | **DONE** (shadow mode) | `pead_equity.py` exists, shadow sidecar in production_scanner |
| 25 | Sync retry logic | KimiCode | **DONE** | `mysql-trading-sync.yml` has 3-attempt retry loop with exponential backoff |
| 26 | Secret name consistency | KimiCode | **DONE** | Commit `dcb1c4aa98` — cross_db_consistency.py + db_freshness_check.py now use db_env resolution chain; all 4 DB workflows inject DB_PASS_STOCKS + DB_PASS_BACKTESTS as canonical names |
| 27 | NVIDIA GPU/CUDA integration | nvidia | **N/A** | Not applicable to this codebase |
| 28 | Strategy emission monitor | ghcopilot | **NOT DONE** | No daily emission/dormancy report |

---

## PR Plan (7 PRs, ordered by priority)

### PR 1: mysql-trading-sync Hardening [P0]

**Branch:** `fix/mysql-sync-hardening`  
**Files:** `.github/workflows/mysql-trading-sync.yml`  
**Risk:** Low (workflow-only change)

Changes:
- Remove `|| echo "MySQL sync failed (non-fatal)"` from line 43
- Add retry loop: 3 attempts with 5s/15s/45s exponential backoff
- On final failure: create GitHub Issue via `actions/github-script`
- Increase `timeout-minutes` from 10 to 15
- Remove hardcoded `'stocks'` fallback password (line 41)
- Use `secrets.MYSQL_PASSWORD || secrets.AUDIT_DB_PASS` only

```yaml
run: |
  for i in 1 2 3; do
    python alpha_engine/mysql_trading_sync.py && break
    echo "Attempt $i failed, retrying in $((5 * i))s..."
    sleep $((5 * i))
  done
  if [ $? -ne 0 ]; then
    echo "::error::MySQL sync failed after 3 retries"
    exit 1
  fi
```

**Acceptance:** Workflow fails visibly on DB outage; retries recover transient failures.

---

### PR 2: trading_picks Composite Indexes [P0]

**Branch:** `fix/trading-picks-indexes`  
**Files:** `alpha_engine/mysql_trading_sync.py` (add index creation after table creation)  
**Risk:** Low (additive DDL, IF NOT EXISTS)

Add after the existing `CREATE TABLE IF NOT EXISTS` block (~line 88):
```sql
CREATE INDEX IF NOT EXISTS idx_tp_strategy_status ON trading_picks(strategy, status);
CREATE INDEX IF NOT EXISTS idx_tp_asset_status ON trading_picks(category, status);
CREATE INDEX IF NOT EXISTS idx_tp_created ON trading_picks(created_at);
CREATE INDEX IF NOT EXISTS idx_tp_closed ON trading_picks(closed_at);
CREATE INDEX IF NOT EXISTS idx_tp_confidence ON trading_picks(confidence);
```

**Acceptance:** `SHOW INDEX FROM trading_picks` shows 5 new composite indexes.

---

### PR 3: at_pick_outcomes Table + Resolver Wire [P0]

**Branch:** `feat/pick-outcomes-table`  
**Files:** `audit_trail/mysql_schema.sql`, `alpha_engine/outcome_resolver.py`  
**Risk:** Medium (new table + resolver modification)

1. Add `at_pick_outcomes` DDL to `audit_trail/mysql_schema.sql`:
```sql
CREATE TABLE IF NOT EXISTS at_pick_outcomes (
    pick_id CHAR(36) PRIMARY KEY,
    symbol VARCHAR(50),
    strategy VARCHAR(200),
    asset_class VARCHAR(20),
    status ENUM('OPEN','WON','LOST','EXPIRED','FLAT'),
    resolution_method ENUM('TP_HIT','SL_HIT','TIME_EXPIRED','MANUAL'),
    pnl_pct DECIMAL(10,4),
    resolved_at DATETIME,
    resolver_version VARCHAR(20),
    INDEX idx_po_status (status),
    INDEX idx_po_strategy (strategy),
    INDEX idx_po_resolved (resolved_at)
);
```

2. Add upsert in `outcome_resolver.py` after each pick resolution
3. Add `--mysql` flag to write outcomes to MySQL (keep JSON as fallback)

**Acceptance:** `SELECT COUNT(*) FROM at_pick_outcomes` returns > 0 after resolver run.

---

### PR 4: Secret Name Standardization [P0]

**Branch:** `fix/secret-name-consistency`  
**Files:** `.github/workflows/db-freshness-guardian.yml`, `.github/workflows/cross-db-audit.yml`  
**Risk:** Low (workflow env var mapping)

Standardize all workflows to use `DB_PASS_BACKTESTS` with `MYSQL_PASSWORD` fallback:
- `db-freshness-guardian.yml` line 43: Change `secrets.DB_BACKTESTS_PASSWORD` to `secrets.DB_PASS_BACKTESTS || secrets.MYSQL_PASSWORD`
- `cross-db-audit.yml` line 45: Same change

**Acceptance:** `grep -rn "DB_BACKTESTS_PASSWORD" .github/workflows/` returns 0 matches.

---

### PR 5: env_check.py + MYSQL_ENV_SETUP.md [P1]

**Branch:** `feat/env-check-docs`  
**Files:** `tools/env_check.py` (new), `docs/MYSQL_ENV_SETUP.md` (new)  
**Risk:** Low (new files only)

`tools/env_check.py`:
- Validates all required env vars are present before running sync
- Checks: `DB_PASS_STOCKS`, `DB_PASS_BACKTESTS`, `MYSQL_PASSWORD` (at least one)
- Exits with clear error message if none found
- Prints which credential source was resolved

`docs/MYSQL_ENV_SETUP.md`:
- Windows setup: `[System.Environment]::SetEnvironmentVariable()`
- GitHub Secrets setup: which secrets to configure
- Fallback chain documentation: `DB_PASS_STOCKS` -> `MYSQL_PASSWORD` -> `AUDIT_DB_PASS`
- Troubleshooting common auth failures

**Acceptance:** `python tools/env_check.py` exits 0 on valid env, exits 1 with helpful message on missing.

---

### PR 6: Remove Deprecated per_asset_thresholds.json [P1]

**Branch:** `chore/remove-deprecated-thresholds`  
**Files:** `config/per_asset_thresholds.json` (delete or add deprecation header)  
**Risk:** Low (zero readers confirmed)

Options:
- **Option A:** Delete the file entirely (zero runtime impact)
- **Option B:** Add `DEPRECATED.md` header pointing to `hf_quality_gates.json`

Recommend **Option A** — dead code removal.

**Acceptance:** File removed; `grep -rn "per_asset_thresholds" *.py *.js` returns 0.

---

### PR 7: FOREX Duplicate Gate Fix [P1]

**Branch:** `fix/forex-duplicate-gate`  
**Files:** `audit_trail/quality_gates.py`  
**Risk:** Low (removing duplicate code)

Per swarm review finding: `FOREX_HARD_DISABLE` gate exists TWICE in `quality_gates.py`, and both use fail-open `except Exception: pass`. Fix:
- Remove the duplicate gate
- Change fail-open to fail-closed (`return False` on exception)

**Acceptance:** Single `FOREX_HARD_DISABLE` check in `quality_gates.py`; exception returns `False`.

---

## Deferred Items (not in this PR batch)

| Item | Reason Deferred | Target Date |
|------|----------------|-------------|
| Prediction quality tracker MySQL migration | JSON approach works; MySQL is optimization | Week 3 |
| Verify predictions MySQL migration | Same as above | Week 3 |
| Strategy emission/dormancy monitor | New feature, needs design | Week 4 |
| FOREX blocklist MySQL trigger | FOREX already hard-disabled; trigger is belt-and-suspenders | When FOREX rehab starts |
| NVIDIA GPU/CUDA | Not applicable to this codebase | N/A |
| money_ready_filter.js deployment | PR #1030 closed; file exists on disk but deployment status unclear | Needs manual verification |

---

## Execution Order

```
PR 1 (sync hardening) ──┐
PR 2 (indexes)          ├── Can run in parallel
PR 4 (secret names)     ──┘
                         │
PR 3 (outcomes table) ──── Depends on PR 2 (indexes)
                         │
PR 5 (env check)     ──── Independent
PR 6 (deprecate)     ──── Independent
PR 7 (forex gate)    ──── Independent
```

**Target:** All 7 PRs merged by 2026-05-18 EOD.

---

## Expanded Platform Audit: 18 Categories

Beyond the daily_ideas items above, the following categories were audited against the live codebase. Each shows what EXISTS, what's MISSING, and concrete action items.

---

### Category 1: Data Ingestion & Validation

**Status: EXISTS (substantial) — gaps in multi-source alignment**

| Component | Status | Evidence |
|-----------|--------|----------|
| Binance OHLCV | DONE | `alpha_engine/data_ingest/market_ohlcv.py` — spot + futures, Parquet storage |
| Yahoo Finance | DONE | `alpha_engine/data/price_loader.py` — batch download, 24h staleness cache |
| Macro factors | DONE | `alpha_engine/data_ingest/macro_factors.py` — BTC dominance, Fear&Greed, FRED |
| Order book depth | DONE | `alpha_engine/data_ingest/orderbook_depth.py` — Binance real-time |
| Economic calendar | DONE | `alpha_engine/finnhub_events.py` — FOMC, CPI, NFP |
| CFTC COT data | DONE | `tools/cftc_cot_fetcher.py` + `alpha_engine/cot_positioning.py` |
| Copy trader scrapers | DONE | `copy_trader_intel/` — 30+ exchange scrapers |
| Data quality gates | DONE | `alpha_engine/data_validator.py` + `data_quality_gates.yaml` + `feed_hygiene.py` |
| Alpha Vantage | **MISSING** | Referenced in docs only, no production code |
| Polygon.io | **MISSING** | Referenced in docs only |
| IEX Cloud | **MISSING** | Key slot exists in STOCKSUNIFY, no fetcher |
| Cross-source timestamp alignment | **MISSING** | Each source stores independently; no common clock |
| Ingestion-time outlier detection | **MISSING** | `data_validator.py` checks NaN/gaps but not z-score outliers |

**Action Items:**
- [ ] **A1.1** Add cross-source timestamp alignment module (`alpha_engine/data_ingest/timestamp_aligner.py`) that normalizes all sources to UTC-second precision before storage
- [ ] **A1.2** Add statistical outlier detection at ingestion boundary (z-score > 5 on returns) in `data_validator.py`
- [ ] **A1.3** Evaluate Alpha Vantage or Polygon.io integration for US equity fundamentals (low priority — yfinance covers basics)

---

### Category 2: Feature Engineering & Store

**Status: EXISTS (rich) — gaps in registry and online serving**

| Component | Status | Evidence |
|-----------|--------|----------|
| Feature Factory (14 families) | DONE | `alpha_engine/features/factory.py` — momentum, volatility, volume, regime, etc. |
| Pick Feature Store | DONE | `audit_trail/pick_feature_store.py` — 18 ML scores + 13 indicators per pick |
| Feature Populator (real-time) | DONE | `alpha_engine/feature_populator.py` — ~20 features at pick creation |
| Feature health monitoring | DONE | `alpha_engine/feature_health.py` + `feature_stability_monitor.py` |
| Batch feature store | DONE | `feature_store/build_features.py` — Parquet materialization |
| Centralized feature registry | **MISSING** | Features scattered across 4+ locations; no YAML/JSON manifest |
| Online feature serving (Redis) | **MISSING** | Real-time path recomputes from scratch each time |
| Cross-asset feature alignment | **MISSING** | Features computed per-asset; no cross-asset correlation matrix |

**Action Items:**
- [ ] **A2.1** Create `config/feature_registry.yaml` — single manifest listing all features, schemas, data lineage, and owning module
- [ ] **A2.2** Evaluate Redis feature cache for hot features (RSI, volume ratio, ATR) to avoid recomputation — low priority, only if latency becomes an issue

---

### Category 3: Model Training & CI

**Status: EXISTS (well-automated) — gaps in regression gates and HPO**

| Component | Status | Evidence |
|-----------|--------|----------|
| ML auto-training (6h) | DONE | `ml-model-autotraining.yml` — consensus + signal quality models |
| Crypto model training (daily) | DONE | `train_crypto_models.yml` — XGBoost v3.1 ensemble |
| Battleground retrain (daily) | DONE | `ml-battleground-retrain.yml` — Systems A/B/C |
| Monthly full retrain | DONE | `ml-monthly-retrain.yml` — bootstrap + drift reset |
| Feedback retrain (12h) | DONE | `ml-feedback-retrain.yml` — learns from closed trades |
| Walk-forward trainer | DONE | `ml_crypto_predictor/enhanced_models/v4_trainer.py` — purged CV, deflated Sharpe |
| Model performance regression gate | **MISSING** | Training commits models regardless of whether new > old |
| Hyperparameter optimization | **MISSING** | Configs hardcoded in Python dicts; no Optuna/Ray Tune |

**Action Items:**
- [ ] **A3.1** Add regression gate to `ml-model-autotraining.yml`: compare new model WR/PF against previous; skip commit if regression > 5%
- [ ] **A3.2** Evaluate Optuna integration for XGBoost hyperparameter sweeps (triggered monthly, not on every PR)

---

### Category 4: Model Versioning & Registry

**Status: PARTIAL — file-based rotation exists, no centralized registry**

| Component | Status | Evidence |
|-----------|--------|----------|
| File-based model rotation | DONE | `ml_battleground/shared/model_versioning.py` — candidate/production/previous |
| Git-based versioning | DONE | Model files committed to repo; git history = version log |
| Model staleness monitoring | DONE | `tools/assert_model_freshness.py` + `ml-staleness-watchdog.yml` |
| MLflow / W&B registry | **MISSING** | No `mlflow` imports; no experiment tracking server |
| External artifact store (S3) | **MISSING** | Models live in git repo; no external binary store |

**Action Items:**
- [ ] **A4.1** Add training metadata JSON to each model commit (hyperparams, dataset snapshot SHA, metrics, git commit) — this is the low-cost version of a model registry
- [ ] **A4.2** Evaluate MLflow for experiment tracking if model count exceeds 20 active models (currently ~12)

---

### Category 5: Model Serving & API

**Status: PARTIAL — batch JSON deployment, no real-time API**

| Component | Status | Evidence |
|-----------|--------|----------|
| A/B testing API | DONE | `ab_testing_agent/api.py` — Flask REST for experiment management |
| JSON file deployment | DONE | FTP deployment of `antigravity_ml_live_picks.json` to site |
| Dashboard data generation | DONE | `audit_trail/dashboard_generator.py` — JSON payloads |
| FastAPI prediction endpoint | **MISSING** | No `/predict` or `/score` endpoint |
| Always-on inference service | **MISSING** | Models loaded inline by batch scripts; no serving layer |
| WebSocket prediction stream | **MISSING** | Predictions are batch → JSON → FTP |

**Action Items:**
- [ ] **A5.1** Create minimal FastAPI service (`api/prediction_server.py`) with `/health`, `/predict`, `/batch-score` endpoints — serves as the bridge between models and website
- [ ] **A5.2** Add GitHub Actions workflow to build + deploy the API container (Docker → GHCR → deploy)
- [ ] **A5.3** This is a **significant architectural change** — defer until the batch JSON approach becomes a bottleneck

---

### Category 6: Prediction Monitoring & Drift Detection

**Status: EXISTS (strong) — gaps in feature-distribution monitoring**

| Component | Status | Evidence |
|-----------|--------|----------|
| Anomaly detector (5 modules) | DONE | `alpha_engine/prediction_anomaly_detector.py` — SPC, drift, isolation forest |
| Drift auto-pause gate | DONE | PR #1021 merged — auto-pauses on KS-test drift |
| Prediction quality tracker | DONE | `prediction-quality-tracker.yml` — hourly |
| Outcome resolver | DONE | `outcome-resolver.yml` — hourly TP/SL/time exit |
| Prediction verification | DONE | `alpha-verify-predictions.yml` — every 2h |
| Feature distribution monitoring | **PARTIAL** | `feature_stability_monitor.py` exists but no KS-test on feature histograms |
| Latency logging | **MISSING** | No prediction latency tracking in production |

**Action Items:**
- [ ] **A6.1** Add feature-distribution KS-test to `feature_stability_monitor.py` — alert when feature histogram drifts from training distribution
- [ ] **A6.2** Add timing instrumentation to `feature_populator.py` — log p50/p95/p99 latency per feature computation

---

### Category 7: Back-testing & Simulation Framework

**Status: EXISTS (extensive but fragmented)**

| Component | Status | Evidence |
|-----------|--------|----------|
| Unified backtest framework | DONE | `backtest_framework.py` — Trade/BacktestResult dataclasses, Strategy ABC |
| Walk-forward backtester | DONE | `alpha_engine/walk_forward_backtester.py` — purged CV |
| V4 realistic backtester | DONE | `v4_trainer.py` — CryptoCostModel, deflated Sharpe, Monte Carlo |
| CI-integrated backtests | DONE | `walk-forward-backtest.yml` (weekly), `battleground-mass-backtest.yml` |
| Institutional backtest suite | DONE | 3000 bootstrap sims in walk-forward workflow |
| Unified backtest CLI | **MISSING** | 80+ ad-hoc scripts with no single entry point |
| Backtest result database | **MISSING** | Results stored as individual JSON files; no central query |
| Backtest-to-live parity enforcement | **MISSING** | Live uses `feature_populator.py`; backtests use batch features |

**Action Items:**
- [ ] **A7.1** Create `backtest_cli.py` — unified entry point: `python backtest_cli.py --strategy X --symbols Y --start Z`
- [ ] **A7.2** Add parity test: run same signals through both live and backtest paths, assert identical outputs
- [ ] **A7.3** Create `backtest_results/` SQLite database for centralized result querying

---

### Category 8: Explainability & Reporting

**Status: PARTIAL — SHAP exists but not surfaced to users**

| Component | Status | Evidence |
|-----------|--------|----------|
| SHAP integration | DONE | `trading/signal_explainer.py` — TreeExplainer with fallback |
| Feature importance | DONE | 20+ files use `feature_importances_` |
| Dashboard SHAP plots | **MISSING** | No SHAP summary/force/dependence plots on dashboards |
| Centralized explainability report | **MISSING** | Per-model attribution scattered; no aggregated report |
| Automated PDF/HTML performance reports | **MISSING** | No daily automated report generation |

**Action Items:**
- [ ] **A8.1** Add SHAP summary plot generation to `ml-model-autotraining.yml` — upload as artifact + embed in dashboard
- [ ] **A8.2** Create `tools/daily_performance_report.py` — generates HTML report with P&L, Sharpe, drawdown, feature importance; committed to `reports/`

---

### Category 9: Security & Secrets Management

**Status: EXISTS (strong) — gaps in secret rotation**

| Component | Status | Evidence |
|-----------|--------|----------|
| Secret scanning (Gitleaks) | DONE | `secret-scan.yml` — PR-blocking, diff-aware |
| No-stale-passwords check | DONE | `no-stale-db-passwords.yml` — checks hardcoded passwords |
| `.gitleaks.toml` false-positive suppression | DONE | Allowlists `${{ secrets.X }}` templates |
| Secret rotation workflow | **MISSING** | No automated rotation schedule for DB/API keys |
| Model artifact key scanning | **PARTIAL** | Gitleaks covers general secrets; no specific model-API-key rules |

**Action Items:**
- [ ] **A9.1** Create `secret-rotation-reminder.yml` — monthly cron that creates GitHub Issue reminding to rotate DB passwords and API keys
- [ ] **A9.2** Add `.gitleaks.toml` rules for model-specific API keys (Alpha Vantage, Finnhub, etc.)

---

### Category 10: Compliance & Legal Disclaimers

**Status: EXISTS (disclaimers strong) — gaps in regulatory compliance**

| Component | Status | Evidence |
|-----------|--------|----------|
| NFA disclaimers on dashboards | DONE | All dashboard pages have "NOT FINANCIAL ADVISORY" banners |
| Per-pick disclaimers | DONE | `template.html:3100` — per-pick NFA text |
| Privacy policy (FavCreators) | DONE | `favcreators/docs/privacy.html` — CCPA + GDPR sections |
| Privacy policy (main platform) | **MISSING** | No privacy policy for the financial prediction platform |
| Cookie consent | **MISSING** | No cookie consent mechanism on dashboards |
| Data retention policy | **MISSING** | No documented retention for trading signals/picks |
| SEC/FINRA compliance docs | **MISSING** | No regulatory compliance documentation |

**Action Items:**
- [ ] **A10.1** Create `docs/privacy-policy.md` — cover the main prediction platform (not just FavCreators)
- [ ] **A10.2** Create `docs/data-retention-policy.md` — document how long picks, signals, and logs are retained
- [ ] **A10.3** Add cookie consent banner to audit dashboard if any cookies/tracking are used

---

### Category 11: User Authentication & RBAC

**Status: PARTIAL — sub-products have auth; main dashboard is public**

| Component | Status | Evidence |
|-----------|--------|----------|
| Google OAuth (FavCreators) | DONE | `oauth_return.html` — domain-restricted callback |
| API token auth (backups) | DONE | `DB_SCRIPT_TOKEN` in backup workflow |
| Main dashboard authentication | **MISSING** | `audit_dashboard/index.html` is fully public, no login |
| RBAC (viewer/trader/admin) | **MISSING** | No role-based access anywhere |
| API authentication | **MISSING** | No JWT/session for alpha engine endpoints |
| Rate limiting | **PARTIAL** | 10 Python files implement rate limiting; no API gateway |

**Action Items:**
- [ ] **A11.1** Evaluate whether the audit dashboard NEEDS auth (it's research/educational; public may be intentional)
- [ ] **A11.2** If auth needed: add Cloudflare Access or GitHub OAuth as a simple gate
- [ ] **A11.3** Add rate limiting to any future prediction API endpoints

---

### Category 12: UI/UX & Visualization

**Status: EXISTS (rich dashboard) — no dedicated audit needed**

The audit dashboard (`audit_dashboard/index.html`, 4800+ lines) already has:
- Interactive tables with sorting/filtering
- Color-coded signal strength
- Sparkline charts
- Per-asset-class breakdowns
- High Conviction filter
- Money Ready filter
- Responsive design

**Action Items:**
- [ ] **A12.1** Add ARIA labels to interactive elements for accessibility
- [ ] **A12.2** Evaluate Chart.js/ApexCharts for interactive price history charts (currently tables only)

---

### Category 13: Observability & Alerting

**Status: PARTIAL — reference architecture exists; production lacks structured logging**

| Component | Status | Evidence |
|-----------|--------|----------|
| Prometheus config | DONE | `trading_system/monitoring/prometheus/` — reference architecture |
| Grafana dashboards | DONE | `trading_system/monitoring/grafana/dashboard.json` |
| Alert rules | DONE | `alerts.yml` — 4 alert groups, 15+ rules |
| JSON-structured logging | **MISSING** | All loggers use plain-text formatters |
| Distributed tracing | **MISSING** | No OpenTelemetry/Jaeger |
| ELK/Loki stack | **MISSING** | No log aggregation |
| Production latency tracking | **MISSING** | No p50/p95/p99 in actual production |

**Action Items:**
- [ ] **A13.1** Add `python-json-logger` to key modules (`mysql_trading_sync.py`, `outcome_resolver.py`, `production_scanner.py`) — structured JSON logs for downstream parsing
- [ ] **A13.2** Add timing decorators to critical paths (data fetch, feature compute, model inference) — log to structured JSON
- [ ] **A13.3** Defer full ELK/Loki until the system moves off shared hosting

---

### Category 14: Infrastructure as Code (IaC)

**Status: PARTIAL — K8s manifests exist as reference; production runs on FTP/shared hosting**

| Component | Status | Evidence |
|-----------|--------|----------|
| Kubernetes manifests | DONE | `trading_system/k8s/manifests.yaml` — 844 lines, reference only |
| Dockerfiles | DONE | `trading_system/docker/Dockerfile.base` + Bayesian container |
| GitHub Actions CI/CD | DONE | 100+ workflow YAML files |
| Terraform/Pulumi | **MISSING** | No IaC provisioning tool |
| Helm charts | **MISSING** | No K8s package management |
| Environment promotion (dev/staging/prod) | **MISSING** | Single environment, FTP deploy |

**Action Items:**
- [ ] **A14.1** No immediate action needed — the GitHub Actions + FTP approach works for current scale
- [ ] **A14.2** If moving to containers: use the existing K8s manifests as a starting point, add Terraform for cloud provisioning

---

### Category 15: Testing Suite

**Status: EXISTS (strong test count) — gaps in coverage tooling**

| Component | Status | Evidence |
|-----------|--------|----------|
| Test files | DONE | 482 test files across repo |
| CI test workflow | DONE | `ci-tests.yml` — Python 3.11 + 3.12, pytest |
| Test count | DONE | ~747 tests in CI |
| conftest.py (gate disabling) | DONE | Disables 15+ production gates for test isolation |
| Code coverage reporting | **MISSING** | No `--cov` or `pytest-cov` in CI |
| Coverage thresholds | **MISSING** | No minimum coverage gate |
| Mutation testing | **MISSING** | No mutmut or similar |

**Action Items:**
- [ ] **A15.1** Add `pytest-cov` to `ci-tests.yml` — generate coverage report, upload as artifact
- [ ] **A15.2** Set initial coverage threshold at 40% (current estimated baseline); increase 5% per quarter
- [ ] **A15.3** Add `pytest --cov-fail-under=40` to CI to enforce minimum

---

### Category 16: Cost & Performance Optimization

**Status: PARTIAL — reference K8s has HPA; production has no monitoring**

| Component | Status | Evidence |
|-----------|--------|----------|
| K8s autoscaling | DONE | `manifests.yaml` — HPA for data-ingestion (2-6) and signal-generation (3-10) |
| Prometheus latency alerts | DONE | `alerts.yml` — P99 > 50ms |
| Resource limits | DONE | CPU/memory requests and limits configured |
| GitHub Actions cost monitoring | **MISSING** | No tracking of Actions minutes usage |
| API call cost tracking | **MISSING** | No monitoring of yfinance/Binance/Finnhub API costs |
| Performance regression testing | **MISSING** | No CI benchmark gate |

**Action Items:**
- [ ] **A16.1** Create `tools/actions_cost_report.py` — monthly script that queries GitHub API for workflow run durations and estimates cost
- [ ] **A16.2** Add API call counters to data fetchers — log daily call counts per provider

---

### Category 17: Backup & Disaster Recovery

**Status: EXISTS (strong)**

| Component | Status | Evidence |
|-----------|--------|----------|
| Daily DB backup | DONE | `db-backup-email.yml` — 8 databases, 4:00 AM UTC, 90-day retention |
| Email delivery | DONE | SQL dumps emailed to 2 recipients |
| Retry logic | DONE | 3 attempts per database export |
| DB sync/mirror | DONE | `db-sync-to-mirror.yml` + `db-sync-bidirectional.yml` |
| Daily picks snapshot | DONE | `daily-picks-snapshot.yml` |
| Restore testing | **MISSING** | No automated restore verification |
| RTO/RPO documentation | **MISSING** | No documented recovery targets |
| Off-site cloud storage | **MISSING** | Backups in GitHub Artifacts + email only |

**Action Items:**
- [ ] **A17.1** Create `backup-verify.yml` — monthly workflow that restores latest backup to a test DB and runs smoke queries
- [ ] **A17.2** Document RTO/RPO targets in `docs/disaster-recovery.md`

---

### Category 18: Documentation & Onboarding

**Status: PARTIAL — extensive internal docs; no onboarding guide**

| Component | Status | Evidence |
|-----------|--------|----------|
| AGENTS.md (agent instructions) | DONE | Comprehensive workspace rules |
| SOUL.md / USER.md | DONE | Identity and user context |
| Daily memory files | DONE | `memory/YYYY-MM-DD.md` |
| Updates directory | DONE | `updates/` — fix documentation per AGENTS.md rules |
| Getting-started guide | **MISSING** | No onboarding doc for new contributors |
| API docs (OpenAPI) | **MISSING** | No auto-generated API documentation |
| Architecture overview | **MISSING** | No high-level system architecture doc |

**Action Items:**
- [ ] **A18.1** Create `docs/ARCHITECTURE.md` — high-level system diagram (data flow: ingestion → features → models → picks → dashboard → website)
- [ ] **A18.2** Create `docs/GETTING_STARTED.md` — local setup, running tests, understanding the workflow
- [ ] **A18.3** Add OpenAPI spec when the prediction API (A5.1) is built

---

## Master Action Item Index

| ID | Category | Action | Priority | Effort | PR? |
|----|----------|--------|----------|--------|-----|
| PR1-7 | daily_ideas | See PR Plan section above | P0-P1 | — | Yes |
| A1.1 | Data Ingestion | Cross-source timestamp aligner | P2 | Medium | Yes |
| A1.2 | Data Ingestion | Ingestion-time outlier detection | P2 | Low | Yes |
| A2.1 | Feature Store | Centralized feature registry YAML | P2 | Low | Yes |
| A3.1 | Model Training | Regression gate in CI | P1 | Medium | Yes |
| A4.1 | Model Registry | Training metadata JSON per commit | P2 | Low | Yes |
| A6.1 | Drift Detection | Feature-distribution KS-test | P2 | Medium | Yes |
| A7.1 | Backtesting | Unified backtest CLI | P3 | Medium | Yes |
| A7.2 | Backtesting | Backtest-to-live parity test | P2 | High | Yes |
| A8.1 | Explainability | SHAP plots in CI | P2 | Low | Yes |
| A8.2 | Explainability | Daily performance report generator | P2 | Medium | Yes |
| A9.1 | Security | Secret rotation reminder workflow | P2 | Low | Yes |
| A10.1 | Compliance | Main platform privacy policy | P1 | Low | Yes |
| A10.2 | Compliance | Data retention policy doc | P2 | Low | No (docs) |
| A13.1 | Observability | JSON structured logging | P2 | Medium | Yes |
| A13.2 | Observability | Timing decorators | P2 | Low | Yes |
| A15.1 | Testing | pytest-cov in CI | P1 | Low | Yes |
| A15.2 | Testing | Coverage threshold gate | P1 | Low | Yes |
| A16.1 | Cost | GitHub Actions cost report | P3 | Low | Yes |
| A17.1 | Backup | Restore verification workflow | P2 | Medium | Yes |
| A18.1 | Documentation | Architecture overview | P2 | Medium | No (docs) |
| A18.2 | Documentation | Getting-started guide | P2 | Medium | No (docs) |

---

## Prioritized Execution Roadmap

### Week 1 (May 16-18): Critical Infrastructure
- PR1: mysql-trading-sync hardening
- PR2: trading_picks composite indexes
- PR3: at_pick_outcomes table
- PR4: Secret name standardization
- PR5: env_check.py + docs
- PR6: Remove deprecated thresholds
- PR7: FOREX duplicate gate fix

### Week 2 (May 19-25): Model Quality & Observability
- A3.1: Model regression gate in CI
- A15.1+A15.2: pytest-cov + coverage threshold
- A13.1: JSON structured logging
- A10.1: Main platform privacy policy
- A9.1: Secret rotation reminder

### Week 3 (May 26-Jun 1): Feature & Data Hardening
- A2.1: Feature registry YAML
- A1.1: Cross-source timestamp aligner
- A1.2: Ingestion-time outlier detection
- A6.1: Feature-distribution KS-test
- A4.1: Training metadata JSON

### Week 4 (Jun 2-8): Reporting & Documentation
- A8.1: SHAP plots in CI
- A8.2: Daily performance report
- A18.1: Architecture overview
- A18.2: Getting-started guide
- A17.1: Restore verification workflow
- A7.1: Unified backtest CLI

### Deferred (when needed)
- A5.1: FastAPI prediction server (when batch JSON becomes bottleneck)
- A7.2: Backtest-to-live parity test (after unified CLI exists)
- A14: Full IaC (when moving off shared hosting)
- A16.1: Actions cost report (when budget matters)

---

## Appendix A: Daily Ideas File Disposition

| File | Items | Already Done | Still Needed | N/A |
|------|-------|-------------|-------------|-----|
| `daily_ideas_ghcopilot_auto.MD` | 8 | 0 | 1 (emission monitor) | 7 (strategic roadmap) |
| `daily_ideas_nvidia.MD` | 7 | 0 | 0 | 7 (not applicable) |
| `daily_ideas_Kilocode_laguna.MD` | 12 | 7 | 2 (env_check, forex trigger) | 3 (strategic) |
| `daily_ideas_KimiCode.MD` | 14 | 6 | 8 (see PR plan above) | 0 |

---

## PR Disposition from Daily Ideas Context

| PR | State | Impact on This Plan |
|----|-------|-------------------|
| #1017-1020 | CLOSED (not merged) | Work decomposed into #1031-1094 range |
| #1021 | MERGED | Drift auto-pause gate live |
| #1030 | CLOSED (not merged) | money_ready_filter.js on disk but not deployed via PR |
| #1084 | MERGED | Phase J quarantine, YC regime gate, forex window, bond/ETF scanners |
| #1087 | MERGED | Bulk update stale hardcoded passwords |
| #1088-1094 | MERGED | AI leaderboard, walkforward gate, multi-model swarm |

---

*Generated by MIMO (mimo-v2.5-pro) via 4-parallel-agent codebase audit. All findings verified against live `main` branch at commit `4a67e6d7b6`.*
