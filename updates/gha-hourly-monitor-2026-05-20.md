# GHA Hourly Health Monitor — 2026-05-20

## 05:00 UTC

**Verdict:** DEGRADED

**Main CI Tests (last 5):** CI Tests is path-filtered (only fires on `alpha_engine/**`, `paper_trading/**`, `tests/**`, `requirements.txt`, `alpha_engine/requirements.txt`, `.github/workflows/ci-tests.yml`). Direct `gh run list` unavailable (MCP-only environment); status inferred from guardian scan + commit diff analysis.

CI-triggering commits confirmed since 03:52Z today:
- `1bfccea76803` (03:55Z): `alpha_engine/statistical_rigor.py` — sr_var floor fix
- `972b254cc7b0` (03:59Z): `alpha_engine/active_picks_sync.py` — harness-visibility fix

Neither run appears in guardian failure list (600 runs scanned at 04:56Z). **Assessment: CI Tests likely GREEN.** The PR #1247 breakage (`test (3.11)` failure merged 2026-05-19 12:31Z, unresolved at yesterday's 16:00Z checkpoint) does not appear in today's guardian failure report — likely superseded/resolved by overnight alpha_engine fixes.

**Chronic workflows:** none — guardian confirms `chronic_cancel_workflows_count: 0` (scan at 04:56Z, 600 runs / 351 workflows scanned)

**Operational failures (4 unresolved per guardian 04:56Z scan):**

| Workflow | Run # | Failed at | Age at 05:05Z | URL |
|---|---|---|---|---|
| Refresh Creator Updates | #100 | 03:12Z | ~1.9h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26138915195 |
| ALPHA ENGINE - Adaptive Trust Tuner | #160 | 01:19Z | ~3.8h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26135365285 |
| Refresh Top Movies Data | #363 | 01:13Z | ~3.9h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26135150398 |
| DB Freshness Guardian | #17 | 01:12Z | ~3.9h | https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/26135132574 |

All rerun attempts blocked with HTTP 403 ("Resource not accessible by integration") — guardian PAT lacks `workflow` write scope.

**Open PRs CI snapshot:** No open PRs.

**Action required:**
1. Operator should manually re-run the 4 failing operational workflows above. Guardian auto-rerun is blocked by 403 — a PAT with `workflow` write scope is needed, or manual re-run via GitHub UI.
2. ALPHA ENGINE - Adaptive Trust Tuner (#160) and DB Freshness Guardian (#17) are ~3.9h old — escalating; no retry path available to the guardian bot.
3. Monitor CI Tests on next `alpha_engine/**` push — yesterday's PR #1247 breakage appears resolved but was never confirmed green via direct run inspection.

**Status change vs yesterday 16:00Z:** DEGRADED → DEGRADED (verdict unchanged; CI Tests appears to have recovered from PR #1247 failure — positive development but unconfirmed without direct run access; operational failure list rotated: 2 prior failures resolved or dropped from guardian window, 2 new ones appeared; chronic list unchanged at 0). First entry for 2026-05-20 — committing to establish daily baseline.

**Most recently merged PR:** #1 (Feb 2026 — no recent PRs merged; all recent main commits are direct pushes).

---
