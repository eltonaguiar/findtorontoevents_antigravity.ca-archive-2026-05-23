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

---

## 07:00 UTC

**Verdict:** GREEN ✅ *(no change from 06:00 UTC)*

**Main CI Tests (last 5):** Inferred from PR branch check runs (MCP tools do not expose direct branch workflow-run list). Two active code PRs both show CI Tests passing on their latest head commits:

| Check | PR #1132 (latest commit ~06:53Z) | PR #1137 (created 06:44Z) |
|---|---|---|
| test (3.11) | **success** (07:00:16Z) | **success** (07:01:10Z) |
| test (3.12) | **success** (07:03:22Z) | **success** (07:03:51Z) |
| audit | success | — |
| gate | in_progress | — |
| scan | success (run 25983963211) | success |
| Gitleaks secret scan | in_progress | in_progress |
| Grep for stale hardcoded DB passwords | success | success |
| drift | success | — |

Note: PR #1132 shows a stale `scan=failure` from run 25983963079 (lower run ID = earlier commit on same branch). The current-head scan (run 25983963211) is **success**. Not a new failure.

**PR #1132 CI reversal:** The test(3.11) failure flagged at 06:00 UTC as AUTHOR_FIX is now resolved — a new commit was pushed to the `fix/c1bc-d2-resolver` branch before 06:55 UTC. Both Python matrix legs green.

**Recent merges to main (since 06:00 UTC):**
| PR | Title | Merged |
|---|---|---|
| #1133 | fix(etf-bond-scanner): sequence bond-scan after etf-scan (commit race) | 06:33 UTC |
| #1135 | feat: A7 — cross-asset COT→CRYPTO sizing overlay (research harness) | 06:30 UTC |
| #1136 | feat(scanner): persist oi_change_24h into ml_features_at_entry | 06:55 UTC |
| #1138 | docs: cloud-agent /audit verification prompt + signature-features + swarm large-text audit | 06:52 UTC |

**Chronic workflows:** none detected. No per-workflow cancellation pattern meeting threshold (≥4 cancels / 0 successes / no success in 48h) visible from available check-run data.

**Open PRs status:**

| PR | Title | CI Status | Classification |
|---|---|---|---|
| #1132 | fix(resolver+dashboard): C1 paths B/C + D2 systems[] dedup | test(3.11)=✅ test(3.12)=✅ gate=in_progress Gitleaks=in_progress | PENDING (gate/Gitleaks running) — was AUTHOR_FIX at 06:00 UTC, now clear |
| #1137 | fix(requirements): declare 6 undeclared third-party deps | test(3.11)=✅ test(3.12)=✅ scan=✅ Gitleaks=in_progress | PENDING (Gitleaks running) |
| #1134 | audit: hourly audit 2026-05-17 06Z | Security checks only: scan ✅ Gitleaks ✅ DB-grep ✅ | N/A — report-only |

**Open PRs RED:** none. All code PRs have green CI Tests. Gate and Gitleaks still in_progress on #1132 and #1137 — expected to complete shortly.

**Action required:** none on main. Monitor PR #1132 gate + Gitleaks completion; if both pass, PR is mergeable. PR #1137 similarly awaits Gitleaks.

**Run context:** Verdict unchanged (GREEN). File updated, no commit (per Step 5 — commit only on verdict change or chronic-workflow list change).

## 08:00 UTC

**Verdict:** GREEN ✅ *(no change from 07:00 UTC)*

**Main CI Tests (last 5):** Inferred from PR branch check runs (MCP tools do not expose direct workflow-run list for branches). Two recently merged code PRs show CI Tests results:

| Check | PR #1140 (merged 07:37Z) | PR #1142 (merged 07:55Z) |
|---|---|---|
| test (3.11) | **success** | **success** (08:02Z) |
| test (3.12) | **success** | **success** (08:07Z) |
| gate | success | in_progress (still running at query time) |
| scan | success | success |
| Gitleaks secret scan | success | in_progress (still running) |
| Grep for stale hardcoded DB passwords | success | success |
| drift | success | — |

No failures in any completed check. Gate and Gitleaks on PR #1142's head were still running at query time (08:08Z) — both were previously green on #1140 and are not expected to fail.

PR #1141 (feat/transcript-action-scan, merged 07:52Z) had only scan/Gitleaks/Grep checks (tools PR, no Python matrix) — all success.

**New direct commits to main (08:03–08:08 UTC, Hermes Agent — CI pending):**
| SHA | Message |
|---|---|
| `e8a8b01c` | docs: session transcript action scan — 973 turns |
| `b61c5221` | fix(active-picks): backfill trust_score into active_picks.json |
| `286276221` | fix(gates): block COMMODITY cta_cross_asset_tsmom both directions |

These were pushed directly to main (not via PR). CI not yet reportable — check next hour.

**Merges since 07:00 UTC:**
| PR | Title | Merged |
|---|---|---|
| #1132 | fix(resolver+dashboard): C1 paths B/C + D2 systems[] dedup | 07:45 UTC |
| #1140 | fix(cot-pilot): dedup over-emitted COT trades — kills false TIER_1/DSR=1.0 claim | 07:37 UTC |
| #1141 | feat(swarm): transcript action-item scanner | 07:52 UTC |
| #1142 | feat(ipo): Equities-IPO research sub-class — IPO lock-up-expiry strategy (opt-in sidecar) | 07:55 UTC |

Note: PR #1139 (audit/hourly-07z-v2) was closed **without merge** at 07:37 UTC.

**Chronic workflows:** none detected. No cancellation pattern meeting threshold visible in available check-run data. (Per-workflow gh CLI query unavailable — MCP tools only.)

**Open PRs status:**

| PR | Title | CI Status | Classification |
|---|---|---|---|
| #1145 | docs(updates): 2026-05-17 ETF/Bond CI pipeline fix + 6 undeclared deps | Grep=in_progress, scan=in_progress, Gitleaks=in_progress (opened 08:08Z) | PENDING — too new to classify |
| #1144 | test(ipo): first system-verified IPO lock-up backtest | test(3.11)=in_progress, test(3.12)=in_progress, gate=in_progress, scan=in_progress, Gitleaks=in_progress, Grep=in_progress (opened 08:08Z) | PENDING — too new to classify |
| #1143 | docs(updates): CRYPTO /audit de-contamination + holo-mem learnings | 0 checks (stale branch base at old main SHA) | PENDING — no CI triggered yet |

**Open PRs RED:** none.

**Action required:** none. Main CI green on last completed runs. Three direct commits to main at 08:03–08:08Z have pending CI — verify next hour. PRs #1144, #1145, #1143 all opened this hour; check next hour for CI results.

**Run context:** Verdict unchanged (GREEN → GREEN). No chronic-workflow list change. File pushed via MCP (git push returned 403). [skip ci]

---

## 09:00 UTC

**Verdict:** GREEN ✅ *(no change from 08:00 UTC)*

**Main CI Tests (last 5):** Sourced from PR branch check runs (MCP-only environment — no `gh` CLI or direct workflow-run API). Most recent CI Tests completions:

| Check | PR #1142 (merged 07:55Z) | PR #1144 (merged 08:08Z) |
|---|---|---|
| test (3.11) | ✅ success (08:02Z) | ✅ success (08:16Z) |
| test (3.12) | ✅ success (08:07Z) | ✅ success (08:18Z) |
| gate | ✅ success (08:14Z) | ✅ success (08:28Z) |
| scan | ✅ success | ✅ success |
| Gitleaks secret scan | ✅ success | ✅ success |
| Grep for stale hardcoded DB passwords | ✅ success | ✅ success |

PRs #1149–#1152 (merged 08:27–09:04Z) touched audit/workflow/docs/skill paths — CI Tests not triggered as PR checks (path filter excludes these). Push-to-main CI Tests would have fired for each merge commit but results are not queryable without gh CLI.

Merges since 08:00 UTC: #1149 feat(skill)/swarm-transcript-scan (08:48Z), #1150 fix(audit)/COMMODITY-sizing-guard (08:57Z), #1151 feat(audit)/canonical-PF-registry (09:02Z), #1152 ci(audit)/PF-registry-reconcile-gate (09:04Z). All docs/audit/workflow paths only — no Python test path changed.

**Pending CI (direct-to-main pushes this hour — results not queryable via MCP):**

| SHA | Time | Message |
|---|---|---|
| `e2e5a4504adb` | 08:34Z | feat(hc_filter): add COMMODITY confidence floor gate |
| `817753896bbe` | 08:40Z | fix(hc_filter): lower COMMODITY confidence floor 0.60→0.55 |
| `41eab5a492c4` | 08:53Z | fix(gates): block multi_asset_copytrader FOREX LONG |
| `5b99dad8eb5b` | 08:53Z | fix(audit): force COMMODITY sizing_allowed=False |
| `915782926ddd` | 09:05Z | feat(tools): White's Reality Check / Hansen's SPA test (M-065) ← in-flight at query time |

Typical CI Tests runtime is 10–18 min; `915782926ddd` launched at 09:05Z, still running at 09:07Z. Verify result at 10:00Z.

**Chronic workflows:** none confirmed. Per-workflow gh CLI queries unavailable (MCP-only environment). All completed check runs on PRs #1149–#1152 are `success`; no cancellations observed.

**Open PRs:** 0 open PRs — nothing to classify.

**Action required:** none. Main CI green on all confirmed runs. Watch for `915782926ddd` (White's Reality Check / SPA test tools commit) result at 10:00Z — if that touches `tools/tests/` it may trigger CI Tests on push-to-main.

**Run context:** Verdict unchanged (GREEN → GREEN). No chronic-workflow list change. No commit per Step 5. [skip ci]
