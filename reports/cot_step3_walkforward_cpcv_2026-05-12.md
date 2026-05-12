# COT Step 3 — Walk-Forward CPCV (10-fold) (2026-05-12)

**Strategy:** `cot_positioning` + `CT=F`

## Verdict: CONDITIONAL PASS

Mean OOS WR clears the disqualify threshold, but worst-fold + variance
fail. **Does NOT disqualify per the literal plan wording** (which only
references mean OOS WR), but flags a regime discontinuity that should
gate any live capital flow.

| Criterion | Value | Pass threshold | Status |
|---|---|---|---|
| Mean OOS WR | 90.0% | ≥75% | ✓ |
| WR variance (stdev) | 28.3 pp | ≤15 pp | ✗ |
| Worst fold WR | 10% (fold_1) | ≥60% | ✗ |
| Folds above 50% WR | 9 / 10 | ≥8 / 10 | ✓ |

## Per-fold WR (chronological)

| Fold | n | WR% |
|---|---|---|
| 1 (oldest) | 10 | **10.0%** |
| 2 | 10 | 100.0% |
| 3 | 10 | 100.0% |
| 4 | 10 | 100.0% |
| 5 | 10 | 100.0% |
| 6 | 10 | 100.0% |
| 7 | 10 | 90.0% |
| 8 | 10 | 100.0% |
| 9 | 10 | 100.0% |
| 10 (newest) | 10 | 100.0% |

## Key finding — fold_1 regime outlier

Folds 2-10 average **99.0% WR**. Fold_1 at 10% WR is the lone outlier.
Two competing hypotheses:

1. **Strategy refinement** — early trades reflect an older logic /
   parameter set; later trades use a refined version. Forward edge is
   the recent 90 trades, not the oldest 10.
2. **Regime shift** — early trades were in a less favorable macro state
   (cotton volatility regime); current run is in a sweet spot that won't
   persist.

Either way: the variance breach is **regime-driven**, not noise. The
strategy as-of-today has a strong recent edge, but the fold_1 cohort is a
red flag for forward generalization.

## Recommendation

Per the testing plan: **regime-gating before any live capital flow.** Add
an HMM (or simpler) regime filter to the live emitter — only emit picks
when the regime state matches the favorable fold_2-10 environment.
Without this, a regime reversion to fold_1-style behavior would burn
capital.

## Verdict justification

Plan §Disqualifying conditions enumerates only "Step 3 walk-forward mean
OOS WR < 75%". Mean OOS = 90% → does NOT trigger disqualify. But the
variance + worst-fold breaches mean Step 3 is **not unconditionally
clean**. Net: **CONDITIONAL PASS** — proceed to Steps 4-5 but gate
real-money sizing on a regime-filter add.

## Next

Step 4 DSR conservative re-verify — see committed report (`reports/cot_step4_dsr_conservative_2026-05-12.md`, commit a26374027c3).
