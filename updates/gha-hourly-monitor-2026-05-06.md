# GHA Hourly Health Monitor — 2026-05-06

## 02:00 UTC

**Verdict:** GREEN

**Main CI Tests (last 5):** N/A — all recent main commits carry `[skip ci]` (bot data-push commits). Last CI Tests check runs observed on PRs targeting main; all passing. No direct CI Tests run triggered on main HEAD within the last ~2 hours.

**Indirect main CI health (from PR checks):**
| PR | test(3.11) | test(3.12) | audit | scan |
|---|---|---|---|---|
| #840 fix/hyrotrader-sltp-gate | success | success | — | success / cancelled† |
| #837 fix/auto-shadow-demote | success | success | success | success |
| #836 fix/commodity-suppress | success | success | success | success |
| #835 fix/crypto-suppress | success | success | success | cancelled† |

†`scan` job cancelled in some runs but NOT chronic (successes present in same PR history).

**Chronic workflows:** none — `scan` job shows isolated cancellations (2 of ~10 observed runs) with successes present; does not meet CHRONIC threshold (requires ≥4 cancels + 0 successes in last 15 runs).

**Open PRs (7 open):**
| PR | Title | CI Tests | Status |
|---|---|---|---|
| #841 | docs: per-class outlier audit | no CI checks (doc-only branch) | SKIP |
| #840 | fix(hyrotrader): SL/TP gate + phantom row migration | success | GREEN |
| #839 | feat(hyrotrader): GHA workflow for bridge regen | no CI checks (YAML-only) | SKIP |
| #838 | feat(hermes): swarm slash commands | scan=success only | GREEN |
| #837 | feat(gates): auto-shadow-probation on degradation | success | GREEN |
| #836 | fix(commodity): suppress forex_copy_trader | success | GREEN |
| #835 | fix(crypto): suppress st_fear_greed_contrarian | success | GREEN |

**Open PRs RED:** none

**Action required:** none — all open PRs with code changes have passing CI Tests. Monitor note: high-frequency `[skip ci]` bot commits on main (~50+ in 2 hours) create a saturated commit log; CI Tests only fires on PR branches + manual non-skip-ci pushes.
