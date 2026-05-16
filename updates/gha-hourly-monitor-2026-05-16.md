# GHA Hourly Health Monitor — 2026-05-16

## 05:00 UTC

**Verdict:** DEGRADED _(improved from RED — see notes)_

**Main CI Tests (last meaningful runs):**
| Run | Branch | test(3.11) | test(3.12) | Source |
|---|---|---|---|---|
| PR #1094 merged (01:52Z) | feat/m051-pick-candidate-gen | FAILURE ❌ | CANCELLED ❌ | last merge to main |
| PR #1097 unmerged (04:52–05:01Z) | fix/trading-picks-indexes (based on main post-#1094) | SUCCESS ✅ | SUCCESS ✅ | most recent CI run |

> **Interpretation:** The systemic `test (3.11)` failure that caused RED verdicts since ≥2026-05-15 06:00Z appears **resolved**. PR #1097's branch — based on main SHA `f69332d2f18165ae7789b71595a9ea6c8b85f59b` (after #1094 merge) — passed both matrix jobs cleanly. However, PR #1094 was merged WITH CI Tests failing (governance concern), and no clean CI Tests run has landed on main itself. Calling DEGRADED, not GREEN, until a passing CI run on a merged-to-main PR is confirmed.

**Chronic workflows:**

| Workflow | Recent runs | Successes | Last success | Verdict |
|---|---|---|---|---|
| Gitleaks secret scan | 5 cancelled (PRs #1094, #1096, #1097, #1098, #1099) | 0 | Unknown (>48h) | **CHRONIC** ⚠️ |

> `Gitleaks secret scan` meets all chronic-flag criteria: latest=cancelled, ≥4 cancels in last 15 visible runs, 0 successes, no success within last 48h. Likely a billing/seat limit issue with the Gitleaks GitHub App, or the workflow timeout is too short for the repo's size. This does not block CI Tests but leaves the secret-scan coverage gap undetected.

**Secondary:** One `scan` job from run [25953192139](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/actions/runs/25953192139) FAILED on PR #1097. A second `scan` run (25953192635) on the same PR SUCCEEDED. Two workflows both named "scan" are racing — the failure is likely a path-specific check (possibly `hc-parity.yml` or `quant-auditor-fast-pr.yml`). Since PR #1097 was not merged, this does not affect main.

**Open PRs RED:** none — 0 open PRs as of 05:06 UTC.

> PRs #1026, #1027, #1037 (which were RED and open in yesterday's report) are now closed/not present. PRs #1096–#1099 were all closed without merging.

**Action required:**
1. **Author/operator:** Investigate why PR #1094 was merged despite CI Tests failing — the governance check (`gate` job?) may not be blocking merges when CI fails. Consider adding a branch protection rule requiring `CI Tests` to pass before merge.
2. **Operator:** Diagnose `Gitleaks secret scan` chronic cancellations — check the Gitleaks app's billing status or increase the workflow timeout in `.github/workflows/secret-scan.yml` (or whichever workflow drives it).
3. **Monitor (next hour):** If a code-touching PR is opened or merged, confirm CI Tests pass to promote verdict to GREEN.

---
_Status changed from RED (2026-05-15 06:00Z) → DEGRADED (2026-05-16 05:00Z). Commit triggered._
