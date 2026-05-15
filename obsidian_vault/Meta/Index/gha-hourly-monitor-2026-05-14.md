---
tags: "#update"
aliases: ["Gha Hourly Monitor 2026 05 14"]
created: 2026-05-14
source: updates/gha-hourly-monitor-2026-05-14.md
---

# GHA Hourly Health Monitor — 2026-05-14

## 04:00 UTC

**Verdict:** RED

**Main CI Tests (last 5):** Direct workflow run history unavailable (`gh` CLI absent; GitHub MCP has no runs-list endpoint). Proxy evidence via PR check runs: PR #993 (last merged to main, 2026-05-14T04:14Z) had `test (3.12)=failure`, `gate=failure`, `test (3.11)=cancelled` on its branch head before merge. `scan` and `audit` passed. Main was merged into while CI Tests was failing — treat as RED.

**Chronic workflows:** Full per-workflow history scan (Step 2) cannot run without `gh` CLI or workflow-runs API. Observed pattern across 4 PRs (#993 merged, #1004 open, #1003 open, #995 open): `gate` + `test (3.11)` + `test (3.12)` failing in tandem — consistent with a systemic import or assertion breakage rather than infra flakes. No cancellation-only pattern flagged (failures are real test failures, not infra timeouts).

**Open PRs RED:**
- **#1004** `fix/cot-ledger-atomic-write-and-direction-key-2026-05-14` — `test (3.11)=failure`, `gate=failure`, `test (3.12)=cancelled` → **AUTHOR_FIX** (test logic / assertion failure; atomic-write + direction-key changes likely broke existing test expectations)
- **#1003** `feat/equity-rsi2-overbought-short-2026-05-14` — `test (3.11)=failure`, `gate=failure`, `test (3.12)=cancelled` → **AUTHOR_FIX** (new strategy registration may have broken strategy-list or gate tests)
- **#995** `fix/etf-sector-momentum-tlt-hyg-2026-05-14` — `test (3.11)=failure`, `gate=failure`, `test (3.12)=cancelled` → **AUTHOR_FIX** (ETF+BOND union change may affect symbol-count assertions)
- **#1007** `feat/deep-dive-verify-2026-05-14` — all 5 checks `in_progress` (opened 04:09Z, still running — no verdict yet)

**Open PRs GREEN / partial:**
- #1006: scan=success (CI Tests not yet triggered on this head)
- #1005: audit=success, scan=success (CI Tests not yet triggered on this head)
- #1002: audit=success, scan=success (CI Tests not yet triggered on this head)
- #994: scan=success (CI Tests not yet triggered on this head)
- #996: scan=success (CI Tests not yet triggered on this head)

**Action required:**
1. Authors of #1004, #1003, #995 must fix test failures before merge.
2. Main branch was merged while CI Tests was RED (PR #993 had `test (3.12)=failure` + `gate=failure` pre-merge). Post-merge main CI state should be verified once a run completes.
3. Do not merge additional PRs to main until CI Tests on main returns GREEN.

**Methodology note:** `gh` CLI absent; Step 1 (workflow run history) and Step 2 (per-workflow chronic-cancel scan) executed via GitHub MCP `get_check_runs` on PR heads as proxy. Findings are conservative — real run counts may differ.
