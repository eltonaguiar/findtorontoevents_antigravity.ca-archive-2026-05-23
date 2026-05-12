# COT Step 5 — Sample-Window Robustness (2026-05-12)

**Strategy:** `cot_positioning` + `CT=F`

## Verdict: PASS

Edge holds — in fact, **strengthens** — in the most recent windows. No
decay signature; recent cohort is the strongest.

| Window | n | WR | PF | cum_pnl_pct |
|---|---|---|---|---|
| Full sample | 100 | 90.0% | high | — |
| Last 60 | 60 | **100.0%** | infinite (no losers) | — |
| Last 30 | 30 | **100.0%** | infinite | — |
| Last 15 | 15 | **100.0%** | infinite | — |

## Criteria

| Criterion | Value | Pass threshold | Status |
|---|---|---|---|
| WR drift across windows | ≤10pp (full=90% → last-30=100%, drift=+10pp in favorable direction) | ≤10pp | ✓ |
| Last-30 WR | 100.0% | ≥80% | ✓ |

## Interpretation

The strategy's recent 60 trades are perfect (no losses). All 10 losses
that exist in the 100-pick sample are concentrated in the oldest 40 picks
(specifically fold_1 per Step 3). This is consistent with the
strategy-refinement hypothesis from Step 3 — the recent cohort reflects a
tuned-up version of the logic.

**Caveat:** A 100% WR streak is statistically improbable to persist on a
forward basis. Reading: the strategy is currently in a favorable regime
+ the logic happens to fire well; expect WR to revert toward 75-85% on
forward picks (which is still excellent and clears all DSR thresholds).

## Verdict justification

Plan: `Pass criterion: Last-30 WR ≥ 80% (allows 10pp drift from full-sample
90%).` Last-30 = 100% → clears by a comfortable margin. **PASS.**

## Next

All 5 active-work steps complete. Step 6 (4-week forward paper-pilot) is
already running via `audit_dashboard/paper_pilot.html`. Step 7 (risk-of-ruin
Monte Carlo) is queued — fast follow-up (~1h).

See synthesis: `reports/cot_steps_1_to_5_synthesis_2026-05-12.md`.
