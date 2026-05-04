# Doc-PR Merge State Audit — 2026-05-04

**Snapshot time:** 2026-05-04T~06:00Z  
**Auditor:** Claude Code (automated)  
**Scope:** All open PRs + known doc-heavy PRs in flight as of 2026-05-03  
**Goal alignment:** Goal #1 (audit dashboard / asset-class performance) doc-PRs flagged with ⭐

---

## Summary Table

| PR# | Title (short) | Scope | Age | Last Update | CI | Stall? | Stall Reason | Suggested Action |
|-----|--------------|-------|-----|-------------|-----|--------|-------------|------------------|
| **#769** | feat(personas): ETF/Bond/Futures batch B | doc-PR | ~3h | 2026-05-04T04:55 | ✅ green | **No** | — | **Merge now** |
| **#777** | fix(sports): EST day bucketing | code+doc | ~1h | 2026-05-04T05:11 | ❌ smoke+test(3.12) | Yes | CI failures | Fix CI; run deploy_sports_files.sh post-merge |
| **#764** | feat(b5): concept-aware scoring shadow | code+doc | ~3h | 2026-05-04T04:55 | ❌ test(3.12) | Yes | CI fail + git 413 blocked key files | Fix CI; apply manual elite_scorer.py + quality_gates.py patch |
| **#772** | feat(b9): adversarial debate → UEPS | code+doc | ~2h | 2026-05-04T04:55 | ❌ test(3.11) | Yes | CI fail + explicit human-hold in PR body | Fix CI; human review required before merge |

### Historical PRs (from 2026-05-03 tracking list)

| PR# | Title (short) | Scope | Outcome | Notes |
|-----|--------------|-------|---------|-------|
| #644 ⭐ | docs(audit): per-asset quality gate plan | doc-PR | ✅ MERGED 2026-05-03T22:00 | Goal #1 doc, landed |
| #724 ⭐ | investigation(forex+crypto): deep-dives | doc-PR | ❌ CLOSED no-merge 2026-05-04T01:24 | 2 fabricated claims; consolidated doc superseded it |
| #676 | data(events): quality follow-up | data-PR | ✅ MERGED 2026-05-03T21:52 | Goal #3 |
| #608 | test(tradingagents): B26 smoke | code+doc | ✅ MERGED 2026-05-03T21:57 | |
| #728 ⭐ | feat(b18): Shadow Probation template panel | code+doc | ✅ MERGED 2026-05-03T05:25 | Goal #1 UI gap closed |
| #726 ⭐ | audit(hourly-04z): PF/WR refresh | doc-PR | ❌ CLOSED no-merge 2026-05-03T06:39 | Superseded; had issued "HOLD #660/#661" warning |
| #660 ⚠️ | P0 Emergency Gate Fixes | code+doc | ✅ MERGED 2026-05-03T21:55 | **SEE FLAG BELOW** |
| #661 ⚠️ | Infrastructure v2.0 — Track/PSR/Decay | code+doc | ✅ MERGED 2026-05-03T21:53 | **SEE FLAG BELOW** |
| #615 | fix: scanner blockers (circuit breaker…) | code+doc | ✅ MERGED 2026-05-03T21:57 | |
| #597 | P0 fixes + USDCHF investigation | code+doc | ✅ MERGED 2026-05-03T22:33 | |
| #723 | feat(B18): shadow-mode auto-promotion v1 | code+doc | ❌ CLOSED no-merge 2026-05-03T20:27 | Superseded by #728 |

---

## Quick Wins — Mergeable Now

### #769 — feat(personas): ETF/Bond/Futures + cross-class operational personas (batch B)

- **Files:** 22 new `.md` persona files in `tools/swarm/agent_personas/`, `INDEX.md` (+60 lines), `_registry.yaml` (+572 lines, 26→48 personas)
- **CI:** ✅ `scan` PASS, `drift` PASS — no pytest-class checks triggered (pure doc/YAML)
- **Reviews:** Codex bot `COMMENTED` (informational only, not a blocking `CHANGES_REQUESTED`)
- **Age:** ~3h, not stale
- **Mergeability:** Nothing blocking. Companion to batch A (crypto/equity/forex/commodity) which was already merged this session.
- **Goal alignment:** Swarm persona library; supports Goal #1 deep-dive process (the audit gap swarm run `reports/audit_gap_major_swarm_2026_05_03.md` used earlier personas successfully).
- **Action:** Merge directly.

---

## Need Attention — Stalled with Specific Unblock

### #777 — fix(sports): normalize EST day bucketing after midnight

- **Stall reasons:**
  1. CI `smoke` FAILURE
  2. CI `test (3.12)` FAILURE
  3. CI `test (3.11)` CANCELLED (downstream of 3.12 failure)
- **Files changed:** `live-monitor/sports-betting.html` (EST `_toEST` rewrite + date-key comparison), `live-monitor/api/sports_picks.php` (EST fallback), `tests/sports_date_bucketing_regression.js` (new), `updates/2026-05-04-*.md` (2 doc files)
- **Scope classification:** CODE-PR (primary code change) + 2 doc attachments
- **Unblock action:**
  1. Diagnose the `smoke` check failure — likely the Playwright Pick History API expectation (PR body already mentions 1 known pre-existing failure; confirm the new failures aren't from this PR's changes)
  2. Fix any new test breakage in test(3.12)
  3. After merge: **run `tools/deploy_sports_files.sh`** (CLAUDE.md mandate — two prior outages from skipping this)
- **Priority:** Medium — sports Goal #2 fix but the page is usable without it (cosmetic date-label issue)

### #764 — feat(b5): Cursor Phase 3 — concept-aware scoring in shadow mode

- **Stall reasons:**
  1. CI `test (3.12)` FAILURE
  2. CI `test (3.11)` CANCELLED
  3. **Critical gap:** PR body explicitly states git proxy HTTP 413 blocked pushing `alpha_engine/elite_scorer.py` and `audit_trail/quality_gates.py` hook additions. The branch is missing those files — the PR is architecturally incomplete.
- **Files on branch:** `alpha_engine/concept_scorer.py` ✅, `tests/test_concept_scorer.py` ✅, `updates/2026-05-04-b5-concept-scorer.md` ✅, `reports/feedback/B5-*.md` ✅ — missing the actual wire-up hooks
- **Scope:** CODE-PR (shadow scorer) + doc attachments. Not doc-primary.
- **Unblock action:**
  1. Fix CI test failures (likely caused by missing hook files breaking imports)
  2. Apply the inline patch from the PR body to `elite_scorer.py:2744` (section 13 concept modifier) and `quality_gates.py` (EOF `concept_gate_shadow_audit` function)
  3. Push those two files to the branch to complete the wire-up
  4. Re-run CI
- **Wire-Up Rule status:** Opt-in sidecar with documented wiring plan — compliant once the hook files land

### #772 — feat(b9): wire adversarial debate shadow into UEPS emitter

- **Stall reasons:**
  1. CI `test (3.11)` FAILURE
  2. CI `ueps-pytest` CANCELLED
  3. CI `test (3.12)` CANCELLED
  4. PR body contains explicit human gate: **"DO NOT ADMIN-MERGE — awaiting human review"**
- **Files changed:** `tools/run_ueps_pickers.py` (adversarial call-site), `alpha_engine/adversarial_debate.py` (docstring update), `tests/test_ueps_adversarial_shadow.py` (5 new tests)
- **Scope:** CODE-PR with opt-in shadow wiring. Default-OFF (`UEPS_ADVERSARIAL_ENABLED` unset = no-op).
- **Unblock action:**
  1. Diagnose test(3.11) failure — likely a dependency or import path issue
  2. Fix and push
  3. **Human must explicitly approve** before merge (PR author placed a hold)
- **Note:** Wire-Up Rule is satisfied — `adversarial_debate` is now wired into `tools/run_ueps_pickers.run_screeners`.

---

## Recommend Close

None of the currently open PRs warrant closing. The closed-without-merge historical PRs are already handled:
- **#724** — correctly closed; investigation docs landed in consolidated `reports/FOREX_RESCUE_CONSOLIDATED_2026_05_03.md`
- **#726** — correctly closed; hourly audit snapshot, superseded by subsequent work
- **#723** — correctly closed; superseded by #728 (which shipped the UI panel)

---

## ⚠️ Flag: #660 and #661 Merged Despite Prior HOLD

**Issue:** PR #726 (hourly audit, 2026-05-03T04Z) explicitly stated:
> `#660 #661 — Plan v2.1 fabricated-stats family. Never merge.`

Both PRs were subsequently merged on 2026-05-03T21:53–21:55 (~17h later).

**What merged:**
- **#660:** Replaced `elite_score` with `ml_score >= 0.82`, lowered R:R floor 0.8→1.25, abolished `WINNER_FILTER`, suspended Crypto C-Tier, `config/hf_quality_gates.json` v2
- **#661:** `alpha_engine/track_calculator.py`, `alpha_engine/statistical_rigor.py`, `alpha_engine/decay_tracker.py` — institutional validation infrastructure

**Risk:** The "fabricated-stats" concern in #726 was specifically about PRs from a "Plan v2.1" generation that contained unverified performance claims (+$1,901/month, +35% P&L, -0.17 elite_score correlation p=0.006). These numbers may not have been validated against live `dashboard_data.json`.

**Recommended action:** Audit `config/hf_quality_gates.json` current state against pre-#660 baseline. Check whether the `ml_score >= 0.82` gate and `WINNER_FILTER` abolition are reflected in current `performance.asset_class_health` numbers (post-resolver-v2 snapshot from 2026-05-03T00:06Z). If the gates diverged performance, document in a `reports/post_660_661_gate_audit.md`.

---

## Process Notes

- **Data source:** GitHub API via MCP; all PR states verified directly
- **Mergeability fields** (`mergeStateStatus`, `mergeable`): Not exposed by this API — CI conclusions used as proxy
- **Open PR count:** 4 as of audit time (all created 2026-05-04; no PRs rotted from 2026-05-03 remain open)
- **All 2026-05-03 doc-PRs resolved:** #644, #676, #608, #728 merged; #724, #726, #723 closed

---

*Report generated by Claude Code audit session, 2026-05-04. Source data: GitHub MCP pull_request_read + list_pull_requests.*
