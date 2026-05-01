# B17 — HC Button Audit + After-Cost Gating
## Multi-AI Review: Claude Critical / Devil's Advocate (2026-05-01)

**Item reviewed:** B17 — High-Conviction button audit + after-cost gating
**Reviewer stance:** Skeptical / adversarial — looking for reasons this PR could fail or cause regressions.

---

## A. Confirmed Assumptions (cautious reading)

1. The audit findings (0 HC survivors, 2 HC-passing picks from non-survivor strategies) are real, not stale.
2. `tools/data/transaction_costs.json` exists with correct structure.
3. B16 artifact `reports/forward_edge_audit_2026-05-01.json` is parseable and has the required fields.

## B. Surfaced Contradictions / Blockers

### BLOCKER 1 — Circular dependency between B16 artifact and dashboard generator

`dashboard_generator.py` is called by the `audit-dashboard-refresh` cron. The cron currently does NOT run `forward_edge_audit.py` before the dashboard generator. If we add a `_load_forward_edge_artifact()` call in the generator, it will silently use a stale artifact (yesterday's) or fail silently if no artifact exists. **The artifact generator must run BEFORE the dashboard generator in the CI workflow**, or the stamped fields will always be stale by one cycle.

Mitigation in this PR: add explicit `artifact_age_hours` check; if >25h, stamp fields as `None` rather than using stale data. The template panel can render "No artifact — run forward_edge_audit.py" as a fallback.

### BLOCKER 2 — strat_fwd_wr is already a per-pick field; the HC gate uses it

The existing HC gate checks `strat_fwd_wr` (from `audit_trail/universal_pick_resolver.py`). This is different from the B16 `wilson_lb_wr_pct`. If we add `wilson_lb_wr` as an alias to the payload without deprecating `strat_fwd_wr`, the operator will see two different WR numbers on the same pick — potentially contradictory. The PR must document which source each number comes from.

### BLOCKER 3 — HC gate regression

The current HC gate passes 2/30 active picks. Adding an `after_cost_net_per_trade > 0 AND wilson_lb_wr >= 50%` requirement would likely pass 0/30 (since there are 0 active picks from B16 survivors). **This would break the HC button entirely** (showing 0 high-conviction picks to the operator). The shadow flag (`HC_AFTER_COST_GATE_ENABLED=1`) prevents this from happening in production, but the test suite must assert this explicitly: "when flag is OFF, existing behavior is preserved; when flag is ON, only after-cost-positive picks pass."

### BLOCKER 4 — Template changes require CI generator run

Changes to `audit_dashboard/template.html` don't take effect until the CI dashboard-generator cron regenerates `audit_dashboard/index.html`. The CLAUDE.md rule "Never run dashboard generators locally" means the PR cannot be manually tested. The PR must document this limitation clearly.

### Risk UPGRADE: MEDIUM → MEDIUM-HIGH

The combination of (a) changing the generator's payload, (b) changing the HC gate logic, and (c) changing the template, in the same PR, raises the regression surface. Recommend splitting:
- PR 1 (LOW risk): stamp fields in generator + update tests
- PR 2 (MEDIUM risk): add HC gate extension behind flag + template panel

However, given the escalation context and the need for progress, a single PR is acceptable IF the shadow flag is strictly enforced.

## C. Recommended Deltas to Action-Item Doc

1. Add explicit cron-ordering note: `forward_edge_audit.py` must run before `dashboard_generator.py` in the refresh workflow.
2. Add explicit test: assert `wilson_lb_wr` ≠ `strat_fwd_wr` field overlap documentation.
3. Change acceptance criterion: "HC button passes ≥ 0 picks when flag is ON" — currently there are 0 active picks from survivors, which is a signal problem, not a gate problem.

## D. Net Verdict: ready-to-ship with conditions

Conditions:
1. Artifact staleness guard (>25h → null fields, not stale data)
2. Test explicitly covers flag-OFF behavior preservation
3. Template panel renders gracefully when 0 after-cost survivors in active book
