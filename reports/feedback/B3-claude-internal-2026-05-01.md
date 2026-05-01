# B3 Multi-AI Feedback: Freshness empty_timeframe_lanes extension (internal review)
*External AIs unavailable in loop env — internal review per §5 protocol*

## A. Confirmed assumptions

1. **File path correct:** `tools/generate_asset_class_freshness_report.py` is 169 lines. The change is an extension — add an `empty_timeframe_lanes` list to the output artifact.
2. **Prereq satisfied:** B2 (PR #558) pre-wires `payload["summary"]["class_tf_grid"]["empty_lanes"]` in the dashboard. B3 should produce a COMPATIBLE list that can cross-reference this.
3. **Wire-Up Rule:** Tool is warn-only artifact. Opt-in sidecar with wiring plan: future cron calls this tool before dashboard regen and injects the empty_lanes list into dashboard payload.
4. **Test file exists:** `tests/test_asset_class_freshness_report.py` should be extended, not replaced.
5. **Risk:** LOW. Additive schema field on the artifact. No behavior change.

## B. Surfaced contradictions

- The freshness tool reads `audit_dashboard/data/dashboard_data.json` (a `recent_closed` pool) whereas B2's grid uses `picks.active`. For `empty_timeframe_lanes`, we need the ACTIVE pick distribution (what's zero now?), not closed. 
- Recommend: add a separate `--active-input` flag that reads the active picks section, OR add the empty_lanes computation using the same `picks.active` data that B2's `class_tf_grid` uses.

## C. Recommended deltas

- Add `empty_timeframe_lanes: list[dict]` to the report artifact, each entry: `{"asset_class": "CRYPTO", "timeframe": "SCALP", "active_count": 0, "last_active_days_ago": null}`
- Read from `payload["picks"]["active"]` for active counts (same source as B2's grid)
- Reuse the 4×4 ASSET_CLASSES × TIMEFRAMES from B2's grid definition

## D. Net verdict

**Ready to ship.** Simple additive extension.
