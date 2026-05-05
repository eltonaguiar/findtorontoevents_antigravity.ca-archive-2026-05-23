# GHA Hourly Health Monitor — 2026-05-05

## 02:00 UTC

**Verdict:** GREEN

**Main CI Tests (last 5):** Main HEAD is a series of `[skip ci]` bot commits. Last code-change PR merged to main was **#804** (merged 2026-05-05T00:43:50Z) — 3/3 success (test 3.11 ✅, test 3.12 ✅, scan ✅). All subsequent main commits carry `[skip ci]` (outcome resolver, scanners, portfolio tracker, Pine Script updater, prediction quality metrics, meta-strategy validator). Main CI: **GREEN**.

> Note: `gh` CLI unavailable in this environment; CI run history queried via GitHub MCP API (check_runs per PR). Per-workflow chronic-cancellation scan (Step 2) inferred from commit log — no `gh run list --workflow` available via MCP.

**Chronic workflows:** No chronic cancellations detected. Ten-plus distinct bot workflows are successfully committing to main in the last ~2h window (Claude Gainer ST, Claude Gainer ML, Rapid Fire, Sustained Gainer, outcome resolver, portfolio tracker, meta-strategy validate, QuantumFusion report, prediction market signals, Pine Script updater, prediction quality metrics). Full 15-run per-workflow verification not possible without `gh` CLI — inference is from commit log only. Flag as **UNVERIFIED** pending CLI access.

**Open PRs RED:**

| PR | Title | Failing checks | Classification | Recommended action |
|---|---|---|---|---|
| #777 | fix/sports-midnight-date-bucketing | smoke ❌, test(3.12) ❌, test(3.11) cancelled | AUTHOR_FIX | Author to rebase on current main (PR #804 fixed related regressions); re-run CI; investigate smoke failure |
| #772 | feat/b9-adversarial-shadow | test(3.11) ❌, test(3.12) cancelled, ueps-pytest cancelled | AUTHOR_FIX (likely stale) | Rebase on current main; PR #804 (merged 00:43Z) fixed `_float` helpers + kimi test regressions that ran at same timestamp |
| #764 | feat/b5-concept-scorer | test(3.12) ❌, test(3.11) cancelled | AUTHOR_FIX (likely stale) | CI ran 2026-05-04T03:12 — before #804 fix; rebase should resolve |
| #798 | fix/memecoin-credential-env-var | smoke ❌ | IGNORE_FLAKE | Sports smoke is known flaky pre-#645; no CI Tests (pytest) failure; acceptable |

Docs-only PRs #805, #806, #807, #808 show only `scan` check — all pass. No CI Tests runs triggered (expected for docs-only branches).

**Action required:** Authors of #777, #772, #764 should rebase on current main to pick up PR #804 regression fixes. PR #777 has an additional `test(3.12)` real failure that may need investigation beyond the rebase. No operator action required on main.
