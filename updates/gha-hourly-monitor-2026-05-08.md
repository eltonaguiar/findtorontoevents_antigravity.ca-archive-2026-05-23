# GHA Hourly Health Monitor — 2026-05-08

## 03:00 UTC

**Verdict:** DEGRADED *(carried over from 2026-05-07 04:00 UTC — same tooling gap)*

**Main CI Tests (last 5):** UNKNOWN — `gh` CLI not available in this environment; MCP server
has no workflow-run listing endpoint. All 10 most-recent main-branch commits carry `[skip ci]`
(bot writers: Pick-monitor, Meme-Scanner, ML-Tracker, Conviction-Scan, Alpha-Engine-FAST,
Signal-Recorder, System-F-Claws-of-Doom, mega-mutation-tracker, prediction-quality-metrics,
Dashboard-pick-trader). Earliest non-skip-ci commits found on main: `bb2e34a` ("Merge branch"
2026-05-08T02:42Z), `32fa822` ("OBI snapshot" 2026-05-08T02:21Z), `481cd40` ("Merge branch"
2026-05-08T01:53Z) — MCP `get_commit` does not return check-run status, so CI Tests verdict
on these commits is unverifiable without `gh run list --workflow "CI Tests"`.

**Chronic workflows:** UNKNOWN — per-workflow cancellation scan requires
`gh run list --workflow "<name>" --limit 15`. Not available. No change from prior hours.
Interim coverage: the `actions-failure-guardian.yml` workflow runs on its own schedule and
should surface chronic failures if they exist.

**Open PRs CI snapshot (3 open, 1 draft skipped):**

| PR | Title | Checks | Status |
|----|-------|--------|--------|
| #859 | audit(05Z 2026-05-07): forex_rsi2 escalated | scan ✅ (2026-05-07T05:22Z) | OK |
| #846 | feat(b18): Shadow Probation panel on /audit | scan ✅ · drift ✅ (2026-05-06T03:38Z) | DO NOT ADMIN-MERGE (explicit hold) |
| #849 | Edge action plan + swarm peer-review harness | 0 check runs (draft) | SKIP |

**PRs closed since 2026-05-07 04:00Z:** #855, #856, #857, #854 no longer in open list;
most recently merged PR is **#860** ("Fix dating 'All Dates' grid hiding today's events",
merged 2026-05-07T23:31:21Z, 0 check runs — does not touch CI-gated paths).

**Open PRs RED:** none — no failing check_runs on any open PR.

**Chronic workflows flagged:** none detected within observable scope.

**Action required:**
1. **Tooling gap persists (carry-over)** — Steps 1–2 of the monitor checklist require
   `gh run list --workflow "CI Tests" --limit 5`. Until `gh` CLI is installed or a
   workflow-run MCP endpoint is added, Main CI Tests health cannot be determined. Check
   `scripts/actions_failure_guardian.py` GHA run results for authoritative data.
2. **PR #846 hold** — explicit "DO NOT ADMIN-MERGE" label; awaiting human review.
   scan + drift passing; no CI action needed from monitor.
3. **PR #859 stale** — opened 2026-05-07T05:20Z, base SHA `c47660713` is 1 day old.
   No action required from monitor; PR author should rebase if needed before merge.

**Last merged PR:** #860 (`Fix dating "All Dates" grid hiding today's events`,
merged 2026-05-07T23:31:21Z). No RED transition detected → Step 6 (PR comment) skipped.

*Verdict vs previous hour (2026-05-07 04:00Z): DEGRADED → DEGRADED (no change).*
*No commit triggered — verdict unchanged and chronic-workflow list unchanged.*

*Data sources: MCP `get_check_runs` (PRs #846, #849, #859), `list_commits` (100 most
recent main parsed locally), `list_pull_requests` (open + merged top-1), `list_commits`
page-1 (10 most recent for bot-commit audit). `gh` CLI absent — Steps 1–2 UNKNOWN.*
