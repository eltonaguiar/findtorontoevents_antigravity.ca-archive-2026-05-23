---
name: Real Money Edge Plan
overview: Build a fast-track, evidence-backed program to move each asset class toward Tier-2 live-capital readiness, using current `/audit` metrics, walk-forward validation, and MySQL/GitHub Actions data health gates. Prioritize immediate edge capture in EQUITY/COMMODITY/ETF while aggressively containing FOREX/overfit risk and closing missing validation coverage.
todos:
  - id: snapshot-audit-baseline
    content: Generate and pin a current money-maker baseline report from dashboard_data.json (asset class, walk-forward, divergence, drift) with reproducible metrics tags.
    status: pending
  - id: enable-class-gates
    content: Define class-level capital gates tied to Performance Charter thresholds plus drift and walk-forward prerequisites.
    status: pending
  - id: fast-track-strong-classes
    content: Create action queue to scale EQUITY/COMMODITY and push ETF over PF threshold with risk caps and monitoring checkpoints.
    status: pending
  - id: contain-weak-classes
    content: Create containment plan for FOREX/CRYPTO/BOND with surgical quarantine and mutation-before-kill protocol.
    status: pending
  - id: db-lineage-and-backtests
    content: Add plan items for DB lineage visibility and backtests/live divergence telemetry using ejaguiar1_stocks and ejaguiar1_backtests.
    status: pending
isProject: false
---

# Real-Money Readiness Edge Plan

## Current Baseline (from live `/audit` data)

- Canonical payload freshness is healthy (`generated_at` ~ within 1 hour) from [audit_dashboard/data/dashboard_data.json](audit_dashboard/data/dashboard_data.json).
- Current per-class performance (`performance.asset_class_health`):
  - `COMMODITY`: n=408, WR=67.4%, PF=3.92 (strong)
  - `EQUITY`: n=443, WR=54.0%, PF=1.60 (Tier-2 candidate)
  - `ETF`: n=100, WR=60.0%, PF=1.48 (near Tier-2 PF threshold)
  - `CRYPTO`: n=7875, WR=47.4%, PF=1.39 (below Tier-2)
  - `FOREX`: n=1825, WR=41.8%, PF=0.28 (stressed; sizing disabled)
  - `BOND`: n=11, WR=54.5%, PF=0.66 (thin sample)
- Walk-forward coverage exists only for `ETF`, `CRYPTO`, `FOREX`, `EQUITY`; `COMMODITY` + `BOND` are missing in `walkforward.by_class` from [audit_dashboard/data/dashboard_data.json](audit_dashboard/data/dashboard_data.json).
- Drift risk is active: `hf_stats.concept_drift.drift_alert=true` with high KS distance, from [audit_dashboard/data/dashboard_data.json](audit_dashboard/data/dashboard_data.json).
- Overfit detector currently flags 12 rows (mostly `baby_strats`) in `fwd_vs_bt_divergence.rows`, from [audit_dashboard/data/dashboard_data.json](audit_dashboard/data/dashboard_data.json).

## Pipeline Reality Check (GHA + MySQL)

- `/audit` is refreshed hourly by [.github/workflows/audit-dashboard.yml](.github/workflows/audit-dashboard.yml) (cron + push paths + FTP deploy).
- Dashboard generation merges local + MySQL non-crypto history via [audit_trail/dashboard_generator.py](audit_trail/dashboard_generator.py) using `mysql_fetch_closed_non_crypto(max_age_days=365, limit=5000)` from `trading_picks`.
- Read path for `/audit` performance uses `ejaguiar1_stocks` (`trading_picks`) via [audit_trail/mysql_client.py](audit_trail/mysql_client.py).
- `ejaguiar1_backtests` support exists mainly for `bt_backtest_*` writes; it is not the primary read source for asset-class health in `/audit` yet (as documented in [audit_trail/mysql_client.py](audit_trail/mysql_client.py)).

## Money-Maker Skill Status

- `money-maker-ready` is already live at [.claude/skills/money-maker-ready/SKILL.md](.claude/skills/money-maker-ready/SKILL.md).
- The specific proposal/report file paths you quoted were not found in this repo snapshot; plan will use the live skill plus current data files as source of truth.

## Execution Plan (ASAP path to real-money readiness)

```mermaid
flowchart TD
  ghaPipeline[GitHubActionsAuditPipeline] --> dashboardPayload[dashboard_data.json]
  stocksDb[ejaguiar1_stocks trading_picks] --> dashboardPayload
  backtestsDb[ejaguiar1_backtests bt_backtest_*] --> validationLayer[BacktestAndDivergenceChecks]
  dashboardPayload --> classTriage[PerClassTriage]
  classTriage --> fastTrack[ScaleReadyClasses]
  classTriage --> containRisk[ContainWeakClasses]
  validationLayer --> containRisk
  fastTrack --> paperShadow[PaperShadowStage]
  paperShadow --> capitalGate[Tier2CapitalGate]
```

### Phase 1 — 72h Triage and Guardrails (no new capital yet)

- Run a deterministic money-maker audit report from current payload (freshness + per-class + walk-forward + divergence + drift), sourced from [audit_dashboard/data/dashboard_data.json](audit_dashboard/data/dashboard_data.json).
- Add hard pre-capital gate: any class with `drift_alert=true` or missing walk-forward class block is auto-`paper_only` regardless of PF/WR.
- Create ranked “dragger quarantine candidates” from `fwd_vs_bt_divergence.rows` and low-PF systems; route through mutation/investigation protocol docs before any blocklist edits:
  - [docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md](docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md)
  - [docs/MUTATION_THREE_AXIS_PROTOCOL.md](docs/MUTATION_THREE_AXIS_PROTOCOL.md)

### Phase 2 — Fast-track classes with measurable edge

- **EQUITY (primary scale candidate)**
  - Target: hold PF>=1.5, WR>=50, n from 443 to 600+ while keeping max drawdown within charter.
  - Action: increase only top validated EQUITY strategies (by forward PF/WR), cap exposure per charter in [docs/PERFORMANCE_CHARTER.md](docs/PERFORMANCE_CHARTER.md).
- **COMMODITY (primary alpha candidate)**
  - Target: preserve PF>=2.0 and WR>=55 through walk-forward verification (currently missing by-class walk-forward section).
  - Action: add commodity class to walk-forward output path in [alpha_engine/walkforward_validator.py](alpha_engine/walkforward_validator.py) and verify surfacing in [audit_trail/dashboard_generator.py](audit_trail/dashboard_generator.py).
- **ETF (near-threshold candidate)**
  - Target: PF lift from 1.48 to >=1.5 with n from 100 to 180+; keep consistency >=80%.
  - Action: controlled emitter expansion only for ETF strategies with positive OOS decay + acceptable drawdown.

### Phase 3 — Contain and repair weak classes

- **FOREX (stressed)**
  - Keep sizing disabled until PF>=1.2 and WR>=45 for sustained rolling window.
  - Run dedicated deep-dive report and isolate worst strategy/symbol clusters from divergence + low-PF buckets.
- **CRYPTO (high-volume, sub-tier)**
  - Do not scale gross capital despite large sample until PF>=1.5 on post-quarantine forward window.
  - Apply targeted quarantine to overfit baby_strats families flagged in divergence table; do not broad-kill source systems.
- **BOND (thin sample)**
  - Keep paper-only until n>=100; focus on data generation quality before optimization.

### Phase 4 — Database and data-contract upgrades for stronger edge discovery

- Add explicit `/audit` telemetry card for DB lineage: “what % of class stats came from local JSON vs MySQL rows” using [audit_trail/dashboard_generator.py](audit_trail/dashboard_generator.py).
- Add optional backtests-vs-live consistency checks pulling `ejaguiar1_backtests` aggregates (read-only) and surface divergence beside `fwd_vs_bt_divergence`.
- Keep primary live-performance truth on `ejaguiar1_stocks.trading_picks` until backtests DB schema and sync quality are proven stable.

## Success Criteria (measurable, near-term)

- **Within 7 days**
  - All classes shown in `walkforward.by_class` or explicitly labeled `UNVERIFIED` in `/audit`.
  - Drift alert either cleared or class-level sizing guard active with visible status.
  - Top 10 draggers have disposition (`quarantine`, `mutate`, or `monitor`) with rationale.
- **Within 14 days**
  - EQUITY and COMMODITY maintain Tier-2 metrics on rolling forward window.
  - ETF crosses PF>=1.5 with n>=150.
  - FOREX PF improves materially from stressed baseline or remains hard-capped (no silent re-enable).
- **Real-money ready gate**
  - At least 2 asset classes sustain Tier-2 (`PF>=1.5`, `WR>=50`, `n>=100`, drawdown within charter) for consecutive monitoring windows and pass drift/divergence checks.
