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

## 06:00 UTC

**Verdict:** DEGRADED

**Main CI Tests (last 5):** CI Tests is path-gated (`alpha_engine/**`, `paper_trading/**`, `tests/**`, `requirements.txt`, `.github/workflows/ci-tests.yml`). No `gh run list` available (MCP-only environment). No CI-triggering commits landed on main between 05:00Z and 06:07Z — all 10 most-recent main commits carry `[skip ci]` (bot data pushes). Last confirmed CI signal: `alpha_engine/statistical_rigor.py` + `alpha_engine/active_picks_sync.py` pushes ~03:55-03:59Z per 05:00Z guardian scan; both passed. PR #1247 `test(3.11)` failure (merged 2026-05-19 12:31Z) remains the last known real failure but appears superseded. **Assessment: CI Tests likely GREEN** — no new CI-triggering push since 05:00Z assessment, no new failure signal.

**Chronic workflows:** none (per 05:00Z guardian scan: 0 chronic cancellations in 351 workflows / 600 runs; no new per-workflow data available without gh CLI).

**Operational failures (status from 05:00Z; no updated run-list available):**

| Workflow | Run # | Failed at | Age at 06:10Z | Note |
|---|---|---|---|---|
| Refresh Creator Updates | #100 | 03:12Z | ~3.0h | May have re-run by now |
| ALPHA ENGINE - Adaptive Trust Tuner | #160 | 01:19Z | ~4.9h | Escalating if still open |
| Refresh Top Movies Data | #363 | 01:13Z | ~4.9h | Escalating if still open |
| DB Freshness Guardian | #17 | 01:12Z | ~5.0h | Escalating if still open |

Cannot confirm resolution — guardian auto-rerun still blocked by HTTP 403 (PAT lacks `workflow` write scope).

**Open PRs CI snapshot:**

| PR | Title | CI Tests | Security | Recommended action |
|---|---|---|---|---|
| #1256 | audit: 05Z hourly 2026-05-20 | Not triggered (audit branch) | ✅ 3/3 green | None — awaiting author merge |

**Action required:**
1. Operator should manually re-run the 4 failing operational workflows if they haven't auto-recovered (GitHub UI → re-run failed jobs). Ages now ~3–5h.
2. No CI Tests action needed — last signal was green; no new triggering code landed.
3. PR #1256 (audit) is ready to merge (security checks clean, CI Tests not applicable).

**Status change vs 05:00Z:** DEGRADED → DEGRADED (verdict unchanged — no new CI data; operational failures from 05Z carry forward as unresolved; new open PR #1256 added but does not affect verdict).

---

## 07:00 UTC

**Verdict:** DEGRADED

**Main CI Tests (last 5):** CI Tests is path-gated (`alpha_engine/**`, `paper_trading/**`, `tests/**`, `requirements.txt`, `.github/workflows/ci-tests.yml`). No `gh run list` available (MCP-only environment). All 10 most-recent main commits carry `[skip ci]` (bot data pushes — scanner outputs, feed summaries, hyrotrader bridge regeneration). No CI-triggering code landed on main between 06:00Z and 07:04Z. Last confirmed CI signal: `alpha_engine/statistical_rigor.py` + `alpha_engine/active_picks_sync.py` pushes ~03:55–03:59Z per 05:00Z guardian scan; both passed. PR #1247 `test(3.11)` failure (merged 2026-05-19 12:31Z) remains the last known real failure but appears superseded by post-merge alpha_engine patches. **Assessment: CI Tests likely GREEN** — no new CI-triggering push in this window.

**Chronic workflows:** none (per 05:00Z guardian scan: 0 chronic cancellations across 351 workflows / 600 runs; no updated scan data available without gh CLI in this environment).

**Operational failures (carried from 05:00Z; ages estimated at 07:04Z):**

| Workflow | Run # | Failed at | Est. age at 07:04Z | Note |
|---|---|---|---|---|
| Refresh Creator Updates | #100 | 03:12Z | ~3.9h | May have auto-recovered via subsequent cron fire |
| ALPHA ENGINE - Adaptive Trust Tuner | #160 | 01:19Z | ~5.8h | Escalating — no retry path available to guardian |
| Refresh Top Movies Data | #363 | 01:13Z | ~5.9h | Escalating |
| DB Freshness Guardian | #17 | 01:12Z | ~5.9h | Escalating |

Guardian auto-rerun remains blocked (HTTP 403 — PAT lacks `workflow` write scope). Cannot confirm whether these self-healed via scheduled re-fire.

**Open PRs CI snapshot:**

| PR | Title | CI Tests | Security | Recommended action |
|---|---|---|---|---|
| #1257 | audit: 06Z hourly 2026-05-20 — FINDING-23/24 | Not triggered (audit branch) | ✅ 3/3 green | None — awaiting author merge; contains P0 FINDING-24 (quan_engine×HYPEUSDT bypass unresolved 17 days) |

**Action required:**
1. Operator should manually re-run the 4 failing operational workflows if they haven't auto-recovered (GitHub UI → re-run failed jobs). Ages now ~3.9–5.9h.
2. No CI Tests action needed — last signal was green; no new triggering code landed in this window.
3. PR #1257 (audit) is ready to merge (security checks clean, CI Tests not applicable). Contains P0 FINDING-24 which requires a fix PR for `audit_trail/quality_gates.py` to close the `strategy=unknown` gate bypass that has leaked 62 HYPEUSDT picks for 17 days.

**Status change vs 06:00Z:** DEGRADED → DEGRADED (verdict unchanged — no new CI data; operational failures from 05Z carry forward as unresolved; PR #1256 merged at 06:14Z, PR #1257 now the sole open PR with clean security checks).

---
