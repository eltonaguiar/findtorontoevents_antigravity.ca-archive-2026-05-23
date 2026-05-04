# B5 Multi-AI Feedback — Gemma4-Style Architecture Review (2026-05-04)

> Second independent review for B5 (Cursor Phase 3: Concept-Aware Scoring).
> Based on reading concept_registry.py, elite_scorer.py, quality_gates.py.

## A. Confirmed assumptions

1. `CONCEPT_SCORING_SHADOW` flag at `alpha_engine/concept_registry.py:58` defaults
   to 0 and is read from environment. The pattern is consistent with
   `TAXONOMY_EMISSION` (default 1) and `CONCEPT_GATE_ENFORCE` (default 0).
   The Phase 3 (B5) is correctly identified as shadow-scoring only.

2. The skyrocket bonus was explicitly disabled at `elite_scorer.py:2550`
   with comment "No forward-test validation exists". The re-enable guard
   (n>=30 forward trades + WR>=50%) directly addresses the stated reason
   for disabling. This is the right acceptance criterion.

3. `concept_registry.py` already has `WIRING_STATUS["concept_scoring_shadow"]`
   as `opt-in` with `"wiring_pr": "B5 PR (TBD)"` — the module expected this PR.

4. `tests/test_concept_registry.py` asserts `CONCEPT_SCORING_SHADOW == 0` by
   default. After B5, this test must still pass (shadow remains off by default).

## B. Surfaced contradictions / blockers

1. **Import circularity risk.** If `concept_scorer.py` imports `elite_scorer.py`
   and `elite_scorer.py` imports `concept_scorer.py`, there's a circular import.
   Solution: `concept_scorer.py` should only import from `concept_registry.py`
   (which has no dependency on elite_scorer). `elite_scorer.py` imports
   `concept_scorer` at the call site (inside the function), not at module level.

2. **quality_gates.py existing structure.** `passes_active_gate()` in
   `audit_trail/quality_gates.py` does not return a "gate decision log" dict —
   it returns a bool. Adding explainability fields requires either:
   (a) A separate `get_concept_gate_context(pick)` helper that returns the
       concept metadata for logging purposes, or
   (b) A new `concept_gate_shadow_audit(pick)` function that computes what the
       concept modifier WOULD have contributed (logged but not applied).
   Option (b) is lower risk and cleaner.

3. **Pre/post score distribution.** The doc mentions "pre/post score-distribution
   capture per Cursor's Phase 0 baseline." This implies running
   `compute_elite_score` on a sample of closed picks with shadow=OFF and shadow=ON
   and capturing the score diff. This should be a test fixture, not a production
   path change.

## C. Recommended deltas

1. Import `concept_scorer` inside `compute_elite_score()` function body (not
   at module level) to avoid any circular import risk.
2. Add `concept_gate_shadow_audit(pick) -> dict` to quality_gates.py as a
   standalone helper (no change to `passes_active_gate`).
3. The pre/post distribution test: run N=50 sample picks through scorer with
   `CONCEPT_SCORING_SHADOW=0` vs `=1`; assert score delta is bounded in ±3.

## D. Net verdict

**Ready-to-ship.** Design is sound. The two implementation risks (circular
import, quality_gates return type) are both resolvable with the deltas above.
The 7-day shadow run before any flag-flip is mandatory and should be enforced
by a note in the PR description.
