# Unified Pre-Promotion Gate — Design Doc

**Date:** 2026-04-22
**Author:** Claude Opus 4.7 (1M) forensic-audit thread (via Plan subagent)
**Framework Audit reference:** `reports/QUANT_FRAMEWORK_AUDIT_2026_04_21.md` §6 priority #4

## 1. Executive Summary (10 lines)

1. The repo has six-to-eight high-quality statistical validators but no single chained gate decides promotion.
2. An existing partial chain lives at `alpha_engine/validation/promotion_gate.py` (min_trades / PSR / DSR / corr / Gini) — we extend, not replace it.
3. New entry point `alpha_engine/validation/unified_pre_promotion_gate.py` orchestrates all validators, emits one pass/fail JSON, and exits non-zero on fail.
4. Phase 1 ships the top-three validators (purged-KFold, Deflated Sharpe, statistical_gates) as the hard gate; Phase 2 adds drift; Phase 3 wires Prometheus.
5. Each validator retains its standalone CLI — the gate calls them as library functions via a uniform `ValidatorResult` dataclass.
6. A short-circuit "resolver-bug bypass" refuses promotion for any strategy whose primary asset class is FOREX/COMMODITY/EQUITY/FUTURES until PR #301 merges.
7. Thresholds are per-asset-class (crypto tighter than equities because of higher bar count and lower resolution latency).
8. Results are cached by content-hash of `closed_picks.json` + validator version; re-runs with unchanged inputs take <2s.
9. A PR comment renders a compact table of validator verdicts; human override via a signed `GATE_OVERRIDE:<ticket>` label + `OVERRIDE_REASON` file.
10. Runtime budget: ≤180s on cold cache, ≤10s on warm cache — fast enough for every PR that touches `alpha_engine/**` or `strategies/**`.

## 2. Architecture

```
                         ┌──────────────────────────────────────────┐
 PR event ──> CI job ───>│  unified_pre_promotion_gate.py (entry)   │
                         │  - discover strategy + asset_class       │
                         │  - load closed_picks, features, returns  │
                         │  - check resolver-bug bypass FIRST       │
                         └───────────────┬──────────────────────────┘
                                         │  fan-out (ThreadPool, io-bound)
         ┌───────────────┬───────────────┼────────────────┬───────────────┐
         v               v               v                v               v
   [purged_kfold]  [deflated_sharpe] [statistical_   [alpha_decay]  [feature_drift
                                      gates]                           + shap_drift]
         │               │               │                │               │
         └───────────────┴──────┬────────┴────────────────┴───────────────┘
                                v
                 ┌──────────────────────────────┐
                 │  Aggregator (ValidatorResult │
                 │   → GateVerdict)             │
                 │  - hard-fail on BLOCKER      │
                 │  - warn on WARNING           │
                 └───────────┬──────────────────┘
                             v
               ┌─────────────────────────────┐
               │ gate_report.json +          │
               │ PR comment + exit code      │
               └─────────────────────────────┘
```

## 3. Per-Validator Integration Table

| # | Validator | Module | Gate Role | Severity | Cache Key |
|---|-----------|--------|-----------|----------|-----------|
| 1 | Purged K-Fold CV | `tools/purged_kfold.py` | Mandatory (P1) | BLOCKER if OOS Sharpe < threshold | closed_picks hash, n_folds, embargo_days |
| 2 | Deflated Sharpe | `tools/deflated_sharpe.py` | Mandatory (P1) | BLOCKER if `survives=False` | returns hash, n_strategies_tested |
| 3 | Statistical Gates | `alpha_engine/validation/statistical_gates.py` | Mandatory (P1) | BLOCKER if FDR rejects OR power<0.5 OR NW p>α | returns hash, family p-values hash |
| 4 | Feature Stability (vzu7oh3k `3537a1e867`) | `tools/purged_kfold_feature_stability.py` | P2 | BLOCKER if IC-IR stability CV > 0.5 | features hash |
| 5 | Alpha Decay | `tools/alpha_decay_monitor.py` | P2 | WARNING if DECAYING; BLOCKER if DEAD | closed_picks hash, window=20 |
| 6 | Feature Drift (KS) | `tools/data_integrity/feature_drift.py` | P2 | WARNING any feat p<0.01; BLOCKER if ≥3 feats | closed_picks hash, window_days |
| 7 | SHAP Drift | `tools/shap_drift_monitor.py` | P2 | WARNING if l1_half>0.20; BLOCKER >0.30 | breakdown hash, baseline hash |
| 8 | Block Bootstrap CI | `tools/block_bootstrap_ci.py` | P2 | BLOCKER if bootstrap Sharpe 95% CI includes 0 | returns hash, n_boot, block_len |
| 9 | Prometheus monitor (nuedxoi6 `8610db7ce2`) | `implementation/EDGE_MONITORING_ALERTING_SETUP.md` | P3 | Info only — pushes metrics | gate_report.json |

Uniform adapter shape:

```python
@dataclass
class ValidatorResult:
    validator: str
    version: str
    status: Literal["PASS","WARNING","BLOCKER","SKIP","ERROR"]
    score: float | None
    threshold: float | None
    details: dict
    duration_ms: int
```

## 4. Gate Contract

### Input
```python
def run_gate(
    strategy_name: str,
    asset_class: Literal["CRYPTO","FOREX","COMMODITY","EQUITY","FUTURES"],
    returns_path: Path,
    closed_picks_path: Path,
    features_path: Path | None,
    family_p_values_path: Path | None,
    *,
    phase: Literal[1,2,3] = 1,
    cache_dir: Path = Path(".cache/gate"),
    override_ticket: str | None = None,
    override_reason_file: Path | None = None,
) -> GateVerdict: ...
```

### Output (`gate_report.json` v1)
```json
{
  "$schema": "https://findtorontoevents.ca/schemas/pre_promotion_gate.v1.json",
  "gate_version": "1.0.0",
  "generated_at": "2026-04-22T18:00:00Z",
  "strategy": "strategy_148_information_ratio",
  "asset_class": "CRYPTO",
  "phase": 1,
  "verdict": "FAIL",
  "blocking_reasons": ["deflated_sharpe:survives=false"],
  "warnings": ["alpha_decay:DECAYING"],
  "resolver_bug_bypass": {
    "triggered": false,
    "pr_301_merged": false,
    "action": "none"
  },
  "validators": [...],
  "override": { "active": false, ... },
  "runtime_ms_total": 14320,
  "cache_hits": ["feature_drift","shap_drift"]
}
```

Exit codes: `0` PASS, `1` FAIL, `2` ERROR, `3` SKIPPED (resolver-bug bypass).

## 5. Thresholds per Asset Class

| Metric | CRYPTO | FOREX | COMMODITY | EQUITY | FUTURES |
|---|---|---|---|---|---|
| Min closed trades | 30 | 50 | 40 | 50 | 40 |
| Purged KFold OOS Sharpe (min) | 1.00 | 0.80 | 0.80 | 0.90 | 0.80 |
| Purged KFold leakage delta (max) | 0.30 | 0.25 | 0.25 | 0.25 | 0.25 |
| Embargo days | 7 | 3 | 5 | 3 | 3 |
| DSR probability threshold | 0.95 | 0.95 | 0.95 | 0.97 | 0.95 |
| BH-FDR α | 0.05 | 0.05 | 0.05 | 0.05 | 0.05 |
| Newey-West p-value (max) | 0.05 | 0.05 | 0.05 | 0.05 | 0.05 |
| Statistical power (min) | 0.50 | 0.50 | 0.50 | 0.50 | 0.50 |
| Forward WR (min) | 0.40 | 0.45 | 0.45 | 0.45 | 0.45 |
| Feature-drift KS p (≥3 feats below → fail) | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 |
| SHAP drift l1_half (BLOCKER) | >0.30 | >0.25 | >0.25 | >0.25 | >0.25 |
| Block bootstrap 95% CI lower | >0.0 | >0.0 | >0.0 | >0.0 | >0.0 |
| Portfolio corr (max) | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 |
| Gini concentration (max) | 0.40 | 0.40 | 0.40 | 0.40 | 0.40 |

Note: `ml_ranker.FEATURES` is frozen (Phase 20). Gate treats feature-count mismatch as ERROR (exit 2), never recomputes.

## 6. CI Workflow Sketch

New file `.github/workflows/pre-promotion-gate.yml`:

```yaml
name: Pre-Promotion Gate

on:
  pull_request:
    paths:
      - 'alpha_engine/**'
      - 'strategies/**'
      - 'tools/purged_kfold*.py'
      - 'tools/deflated_sharpe.py'
      - 'tools/alpha_decay_monitor.py'
      - 'tools/data_integrity/feature_drift.py'
      - 'tools/shap_drift_monitor.py'
      - 'alpha_engine/validation/**'
  workflow_dispatch:
    inputs:
      strategy:
        required: true
      phase:
        default: '1'

permissions:
  contents: read
  pull-requests: write

concurrency:
  group: pre-promotion-gate-${{ github.ref }}
  cancel-in-progress: true

jobs:
  gate:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v6
        with: { fetch-depth: 2 }
      - uses: actions/setup-python@v6
        with: { python-version: '3.11', cache: pip }
      - run: pip install -r requirements.txt -r alpha_engine/requirements.txt
      - uses: actions/cache@v4
        with:
          path: .cache/gate
          key: gate-${{ hashFiles('audit_dashboard/data/dashboard_data.json','alpha_engine/data/closed_picks*.json') }}-${{ hashFiles('tools/purged_kfold.py','tools/deflated_sharpe.py','alpha_engine/validation/statistical_gates.py') }}
      - run: python scripts/ci/detect_changed_strategies.py --base ${{ github.event.pull_request.base.sha }} --head ${{ github.sha }} --out changed.json
      - env:
          PR_301_MERGED: ${{ vars.PR_301_MERGED || 'false' }}
        run: python -m alpha_engine.validation.unified_pre_promotion_gate --changed-strategies changed.json --phase 1 --out gate_report.json
      - uses: actions/upload-artifact@v4
        if: always()
        with: { name: gate-report, path: gate_report.json }
      - name: Comment on PR
        if: always() && github.event_name == 'pull_request'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const rep = JSON.parse(fs.readFileSync('gate_report.json','utf8'));
            const body = require('./scripts/ci/render_gate_comment.js')(rep);
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner, repo: context.repo.repo, body
            });
```

Branch protection on `main`: add `Pre-Promotion Gate / gate` as a required check.

## 7. Performance Budget

| Validator | Cold (s) | Warm (s) |
|---|---|---|
| purged_kfold | 15 | 0.2 |
| deflated_sharpe | 3 | 0.1 |
| statistical_gates | 2 | 0.1 |
| feature_stability | 20 | 0.2 |
| alpha_decay | 4 | 0.1 |
| feature_drift | 10 | 0.1 |
| shap_drift | 3 | 0.1 |
| block_bootstrap | 60 | 0.5 |
| aggregation/IO | 5 | 1 |
| **Total** | **~122 s** | **~2.5 s** |

Parallelize via `ThreadPoolExecutor(max_workers=4)`.

## 8. Resolver-Bug Bypass (explicit)

```python
def _resolver_bug_bypass(asset_class: str, pr_301_merged: bool) -> Optional[GateVerdict]:
    non_crypto = asset_class in {"FOREX","COMMODITY","EQUITY","FUTURES"}
    if non_crypto and not pr_301_merged:
        return GateVerdict(
            verdict="SKIP",
            exit_code=3,
            blocking_reasons=[f"non_crypto_resolver_bug:PR_301_not_merged:asset={asset_class}"],
            resolver_bug_bypass={"triggered": True, "pr_301_merged": False, "action": "refuse_promotion"},
        )
    return None
```

Called BEFORE any validator runs. Configurable via `PR_301_MERGED` repo variable. The gate also emits an advisory WARNING (non-blocking) when any pick in recent window has `exit_reason in {"PRICE_RESOLVED","RESOLVE_FAILED_BREAKEVEN"}` — a useful canary even for crypto.

## 9. Override Escape Hatch

Three signals must co-occur:
1. PR label matching `^GATE_OVERRIDE:[A-Z]+-\d+$` (e.g. `GATE_OVERRIDE:QUANT-412`)
2. File `.gate_overrides/<strategy>.md` with `## Justification` header + SHA-256 anchor
3. PR approved by member of CODEOWNERS `@quant-reviewers`

Gate still runs all validators, still reports `verdict=FAIL`, but exits `0` and annotates `override.active=true`. Override metadata committed to `alpha_engine/data/anti_overfit_registry.json`.

## 10. Phased Implementation — 9 days total

**Phase 1 — Core three-validator gate (4 days)**
- Day 1: scaffold `alpha_engine/validation/unified_pre_promotion_gate.py` + `_adapters/` + `ValidatorResult` dataclass
- Day 2: adapters for `purged_kfold`, `deflated_sharpe`, `statistical_gates`; resolver-bug bypass; aggregator + JSON schema
- Day 3: CI workflow, cache, PR comment script, unit tests (`tests/fixtures/gate/`)
- Day 4: branch-protection rule, docs, dogfood on one open PR

**Phase 2 — Drift + stability (3 days)**
- Day 5: adapters for `purged_kfold_feature_stability`, `feature_drift`, `shap_drift`, `alpha_decay`
- Day 6: port `block_bootstrap_ci` from worktree to `tools/block_bootstrap_ci.py`; wire in
- Day 7: tune per-asset-class thresholds from historical closed picks; shadow-mode run 48h

**Phase 3 — Monitoring tie-in (2 days)**
- Day 8: push `gate_report.json` metrics to Prometheus per nuedxoi6's monitoring doc; Grafana "Pre-Promotion Gate" panel
- Day 9: alert rule "gate_fail_rate > 40% over 7 days" → webhook

## 11. Acceptance Criteria

1. Every PR touching `alpha_engine/**` or `strategies/**` produces a gate comment within 180s cold / 10s warm
2. Synthetic known-bad strategy (random-signal) fails with `deflated_sharpe:BLOCKER`
3. Synthetic known-good strategy (constant positive alpha, n≥100) passes with `verdict=PASS`
4. Forcing non-crypto strategy while `PR_301_MERGED=false` yields exit `3` + `resolver_bug_bypass.triggered=true`
5. Running gate twice on unchanged inputs yields identical `gate_report.json` bytes (idempotency proven)
6. Override path: labelled PR with valid `.gate_overrides/*.md` + CODEOWNER approval turns FAIL into allowed merge with `override.active=true` persisted
7. `anti_overfit_registry.json` gains one entry per promotion, each carrying gate_report SHA
8. Branch-protection blocks merge without green gate (or valid override)
9. Re-running Phase 1 gate across last 20 weekly snapshots produces stable verdicts
10. Prometheus exposes `pre_promotion_gate_verdict_total{verdict="FAIL"}`, Grafana renders it

## 12. Critical Files for Implementation

- `alpha_engine/validation/promotion_gate.py` (extend — partial gate already here)
- `alpha_engine/validation/statistical_gates.py` (direct library call)
- `tools/purged_kfold.py` (adapter wrap)
- `tools/deflated_sharpe.py` (adapter wrap)
- `.github/workflows/ci-tests.yml` (template for new workflow)

## 13. Top Risk

Non-crypto resolver bug (`outcome_resolver.py:384-405`) poisoning validator inputs — the bypass mitigates blindly-promoting, but if `PR_301_MERGED` toggles before the underlying fix actually lands (human error on the repo variable), the gate will happily promote strategies built on contaminated PnL. **Mitigation:** gate also emits a hard-BLOCKER when recent-window picks contain `exit_reason in {"PRICE_RESOLVED","RESOLVE_FAILED_BREAKEVEN"}`, independent of the asset-class flag.
