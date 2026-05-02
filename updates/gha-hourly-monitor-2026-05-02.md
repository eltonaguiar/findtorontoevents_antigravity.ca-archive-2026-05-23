# GHA Hourly Health Monitor — 2026-05-02

## 08:00 UTC

**Verdict:** GREEN

**Main CI Tests (last 5 observable runs):** 5 success, 0 failure, 0 in_progress

> Note: `gh` CLI unavailable in this environment; CI status inferred from PR check runs.
> All 4 recent commits to main carry `[skip ci]` (bot commits: signal-recorder, System-F-Claws,
> dashboard-pick-trader, mega-mutation-tracker) — CI Tests not triggered on those.
> Most recent code PR with full test run: PR #665 (08:08–08:14Z) — 5/5 pass.
> Most recent merged code PR: #659 (07:30–07:35Z) — 4/4 pass.

**CI check runs observed (code PRs, today 2026-05-02):**

| PR | Branch | test(3.11) | test(3.12) | validate | scan | hc-parity | drift | verdict |
|----|--------|-----------|-----------|---------|------|-----------|-------|---------|
| #665 (open) | feat/b17-hc-after-cost-gate | ✅ | ✅ | ✅ | ✅ | ✅ | — | PASS |
| #659 (merged 07:36Z) | docs/hedge-fund-master-synthesis | ✅ | ✅ | — | ✅ | — | ✅ | PASS |
| #647 (open) | fix/risk-controls-none-date | — | — | — | ✅ | — | — | scan-only |
| #615 (open, HELD) | scanner-fixes-2026-05-01 | ❌ cancelled | ❌ failure | — | ✅ | — | — | FAIL |
| #597 (open) | investigate/usdchf-concentration | ❌ failure | ❌ cancelled | — | ✅ | — | — | FAIL |
| #664 (open) | audit-credibility-supplements | (no checks recorded) | — | — | — | — | — | UNKNOWN |

**Chronic workflows:** none detected

> Per-workflow history scan (15-run window) requires `gh run list --workflow` which is unavailable.
> Based on observable check-run data: all workflows (test, scan, validate, hc-parity, drift) show
> success on the most recent triggers. No pattern of 4+ consecutive cancellations observed.

**Open PRs RED:**

- **#615** — `fix: resolve 5 scanner blockers (circuit breaker, stdout crashes, earnings dict bug)`
  - `test (3.12)`: failure | `test (3.11)`: cancelled (run at 06:13–06:18Z)
  - Classification: **AUTHOR_FIX** — PR is explicitly HELD per broadcast PR #625: "10 test failures + risky CB reset, do not merge." Failure is pre-existing.
  - Action: author should fix 10 failing tests and address CB reset risk before merging.

- **#597** — `P0 fixes + USDCHF investigation: rapid_fire pair-block, pick revalidator`
  - `test (3.11)`: failure | `test (3.12)`: cancelled (run at 06:14–06:18Z, two separate run IDs)
  - Classification: **AUTHOR_FIX** — bundled multi-purpose PR; test failures on both Python versions. Pre-existing.
  - Action: author should isolate failing tests and fix before merging.

**Action required:** author should fix test failures in #615 and #597 before merging. No new regressions detected on main; these are pre-existing failures on open/held PRs.
