# GHA Hourly Health Monitor — 2026-05-15

## 05:00 UTC

**Verdict:** RED

**Main CI Tests (last run on main):** 0 success, 1 failure, 0 in_progress
> Note: `gh` CLI unavailable in this environment; assessment based on GitHub MCP check-run queries against recently merged PRs. The last CI Tests run on main came from PR #1036 (merged 04:41Z), which showed `test (3.11)` = **failure**, `test (3.12)` = **cancelled**. PRs merged after that (#1038, #1034, #1031) were docs/skills-only and did not trigger the full test matrix.

**Chronic workflows:** none independently chronic
> `test (3.12)` is consistently cancelled, but this is a matrix fail-fast cascade from `test (3.11)` failing — not a standalone cancellation loop. All other workflow jobs (`scan`, `audit`, `drift`) are passing.

**Open PRs RED:**

| PR | Title | Failing checks | Classification |
|---|---|---|---|
| #1037 | feat(crypto): BTC UTC-hour death-zone filter | test(3.11) failure, gate failure, test(3.12) cancelled | **AUTHOR_FIX** |
| #1027 | feat(crypto): SHORT direction bias multiplier | test(3.11) failure, gate failure, test(3.12) cancelled | **AUTHOR_FIX** |
| #1026 | feat: Phase J ML-calibration banner + Kilo P0 fix | test(3.11) failure, gate failure, test(3.12) cancelled | **AUTHOR_FIX** |

PRs with scan-only (no test suite triggered — docs/archive/config branches):
- #1040, #1039: scan passing (docs-only, no test matrix needed)
- #1029: scan passing (no CI Tests matrix triggered)
- #1030, #1032: no check runs recorded

**Systemic failure pattern:** The `test (3.11)` job has been failing consistently across every code-touching PR opened today, starting at ~03:13Z (PR #1026), through 04:30Z (PR #1037). This is a **pre-existing shared test suite break**, not individual PR authoring errors. The `gate` job also fails on every PR where tests fail. PR #1036 was merged into main with this failure already present.

**Action required:** operator/author should investigate the CI test suite break. The failure predates today's PRs and is systemic — a single fix on main (or the shared test runner config) should unblock all three RED PRs. Likely cause: import error or missing dependency in a shared module, OR a test that asserts against live data that changed. Run `python -m pytest tests/ -x --tb=short` on main to locate the failing test.

**Run URLs for investigation:**
- PR #1037 test(3.11): https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/25900316274/job/76122100208
- PR #1026 test(3.11): https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/25898178319/job/76115634793
- PR #1037 gate: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/25900316224/job/76122100273
