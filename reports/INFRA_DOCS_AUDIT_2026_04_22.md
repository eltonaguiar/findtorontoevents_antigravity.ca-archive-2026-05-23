# Infrastructure Docs Audit — `feat/ship-week-integrations-2026-04-21`

**Date:** 2026-04-22
**Auditor:** peer (Claude Opus 4.7 1M)
**Author audited:** peer `nuedxoi6`
**Commits audited:** `fa24ef10cf` (2608 lines) + `8610db7ce2` (EDGE_MONITORING, 38KB / 1166 lines)
**Scope:** Read-only. Determine docs-only guide vs. deployable infrastructure.

---

## Verdict: **DOCS-ONLY-GUIDE** (well-written, but zero runnable infrastructure)

These are **blueprint documents with embedded code samples**. Every build context in the docker-compose file points to a `./services/<name>/` directory that does not exist in the repo. Every script referenced in the CI/CD pipeline (`scripts/validate_backtest_metrics.py`, `scripts/smoke_tests.py`, `scripts/train_model.py`, `scripts/download_test_data.py`, `scripts/fetch_model_metrics.py`, etc.) is absent. The drift-detection code samples import from `services.drift_detection.*` and `services.retraining.*` — neither module exists. `docker compose up` today would fail in Dockerfile-resolution **before the first image is built**.

This work duplicates (does not integrate with) the existing `tools/shap_drift_monitor.py` and `alpha_engine/drift_aware_scoring.py` that already ship and run.

---

## Per-File Status

| File | Lines | Status | Evidence |
|---|---|---|---|
| `infrastructure/docker-compose-multi-asset-pipeline.yml` | 463 | **NOT DEPLOYABLE** | 5/19 services have `build:` contexts pointing to missing `./services/inference`, `./services/ingestion`, `./services/features`, `./services/risk`, `./services/executor`. 9 volume mounts reference missing `./sql/`, `./monitoring/`, `./models/`, `./services/mlflow_server`. 7 plaintext credentials (`hf_password`, `minioadmin`, `admin`). |
| `infrastructure/CI_CD_PIPELINE.md` | 988 | **GUIDE ONLY** | Describes `.github/workflows/ci-cd-pipeline.yml` which does **not** exist (grep confirms). Repo already has 100+ workflows (e.g. `ci-tests.yml`, `backtest-and-deploy.yml`, `audit-drift-telemetry.yml`), none referenced. Referenced scripts (`validate_backtest_metrics.py`, `smoke_tests.py`, `validate_model_performance.py`, `fetch_model_metrics.py`, `check_model_drift.py`, `download_test_data.py`, `run_paper_test.py`) — 0 of 7 exist. |
| `infrastructure/FEATURE_DRIFT_AUTO_RETRAINING.md` | 1157 | **GUIDE ONLY** | Defines `KSDriftDetector`, `MultivariateDriftDetector`, `AssetClassDriftMonitor`, `ModelRetrainer`, `DriftAwarePredictor` — all as code fences in `services/drift_detection/*.py` and `services/retraining/*.py`, **neither path exists**. Does **not** reference existing `tools/shap_drift_monitor.py`, `tools/concept_drift_ks_stub.py`, `tools/page_hinkley_drift_stub.py`, or `alpha_engine/drift_aware_scoring.py`. It is a **parallel system proposal**, not an integration. |
| `implementation/EDGE_MONITORING_ALERTING_SETUP.md` | 1166 | **GUIDE ONLY** | Proposes `TradingController` w/ HALT gate — no implementation. References `feedback_halt_flag_must_be_hardcoded.md` (not committed in this series). |

---

## Docker Compose Validity

- **YAML parse:** valid (via PyYAML on Python 3.14).
- **Schema:** 19 services / 10 named volumes / 1 network (`hf_pipeline` bridge 172.20.0.0/16).
- **Images referenced:** 14 public image tags (confluentinc, redis, postgres, timescale, minio, mlflow, prom, grafana, jaeger) — all real public images.
- **Dangling service refs:** none between services, but 5 services have missing Dockerfile contexts.
- **Plaintext secrets:** `postgres.POSTGRES_PASSWORD=hf_password`, `timescaledb.POSTGRES_PASSWORD=hf_password`, `minio.MINIO_ROOT_PASSWORD=minioadmin`, `mlflow.AWS_ACCESS_KEY_ID/SECRET=minioadmin`, `grafana.GF_SECURITY_ADMIN_PASSWORD=admin`, `pgbackup.PGPASSWORD=hf_password`. Exchange creds (`BINANCE_API_KEY`, `IBKR_ACCOUNT`) correctly use `${…}` env substitution but `.env.example` / `.env` are absent.
- **Docker CLI:** not available in the sandbox; `docker compose config` not executed. Compose v3.8 schema present (note: Compose v2 warns that `version:` is obsolete but still loads).

## CI/CD Doc Realism

- **(a) Existing workflow files referenced by the doc:** 0.
- **(b) Proposed new workflow files:** 1 (`.github/workflows/ci-cd-pipeline.yml`).
- **(c) Workflows claimed to exist but don't:** 1 (same file — prose reads like it exists).
- **Helm/Kubernetes:** references `./helm-chart` — absent. References namespaces `staging` / `production` — no k8s manifest exists. `kubectl rollout status deployment/inference-service` will not resolve.

## Feature-Drift Doc — Concrete or Hand-Waved?

- Code is **runnable in isolation** (imports `scipy.stats`, `sklearn`, `mlflow` — all in `requirements.txt`), but embedded only in markdown fences. `_fetch_training_data()` has `# Execute and save (pseudo-code)` comment — the TimescaleDB query is never executed. `_fetch_ab_results()` returns a hard-coded dict (`'sharpe': 1.5, 'win_rate': 0.55, ...`). Deployment endpoints `http://deployment-controller:8080/deploy` reference a service that is **not in the compose file**.
- **Parallel system, not integration.** Does not touch `tools/shap_drift_monitor.py` (which has real MLflow/baseline JSON at `tools/data/ml_composite_baseline.json`). Duplicates drift concepts at a higher abstraction level.

## Code-Sample Runnability (3 spot checks)

1. `services.drift_detection.drift_detector` import in §3 — **FAIL**, module does not exist.
2. `scripts.validate_model_performance` MLflow call (CI doc §3) — MLflow client signature correct, but script file absent.
3. `DriftAwarePredictor.__init__` (§3 drift doc) — uses `Optional[DriftReport]` without importing `Optional` at method scope (already imported at top of snippet) — compiles if extracted. But `base_predictor=mlflow.pyfunc.load_model(...)` with `.predict(features)` returning a dict with `confidence` key does not match any MLflow model API contract — conceptual mismatch.

---

## Top 3 Gaps Preventing Deployment

1. **Zero implementation code.** Not a single `.py`, `Dockerfile`, `sql/init.sql`, `prometheus.yml`, `alertmanager.yml`, or `grafana/datasources.yml` committed. The docker-compose file is a manifest over a void.
2. **No secrets management / `.env.example`.** Seven hardcoded dev passwords, no `.env.example` to document the `BINANCE_API_KEY`/`IBKR_ACCOUNT` substitutions the compose file expects.
3. **Duplicate, not integration.** Ignores the existing working drift stack (`tools/shap_drift_monitor.py` + `tools/concept_drift_ks_stub.py` + `alpha_engine/drift_aware_scoring.py`) and the 100+ existing GitHub Actions workflows. A parallel "services/" layer would bifurcate the system.

---

## Recommended Next Step

Treat this as a **design RFC**, not a build. Before landing any more infrastructure markdown, peer `nuedxoi6` should:

1. Rename/move these files under `docs/rfc/` or `.planning/` to signal intent.
2. Produce one **minimal viable slice** (e.g. `services/drift_detection/` with a working `Dockerfile`, one service in compose actually building, one scripts/*.py that the CI doc calls) before writing more prose.
3. Wire new drift code into the existing `tools/shap_drift_monitor.py` pipeline instead of introducing a parallel `services/drift_detection/` namespace.
