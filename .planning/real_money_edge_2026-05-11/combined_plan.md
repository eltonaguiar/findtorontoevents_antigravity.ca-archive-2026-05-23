# Combined Real-Money Edge Plan — 2026-05-11T20Z (v2 — swarm-revised)

> **Swarm review revisions (3-engine deepseek/xai/cerebras, run_20260511T205216Z):**
> - **Phase ordering:** Phase 4 (measurement infrastructure) MOVED ahead of Phase 2 (fast-track classes). Unanimous swarm consensus — cannot certify T2 readiness without measurement infrastructure live first.
> - **NEW Phase 1.5 — Drift Clearance Gate:** require `drift_alert=false` for 7 consecutive days before any class advances past Phase 2 fast-track. If drift persists >30d, trigger plan halt + regime-recalibration sprint.
> - **Walk-forward by_class downgraded to advisory** while `drift_alert=TRUE`. Opt B gate (commit cf4e924744a) currently feeds on by_class — add drift_alert precondition.
> - **NEW Risk:** regime-overfitting + no Phase 5 rollback mechanism — added to risk register.
> - **Refuted baseline values corrected:** EQUITY sharpe 6.555/87.5%, CRYPTO sharpe 1.936/68.0%, FOREX sharpe -3.518/46.2% (was 6.43/75 / 2.57/84 / -3.74/48).
> - **Unfixed Block A:** edge_stability INDEX class collision still present (commit dae4ae1c979 fixed XSS only). Block A remains BLOCKING for Phase 1.



**Sources merged:**
- Cursor's `real_money_edge_plan_ed80c0d8.md` (strategy + capital-gate scaffold)
- Claude-B's `claude_b_plan.md` (measurement infrastructure + Block A–G)

**Branch:** `feat/audit-dashboard-enhancements-hermes-2026-05-09`
**Owner:** rotates between cursor + claude-b + freebuff per Block

## Goal

≥2 asset classes sustain Tier-2 (PF≥1.5 / WR≥50 / n≥100 / drawdown within charter)
for consecutive monitoring windows AND pass drift + divergence checks AND have
walk-forward by_class + by_strategy coverage. Real-money allocation only after
that gate clears.

## Current baseline (as of 2026-05-11T19Z, dashboard_data.json::performance.asset_class_health)

| Class | n | WR % | PF | Verdict | Walk-forward |
|---|---|---|---|---|---|
| COMMODITY | 408 | 67.4 | **3.92** | strong (T2+) | MISSING |
| EQUITY | 443 | 54.0 | 1.60 | T2 candidate | sharpe 6.555 / 87.5% consistency |
| ETF | 100 | 60.0 | 1.48 | near-T2 (PF gap) | sharpe 11.414 / 100% consistency |
| CRYPTO | 7875 | 47.4 | 1.39 | sub-T2 (drag) | sharpe 1.936 / 68.0% consistency |
| FOREX | 1825 | 41.8 | **0.28** | stressed (size disabled) | sharpe -3.518 / 46.2% consistency |
| BOND | 11 | 54.5 | 0.66 | thin | MISSING |

Additional state:
- `hf_stats.concept_drift.drift_alert = true` (KS_D 0.31 vs 0.047 critical) — root cause: VIX -44.64% / 30d real regime collapse since 2026-04-22 (per `reports/concept_drift_root_cause_2026-05-11.md`)
- `fwd_vs_bt_divergence.rows = 12` (mostly baby_strats overfit, quarantined 2026-05-10)
- `BLOCKED_ASSET_STRATEGY_PAIRS = 30` (37h post-quarantine: 0 active picks match)

## Phased execution (combined)

### Phase 1 — 72h Triage and Guardrails (no new capital)

| # | Block | Item | Owner | Effort |
|---|---|---|---|---|
| 1.1 | A | Fix 2 HIGH bugs in freebuff edge_stability (INDEX collision + case-sensitive fetch) | freebuff or claude-b | 30min |
| 1.2 | B | Deterministic money-maker baseline report from current payload | claude-b | 1h |
| 1.3 | cursor | Hard pre-capital gate: any class with drift_alert OR missing walk-forward = `paper_only` | cursor | 2h |
| 1.4 | cursor | Ranked dragger quarantine candidates from fwd_vs_bt_divergence (mutate-before-kill per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`) | cursor | 4h |

**Gate to Phase 2:** Phase 1 items all green + at least 1 class has walk-forward by_class verified.

### Phase 1.5 — Drift Clearance Gate (NEW per swarm consensus)

| # | Item | Owner | Trigger |
|---|---|---|---|
| 1.5.1 | Require `dashboard_data.json::hf_stats.concept_drift.drift_alert == false` for 7 consecutive daily snapshots before any class advances past Phase 2 fast-track | claude-b + cursor | continuous |
| 1.5.2 | If drift persists >30d, trigger plan halt + regime-recalibration sprint (rebuild rolling baselines on post-VIX-collapse data) | cursor | conditional |
| 1.5.3 | While drift_alert TRUE: walk-forward by_class is ADVISORY only (NOT a Tier-1 gate input). Opt B gate (commit `cf4e924744a`) needs drift_alert precondition wired in. | claude-b | 2h |

### Phase 2 — Measurement infrastructure FIRST (was Phase 4 — swarm consensus reorder)

| # | Block | Item | Owner | Effort |
|---|---|---|---|---|
| 2.1 | C | Walk-forward extension: add COMMODITY + BOND + ETF to `alpha_engine/walkforward_validator.py` (currently 4 classes; need 7) | claude-b | 2h |
| 2.2 | C | NEW `walk_forward_by_strategy()` + surface `walkforward.by_strategy[name]` in dashboard payload | claude-b | 4h |
| 2.3 | cursor | EQUITY scale-up: hold PF≥1.5 / WR≥50, push n 443→600+ via top validated strategies only | cursor | continuous |
| 2.4 | cursor | COMMODITY preserve PF≥2.0 / WR≥55 — requires 2.1 walk-forward verification first | cursor | continuous |
| 2.5 | cursor | ETF controlled expansion: PF 1.48→1.5, n 100→180+, consistency ≥80% | cursor | continuous |

### Phase 3 — Fast-track classes with measurable edge (was Phase 2)

| # | Block | Item | Owner | Effort |
|---|---|---|---|---|
| 3.1 | cursor | FOREX hold size=0 until PF≥1.2 + WR≥45 sustained rolling window | cursor | gate |
| 3.2 | cursor | FOREX deep-dive report: isolate worst strategy/symbol clusters | cursor | 1d |
| 3.3 | cursor | CRYPTO: do NOT scale gross capital despite n=7875; require PF≥1.5 on post-quarantine forward window | cursor | gate |
| 3.4 | cursor | CRYPTO targeted quarantine for overfit baby_strats per divergence table (already shipped commit `d884694ace2`) | done | — |
| 3.5 | cursor | BOND: paper-only until n≥100; data generation quality first | cursor | gate |

### Phase 4 — Contain weak classes (was Phase 3)

| # | Block | Item | Owner | Effort |
|---|---|---|---|---|
| 4.1 | D | Drift auto-pause Stage 1 dry-run: `DRIFT_AUTO_PAUSE_DRY_RUN=1`, log "would-pause" without acting; per-class KS not just system-wide | claude-b | 4h |
| 4.2 | E | Capital gate scaffolding: `class_capital_gate(class)` returning `(allow_size, max_pct, reason)`; logs decisions to `capital_gate_log.jsonl` | claude-b | 1d |
| 4.3 | G | DB lineage card on /audit: % per-class stats sourced local_json vs MySQL | claude-b + cursor | 1d |
| 4.4 | G | Optional backtests-vs-live consistency check pulling `ejaguiar1_backtests` aggregates (read-only); surface beside `fwd_vs_bt_divergence` | cursor | 1d |

### Phase 5 — Edge-durability measurement (10 investigations)

| # | Wave | Item | Owner | Effort |
|---|---|---|---|---|
| 5.1 | Wave 1 | Rolling-window profiling at 7/30/90/365/1095 days + edge-decay heatmap (class × horizon → excess_return) | claude-b | 1.5d |
| 5.2 | Wave 2 | Regime tag persistence on closed picks + cross-symbol std-dev block | claude-b + freebuff | 1d |
| 5.3 | Wave 3 | Top-N portfolio Monte Carlo simulator (settles concentration debate empirically) | claude-b | 1.5d |
| 5.4 | F4 | Strategy clustering (k-means on 8-feature binary matrix) | claude-b | 2d |
| 5.5 | F8 | Feature-importance drift per asset class (KS per feature) | claude-b | 1.5d |
| 5.6 | F9 | Meta-learning gate-pass estimator (logistic regression with purged-CV) | claude-b | 3d |
| 5.7 | F10 | Peer-review rubric (6-axis 1-5 scoring; 2-reviewer consensus per system) | claude-b | 0.5d + ongoing |

## Success criteria (combined)

### 7-day gate

- [ ] All 7 asset classes in `walkforward.by_class` OR explicitly tagged `UNVERIFIED` on /audit
- [ ] Drift alert cleared OR per-class capital gates visibly active
- [ ] Top 10 draggers have disposition: `quarantine` / `mutate` / `monitor` with rationale
- [ ] Phase 1+4.1 done; Phase 2.1+2.2 done; Phase 5.1 done

### 14-day gate

- [ ] EQUITY + COMMODITY sustain Tier-2 on rolling forward window
- [ ] ETF crosses PF≥1.5 with n≥150
- [ ] FOREX PF materially improves OR remains hard-capped (no silent re-enable)
- [ ] Phase 4 + Phase 5 Wave 1-2 done

### Real-money-ready gate

- [ ] ≥2 asset classes sustain Tier-2 (PF≥1.5 / WR≥50 / n≥100 / drawdown within charter) consecutively
- [ ] All eligible classes pass walk-forward (consistency≥60 + oos_sharpe>0 per Opt B)
- [ ] No drift_alert OR per-class drift gate proven (Phase 4.1 dry-run clean)
- [ ] Capital gate scaffold (Phase 4.2) logging real decisions — no manual size overrides for 7d
- [ ] Peer-review rubric (Phase 5.7) scores ≥22/30 for top promoted candidates

## Risk register

| Risk | Mitigation |
|---|---|
| Premature Tier-1 promotion on regime-lucky data | Phase 2.2 walk-forward by_strategy + Opt B gate (already shipped `cf4e924744a`) |
| Drift auto-pause over-corrects during regime change | Phase 4.1 dry-run before flipping `DRIFT_AUTO_PAUSE_ENABLED=1` |
| Capital gate logic bypasses exec path | Phase 4.2 logs at exec time (lesson from `feedback_gate_at_execution_not_generation.md`) |
| Quarantine drift (re-emergence of quarantined strategies) | 24h verification per swarm verification plan (continue beyond T+37h checkpoint) |
| Local-vs-prod state divergence | Phase 4.3 DB-lineage card surfaces provenance |
| Peer commit collisions on shared `.git` | DM peer before any >1-file edit; this plan was DM'd before commit |
| Concentration error: scaling COMMODITY based on `multi_asset_cot` PF 19.19 / n=130 (statistical outlier) | Phase 5.3 top-N portfolio Monte Carlo + walk-forward by_strategy gate |
| **Regime-overfitting** (added per swarm consensus) — strategies calibrated on PANIC-vol regime that no longer exists; walk-forward results structurally biased | Phase 1.5 drift-clearance gate + walk-forward by_class advisory-only during drift |
| **No Phase 5 rollback mechanism** (added per deepseek) — if drift fires post-real-money-deploy, no auto-circuit-breaker | Add `deploy_rollback`: drift_alert within 14d of real-money start auto-reverts to paper-trading within 1h |
| **Plan-references-non-existent-functions** (per cavecrew-reviewer) — `walk_forward_by_strategy()` and `class_capital_gate()` cited but not yet implemented | Mark Phase 2.2 + Phase 4.2 as PROPOSED-NEW not READY-PENDING-WIRING |

## References

- Cursor source: `.planning/real_money_edge_2026-05-11/cursor_plan_ed80c0d8.md`
- Claude-B overlay: `.planning/real_money_edge_2026-05-11/claude_b_plan.md`
- This file: `.planning/real_money_edge_2026-05-11/combined_plan.md`
- HTML render: `updates/2026-05-11-real-money-edge-combined-plan.html`
- 10 investigations: `updates/2026-05-11-ten-investigations-edge-durability.html`
- Concept drift root cause: `reports/concept_drift_root_cause_2026-05-11.md`
- Quarantine verification: `reports/quarantine_verification_2026-05-11T19Z_16h_plus.md`
- Code review (freebuff): `reports/code_review_freebuff_edge_stability_2026-05-11.md`
- Performance charter: `docs/PERFORMANCE_CHARTER.md`
- Investigation protocols: `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`, `docs/MUTATION_THREE_AXIS_PROTOCOL.md`
- Money-maker skill: `.claude/skills/money-maker-ready/SKILL.md`
