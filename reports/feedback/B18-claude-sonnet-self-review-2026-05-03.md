# B18 Multi-AI Feedback — Claude Sonnet (self-review proxy) — 2026-05-03

**Item reviewed:** B18 — Shadow-mode auto-promotion for "no closed history" strategies  
**Reviewer:** Claude Sonnet 4.6 (self-review against §5 criteria)  
**Date:** 2026-05-03

---

## A. Confirmed assumptions

1. **File paths are correct hook points.**
   - `audit_trail/quality_gates.py` at line 3882 (`passes_active_gate`) and post-line 4705 (after the gate body) — adding `should_shadow_promote()` as a standalone helper that is called from `dashboard_generator.py` is the right architecture. The function is a pure gate; state (shadow count) is passed by the caller.
   - `audit_trail/dashboard_generator.py` at line ~13546 (after `final_active_picks` is built from `_is_pre_score_active_candidate` filter) — this is the right place to inject shadow picks since both the raw `active` list and `resolved_closed` are in scope at that point.
   - `tools/dashboard_hc_rules.py` at line 368 (`passes_high_conviction_pick`) — the shadow_mode early-return belongs before `evaluate_hc_gates_1_to_9` so shadow picks never pass HC regardless of gate scores.

2. **Wire-Up Rule respected.**  
   - `should_shadow_promote()` has a direct caller in `dashboard_generator.py`'s `generate()` function — Wire-Up Rule satisfied.
   - The feature is default-OFF behind `SHADOW_MODE_AUTO_PROMOTE_ENABLED=1`. PR body will flag it as opt-in with a wiring plan describing the shadow-graduation path.

3. **Prereqs correctly identified.**  
   - B16 (`tools/forward_edge_audit.py`) ships `after_cost_net_per_trade` and `wilson_lb_wr` fields on picks. B18 uses these in the graduation check (after 10 shadow-closed picks: recompute using B16 metrics). B16 ✅ on main — prereq satisfied.

4. **Test plan is reasonable.**  
   - Existing tests in `tests/test_quality_gates.py` and `tests/test_dashboard_generator.py` can be extended with shadow-specific cases (extend rather than create-new). However, the logic is isolated enough that a new `tests/test_shadow_promotion.py` is cleaner and avoids bloating existing test files.
   - Unit tests should cover: flag-off default, zero-closed-history path, closed-history blocks, raw-count minimum, system-wide cap, HC exclusion.

5. **Risk classification is accurate.**  
   - MEDIUM is correct. The feature is default-OFF, but it does modify `final_active_picks` by appending picks that previously failed quality gates. If the env flag is accidentally enabled in production without operator review, shadow picks will appear on /audit. Mitigation: clear `shadow_mode=True` label in the dashboard payload so the operator can identify them.

---

## B. Surfaced contradictions / blockers

1. **`active` list mutation risk.** The raw `active` list contains objects that are also pointed to by other data structures (e.g., the `by_strategy` / `by_source` breakdown). Appending to `final_active_picks` is safe; mutating the pick dict in-place (adding `shadow_mode=True`) could affect those other aggregations. **Mitigation:** copy the pick dict before setting `shadow_mode=True` — use `{**rp, "shadow_mode": True}` rather than modifying in-place.

2. **14-day active_raw window is not tracked.** The B18 spec says "≥10 active_raw emits over a 14-day window." The raw `active` list contains only current active picks (not a 14-day rolling count). For the initial implementation, counting picks in the current raw `active` list per strategy is a reasonable approximation — the doc should note this explicitly. Full 14-day rolling window would require persisting emit counts to a cache file (scope creep for v1).

3. **Strategy name collision risk.** The raw `active` list uses `pick.get("strategy")` as the key; some picks use `source_system` when `strategy` is empty. The implementation should key on `source_system` (more stable) and fall back to `strategy`.

4. **System-wide cap interaction with existing pick gate bypasses.** The pair-exception carve-out (B19, merged #620) also appends to `final_active_picks` after gate filtering. B18 should check `id()` membership in the ALREADY-filtered final list (not just the pre-gate active list) to avoid double-counting pair-exception picks in the shadow promotion path.

---

## C. Recommended deltas to the action-item doc

1. Clarify that "14-day window" is approximated as "current raw active count per strategy" in v1.
2. Specify that in-place mutation of the raw pick dict must be avoided — use `{**pick, "shadow_mode": True}`.
3. Note that the "Shadow Probation" panel is opt-in (informational only), not a gate change.
4. Add explicit acceptance criterion: `shadow_mode=True` picks are NOT included in asset-class aggregate WR/PF stats in the dashboard.

---

## D. Net verdict

**Ready-to-ship** with the deltas applied:
- Use `{**rp, ...}` copy pattern (not in-place mutation)
- Key shadow candidates by `source_system` first, `strategy` fallback
- 14-day window = current raw count (document the approximation)
- Tests must cover the HC exclusion and the system-wide cap
