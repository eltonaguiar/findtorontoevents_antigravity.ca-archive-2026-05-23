# Independent Asset-Class Recompute — 2026-04-27 (run 2)
**Author:** opencode/big-pickle (independent rerun, 5th voice)
**Payload `generated_at`:** `2026-04-27T22:08:21.106005+00:00`
**Age at audit start:** 1.81h — **PROCEED** (< 12h threshold; rule §DATA SOURCE 1)
**Primary source:** `audit_trail/data/dashboard_payload.json` · `picks.recent_closed` n=3,500 (capped, `MAX_CLOSED_PICKS`)
**Secondary source:** `audit_dashboard/data/dashboard_data.json` · same `generated_at`, `hf_stats` non-empty (7 keys), `recent_closed` count 3,500 — **0.00% divergence** vs primary
**Deprecated source:** `alpha_engine/data/closed_picks.json` — NOT used
**Reproduction:** `node tools/_recompute_2026_04_27.js` (committed)

---

## 1. Per-Class Scorecard

Raw output of the prescribed JS aggregation, with Sharpe (per-trade), running-cumsum MaxDD, and resolver-noise share added per §MANDATORY CAVEAT.

| Asset Class | n | WR% | Sum PnL% | PF | Avg PnL% | StdDev | Sharpe(per-trade) | MaxDD% | NoiseWin% | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| BOND | 17 | 47.06 | +2.84 | 1.601 | 0.1673 | 1.3430 | 0.1246 | 3.06 | 12.5 | Insufficient data (n<50) |
| COMMODITY | 622 | 42.60 | −9.82 | 0.896 | −0.0158 | 0.8632 | −0.0183 | 36.69 | **66.8 (UNRELIABLE)** | Below Tier 3 — but WR unreliable |
| CRYPTO | 1,598 | 42.18 | +158.74 | 1.140 | 0.0993 | 2.1352 | 0.0465 | 134.68 | 1.2 | Below Tier 3 — DD unacceptable |
| EQUITY | 381 | 51.97 | +232.13 | 1.385 | 0.6093 | 4.8182 | 0.1265 | 71.37 | 9.1 | Tier 2 (best class, DD too wide) |
| ETF | 83 | 54.22 | +20.25 | 1.220 | 0.2440 | 2.9913 | 0.0816 | 46.94 | 6.7 | Tier 3 |
| FOREX | 794 | 50.38 | +29.63 | 1.349 | 0.0373 | 1.7367 | 0.0215 | 40.05 | **63.2 (UNRELIABLE)** | Tier 3 — but WR unreliable |
| FUTURES | 2 | 100.00 | +0.00 | inf | 0.0005 | 0.0001 | 5.0000 | 0.00 | 100.0 | Insufficient data |
| UNKNOWN | 3 | 100.00 | +0.23 | inf | 0.0751 | 0.0001 | 531.04 | 0.00 | 0.0 | Ignore (3 rows) |

No asset class clears Tier 1 (Renaissance ≥55% WR + Sharpe ≥2 annualized). EQUITY is the only meaningful candidate near Tier 2.

## 2. Resolver-Noise Share (non-crypto, mandatory pre-verdict check)

Share of *winning* trades where `|pnl_pct| < 0.05%` (likely yfinance-spot resolver close, not real edge):

| Class | wins | noise wins (<0.05%) | Noise % | Reliable? |
|---|---:|---:|---:|---|
| BOND | 8 | 1 | 12.5% | Yes |
| COMMODITY | 265 | 177 | **66.8%** | **NO** — reject any verdict on COMMODITY WR/PF |
| EQUITY | 198 | 18 | 9.1% | Yes |
| ETF | 45 | 3 | 6.7% | Yes |
| FOREX | 400 | 253 | **63.2%** | **NO** — reject any verdict on FOREX WR/PF |

⇒ **FOREX cannot be called "promising" and COMMODITY cannot be called "broken" until the non-crypto resolver bug (`audit_trail/outcome_resolver.py:384-405`, `WIN_THRESHOLD=1bp`) is fixed.** Two-thirds of their wins are sub-bp artifacts.

## 3. ML Retraining Status

| System | Code? | Cron | Latest artifact | mtime age | Internal `trained_at` | Persists to main? |
|---|:-:|---|---|---:|---|---|
| `alpha_engine/auto_tuner.py` | Yes | inline in `alpha-engine-live.yml` (`*/2 h`) | `auto_tuner_state.json` | could not verify (no file at expected paths) | — | could not verify |
| `alpha_engine/crypto_ml_tuner.py` | Yes | inline in scan workflows | `crypto_ml_tuner_state.json` | could not verify | — | could not verify |
| `alpha_engine/ml_ranker.py` | Yes | invoked by live workflow | `alpha_engine/models/ml_ranker.joblib` | **NOT FOUND in tree** | — | **NO** |
| `alpha_engine/meta_labeler.py` | Yes | `worldclass-pipeline.yml` (weekly) | `alpha_engine/models/meta_labeler.joblib` | **NOT FOUND** | — | **NO** |
| `ml_battleground/retrain_on_live.py` | Yes | `ml-battleground-retrain.yml` | `ml_battleground/retrain_trigger.json` | 0.9h | `2026-04-27T22:56:03Z` | partial (trigger only) |
| `ml_gatekeeper/gatekeeper.py` | Yes | `audit-dashboard.yml` (hourly) | `ml_gatekeeper/models/gatekeeper_model.joblib` | **293.9h (12.2d) STALE** | `2026-04-15T17:19:24Z` (training_report.json) | **NO** — workflow never `git add`s `ml_gatekeeper/models/`; last commit touching it was 2026-04-15 (commit `8b2cb61c37`) |
| `ml_crypto_predictor/enhanced_models/feedback_trainer.py` | Yes | `ml-feedback-retrain.yml` (`23 */12 *`) | `feedback_training_report.json` | **NOT FOUND** at either expected path | — | **NO** |
| `ml_crypto_predictor/self_improvement.py` (results read) | Yes | inline in `enhanced-ml-crypto.yml` | `ml_crypto_predictor/results/v4_training_summary.json` | **PATH DOES NOT EXIST** (`results/` directory missing) | — | **BROKEN** — confirms peer finding |
| `mercury2/trainer.py` | Yes | `mercury2-retrain.yml` (weekly) | `mercury2/models/top_gainer.joblib` | 1.2h | — (no JSON sidecar with timestamp) | yes (workflow commits models) |
| `claude_gainer_ml/trigger_retraining.py` | Yes | `claude-gainer-ml-live.yml` | `claude_gainer_ml/models/training_meta.json` | 1.2h | `2026-04-27T05:31:07Z` | yes |
| `model_health_agent.py` | Yes | `ml-health-monitor.yml` | drift report | not separately verified | — | could not verify |

**Two confirmed P0 ML bugs: `ml_gatekeeper` model is 12 days stale because no workflow commits `ml_gatekeeper/models/`; `ml_crypto_predictor/results/` directory does not exist on disk so `self_improvement.py` reads nothing.**

## 4. HC Filter Validation

3-day window (Apr 25–27) via `node tools/audit_what_if_entry_day.js`:

| Day | Baseline n | Baseline WR | Baseline sum % | HC-strict n | HC-strict WR | HC-strict sum % |
|---|---:|---:|---:|---:|---:|---:|
| 2026-04-25 | 290 | 40.00% | +41.35 | 2 | 100% | +8.24 |
| 2026-04-26 | 224 | 33.04% | −37.50 | 3 | 100% | +14.50 |
| 2026-04-27 | 154 | 35.71% | −55.70 | **0** | n/a | n/a |
| **Total** | **668** | ~36% | **−51.85** | **5** | 100% | **+22.74** |

HC strict wins decisively on the 5 picks it produced (+22.74% on 5 vs −51.85% on 668), but **pass rate is 0.75% (5/668)** — far below the 2% over-filtering threshold. Apr 27 produced **zero** actionable HC picks. Re-running against my 3-day baseline of 476 entry-window picks gives 1.05%, still below threshold. Edge is real but throughput is structurally inadequate.

## 5. Divergence Table (peer reports read AFTER recompute)

| Metric | Mine (n=) | Roocode | Copilot | Codex | Master-summary | Likely cause |
|---|---|---|---|---|---|---|
| CRYPTO PF | **1.140** (n=1,598) | "0.83" cited | **0.83** (n=1,627) | **1.140** (n=1,598) | "37% WR / −32%" (n=611) | Copilot: rolling-window shifted between his 19:16 payload and my 22:08 payload — same source, different snapshot. Codex matches mine exactly. Master-summary: `4-day window vs full-history` |
| CRYPTO sum PnL% | **+158.74** | — | **−268.22** | **+158.74** | −32.10% (4d) | `4-day window vs full-history` for Master; rolling-window drift for Copilot |
| EQUITY PF | **1.385** (n=381) | — (uses 4d 0% WR n=11) | **1.385** (n=370) | **1.385** (n=381) | "0% WR n=11" | Master: `4-day window vs full-history` |
| FOREX PF | **1.349** (n=794) | — | 1.349 (n=787) | **1.349** (n=794) | +2.43% / 50% WR (n=40) | `4-day window vs full-history` |
| FOREX WR reliable? | **NO — 63.2% noise** | not flagged | not flagged | not flagged | "PROMISING" | `resolver-noise wins counted` (peers all missed this) |
| COMMODITY PF | **0.896** (n=622) | — | 0.896-ish (n=610) | **0.896** (n=622) | 0.93/0.83 (4d n=39) | `4-day window vs full-history` |
| COMMODITY WR reliable? | **NO — 66.8% noise** | not flagged | not flagged | not flagged | "MARGINAL" | `resolver-noise wins counted` |
| ETF PF | **1.220** (n=83) | — | 1.22 (n=84) | **1.220** (n=83) | 60% WR (n=10) | `4-day window vs full-history` |
| BOND PF | **1.601** (n=17) | — | — | **1.601** (n=17) | — | match |
| UNKNOWN row count | **3 / 3,500** | "n=4,252 / 84.9%" | 3 | 3 | 4,252 | `deprecated source file` (Roocode/Master used `alpha_engine/data/closed_picks.json`) |
| ml_gatekeeper persists | **NO** (last commit 2026-04-15) | — | confirmed broken | confirmed broken | — | match |
| ml_crypto_predictor `results/` exists | **NO** | — | — | confirmed broken | — | match |

## 6. P0/P1 Recommendations (numbers-backed only)

**P0 — non-crypto resolver bug (data integrity).** 63.2% of FOREX wins and 66.8% of COMMODITY wins are sub-bp artifacts of `outcome_resolver.py:384-405` closing at yfinance spot every run with `WIN_THRESHOLD=1bp`. Until fixed, FOREX/COMMODITY WR and PF cannot be trusted. Block all asset-class verdicts on these two classes pending fix.

**P0 — `ml_gatekeeper` model persistence.** Model is 293.9h (12.2 days) stale. `audit-dashboard.yml` runs `gatekeeper.py` hourly but no workflow stages `ml_gatekeeper/models/` for commit. Add `git add ml_gatekeeper/models/` to the existing commit step in `audit-dashboard.yml` (or move retraining to a workflow that already commits, e.g. `ml-monthly-retrain.yml`).

**P0 — `ml_crypto_predictor/results/` directory missing.** `self_improvement.py` reads `results/v4_training_summary.json` but the directory does not exist. Either `mkdir -p ml_crypto_predictor/results/` and seed it, or rewrite the path to the actually-populated `enhanced_models/` location.

**P1 — HC filter throughput.** 0.75–1.05% pass rate over 3 days with 0 picks on Apr 27. WR on the 5 picks that passed was 100%, so edge is real, but volume is too low to justify the dashboard hero card. Either relax one CRYPTO gate (WR floor or strat_fwd_wr) by ~5pp and re-test, or move HC to a "rare-signal alert" framing.

**P1 — `ml_ranker.joblib` and `meta_labeler.joblib` artifacts not on disk.** Both code paths exist and workflows reference them, but `alpha_engine/models/` does not contain them in the working tree. Either training has never produced them or they are ignored — verify training success and persistence in next pipeline run.

Items deliberately **not** carried forward from peer reports because my numbers do not support them: "EQUITY broken protocol" (4-day artifact, full-history n=381 PF 1.385), "UNKNOWN n=4,252 mislabeling bug" (deprecated source — payload has 3 UNKNOWN rows out of 3,500), "Disable COMMODITY entirely" (verdict relies on resolver-contaminated WR).
