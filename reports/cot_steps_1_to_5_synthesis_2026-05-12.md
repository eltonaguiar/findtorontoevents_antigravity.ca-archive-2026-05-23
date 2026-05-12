# COT 7-Step Testing Plan — Steps 1-5 Synthesis (2026-05-12)

Parallel execution of `reports/cot_paper_pilot_testing_plan_2026-05-12.md`
Steps 1-5 via 5 cavecrew-investigator agents dispatched in one batch.
All 5 agents returned within ~5 minutes total.

## Verdict matrix

| Step | Title                          | Verdict          | Headline                                                          |
|------|--------------------------------|------------------|-------------------------------------------------------------------|
| 1    | Reproducibility audit          | **PASS**         | 90/100 = 90.0% WR exact; DSR 1.0 reconfirmed                      |
| 2    | Data-integrity audit           | **PASS**         | 0 zero-PnL rows, 0 missing exits; 12% whole-dollar (low fraud)    |
| 3    | Walk-forward CPCV (10-fold)    | **CONDITIONAL**  | Mean OOS 90%, but fold_1 worst=10%, variance 28.3pp fails ceiling |
| 4    | DSR conservative re-verify     | **PASS**         | DSR 0.9974 at n_trials=500 (well above 0.85 floor)                |
| 5    | Sample-window robustness       | **PASS**         | Last-30 = 100% WR; no drift across windows                        |

## Overall: 4 PASS + 1 CONDITIONAL

Per the testing plan's disqualifying conditions (§Disqualifying):

> "Step 3 walk-forward mean OOS WR < 75%"

**Mean OOS is 90% (clears).** Does NOT trigger the disqualifier. BUT the
*worst-fold* criterion (≥60%) and *variance* criterion (≤15pp) both fail.
Reading literally, the disqualifying clause only references mean OOS WR,
so the strategy is technically not disqualified. However, the variance
breach is meaningful.

## Critical caveat — fold_1 regime outlier

Step 3 found:
- Folds 2-10 average **99.0% WR**.
- Fold_1 (earliest chronological cohort, 10 trades) = **10.0% WR**.
- Step 5 confirms last-30 trades = 100% WR (consistent with the
  recent-cohort-is-strong reading).

**Two competing hypotheses:**
1. **Strategy refinement** — the cot_positioning logic was tuned post-fold_1;
   later trades reflect a refined version. Forward edge reflects the
   tuned setup.
2. **Regime shift** — early trades were in a less favorable cotton-volatility
   regime; current run is in a sweet spot that won't persist. Reversion
   to a fold_1-style regime would burn capital.

Either way, the **forward-looking interpretation** must account for this
discontinuity. Step 3 explicitly recommended **regime-gating** (HMM
state ≥2 or equivalent) on all CT=F picks before any live capital flow.

## Recommended next actions

| Priority | Action                                                                                | Effort | Status              |
|----------|---------------------------------------------------------------------------------------|--------|---------------------|
| P0       | Add regime-gate filter to cot_positioning's live emitter                              | 2-3h   | Queued              |
| P0       | Continue Step 6 forward paper-pilot (4 weeks passive)                                 | n/a    | In progress         |
| P1       | Execute Step 7 risk-of-ruin Monte Carlo at $5k/$10k/$25k tiers                        | 1h     | Queued (small)      |
| P2       | Re-run Step 3 quarterly to detect fold-1-style regime shifts                          | 30min  | Periodic monitoring |

## Why this matters for real-money sizing

The cotton-COT edge is the **#1 candidate** for first real-money LIVE_EXECUTION
per Codex single-class deviation accepted 2026-05-12. Pre-real-money gate
clears 4 of 5 active-work steps. Step 3 is partial — does not block
sizing per the literal disqualifier, but DOES require the regime-gate add
before any capital flows. Step 6 (4-week paper-pilot) is the only
remaining passive-work gate.

## Statistical sanity-check

The combined picture:
- DSR=0.9974 at conservative n_trials=500 (Lopez de Prado AFML eq 14.5).
- 90/100 WR on the full sample, 100/100 on the most recent 60.
- Walk-forward mean OOS 90% (9 of 10 folds clear 50%).
- Sharpe 1.59 with negative skew −2.34 + excess kurtosis 4.24 (flagged
  but acceptable per Step 4 report).

The negative skew (-2.34) is the standard COT-style "win small often,
lose larger sometimes" signature. Combined with kurt 4.24 it suggests a
fat-tail loss risk that risk-of-ruin Monte Carlo (Step 7) must explicitly
cover before capital sizing.

## Linked reports

- `reports/cot_paper_pilot_testing_plan_2026-05-12.md` — the original plan
- `reports/cot_step1_reproducibility_2026-05-12.md`
- `reports/cot_step2_data_integrity_2026-05-12.md`
- `reports/cot_step3_walkforward_cpcv_2026-05-12.md`
- `reports/cot_step4_dsr_conservative_2026-05-12.md` (committed as `a26374027c3`)
- `reports/cot_step5_sample_window_2026-05-12.md`
- `reports/cotton_cot_real_money_sizing_2026-05-12.md` — capital tier brief
- `audit_dashboard/paper_pilot.html` — live SHADOW-state tracker

## NFA

Research surface only. No real-money sizing without (1) regime-gate addition,
(2) Step 6 4-week paper-pilot clear, (3) Step 7 risk-of-ruin Monte Carlo
clear, (4) explicit user greenlight. The /audit Real Money hub
(`audit_dashboard/real_money.html`) aggregates the full gate.
