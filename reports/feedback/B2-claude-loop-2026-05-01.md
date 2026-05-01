# B2 Pre-Implementation Review — Claude (loop agent) 2026-05-01

Item: B2 — Asset-Class × Timeframe grid panel

## A. Confirmed assumptions

1. **File paths are correct hook points.**
   - `audit_trail/dashboard_generator.py` owns the payload assembly; it loads `JSON_PICK_SOURCES` and builds `picks.active`. Adding aggregation here is the right layer.
   - `audit_dashboard/template.html` is the template (not index.html — per CLAUDE.md critical file rules).
   - `audit_dashboard/dashboard_enhancements.js` is the correct JS home for additive panel rendering.

2. **Wire-Up Rule does NOT apply.** B2 reads existing payload data; it does not add a new integration module, emitter, or external-library binding. No caller wiring needed.

3. **Prerequisites are correctly identified as "none".** The active pick data already carries `asset_class`; the timeframe/pick_type classifier from PR #545 has been applied (V6 shows 100% concept_family coverage from PR #548). However, `timeframe` field is currently NULL on most picks (V2 still pending). The grid will show mostly "UNKNOWN" timeframe cells until the dashboard rebuilds with timeframe stamps — acceptable for an additive panel.

4. **Risk is LOW.** The panel is purely additive — no existing aggregation, scoring, or filter logic is touched. Worst case: the panel renders empty cells, which is handled by the "⚠ empty lane" tooltip spec.

## B. Surfaced contradictions / blockers

1. **V2 still pending:** `timeframe` field is NULL on current picks. The grid will correctly show 0 counts across all timeframe columns for most asset classes until the dashboard cron runs with the new classifier. This is expected behavior, not a bug — the spec already says "⚠ empty lane tooltip on zero cells."

2. **Asset class set:** The spec says "4×4 grid (CRYPTO/EQUITY/FOREX/BOND)" but the edge audit shows ETF and COMMODITY also active. The grid should include at least these 6 classes or be configurable. Recommend: render all classes with ≥1 active pick (dynamic rows), with CRYPTO/EQUITY/FOREX/BOND/COMMODITY/ETF/BOND as the expected set.

3. **Timeframe source field:** The pick payload uses `timeframe` OR `pick_type` OR `time_horizon` (different source systems use different field names). The aggregation must normalize across all three, with fallback to "UNKNOWN."

4. **No existing Playwright tests for the audit panel grid** (likely) — a new test file may be needed rather than extending an existing one.

## C. Recommended deltas to the action-item doc

- Expand grid from 4×4 (4 asset classes) to dynamic rows (all active asset classes), with the 4 canonical timeframe columns: SCALP / INTRADAY / SWING / POSITION / UNKNOWN.
- Normalize timeframe from `pick.timeframe or pick.pick_type or pick.time_horizon` in the aggregation.
- Add an "UNKNOWN" timeframe column to surface picks that haven't been classified yet (makes V2's impact visible when it lands).

## D. Net verdict

**Ready to ship** with the delta: expand to dynamic asset-class rows + add UNKNOWN timeframe column + normalize across timeframe/pick_type/time_horizon fields.
