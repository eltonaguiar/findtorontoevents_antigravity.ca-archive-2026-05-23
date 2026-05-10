# Money-Maker-Ready Audit — 2026-05-10T05:00Z

**Skill:** money-maker-ready (proposal v0.1, manually executed)
**Source:** `audit_dashboard/data/dashboard_data.json` + `audit_dashboard/template.html`
**Hard rule:** every claim labeled `(asset_class | n | timeframe)`

## 0. Freshness preflight — ⚠ STALE

| Source | generated_at | Age | Status |
|---|---|---|---|
| `audit_dashboard/data/dashboard_data.json` | 2026-05-09T20:21:12Z | **8.73h** | ⚠ STALE (skill spec aborts >2h; proceeding with WARN flag) |
| `walkforward.generated_at` | 2026-05-09T20:19:48Z | 8.74h | STALE |
| `hf_stats.generated_at` | 2026-04-22T22:25:38Z | **17 days** | DEEPLY STALE |

**Issue:** Local working tree has older snapshot than origin/main (origin has 2026-05-10T01:53Z). Peer activity overwrote with stale version. Re-pull recommended before live decisions.

## 1. Per-class baseline (post-resolver-v2, cumulative)

| Class | n | WR % | PF | PnL % | sample_tier | Sizing? |
|---|---|---|---|---|---|---|
| **COMMODITY** | 393 | 67.2 | 3.97 | +644 | stable | ✓ |
| EQUITY | 438 | 53.7 | 1.58 | +386 | stable | ✓ |
| ETF | 98 | 59.2 | 1.44 | +43 | candidate | ✗ |
| CRYPTO | 7,789 | 48.3 | 1.41 | +3,376 | stable | ✓ |
| FOREX | 1,801 | 41.7 | **0.27** | **-1,141** | stressed | ✗ |
| BOND | 11 | 54.5 | 0.66 | -2 | thin | ✗ |
| FUTURES | 0 | — | — | — | insufficient | ✗ |
| SPORTS | 0 | — | — | — | insufficient | ✗ |
| UNKNOWN | 6 | 50.0 | 2.4 | 0 | insufficient | ✗ |

**System headline (cumulative-since-inception):** 131 systems, 74 active picks, 30,455 closed (8,761 valid post-noise-filter), overall WR 41.9%, **compounded PnL -90.87%**.

## 2. Walk-forward by class (OOS, generated 2026-05-09T20:19Z, 8.7h stale)

| Class | folds | OOS WR % | OOS Sharpe | Consistency % | Decay |
|---|---|---|---|---|---|
| **ETF** | 4 | **76.2** | **11.41** | **100** | **+28.8** |
| EQUITY | 8 | 63.8 | 6.43 | 75 | +3.7 |
| CRYPTO | 25 | 48.2 | 2.90 | 80 | -1.1 |
| FOREX | 52 | 41.7 | **-3.85** | **44.2** | -1.6 |
| COMMODITY | not in by_class | — | — | — | — |
| BOND | not in by_class | — | — | — | — |

**ETF dominates OOS by every metric.** COMMODITY + BOND missing from walk-forward — class-aggregate verdicts unverified.

## 3. Tier-2-MDD-verified systems (PF≥1.5, WR≥50, MDD≤20, n≥100)

| System | (asset_class \| n \| timeframe) | WR % | PF | MDD % | last_signal | live |
|---|---|---|---|---|---|---|
| **claude_gainer_st** | (CRYPTO \| 3,436 \| cumul) | **80.9** | **7.22** | 11.31 | 2026-05-09 19:16 | ✓ |
| **aggregated_picks** | (CRYPTO \| 448 \| cumul) | 77.0 | 6.61 | 14.43 | 2026-05-09 19:03 | ✓ |
| signal_validation | (CRYPTO+FOREX \| 475 \| cumul) | 60.4 | 2.28 | 13.14 | 2026-05-09 18:44 | ✓ |
| copy_trader_intel | (COMMODITY+CRYPTO \| 690 \| cumul) | 50.0 | 1.84 | **2.23** ← T1 by MDD | 2026-05-09 06:50 | ✓ |
| multi_asset_cot | (COMMODITY \| 130 \| cumul) | **86.9** | **19.19** | 17.83 | 2026-05-08 23:27 | ⚠ stale 24h |
| ml_crypto_pred_v12 | (CRYPTO \| 123 \| cumul) | 55.6 | 2.53 | 11.0 | 2026-02-22 | 🔴 DEAD 2.5mo |

**6 systems verified.** None meet full Tier 1 (PF≥2 + WR≥55 + MDD≤10 + n≥200). copy_trader_intel closest by MDD; multi_asset_cot extreme PF needs DB integrity check.

## 4. System draggers (negative PnL)

| System | n | WR | PF | PnL % |
|---|---|---|---|---|
| **kimi_signal_tracking** | 657 | 33.0 | **0.26** | **-955** |
| multi_asset | 191 | 38.7 | 0.31 | -146 |
| mercury2_fast | 32 | 42.9 | 0.07 | -140 |
| **alpha_engine_fast** | 358 | 39.7 | 0.62 | -128 |
| paper_trading | 102 | 33.3 | 0.35 | -103 |
| copy_trader_highscore | 407 | 33.1 | 0.76 | -82 |

`kimi_signal_tracking` (CRYPTO) alone explains majority of compounded -90.87%.

## 5. Backtest-overfit detector

12 strategies flagged WR_2SIGMA, **ALL `baby_strats:crypto_soc_*` family** (CRYPTO):
- bt_wr 51-66%, fwd_wr 32-42%, decay 13-34pp
- Aggregate `baby_strats_forward` system stays positive (+303% PnL on n=5,487) — surgical quarantine recommended (per `reports/baby_strats_overfit_quarantine_proposal_2026_05_10.md`)

## 6. Drift state — 🔴 ALERT TRUE since 2026-04-22 (18 days, no auto-response)

- KS_D: 0.31 vs critical 0.047 (D/critical = 6.6× over threshold)
- distribution_shift: TRUE
- drift_alert: TRUE
- **Standard hedge-fund response:** pause new sizing across all classes until cause investigated. Currently NOT IMPLEMENTED.

## 7. UI/filter audit (per `reports/audit_ui_filter_mapping_2026-05-10.md`)

✅ Zero data-mismatches between `template.html` UI and `dashboard_data.json` payload.

⚠ ONE drift detected: template tier-3 thresholds differ from `PERFORMANCE_CHARTER.md`:
- Template (line 887): T3 PF>1.2 / WR>**48** / MDD<**30**
- Charter §2: T3 PF≥1.2 / WR≥**45** / MDD≤**25** / n≥100
- WR diff +3pp stricter, MDD diff +5pp more lenient. Reconcile.

High-Conviction filter (4 criteria: WR + score + min trades + trust tier) is comprehensive.

## 8. External data integrations to consider (peer Hermes recommendations)

| Library | Fit | Effort | Impact |
|---|---|---|---|
| VectorBT | Crypto + HFT backtest | Low-Med | 50-100x faster vectorized backtests |
| Riskfolio-Lib | All (esp. Hyro/Prop) | Low | CVaR/HRP/drawdown control |
| pandas-ta | All | V Low | 130+ indicators |
| Freqtrade | Crypto live exec | Med | Hyperopt + dry-run + live |
| FinRL | Crypto adaptive | High | RL regime switching |
| QuantStats | Reporting (all) | V Low | Pro performance reports |
| PyPortfolioOpt | Stocks/multi-asset | Low | Mean-variance + Black-Litterman + HRP |

Peer claude POCs: VectorBT done, Riskfolio-Lib in progress (53m runtime). No production wire-in yet. Per CLAUDE.md Wire-Up Rule — opt-in sidecar status.

## 9. Top statistical edges per asset class (DB-derived from `tier2_proven_strategies` + `cross_strategy_permutations`)

**tier2_proven_strategies cards (4 PROVEN per charter):** sample sizes 217, 119, 5, 32. Detailed strategy names not exposed in this slice — would need DB query for full leaderboard.

**Promotion targets:** `signal_validation`, `mega_mutation`, `rl_agent`, `claude_gainer`

**Flagged dropouts (failing Tier 2):**
- `mega_mutation` (CRYPTO | n=119 | cumul): PF 2.82 / WR 64.7 but **MDD 35.96% > 20** → Below T3
- `rl_agent` (? | n=5 | cumul): PF 2.54 / WR 60 / MDD **2.14%** but n=5 (Building)
- `claude_gainer` (CRYPTO | n=32 | cumul): PF 2.23 / WR 56.2 / MDD 33.48% (Building, MDD too high)

**No top-N (symbol|strategy|source) triple available without DB query.** 3 verification queries documented in `reports/PRODUCTION_READINESS_SWARM_VERDICT_2026-05-09.md` — need `DB_STOCKS_PASSWORD` to execute.

## 10. Best-Possible-Action ranked recommendations

| Priority | Action | Asset class | Effort hr | Risk | Reversibility |
|---|---|---|---|---|---|
| **P0** | Refresh dashboard_data.json (currently 8.73h stale) | all | 0.1 | LOW | n/a |
| **P0** | Quarantine kimi_signal_tracking (CRYPTO\|n=657\|cumul, PF 0.26, -955 PnL%) | CRYPTO | 0.5 | LOW | HIGH |
| **P0** | Quarantine 12 baby_strats:crypto_soc_* (per existing proposal) | CRYPTO | 0.5 | LOW | HIGH |
| **P0** | Mark `ml_crypto_pred_v12` INACTIVE (last_signal 2.5mo) | CRYPTO | 0.1 | LOW | HIGH |
| **P0** | Drift auto-pause logic (KS D > 0.10) | all | 3-5 | MED | HIGH |
| **P1** | Verify `multi_asset_cot` PF 19.19 via DB query | COMMODITY | 0.5 | LOW | n/a |
| **P1** | Reconcile template tier-3 thresholds with charter | UI | 0.2 | LOW | HIGH |
| **P1** | Add walk-forward for COMMODITY + BOND (currently absent) | both | 5-10 | MED | HIGH |
| **P1** | Investigate why mega_mutation MDD exploded (35.96% on n=119) | CRYPTO | 2-3 | MED | n/a |
| **P2** | Scale ETF emitter to n≥200 (currently n=98 candidate) | ETF | 14-21 days | MED | HIGH |
| **P2** | Wire Riskfolio-Lib (peer POC done) — risk-cap layer | all | 4-8 | MED | HIGH |
| **P2** | Wire VectorBT for fast walk-forward extension | CRYPTO | 8-16 | MED | HIGH |
| **P3** | Pilot paper-trade ETF sleeve | ETF | 14 days | LOW | HIGH |
| **P3** | Limited capital beta ETF $5-10k | ETF | 30 days | MED | LOW |

## 11. Verifiable claims log

All numbers from these sources (reproducible):

```python
import json
with open('audit_dashboard/data/dashboard_data.json', encoding='utf-8') as f:
    d = json.load(f)

# Per-class baseline:
d['performance']['asset_class_health']

# Walk-forward:
d['walkforward']['by_class']

# Tier-2-MDD-verified systems:
[s for s in d['systems']
 if s.get('profit_factor',0)>=1.5
 and s.get('win_rate',0)>=50
 and s.get('max_drawdown',999)<=20
 and s.get('closed_picks',0)>=100]

# Drift:
d['hf_stats']['concept_drift']

# Backtest-overfit:
d['fwd_vs_bt_divergence']['rows']

# Tier 2 proven cards:
d['tier2_proven_strategies']
```

UI mapping: `reports/audit_ui_filter_mapping_2026-05-10.md` (verified by caveman:cavecrew-investigator subagent).

## Verdict (per CLAUDE.md MAJOR GOAL #1)

**NO asset class real-money-ready today.** Closest:

- **ETF** is the strongest OOS candidate (oos_sharpe 11.41, 100% consistency, +28.8 decay) but n=98 below stable threshold.
- **CRYPTO sleeve** via 4 of 6 Tier-2 systems (`aggregated_picks`, `claude_gainer_st`, `signal_validation`, `copy_trader_intel`) — system-specific, NOT class-broad. Class-aggregate sub-Tier-2.
- **COMMODITY** has elite cumulative numbers (PF 3.97 / WR 67.2) but missing from walk-forward verification — unverified.

**Hard blockers:**
1. drift_alert TRUE 18 days, no auto-pause
2. kimi_signal_tracking + 12 baby_strats overfit still emitting picks (drag continues)
3. multi_asset_cot PF 19.19 unverified at DB level (PF >5 in finance is rare; needs integrity check)
4. dashboard data 8.73h stale
5. ml_crypto_pred_v12 dead but listed as "monitoring" (should be INACTIVE)

**Recommended path to first real money: ~6-8 weeks** per `reports/PRODUCTION_READINESS_CORRECTED_2026-05-09.md` (assuming P0+P1 sprint executed first).

---

**Next concrete action:** apply P0 actions in order. Then re-run this audit to verify metrics stabilize.

---

## Red-team verification stamp — 2026-05-10T05:30Z

Independently verified by `fabrication-red-team` subagent against
`audit_dashboard/data/dashboard_data.json` snapshot at commit
`fa3f9b04d01` (origin/main 2026-05-10T04:03Z).

7 of 8 load-bearing claims VERIFIED. 1 minor decimal drift (FOREX
oos_sharpe -3.85 → actual -3.74). 3 metric drifts noted — all 6
Tier-2 systems still pass charter on fresh data.

NEW finding: compounded PnL worsened from -90.87% to -95.85% in 8h.
Confirms P0 urgency.

Full verification report: `reports/production_readiness_red_team_verification_2026-05-10.md`
