# Multi-round swarm review — Real-money edge combined plan

**Run:** `swarm_runs/run_20260511T205216Z`
**Engines:** deepseek-v4-flash, grok-3 (xai), gpt-oss-120b (cerebras)
**Plan reviewed:** `.planning/real_money_edge_2026-05-11/combined_plan.md` (commit `14d1dce0582`)

## Convergent consensus (revisions applied to plan v2)

### Q1 Phase ordering — UNANIMOUS REORDER

All 3 engines: **Phase 4 (measurement infrastructure) MUST precede Phase 2 (fast-track classes)**. Reason: cannot certify T2 readiness without measurement infrastructure live. Plan v2 swap applied.

### Q4 Walk-forward by_class while drift_alert TRUE — UNANIMOUS DOWNGRADE

All 3 engines: **stop accepting walk-forward by_class as Tier-1 gate input** while drift_alert TRUE. Reason: OOS distribution non-stationary; PF>1.5 could be regime artefact, not edge. Plan v2 marks Opt B gate (commit `cf4e924744a`) as needing drift_alert precondition.

### Q5 Concrete change — convergent on drift-clearance gate

- **deepseek:** "Add drift_clearance_gate before Phase 2 — require drift_alert=false 7 consecutive days before any class advances"
- **cerebras:** "Insert Regime-Stability Check (rolling KS-D 30d window, hard limit 0.15) before any Tier-1 gate evaluation"
- **xai:** "Mandatory stress-test layer Phase 3 — synthetic VIX +50% spike test"

Plan v2 adopts deepseek's drift_clearance_gate as **NEW Phase 1.5**. Cerebras's rolling-KS monitor + xai's stress-test are queued for Phase 5 follow-up.

## Divergent / weaker findings

### Q2 Threshold stringency — MIXED + partially hallucinated

Engine outputs cited threshold values not actually in the plan:
- cerebras: "PF 2.0 for Tier-1 promotion", "PF >= 1.5 + Sharpe >= 4 + consistency >= 90% real-money-ready" — neither set is in plan
- xai: "7d PF 1.2 threshold for Tier-2 candidacy" — not in plan

Plan's actual thresholds: PERFORMANCE_CHARTER Tier-2 floor (PF≥1.5/WR≥50/n≥100) + Opt B walk-forward gate (consistency≥60 + sharpe>0). Threshold critique is partial fabrication; weight reduced.

deepseek's specific critique ("14d real-money-ready gate consistency≥80% too stringent under drift") is closer to real plan content but the actual real-money-ready gate text says "All eligible classes pass walk-forward (consistency≥60 + oos_sharpe>0 per Opt B)" — 60 not 80. Critique noted but threshold left at 60.

### Q3 Hidden risk — convergent themes

- cerebras + xai: **regime-overfitting / model overfitting to historical regimes**
- deepseek: **no Phase 5 rollback mechanism** if drift fires post-deploy

Both added to risk register in plan v2.

## Independent reviewer findings (cavecrew-reviewer subagent, separate run)

`agentId a5f21fcbaf152a901`. Compatible with swarm consensus + adds:

- **Block A unfixed:** commit `dae4ae1c979` fixed XSS only, not the INDEX class collision in `tools/edge/edge_stability.py:55`. Block A remains BLOCKING.
- **walk_forward_by_strategy() doesn't exist** — Phase 2.2 cites function as if shipping; should be PROPOSED-NEW not READY-PENDING-WIRING. Plan v2 risk register flags this.
- **class_capital_gate() doesn't exist** — Phase 4.2 same issue.
- **"freebuff" has no commit credit on repo** — author "Antigravity" does. Plan v2 should drop "freebuff" name.
- **dashboard_data.json read failed** for the reviewer at one point — file IS present. Likely WSL/Windows path mismatch.

## Independent fact-check (fabrication-red-team subagent)

`agentId ae6b81ea2c7a4de7a`. 22 of 22 baseline + commit-SHA + drift + VIX + quarantine claims confirmed.

**Refuted (3):**
- EQUITY walk-forward sharpe/consistency: plan said `6.43 / 75%`, actual `6.555 / 87.5%` — **plan v2 corrected**
- CRYPTO walk-forward: plan said `2.57 / 84%`, actual `1.936 / 68.0%` — **plan v2 corrected** (CRYPTO consistency actually lower than plan claimed; weakens CRYPTO walk-forward case)
- FOREX walk-forward: plan said `-3.74 / 48%`, actual `-3.518 / 46.2%` — **plan v2 corrected**

## Net assessment

Plan v1 was directionally correct but had wrong phase ordering (Phase 4 should come first), missing drift-clearance pre-gate, and 3 wrong walk-forward numbers. **Plan v2 (this revision) addresses all 3 unanimous swarm consensus points + 2 reviewer findings.** Remaining gaps:

1. Block A bugs still unfixed (will execute next).
2. walk_forward_by_strategy() + class_capital_gate() are PROPOSED, not yet implemented — plan correctly tagged.
3. cerebras's rolling-KS-D 30d monitor + xai's stress-test layer queued for Phase 5 follow-up (not P0).

## References

- Swarm raw outputs: `swarm_runs/run_20260511T205216Z/{cerebras,deepseek,xai}.json.raw.txt`
- Reviewer subagent: `cavecrew-reviewer` agentId `a5f21fcbaf152a901`
- Fact-checker subagent: `fabrication-red-team` agentId `ae6b81ea2c7a4de7a`
- Plan v1 commit: `14d1dce0582`
- Plan v2 (this revision): pending commit
