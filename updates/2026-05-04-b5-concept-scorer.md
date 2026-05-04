# B5 — Cursor Phase 3: Concept-Aware Scoring (Shadow Mode)

**Date:** 2026-05-04  
**PR branch:** `feat/b5-concept-scorer-2026-05-04`  
**Risk:** HIGH → mitigated by default-OFF flag (`CONCEPT_SCORING_SHADOW=0`)  
**Status:** Shadow mode implementation complete; 7-day soak required before flag flip

## What changed

### New: `alpha_engine/concept_scorer.py`

Shared module that provides concept-family based scoring modifiers for
`elite_scorer.py`. Key properties:

- **Shadow-mode only.** When `CONCEPT_SCORING_SHADOW=0` (default), always returns
  `pts=0` — zero production impact until operator enables the flag.
- **Bounded modifiers.** All pts values are in `[-3, +3]` on the 0-100 elite score
  scale, preventing concept family from dominating other scoring components.
- **Forward-test gated.** Positive modifiers for `skyrocket` (+3) and
  `tradingagents` (+2) require `strategy_perf.closed_picks >= 30` AND
  `win_rate >= 50%/55%` respectively — directly addresses the "No forward-test
  validation exists" comment at `elite_scorer.py:2547`.
- **Unconditional small modifiers.** `long_term_value` +1, `penny_stock` -1,
  `meme_coin` -2, `reverse_engineer` -1 (no gate — risk/type signals, not
  validation-dependent).
- **Neutral families.** `standard` and `mercury2` → 0 pts always.

### `alpha_engine/elite_scorer.py` — section 13 hook

Appended section 13 after section 12 (BTC lead-lag / uncertainty adjustment):

```
# 13. Concept-aware scoring modifier (shadow mode only)
#     CONCEPT_SCORING_SHADOW=0 by default → pts always 0, no production impact.
```

The hook calls `compute_concept_modifier(pick, strategy_perf)` inside a
try/except so any import failure leaves scoring unchanged.

Section 10 (skyrocket_pts) remains zeroed — the concept_scorer now handles
the skyrocket family's forward-test-gated re-enablement.

### `audit_trail/quality_gates.py` — `concept_gate_shadow_audit()` helper

New standalone function that returns concept metadata for gate explainability.
Does **not** change `passes_active_gate()` behaviour. Returns what the concept
modifier *would* contribute, logged separately for analysis.

### `tests/test_concept_scorer.py` — 27 tests

- Shadow flag gate (2 tests)
- All 8 families bounded in [-3, +3] (8 parametrized)
- Skyrocket: gated when n<30, gated when WR<50%, bonus when n≥30+WR≥50% (4)
- TradingAgents: gated n<30, bonus n≥30+WR≥55% (2)
- Unconditional modifiers: long_term_value, penny_stock, meme_coin, reverse_engineer (4)
- Neutral: standard, mercury2 (2)
- Robustness: missing/unknown concept_family (2)
- Pre/post score distribution bounded ±3 (1)
- concept_gate_shadow_audit returns required keys (1)

All 27 tests pass.

## Wire-Up Rule compliance

**Opt-in sidecar pattern:**
- `concept_scorer.py` is called from `alpha_engine/elite_scorer.py::compute_elite_score`
  (section 13 hook) — production caller exists.
- Default-OFF via `CONCEPT_SCORING_SHADOW=0` makes this opt-in.
- Wiring plan: operator sets `CONCEPT_SCORING_SHADOW=1` after ≥7-day shadow review
  (earliest: **2026-05-11**). No code change required for the flag flip — it's an
  env-var-only operator action.

## Acceptance criteria check

| Criterion | Status |
|---|---|
| `concept_scorer.py` shadow-only (no prod impact at default) | ✅ |
| All pts in [-3, +3] | ✅ 27 tests |
| Skyrocket bonus gated on n≥30, WR≥50% | ✅ |
| Ships behind `CONCEPT_SCORING_SHADOW` flag | ✅ |
| `py_compile` passes all 3 files | ✅ |
| Per-PR `updates/` doc | ✅ this file |
| Wire-Up Rule: production caller named | ✅ |

## References

- B4 (Cursor Phase 2): merged PR #566, concept_registry.py scaffold
- B5 action item: `reports/REMAINING_ACTION_ITEMS_2026_04_30.md §4`
- Feedback docs: `reports/feedback/B5-self-review-codereview-2026-05-04.md`,
  `reports/feedback/B5-gemma4-style-2026-05-04.md`
