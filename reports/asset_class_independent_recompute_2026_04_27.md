# Independent Asset-Class Recompute — 2026-04-27

**Author:** mercury-2  
**Payload `generated_at`:** `2026-04-27T23:07:14.303625+00:00`  
**Age at audit start:** 0.63h — **PROCEED** (< 12h threshold)  
**Primary source:** `audit_trail/data/dashboard_payload.json` · `picks.recent_closed` n=3,500 (capped)  
**Secondary source:** `audit_dashboard/data/dashboard_data.json` · same `generated_at`, `hf_stats` non-empty, `recent_closed` count 3,500 — **no divergence** vs primary  
**Deprecated source:** `alpha_engine/data/closed_picks.json` — NOT used  

---

## 1. Per-Class Scorecard

Raw JS output (see command in §6):

| Asset Class | n | WR% | Sum PnL% | PF | Avg PnL% | StdDev | Sharpe(raw) | MaxDD% | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| BOND | 17 | 47.06 | 2.84 | 1.601 | 0.1673 | 1.3430 | 0.1246 | 3.06 | Insufficient data (n<50) |
| COMMODITY | 622 | 42.60 | −9.82 | 0.896 | −0.0158 | 0.8632 | −0.0183 | 36.69 | Below Tier 3 — WR<50%, PF<1 |
| CRYPTO | 1598 | 42.18 | +158.38 | 1.140 | +0.0991 | 2.1370 | +0.0464 | 134.03 | Below Tier 3 — WR<50%, high DD |
| EQUITY | 381 | 51.97 | +232.13 | 1.385 | +0.6093 | 4.8182 | +0.1265 | 71.37 | Tier 2 — best class by sum PnL |
| ETF | 83 | 54.22 | +20.25 | 1.220 | +0.2440 | 2.9913 | +0.0816 | 46.94 | Tier 3 — positive, n thin |
| FOREX | 794 | 50.38 | +29.63 | 1.349 | +0.0373 | 1.7367 | +0.0215 | 40.05 | Tier 3 — small positive edge |
| FUTURES | 2 | 100.00 | 0.00 | inf | 0.0005 | 0.0001 | — | 0.00 | Insufficient data (n=2) |
| UNKNOWN | 3 | 100.00 | +0.23 | inf | 0.0751 | 0.0001 | — | 0.00 | Insufficient data (n=3) |

Tier definitions: Tier 1 = PF>2.0, WR>55%, ann-Sharpe>2.0; Tier 2 = PF>1.5, WR>50%, ann-Sharpe>1.0; Tier 3 = PF>1.2, WR>48%; Below Tier 3 = not investable.  
Raw Sharpe = avg/σ per trade; annualisation requires trades-per-year which is not available in `recent_closed`.

---

## 2. Resolver-Noise Share (Non-Crypto Classes)

Non-crypto resolver closes at yfinance spot on every run with a 1 bp WIN_THRESHOLD. Check: % of wins where |pnl_pct| < 0.05%.

| Asset Class | Total Wins | Noise Wins (<0.05%) | Noise Share% | Verdict |
|---|---:|---:|---:|---|
| BOND | 8 | 1 | 12.5 | OK |
| COMMODITY | 265 | 177 | **66.8** | **UNRELIABLE — resolver noise >30%** |
| EQUITY | 198 | 18 | 9.1 | OK |
| ETF | 45 | 3 | 6.7 | OK |
| FOREX | 400 | 253 | **63.2** | **UNRELIABLE — resolver noise >30%** |

**COMMODITY WR 42.60% and FOREX WR 50.38% must be treated as unreliable.** Over 60% of their wins are sub-0.05% pnl resolver artifacts, not real edge. Do not call FOREX "promising" or COMMODITY "fixable" until this is resolved (see `feedback_noncrypto_resolver_live_close_bug.md`).

---

## 3. Root Cause Summary for Underperforming Classes

**Underperforming classes (WR<50% OR PF<1.0):** COMMODITY, CRYPTO, BOND (n<50 — skip).

### COMMODITY (n=622, WR 42.60%, PF 0.896)
- `strat_name` field is UNKNOWN for all 622 picks — strategy attribution unavailable in payload
- Direction WR: LONG 45.0% (n=333) vs SHORT 39.8% (n=289) — SHORT asymmetry
- Poison pills (n>10, WR<30%): CT=F (n=12, WR 8.3%), KC=F (n=12, WR 8.3%)
- Resolver-noise share 66.8% — stated WR is unreliable

### CRYPTO (n=1598, WR 42.18%, PF 1.140)
- `strat_name` field is UNKNOWN for all 1598 picks — strategy attribution unavailable
- Direction WR: LONG 44.5% (n=1144) vs SHORT 36.3% (n=454) — SHORT significantly worse
- Poison pills (n>10, WR<30%): TONUSDT 9.1% (n=11), ONDOUSDT 11.5% (n=26), TIAUSDT 25.0% (n=16), HYPEUSDT 26.1% (n=46), LTCUSDT 27.2% (n=81), OPUSDT 27.3% (n=22)
- Note: strat_name=UNKNOWN prevents per-strategy gate analysis; payload does not populate this field

---

## 4. ML Retraining Status

| System | Training Code? | Scheduled? | Artifact mtime | `trained_at` | Persists to main? | Status |
|---|---|---|---|---|---|---|
| `alpha_engine/auto_tuner.py` | YES — trigger every 25 picks | YES — `alpha-engine-live.yml` every 2h | `2026-04-27 23:44` | n/a (no summary JSON) | YES (`rf_model.pkl`, `ml_challenger.joblib`) | OK |
| `alpha_engine/crypto_ml_tuner.py` | YES — 5 conditions incl. force-retrain >7d | Called by auto_tuner | `2026-04-27 23:44` | n/a | YES | OK |
| `alpha_engine/ml_ranker.py` | YES — `smart_train`/`incremental_train` | Embedded in engine run | `2026-04-27 23:44` | n/a | YES | OK |
| `alpha_engine/meta_labeler.py` | YES — walk-forward split, XGBoost | Embedded in engine run | `2026-04-27 23:44` | n/a | could not verify persistence | Unknown |
| `ml_battleground/retrain_on_live.py` | YES — Systems A/B retrain | **DISABLED** — workflow `.retired` since 2026-04-18; CATASTROPHIC 1.9% WR | `2026-04-27 23:44` (git sync only) | n/a | Partial (trigger JSON only) | **RETIRED** |
| `ml_gatekeeper/gatekeeper.py` | YES | YES — `audit-dashboard.yml` hourly | `2026-04-27 23:44` | **`2026-04-15T17:19:24Z` (12 days old!)** | **YES — IN GIT** (verified via `git show HEAD`) | **STALE >7d** |
| `ml_crypto_predictor/enhanced_models/feedback_trainer.py` | YES | YES — `ml-forward-test.yml` | `2026-04-27 23:44` | `2026-04-27T12:58:18Z` (~10h old) | YES (`outcome_feedback_model.joblib` in git) | OK |
| `ml_crypto_predictor/self_improvement.py` | YES — reads `results/v4_training_summary.json` | unclear | n/a | n/a | n/a | **BROKEN — `results/` dir MISSING; `v4_training_summary.json` does not exist** |
| `mercury2/trainer.py` | YES — weekly full retrain, DSR/PSR gates | YES — `mercury2-scan.yml` | `2026-04-27 23:44` | `2026-04-26T03:18:13Z` (~1.3 days old) | YES (`mercury2/models/*.joblib`) | OK |
| `claude_gainer_ml/trigger_retraining.py` | YES — quality gate AUC>0.537 | YES — `claude-gainer-short-term.yml` every 30min | `2026-04-27 23:44` | `2026-04-27T05:31:07Z` (~18h old) | YES (`claude_rf.joblib`, `claude_xgb.joblib`) | OK |
| `model_health_agent.py` | YES — drift detection code present | could not verify workflow trigger | n/a | n/a | could not verify | could not verify integration |

**Confirmed bugs:**
- `ml_crypto_predictor/self_improvement.py` line 9: `open('results/v4_training_summary.json')` — `results/` directory does not exist. Will throw `FileNotFoundError` on every run.
- `ml_gatekeeper` `trained_at` is 12 days old despite hourly CI runs. Gatekeeper model IS in git (`git show HEAD:ml_gatekeeper/models/gatekeeper_model.joblib` confirmed), contradicting Codex's "likely does not persist" claim. However the artifact is stale — retraining in CI is not triggering a save.

---

## 5. HC Filter Validation

Command: `node tools/audit_what_if_entry_day.js --dates 2026-04-25,2026-04-26,2026-04-27`

3-day window summary (Apr 25–27):
- Baseline: 670 picks total, combined WR ~37%, sum PnL −52.87%
- HC strict: 5 picks (2026-04-25: n=2; 2026-04-26: n=3; 2026-04-27: n=0), WR 100%, sum PnL +22.74%
- **HC pass rate: 5/670 = 0.75% — OVER-FILTERING RISK** (threshold is <2%)
- All HC picks were CRYPTO; 2026-04-27 produced zero HC passes
- HC strict outperforms baseline massively on this window, but the 0.75% pass rate makes it operationally useless — 99.25% of picks are discarded. Apr 27 produced zero actionable calls.
- Gate analysis: cannot compute per-gate failure breakdown — `strat_name` field is UNKNOWN for all picks in `recent_closed`, blocking `evaluateHcGates1to9()` attribution.

---

## 6. Divergence Table (vs Peer Reports)

Commands used:
```
node tools/audit_what_if_entry_day.js --dates 2026-04-25,2026-04-26,2026-04-27
node -e "..." # JS snippet from problem statement (fixed UNKNOWN edge case)
git show HEAD:ml_gatekeeper/models/gatekeeper_model.joblib >/dev/null && echo "IN GIT"
git log --oneline -- ml_gatekeeper/models/
```

| Metric | **This report** (n=) | Roocode/DeepSeek | Copilot | Codex | opencode/big-pickle | Likely cause |
|---|---|---|---|---|---|---|
| CRYPTO n | 1598 | 611 (4-day) | 1627 | 1598 | 611 (4-day) | `4-day window vs full-history`; Copilot n=1627 = different rolling window snapshot (payload 19:16 vs 23:07) |
| CRYPTO PF | 1.140 | 0.83 (structural claim) | 0.83 | 1.140 (stale label) | not computed full-history | Copilot payload was generated 23:07−19:16=3.9h earlier, 3500-row rolling window shifted |
| CRYPTO sum PnL% | +158.38 | −268.22 (structural) | −268.22 | +158.74 | −32.10% (4-day) | same as above — different rolling window composition |
| CRYPTO WR% | 42.18 | 37% (4-day) | 36.57 | 42.18 | 37% (4-day) | `4-day window vs full-history` for Roocode/opencode; rolling-window shift for Copilot |
| EQUITY n | 381 | 11 (4-day) | 370 | 381 | 11 (4-day) | `4-day window vs full-history` |
| EQUITY WR% | 51.97 | 0% (4-day) | 52.16 | 51.97 | 0% (4-day) | `4-day window vs full-history` |
| COMMODITY n | 622 | 39 (4-day) | 610 | 622 | 39 (4-day) | `4-day window vs full-history` |
| UNKNOWN n (full-history) | 3 | 4,252 | 3 | 3 | 4,252 | opencode/Roocode read `deprecated source file` (`closed_picks.json`) |
| FOREX WR (reliable?) | **UNRELIABLE** (63.2% noise) | n/a | not checked | not checked | n/a | `resolver-noise wins counted` — not flagged by peers |
| COMMODITY WR (reliable?) | **UNRELIABLE** (66.8% noise) | not checked | not checked | not checked | not checked | `resolver-noise wins counted` — missed by all peers |
| ml_gatekeeper persists to main? | **YES** (confirmed `git show HEAD`) | n/a | n/a | NO (incorrect) | n/a | Codex claim was wrong; artifact IS in git but `trained_at` is 12 days stale |
| ml_gatekeeper `trained_at` | 2026-04-15T17:19Z (**12d stale**) | n/a | n/a | not reported | n/a | `unknown` — stale despite hourly CI |
| ml_crypto_predictor results path bug | **CONFIRMED BROKEN** | n/a | n/a | CONFIRMED | n/a | agree |
| ml_battleground status | **RETIRED** 2026-04-18 | "fragmented" | n/a | "healthiest" (incorrect) | n/a | Codex claim of "best operational state" ignores CATASTROPHIC 1.9% WR and disabled schedule |

---

## 7. P0/P1 Recommendations

**P0 (data integrity):**
- FOREX WR 50.38% and COMMODITY WR 42.60% are **unreliable** (resolver-noise share 63.2% and 66.8% respectively). Fix `audit_trail/outcome_resolver.py` 1 bp WIN_THRESHOLD before making any routing decision on these classes.
- `ml_crypto_predictor/self_improvement.py`: `results/` directory is missing. This script throws on every invocation. Create the directory or fix the path.

**P0 (ML staleness):**
- `ml_gatekeeper` `trained_at` is 12 days old. Hourly CI runs gatekeeper but a save is not triggering. Verify the retraining condition in `gatekeeper.py` — the model is served stale.

**P1 (CRYPTO poison pills):**
- 6 symbols (TONUSDT, ONDOUSDT, TIAUSDT, HYPEUSDT, LTCUSDT, OPUSDT) each have WR<30% with n>10. Blacklist or investigate individually.

**P1 (HC over-filtering):**
- HC pass rate 0.75% over 3 days (5/670 picks). The system produced zero actionable picks on Apr 27. Gate thresholds need recalibration — cannot recommend specific gate relaxation because `strat_name` is UNKNOWN for all `recent_closed` entries, blocking gate-level attribution.

**P1 (observability):**
- `strat_name` / `system` fields are `UNKNOWN` for all 3,500 entries in `recent_closed`. Per-strategy WR breakdown, gate attribution, and root-cause analysis are blocked until this is populated.
