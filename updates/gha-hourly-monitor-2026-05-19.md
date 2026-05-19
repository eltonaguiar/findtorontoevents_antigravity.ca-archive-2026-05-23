# GHA Hourly Health Monitor — 2026-05-19

## 05:00 UTC

**Verdict:** DEGRADED

**Main CI Tests (last 5):** CI Tests is path-filtered (only fires on `paper_trading/**`, `alpha_engine/**`, `tests/**`, `requirements.txt`, `ci-tests.yml`). Last confirmed run: PR #1237 (2026-05-18T06:26Z) — 2 success (py3.11 + py3.12), 0 failure. All commits to main since then carry `[skip ci]` or touch non-qualifying paths — no new CI Tests runs triggered. Gate status: **GREEN** (last known run clean, concurrency fix from PR #1231 still active).

**Chronic workflows:** none (`chronic_cancel_workflows_count: 0` per `reports/actions_failure_guardian.json` scanned at 04:53Z, 600 runs / 344 workflows)

**Operational failures (4 unresolved — source: `reports/actions_failure_guardian.json` 04:53Z):**

| Workflow | Run # | Failed at | Age | URL |
|---|---|---|---|---|
| Gate Config Emit | #60 | 03:48Z | ~1.1h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26074988945 |
| ALPHA ENGINE - Adaptive Trust Tuner | #158 | 01:19Z | ~3.6h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26070262102 |
| DB Freshness Guardian | #13 | 01:10Z | ~3.7h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26069984624 |
| Strategy Health Monitor | #452 | 00:23Z | ~4.5h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26068405857 |

Guardian bot attempted re-run on all 4; all received 403 `Resource not accessible by integration` — manual operator re-run required.

**Open PRs RED:** none (0 open PRs at 05:04Z)

**Action required:** operator should manually re-run the 4 failed workflows listed above (guardian bot lacks re-run permissions). No CI Tests fix needed — the PR gate itself is green.

**Status change vs prior hour:** GREEN (2026-05-18 07:00Z) → DEGRADED. Four overnight operational failures not present in prior monitor. This is the first entry for 2026-05-19.

**Most recently merged PR:** #1239 ("audit(hourly-07z): 2026-05-18 per-asset PF/WR + futures_momentum kill candidate", merged 2026-05-18T08:37:21Z).

---

## 06:00 UTC

**Verdict:** DEGRADED

**Main CI Tests (last 5):** 1 in_progress (run #6143, started 06:10:49Z, triggered by "scheduled: pick check" commit `bff5e24b`; run #6142 also in_progress since 06:08:57Z from prior push). Last completed run: PR #1237 (2026-05-18T06:26Z) — 2 success (py3.11 + py3.12), 0 failure. CI gate status: **PENDING** (in_progress, last known result clean).

**Chronic workflows:** none (`chronic_cancel_workflows_count: 0` per `reports/actions_failure_guardian.json` generated 04:53Z, 600 runs / 344 workflows scanned; all recent failures carry `failure` conclusion, not `cancelled` — chronic-cancellation threshold not met for any workflow)

**Operational failures (6 unresolved — 4 from guardian + 2 new post-scan):**

| Workflow | Run # | Failed at | Age at 06:10Z | URL |
|---|---|---|---|---|
| Secret Scan (M-043) | #283 | 05:22Z | ~0.8h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26077965617 |
| Check Streamer Live Status | #2281 | 05:20Z | ~0.8h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26077901771 |
| Gate Config Emit | #60 | 03:48Z | ~2.4h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26074988945 |
| ALPHA ENGINE - Adaptive Trust Tuner | #158 | 01:19Z | ~4.9h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26070262102 |
| DB Freshness Guardian | #13 | 01:10Z | ~5.0h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26069984624 |
| Strategy Health Monitor | #452 | 00:23Z | ~5.8h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26068405857 |

Guardian bot (04:53Z scan) attempted re-run on the bottom 4; all received 403 `Resource not accessible by integration` — manual operator re-run required for all 6. Secret Scan (M-043) and Check Streamer Live Status appeared after the guardian scan window.

**Open PRs RED:** none (0 open PRs confirmed at 06:10Z)

**Action required:** operator should manually re-run all 6 failed workflows above. Secret Scan (M-043) failure may indicate a newly committed secret — review the run log before dismissing. CI Tests in-progress runs expected to complete within ~5 min; check next hourly report for result.

**Status change vs prior hour:** DEGRADED → DEGRADED (no verdict change; failure count increased 4→6 with Secret Scan M-043 and Check Streamer Live Status added since 05:00Z scan). No commit triggered per step-5 policy (verdict unchanged, chronic list unchanged).

**Most recently merged PR:** #1239 ("audit(hourly-07z): 2026-05-18 per-asset PF/WR + futures_momentum kill candidate", merged 2026-05-18T08:37:21Z).

---
