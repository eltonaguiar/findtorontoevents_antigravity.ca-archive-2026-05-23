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
