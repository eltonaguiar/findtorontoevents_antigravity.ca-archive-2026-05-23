# B18 Multi-AI Feedback — Codebuff proxy (self-review) — 2026-05-03

**Item reviewed:** B18 — Shadow-mode auto-promotion for "no closed history" strategies  
**Reviewer:** Codebuff proxy (Claude Sonnet self-review, second pass)  
**Date:** 2026-05-03

---

## A. Confirmed assumptions

1. **`passes_active_gate` is the right caller for `should_shadow_promote` — confirmed NOT.**  
   Re-reading `passes_active_gate()`: it processes one pick at a time with no access to system-wide state. The "system-wide cap of 5" cannot be enforced here. Correct hook is `dashboard_generator.generate()` post-`final_active_picks` construction, where full `active` (raw) and `resolved_closed` are available.

2. **`dashboard_hc_rules.passes_high_conviction_pick` is the right HC exclusion point.**  
   Confirmed by reading the function at line 368: it delegates to `evaluate_hc_gates_1_to_9` and `passes_stamped_tier_supplemental_path`. A top-level `if pick.get("shadow_mode"): return False` before both guards is the correct pattern — mirrors how `exception_carve_out` is handled elsewhere.

3. **Test file: new file preferred over extending existing.**  
   `tests/test_quality_gates.py` is 3,200+ lines. Adding 6+ shadow-mode tests inline would bury them. New `tests/test_shadow_promotion.py` is correct.

4. **Graduation path (≥10 closed shadow picks → recompute → graduate or demote) is OUT OF SCOPE for v1.**  
   This requires a separate promotion-event tracking file and a cron step. For v1, the PR should implement shadow promotion only. Graduation is a v2 follow-up (B18b). The PR body should note this scope explicitly.

---

## B. Surfaced contradictions / blockers

1. **`_is_pre_score_active_candidate` filters by trust tier (BANNED/AVOID) and non-empty strategy.** Shadow promotion should NOT bypass trust-tier BANNED/AVOID picks — these are system-level blocks. The implementation must apply `_is_pre_score_active_candidate(pick)` to any shadow candidate before promoting it.

2. **Score-based gate floor:** The spec says shadow picks are "visible on /audit but flagged with `shadow_mode=true`". The current `passes_active_gate` enforces a score floor of 40. For shadow picks, by definition their score may be 0 or below 40 (that's why they were filtered). The implementation should still require a non-negative score to avoid promotin garbage picks (score <= 0 should remain blocked even for shadow mode). Use `score > 0` as the minimum bar for shadow promotion candidates.

3. **The "10% of normal size" sizing specification** is a live-trading concept — the dashboard is read-only and doesn't control position sizing. Mark this as "out of scope for dashboard-only v1; relevant if picks are wired to a live sizing module."

4. **No existing `shadow_probation_panel` template hook exists.** Adding a Shadow Probation panel to `template.html` is non-trivial — it requires editing `audit_dashboard/template.html` (hand-coded HTML, 4,845+ lines). For v1, emit the `shadow_probation` array in the payload only; defer the UI panel to a follow-up PR to keep this PR small and independent.

---

## C. Recommended deltas to the action-item doc

1. **Scope v1 to: helper + dashboard_generator hook + HC exclusion + tests.** No UI panel in v1.
2. **Add acceptance criterion:** shadow candidates must still pass `_is_pre_score_active_candidate` (no BANNED/AVOID trust tier, non-empty strategy) AND have score > 0.
3. **Document that "10% sizing" is a live-trading concern** not relevant to the dashboard display layer.
4. **Graduation (≥10 closed shadow picks → promote/demote)** is B18b, a separate PR after shadow data accumulates.

---

## D. Net verdict

**Ready-to-ship** with scope trimmed to v1 (no UI panel, no graduation logic). Key constraints:
- Shadow candidates must pass `_is_pre_score_active_candidate` AND have score > 0
- HC exclusion via top-level guard in `passes_high_conviction_pick`
- Emit `shadow_probation` list in payload (no template change)
- 6 unit tests minimum (flag-off, zero-closed, has-closed blocks, raw-count floor, cap enforcement, HC exclusion)
