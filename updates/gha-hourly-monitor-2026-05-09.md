# GHA Hourly Health Monitor — 2026-05-09

## 03:00 UTC

**Verdict:** DEGRADED

**Main CI Tests (last 5):** UNKNOWN — `gh` CLI unavailable in this environment; GitHub MCP tools do not expose the `/actions/runs` endpoint. All recent commits to main carry `[skip ci]` (bot picks/scan commits), so CI Tests has not been triggered by a code merge in the observable window. Inference from PR check-runs: the last 3 merged PRs (#864, #863, #861) were doc-only and only ran the `scan` job (success). No Python-test-matrix failures have landed on main. **No known RED on main**, but cannot confirm last-5 CI Tests SUCCESS chain — hence DEGRADED rather than GREEN.

**Chronic workflows:** UNKNOWN — per-workflow `--limit 15` run history requires `gh run list --workflow`, which is unavailable. From PR check-run sampling: `scan` consistently succeeds across all recent PRs; `drift` passes on #846; `test (3.11)` / `test (3.12)` matrix only appeared on #862 (unmerged, see below). No chronic-cancellation signal detectable from available data.

**Open PRs RED:**
- **#862** `findings/db-query-bank-2026-05-07` — `test (3.11)` = **FAILURE**, `test (3.12)` = **cancelled** (2026-05-08T04:10Z). Classification: **AUTHOR_FIX** — PR #865's triage note confirms this is a real test failure, not infra flake ("HOLD — CI not green"). Author should fix the failing test(s) in `tools/db_query_bank_2026-05-07.py` / `tools/db_query_bank_secondary_2026-05-07.py` before merging. Run: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/25536096031

**Open PRs GREEN (scan-only, doc or template PRs):**
- **#865** `audit/hourly-2026-05-08-05z` — scan ✅ (doc-only)
- **#866** `feat/swarmwithprework-skill-2026-05-08` — scan ✅
- **#867** `verify/rapid-fire-pair-block-2026-05-08` — scan ✅
- **#846** `feat/b18-shadow-probation-panel-2026-05-06` — scan ✅ drift ✅ (HOLD: "DO NOT ADMIN-MERGE" flag — awaiting human review, not a CI issue)

**Open PRs SKIPPED:**
- **#849** — draft (Copilot); excluded per checklist

**Most recently merged PR:** #864 — *chore(loop): V1-V7 re-verified 2026-05-08 04:17 UTC* (merged 2026-05-08T05:11Z, scan ✅ only)

**Action required:** Author of #862 should fix `CI Tests` failures before that PR can be considered for merge. No action on main branch itself — no confirmed failures.

---

> **Tool note:** `gh` CLI is not installed in this environment. Steps 1 and 2 of the checklist (direct `gh run list` queries) were approximated using GitHub MCP `pull_request_read:get_check_runs` against recent PRs. If the hourly monitor is a recurring fixture, install `gh` in the runner for full workflow-run history access.
