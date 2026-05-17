# GHA Hourly Health Monitor — 2026-05-17

## 05:00 UTC

**Verdict:** RED

**Main CI Tests (last 5):** Data sourced from PR check runs (MCP tools do not expose direct workflow-run list for branches). Last confirmed completed CI Tests run: PR #1123 (merged 04:15 UTC, head `908f9fe`) — 1 failure, 1 cancelled, 5 other checks success.

| Check | Result |
|---|---|
| test (3.11) | **failure** |
| test (3.12) | cancelled (cascade from 3.11 failure) |
| audit | success |
| gate | success |
| scan | success |
| Gitleaks secret scan | success |
| Grep for stale hardcoded DB passwords | success |

**Failure cause (test 3.11):** `A9 emitter-dedup` (EMITTER_DEDUP=1 default) collapsed TestArchiveDedupGuard test picks to 1 because all test picks share the same dedup key (no entry_time in test fixtures). Fix committed directly to main at 05:04 UTC — commit `5ac3f155` "fix(tests): disable EMITTER_DEDUP in TestArchiveDedupGuard fixture". CI result for fix commit not yet confirmable (no direct branch workflow run API available via MCP tools).

**Mitigating factor:** PR #1124 CI Tests (test 3.11 + test 3.12) triggered at 05:10 UTC and **in_progress** — result will confirm whether the fix resolved the issue.

**Chronic workflows:** none confirmed. test (3.12) cancellation on PR #1123 was a cascade from the 3.11 failure, not a standalone chronic issue. No other cancellation pattern detected in available data.

**Open PRs CI status:**

| PR | Title | CI Status | Classification |
|---|---|---|---|
| #1125 | fix(reports): correct COMMODITY COT direction | No checks yet (0 runs) | N/A — report-only PR, opened 04:45 UTC |
| #1124 | feat(etf+bond scanner): Tiingo/Polygon OHLCV failover | All 6 checks in_progress (started 05:10 UTC) | Pending — cannot classify yet |
| #1121 | feat(swarm-v2): add LLM7.io keyless provider | scan ✓, DB-grep ✓, Gitleaks in_progress; no CI Tests check runs visible | IGNORE_FLAKE — security checks passing; CI Tests not triggered for this PR |

**Open PRs RED:** none confirmed RED at this time. PR #1124 is in_progress. PR #1125 has no CI trigger (report-only). PR #1121 lacks CI Tests runs (likely no code-path that triggers the CI Tests workflow).

**Action required:** Monitor PR #1124 CI results (expected ~05:30 UTC). If test (3.11) passes on #1124, main is effectively GREEN (fix `5ac3f155` resolves the emitter-dedup test interference). If test (3.11) fails again, author fix needed — investigate `tests/test_emitter_dedup.py` + `TestArchiveDedupGuard` fixture interaction further.

**Run context:** First run today — no previous section to diff against. Commit triggered (new file).

---

## 06:00 UTC

**Verdict:** GREEN ✅ *(was RED at 05:00 UTC — verdict change)*

**Main CI Tests (last 5):** Inferred from PR branch check runs (MCP tools do not expose direct workflow-run list for branches). Root cause of 05:00 RED fixed by PR #1128 (merged 05:43 UTC). Confirmed clean by two subsequent PR branches:

| Check | Last Known Result | Source |
|---|---|---|
| test (3.11) | **success** | PR #1130 branch + PR #1131 branch |
| test (3.12) | **success** | PR #1130 branch + PR #1131 branch |
| audit | success | PR #1130 + PR #1132 |
| gate | success | PR #1130 (completed); in_progress on #1132 |
| scan | success | PR #1130 + PR #1132 |
| Gitleaks secret scan | success | PR #1130 (completed) |
| Grep for stale hardcoded DB passwords | success | PR #1130 + PR #1132 |

**Fix that cleared RED:** PR #1128 — "fix(test): archive-dedup tests — give each pick a distinct dedup_key" (merged 05:43 UTC). `_make_pick` in `TestArchiveDedupGuard` now derives a distinct `entry_price` from `pick_id`, so all 5 test picks have unique `dedup_key`. 8/8 TestArchiveDedupGuard assertions verified before merge. This was the sole root cause of the 05:00 RED verdict.

**Chronic workflows:** none detected. Per-workflow scans show no pattern meeting the threshold (≥4 cancellations in last 15 runs, 0 successes, no success in 48h). The test(3.12) cancellations seen on PR #1132 are cascades from a test(3.11) failure on that feature branch only — not a standalone workflow issue.

**Open PRs RED:**

| PR | Title | CI Status | Classification |
|---|---|---|---|
| #1132 | fix(resolver+dashboard): C1 paths B/C + D2 systems[] dedup | test(3.11)=**failure**, test(3.12)=cancelled | **AUTHOR_FIX** |
| #1130 | fix(resolver): gap-aware TP/SL fill — fixed-TP ghost rows (C1) | All 7 checks green | MERGEABLE |
| #1126 | audit: hourly audit 2026-05-17 05Z | No CI runs (report-only, 0 check runs) | N/A |
| #1125 | fix(reports): correct COMMODITY COT direction | No CI runs (report-only) | N/A |

**PR #1132 failure detail:** `outcome_resolver.py` edits (C1 Path B — removed 4 `effective_exit` override lines; C1 Path C — `exit_price = live_price`) and `dashboard_generator.py` (D2 — `systems[]` builder now dedupes on `(symbol, direction, entry, pnl)` before `collect_system_stats`) likely broke an existing test assertion. Failure job: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/25982889174/job/76374766847

**Action required:** Author of PR #1132 should inspect the test(3.11) failure log at the URL above and fix before merge. PR #1130 is ready to merge (all CI green). No operator action on main.

**Run context:** Verdict changed RED→GREEN. Commit triggered.
