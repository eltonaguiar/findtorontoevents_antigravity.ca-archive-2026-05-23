# GHA Hourly Health Monitor — 2026-05-12

## 05:00 UTC

**Verdict:** DEGRADED

**Main CI Tests (last 5):** Inferred from merged-PR check runs (gh CLI unavailable; direct workflow-run history accessed via MCP check_runs). Last 3 "CI Tests" executions on code PRs all passed — PR #909 (merged 05:00): test(3.11) ✅ test(3.12) ✅; PR #912 (merged 04:58): test(3.11) ✅ test(3.12) ✅; PR #906 (merged 04:58): test(3.11) ✅ test(3.12) ✅. Docs-only merges #915 and #911 triggered scan only (no CI Tests run). **3 success, 0 failure, 0 in_progress — main CI Tests GREEN.**

**Chronic workflows:** none meeting cancellation criteria. Side note: `gate` workflow shows FAILURE on 4/4 recently sampled PRs (#916, #909, #912, #906) with 0 successes visible (run IDs: 25714591174, 25714401989, 25714078856, 25714072817). This is a persistent FAILURE pattern (not cancellation) — PRs are merging regardless, so `gate` appears non-blocking. Warrants operator investigation but does not trip the CHRONIC-cancel threshold.

**Open PRs RED:** #916 "feat(commodity): seasonal supply-demand strategy (PR-I)" — `test (3.12)` FAILURE (run https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/25714591163), `test (3.11)` CANCELLED (matrix cancel-on-failure), `gate` FAILURE (chronic pattern). Action: **AUTHOR_FIX** — 575-line new feature module (USDA seasonal strategy), test failure is likely logic/import in the new module, not infra flake. Author claimed 8/8 tests pass locally; re-check against base-branch drift after today's 9 post-base merges.

**Action required:** Author of PR #916 should rebase onto current main and fix `test (3.12)` failure before merge. Operator should also investigate chronic `gate` failures appearing on every PR.
