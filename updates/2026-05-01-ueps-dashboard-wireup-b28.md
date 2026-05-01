# 2026-05-01 — B28: UEPS direct JSON_PICK_SOURCES registration

## Summary

Fixes the UEPS V1 race condition: PR #547's `sync_to_active_picks()` was
correctly inserting 30 UEPS long-picks into `active_picks.json`, but
competing `alpha-engine-live` and `copy-trader-intel` crons were performing
a **9,824-line wholesale rewrite** of that file within ~4h of every sync,
wiping all UEPS rows before the next dashboard rebuild could see them.

## Root cause (§6.7 of reports/REMAINING_ACTION_ITEMS_2026_04_30.md)

| Time (UTC) | Event | Result |
|---|---|---|
| 2026-04-30 20:55 | UEPS workflow synced 30 rows | active_picks.json gains UEPS rows |
| 2026-05-01 01:31 | UEPS workflow re-synced 30 rows | Re-confirmed |
| 2026-05-01 05:26 | alpha-engine-live cron ran | **9,824-line rewrite — UEPS rows wiped** |
| 2026-05-01 05:45 | V1 verification | 0 UEPS rows in active_picks.json |

The insert-only approach was architecturally wrong: `active_picks.json` is a
shared, compete-for-write file. UEPS needs its own stable file that no other
cron touches.

## Fix

Registers `audit_dashboard/data/ueps_picks.json` directly in
`audit_trail/dashboard_generator.JSON_PICK_SOURCES` under the `"ueps"` key —
the same pattern as TradingAgents (PR #544) and skyrocket (PR #546).

Also teaches `_extract_picks()` to recognise the `long_picks` key used by
the UEPS JSON schema so picks surface on /audit's main table.

Drops `alpha_engine/data/active_picks.json` from the workflow's `git add`
step to eliminate the race condition at source.

## Files changed

| File | Change |
|---|---|
| `audit_trail/dashboard_generator.py` | Add `"long_picks"` to `_extract_picks()` key list; append `("ueps", "audit_dashboard/data/ueps_picks.json", None)` to `JSON_PICK_SOURCES` |
| `.github/workflows/ueps-pick-runner.yml` | Drop `active_picks.json` from `git add`; update header comment |
| `tools/run_ueps_pickers.py` | Add deprecation note to `sync_to_active_picks()` docstring |
| `tests/test_ueps_dashboard_wireup.py` | **New** — 6 tests pinning the registration contract |
| `tests/test_ueps_active_sync_workflow.py` | Update to assert `active_picks.json` is NOT in git add |

## Verification

After merge, V1 will pass on the next dashboard rebuild (within 1h):
```
python -c "
import json
d = json.load(open('audit_dashboard/data/dashboard_data.json'))
active = d['picks']['active']
ueps = [p for p in active if p.get('source','').startswith('ueps') or p.get('pick_type')=='long_term_value']
print(f'UEPS picks on /audit: {len(ueps)}')
"
```
Expected: ≥1 (30 if the full long_picks list passes the active gate).

## Wire-Up Rule

Wired: `JSON_PICK_SOURCES` is read directly by `build_dashboard_data()` in
`audit_trail/dashboard_generator.py` — every source registered there flows
to the `/audit` dashboard. No opt-in flag needed; this is a pure registration.
