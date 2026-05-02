# Multi-AI Consensus Review (PR Batch)

Date: 2026-05-02  
Requested scope: consensus review using subagents/other AI models over:
- `plan.md`
- `pr_597_review.json`
- `pr_608_review.json`
- `PR_615_commentary.md`
- `PR_615_review.json`
- `pr_665_review.json`
- `pr_669_review.json`
- `pr_676_diff.txt`
- `pr_676_review.json`
- `pr644_review.json`

Models used for independent consensus:
- GPT (`gpt-5-mini`)
- Grok (`grok-4-20-thinking`)
- Kimi (`kimi-k2.5`)

## Findings First (Highest Severity)

1. **PR #615 remains the top blocker (REQUEST_CHANGES).**
   - Evidence across reviewers converges on concrete regressions and safety risk:
   - `__builtins__.print` dict/module bug causing test failures
   - unsafe circuit-breaker reset with impossible `-25,465.5%` drawdown
   - timeout/shutdown behavior that can still stall resolver flow
   - scope creep (scanner fix PR includes resolver v2.1 payload)

2. **PR #597 should not merge as a bundled change-set (REQUEST_CHANGES).**
   - Four independent workstreams are mixed together.
   - Reported staleness-filter regression in `index.html` remains a production-risk concern.
   - Strong recommendation: split into focused PRs and rebase.

3. **PR #644 is blocked by trust/test quality concerns (REQUEST_CHANGES).**
   - Reported scope mismatch (claims one-file plan, diff spans multiple production files).
   - New CI-enforcement modules have no automated tests in the provided evidence.
   - Thresholds built from very small samples (notably FOREX n=3) are not robust.

4. **PR #665 is blocked by a likely frontend contract break (REQUEST_CHANGES).**
   - Review evidence says walkforward payload fields were removed while frontend still consumes `data.walkforward`.
   - Also flagged as needing rebase/conflict resolution.

5. **Only PR #669 and PR #676 are merge-ready now (MERGE).**
   - #669: additive UI/grid feature with targeted tests.
   - #676: data-quality cleanup with no production logic code-path edits.

## Per-PR Consensus Verdict

| PR | Consensus Verdict | Confidence | Why |
|---|---|---|---|
| #669 | **MERGE** | High | Additive, tested, low production risk |
| #676 | **MERGE** | High | Data-only cleanup, symmetric duplicate removal |
| #608 | **HOLD** | High | Safe test-only change, but needs rebase |
| #665 | **REQUEST_CHANGES** | High | Walkforward payload/frontend mismatch risk + conflicts |
| #597 | **REQUEST_CHANGES** | High | Bundled scope + staleness-filter regression risk |
| #615 | **REQUEST_CHANGES** | High | Regressions + unsafe CB reset + scope creep |
| #644 | **REQUEST_CHANGES** | High | Scope misrepresentation + no CI-module tests + weak sample sizing |

## Consensus Strength vs Original Kimi Notes

Overall agreement with original Kimi direction: **strong (about 80-90% range across independent reviewers)**.

What had strongest agreement:
- Merge-ready set: **#669 and #676**
- Rebase-only hold: **#608**
- Blocked set: **#597, #615, #644, #665**

Where consensus still wants explicit verification:
- #676: optional spot-check that retained duplicate counterpart keeps key fields (`end_date`, multi-day metadata).
- #608: optional hardening of env var mutation pattern in tests (`monkeypatch`/`patch.dict`) after rebase.

## Recommended Merge Queue

1. Merge now: **#676**
2. Merge now: **#669**
3. Rebase then merge: **#608**
4. Postpone and require split/rework: **#665**, **#597**, **#615**, **#644**

## Immediate Action Checklist (P0/P1)

- **P0:** Keep #615 blocked until circuit-breaker data integrity issue is resolved and scanner regressions are fixed.
- **P0:** Keep #597 blocked until staleness-filter regression risk is removed and workstreams are split.
- **P1:** Require rebase/conflict cleanup for #608 and #665 before any merge decision.
- **P1:** Require automated tests for new enforcement/gating modules in #644 before re-review.

## Notes on Method

- This memo is based only on the supplied review artifacts and commentary.
- No additional repo-wide code re-audit was performed for this document.
