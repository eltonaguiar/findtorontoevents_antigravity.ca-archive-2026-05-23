# Production-Readiness CORRECTED Verdict — 2026-05-09

**Supersedes:** `reports/PRODUCTION_READINESS_SWARM_VERDICT_2026-05-09.md` (swarm assumed walk-forward was broken; actually running).

## Correction

The 5-engine swarm verdict was based on the (correct-at-the-time) `TESTING_PROTOCOL.MD` audit text from 2026-04-04 saying "walk-forward stale (21 days)". But:

`audit_dashboard/data/dashboard_data.json::walkforward.generated_at = 2026-05-10T01:52:15Z` — **walk-forward IS running. Less than 1 hour ago.** The swarm verdict needs revision.

## Walk-forward results per asset class (FRESH, 2026-05-10T01:52Z)

Source: `audit_dashboard/data/dashboard_data.json::walkforward.by_class`

| Class | folds | OOS WR | OOS WR std | OOS Sharpe | Decay | Consistency | Range |
|---|---|---|---|---|---|---|---|
| **ETF** | 4 | **76.2%** | 10.8 | **11.41** | +28.8 | **100%** | 70-95% |
| EQUITY | 8 | 63.8% | 14.3 | 6.43 | +3.7 | 75% | 40-80% |
| CRYPTO | 25 | 47.7% | 9.4 | 2.78 | -1.8 | 84% | 30-66% |
| FOREX | 52 | 41.1% | 18.3 | **-3.74** | -1.8 | 48% | 0-68% |

(Decay = (test_wr - train_wr); positive = strategy improves on unseen data; negative = backtest overfit.)

**Key per-class verdict (REVISED):**

| Class | Walk-forward verdict | Tier-2 cumulative | Real-money verdict |
|---|---|---|---|
| **ETF** | Sharpe 11.4 / 100% consistency / +28.8 decay (improves OOS!) | n=98 / WR 59.2 / PF 1.44 | **STRONGEST candidate**, but n still <100. Scale up emitter. |
| EQUITY | Sharpe 6.43 / 75% consistency / +3.7 decay | n=438 / WR 53.7 / PF 1.58 | Tier 2 candidate; 75% consistency means 2 of 8 folds went bad — needs investigation |
| CRYPTO | Sharpe 2.78 / 84% consistency / -1.8 decay | n=7,675 / WR 48.9 / PF 1.46 | Sub-Tier-2 class but **walk-forward CONFIRMS ~48% real WR** (matches cumulative). Source-mix problem, not signal problem |
| FOREX | Sharpe **-3.74** / 48% consistency / 18.3 std | n=1,801 / WR 41.7 / PF 0.27 | **CONFIRMED BROKEN by walk-forward** — half the folds catastrophic |

ETF folds detail (`audit_dashboard/data/dashboard_data.json::walkforward.by_class.ETF.folds_detail`):

| Fold | Train WR | Test WR | Test Sharpe | Decay |
|---|---|---|---|---|
| 1 | 35.0 | 70.0 | 5.75 | +35.0 |
| 2 | 32.5 | **95.0** | **23.84** | +62.5 |
| 3 | 55.0 | 70.0 | 8.23 | +15.0 |
| 4 | 67.5 | 70.0 | 7.84 | +2.5 |

All 4 ETF test folds positive. Window: train=40, test=20, step=10, n_trades=97. Small but consistent.

## Backtest-vs-forward divergence (overfit detection)

Source: `audit_dashboard/data/dashboard_data.json::fwd_vs_bt_divergence`. Filter: min_fwd_trades=20, wr_z<-2.0, pf_ratio<0.6.

**12 strategies flagged**, ALL under `baby_strats` system in CRYPTO. Top 8:

| Strategy | system | bt_wr | fwd_wr | wr_z | severity |
|---|---|---|---|---|---|
| crypto_soc_proxy_decoupling_a03_v1 | baby_strats | 66.0 | 32.4 | -5.85 | 5.85 |
| crypto_adx_pullback_trendresume | baby_strats | 63.0 | 37.5 | -4.48 | 4.48 |
| crypto_soc_delta_divergence_a0* | baby_strats | 60/58 | 40/40 | -4.4 | 4.4 |
| crypto_soc_orderflow_absorption_* | baby_strats | 51-57 | 36-42 | -4.2 | 4.2 |
| crypto_soc_regime_filters_a03_* | baby_strats | 66.0 | 38.0 | -4.18 | 4.18 |

**ALL 12 are baby_strats:crypto_soc_*.** Pattern: backtest WR 51-66%, forward WR 32-42%, decay 19-34pp. Classic overfit signal. **Recommendation: quarantine the entire `baby_strats:crypto_soc_*` family pending re-engineering.**

None of the 6 Tier-2 candidates (`aggregated_picks`, `claude_gainer_st`, `copy_trader_intel`, `multi_asset_cot`, `signal_validation`, `ml_crypto_pred_v12`) appear in the divergence list. Their cumulative numbers are not flagged as backtest-overfit at the divergence-detector threshold.

## Tier-2 candidate active state (verified 2026-05-10T01:52Z)

| System | (class \| n_closed \| timeframe) | active_picks | last_signal | live? |
|---|---|---|---|---|
| aggregated_picks | (CRYPTO \| 439 \| cumulative) | **6** | 2026-05-10T00:00Z | ✓ active |
| claude_gainer_st | (CRYPTO \| 3,451 \| cumulative) | 0 | 2026-05-09 17:15 | monitoring |
| copy_trader_intel | (COMMODITY+CRYPTO \| 690 \| cumulative) | **1** | 2026-05-09T22:47Z | ✓ active |
| multi_asset_cot | (COMMODITY \| 130 \| cumulative) | 0 | 2026-05-08T23:27Z | monitoring |
| signal_validation | (CRYPTO+FOREX \| 500 \| cumulative) | **5** | 2026-05-09T18:44Z | ✓ active |
| ml_crypto_pred_v12 | (CRYPTO \| 123 \| cumulative) | 0 | **2026-02-22 STALE** | DEAD |

3 of 6 actively emitting. 2 in "monitoring" (between cycles, recent emissions). 1 dead (ml_crypto_pred_v12 — recommend remove from active dashboard listings).

## REVISED real-money verdict per class

Combining walk-forward + cumulative + active state:

| Class | Verdict | Reason |
|---|---|---|
| **ETF** | 🟢 **CLOSEST TO READY** | Walk-forward: oos_sharpe 11.4, 100% consistency, +28.8 decay. Class aggregate n=98 small but quality is best. **Need: scale emitter to n≥200 + pilot.** |
| EQUITY | 🟡 CONDITIONAL | Walk-forward: oos_sharpe 6.43, 75% consistency. 25% of folds failed — investigate why. |
| CRYPTO | 🟡 CONDITIONAL — system-specific only | Class aggregate sub-Tier-2 (PF 1.46 / WR 48.9) but 4 individual systems hit Tier-2 cumulative. Walk-forward confirms ~48% real WR. Risk: 12 baby_strats overfit detected. **Approach: ship the 4 Tier-2 systems as a sleeve, NOT class-broad CRYPTO.** |
| FOREX | 🔴 NOT_READY | Walk-forward: oos_sharpe **-3.74**, 48% consistency. Confirmed broken across 52 folds. |
| BOND | 🚫 INSUFFICIENT | n=11. No walk-forward in by_class output. |
| COMMODITY | 🟡 CONDITIONAL | n=393 cumulative / PF 3.97 looks elite, but **no walk-forward in by_class output** — unverified. multi_asset_cot PF 19.19 needs DB-level data integrity check. |

## REVISED next actions

1. **Verify multi_asset_cot PF 19.19** via DB query (need DB_STOCKS_PASSWORD from user). 3 queries from `reports/PRODUCTION_READINESS_SWARM_VERDICT_2026-05-09.md` are ready.
2. **Quarantine baby_strats:crypto_soc_* family** (12 strategies, 19-34pp WR decay vs backtest). Per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + `docs/MUTATION_THREE_AXIS_PROTOCOL.md`.
3. **Quarantine kimi_signal_tracking** — already in earlier verdict, still highest-impact action.
4. **Add walk-forward for COMMODITY + BOND** classes — currently not in `by_class` output, blocks any real-money decision on those.
5. **Investigate ETF emitter scale-up** — class is best OOS-verified but only n=98. Get to n≥200 for institutional confidence.
6. **Mark ml_crypto_pred_v12 INACTIVE** — last signal 2.5 months ago. Remove from active dashboard listings.
7. **Drift_alert response** — KS D=0.31 since 2026-04-22 still standing. Implement auto-pause-on-drift-D>0.10 logic.

## Path-to-real-money (revised, faster than swarm phases)

Given walk-forward IS running:

| Phase | Action | Days | Exit criteria |
|---|---|---|---|
| 0 | DB credential + 3 verification queries | 1 | multi_asset_cot PF 19.19 confirmed real OR demoted |
| 1 | Quarantine baby_strats:crypto_soc_* + kimi_signal_tracking | 1 | added to BLOCKED_SOURCE_SYSTEMS via investigation gate |
| 2 | ETF emitter scale-up (target n=200) | 14-21 | n≥200, walk-forward consistency stays ≥80%, oos_sharpe ≥5 |
| 3 | Add walk-forward for COMMODITY + BOND | 5 | by_class output includes these |
| 4 | Drift auto-pause logic | 3 | KS D-monitor + auto-pause if D > 0.10 hardcoded per `feedback_halt_flag_must_be_hardcoded.md` |
| 5 | Pilot paper-trade ETF sleeve | 14 | $0 capital, real-time P&L variance vs backtest < 5% |
| 6 | Limited capital beta ETF ($5-10k) | 30 | no kill-switch trips, P&L positive over 30d |
| 7 | Scale to multi-class real money | 60+ | per CLAUDE.md MAJOR GOAL #1 — "Tier 2 minimum for any class we size up" |

**Total to first real-money: ~8 weeks** (vs swarm's ~12+ weeks because walk-forward isn't a from-zero build).

## What was wrong in the original swarm verdict

The swarm prompt said "walk-forward stale (21 days)" — verbatim from `TESTING_PROTOCOL.MD` audit dated 2026-04-04. The doc is stale; walk-forward has since been built and is running every cycle. **Lesson:** when swarm prompts cite repo-text, also cite `*::generated_at` from the actual data file to catch stale claims. I've added this to the swarm-input checklist.

## Verifiable claims log

All numbers from `audit_dashboard/data/dashboard_data.json::walkforward` and `::fwd_vs_bt_divergence`. Reproducible:

```python
import json
with open('audit_dashboard/data/dashboard_data.json', encoding='utf-8') as f:
    d = json.load(f)
print('walkforward generated:', d['walkforward']['generated_at'])
print('by_class:', d['walkforward']['by_class'].keys())
print('divergence rows:', len(d['fwd_vs_bt_divergence']['rows']))
```
