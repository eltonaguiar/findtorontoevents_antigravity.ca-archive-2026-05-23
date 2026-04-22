# HC Threshold Optuna Sweep — 2026-04-21

Prototype only. **DO NOT auto-apply.** Past-only fit on closed picks; not forward-tested.
Per `MEMORY.md > feedback_confidence_is_not_edge`: realized PF from a static
retrospective is **not** edge — treat these numbers as hypothesis candidates
only.

## Methodology

- **Dataset:** `audit_trail/data/universal_resolved_picks.json` — 5000 CLOSED
  crypto picks (status=CLOSED, pnl_pct present). Realized baseline: 44.0% WR,
  avg pnl 0.29%.
- **Predicate:** `tools/dashboard_hc_rules.py::passes_high_conviction_pick` (not
  modified). `get_hc_gate_params()` monkey-patched per trial.
- **Search space (11 params):** `scoreFloor{Crypto,Equity,Forex}`,
  `forwardWRMinPct{Crypto,Equity,Forex}`, `forexRelaxedWRMinPct`,
  `confidenceMax`, `independentGroupsMin`, `trustScoreMin{Crypto,Other}`.
- **Enrichment for missing fields:** score=55, trust_score=6, fwd_wr=0.50,
  fwd_trades=30, confidence=0.70, trust_tier=CANDIDATE, regime=neutral,
  wf_verdict=PASSING. Real values are used when present (confidence 42.6%,
  forward stats 7.6%, trust_tier 3.5%).
- **Objective:** `PF + 0.25 * log(n)/log(total_n)` with hard constraint
  `n_retained >= 100` (penalty −10 below).
- **Sampler:** TPE (seed=42), 100 trials, Optuna 4.7.0, Python 3.14.2.

## Baseline

| Config                            | n_retained | WR    | PF    | total_pnl |
|-----------------------------------|------------|-------|-------|-----------|
| Current hybrid params             | **0**      | –     | –     | –         |
| Same, but `independentGroupsMin=1`| 3341       | 45.9% | 1.344 | +1052.07  |

The current-params baseline retains **zero** picks because the
`universal_resolved_picks.json` snapshot stores only `source_system` (singular);
Gate 8 (`independentGroupsMin=3`) rejects 100% of picks. This is a
**dataset-shape finding**, not a config flaw — live picks carry a multi-source
`source_systems` list that the resolved-picks archive does not preserve.

## Top 3 candidates

| rank | obj   | n    | WR    | PF    | total_pnl | bindings vs current                  |
|------|-------|------|-------|-------|-----------|--------------------------------------|
| 1    | 1.583 | 3339 | 45.9% | 1.345 | +1054.40  | indGrps=1, confMax=0.777             |
| 2    | 1.583 | 3339 | 45.9% | 1.345 | +1054.40  | indGrps=1, confMax=0.800             |
| 3    | 1.583 | 3341 | 45.9% | 1.344 | +1052.07  | indGrps=1 only (ties baseline_ig1)   |

All top trials collapse into a plateau of WR≈45.9% / PF≈1.345. Optuna's small
PF edge (+0.001) comes from `confidenceMax ≈ 0.78` clipping 2 high-confidence
losers. The other 10 swept parameters sit in "non-binding" regions under our
neutral-default enrichment.

## Delta table — proposed vs current

| Param                  | Current | Proposed | Reason (prototype-only)                            |
|------------------------|---------|----------|----------------------------------------------------|
| `independentGroupsMin` | 3       | **3**    | **KEEP.** The indGrps=1 "win" is an artefact of the archive schema, NOT evidence the gate should relax. Live picks have full source_systems arrays. |
| `confidenceMax`        | 0.90    | 0.78–0.80 (prototype hint) | Weak past-only signal; PF +0.001. Investigate further with live data before changing. |
| `scoreFloorCrypto`     | 45      | 45       | No binding signal under current enrichment defaults. |
| `forwardWRMinPctCrypto`| 40      | 40       | Same — real fwd_wr coverage is only 7.6% of rows.   |
| All other 7 params     | —       | —        | Non-binding in this sweep; insufficient evidence.   |

## Caveats

1. **Overfitting risk:** 100 trials × 11 params on a single 5000-pick window is
   fit-to-noise territory.
2. **Past-only:** The dataset is realized closed picks. HC gates are prospective
   filters applied *before* trades close — retroactive filtering can't model
   selection effects (trades that never opened because HC rejected them).
3. **Field sparsity:** Forward stats present on 7.6% of rows, trust_tier on
   3.5%, regime on 0.4%. The enrichment defaults substitute for 90%+ of
   per-row gate inputs, so swept params on those fields have minimal signal.
4. **Gate 8 archive schema mismatch:** See baseline discussion above. The #1
   improvement from a data-quality standpoint is to persist the full
   `source_systems` list into `universal_resolved_picks.json`, not to change
   HC thresholds.
5. **Single asset class:** Dataset is 100% crypto; Equity/Forex floor moves
   cannot be evaluated here.

## Artefacts

- Script: `tools/optimize_hc_thresholds.py`
- Output JSON: `C:/Users/zerou/AppData/Local/Temp/hc_best_params_2026-04-21.json`
  (default via `tempfile.gettempdir()`)

**Action:** Do NOT modify `config/hc_gate_params.json`. File an issue to add
`source_systems` (list) to the resolved-picks archive, then re-run this sweep
on the enriched dataset before drawing conclusions.
