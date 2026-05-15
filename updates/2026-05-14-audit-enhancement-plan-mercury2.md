# 2026-05-14 - Unified Audit Enhancement Plan (Mercury2)

## Scope reviewed

1. Live audit surface: https://findtorontoevents.ca/audit/
2. Local payload + gate code:
   - `audit_dashboard/data/dashboard_data.json`
   - `audit_trail/quality_gates.py`
   - `alpha_engine/forward_validator.py`
   - `config/hf_quality_gates.json`
   - `config/per_asset_thresholds.json`
3. Kimi protocol notes provided in Downloads:
   - `ENHANCEMENTS_PER_ASSET_CLASS.md`
   - `plan.md`
   - `PROTOCOL_GATE_TO_MONEY.md`

This plan is implementation-oriented and focuses on production truthfulness, gate consistency, and deployability.

---

## Findings (ordered by severity)

### Critical

1. Live audit frontend is missing a required script (`money_ready_filter.js` 404).
- Evidence: live page snapshot captured request failure `GET /audit/money_ready_filter.js`.
- Impact: risk of broken "money-ready" filtering/UI logic and operator misreads.

2. Gate policy source-of-truth is inconsistent across runtime vs config docs.
- `config/hf_quality_gates.json` sets `min_ml_score: 0.82`, `min_risk_reward: 1.25`, `max_risk_reward: 3.0`.
- `config/per_asset_thresholds.json` sets stricter `min_ml_score: 0.90`, `min_risk_reward: 1.50`, `max_risk_reward: 2.00`.
- `audit_trail/quality_gates.py` has `SMART_PICKS_MIN_ML_SCORE = 0.0` (disabled) and applies it in smart-pick filtering.
- Impact: operators think one policy is active while another is actually enforced; this can invalidate promotion/kill decisions.

3. Drift/circuit-breaker signaling appears stale/fail-open for active classes.
- `audit_dashboard/data/dashboard_data.json` includes many class breakers with reasons like `cold_start (n=0<30)` or `no_backtest` while the same classes show large historical `n`.
- `audit_trail/quality_gates.py` drift auto-pause reads payload and fails open by design in several paths.
- Impact: high chance of false confidence in "sizing_allowed" when drift gates are not fed by fresh, class-aligned windows.

### High

4. Audit narrative and payload versions can diverge, creating operator confusion.
- The live page and local committed payload can show materially different per-class PF/WR/n snapshots depending on generation time and deployment state.
- Impact: triage discussions become non-deterministic; teams argue over different truths.

5. Bond and futures progression is still structurally fragile despite partial fixes.
- `alpha_engine/forward_validator.py` has `FORWARD_GATE_OVERRIDES` for bond=10 trades, but flow still depends on consistent pick emission + merge paths.
- Impact: thin classes can look "fixed" in docs while still starving in production if one wiring leg regresses.

### Medium

6. Audit UI complexity is very high for operational decisioning.
- Current audit has many controls and tabs; it is powerful but heavy for an on-call decision loop.
- Impact: slower incident response and elevated operator error risk.

---

## Enhancement plan (Mercury2)

## P0 - Truth and Safety (ship first)

1. Fix the missing money-ready script and add a deploy-time static-asset verifier.
- Add CI check to assert all script tags in `audit_dashboard/template.html` resolve in built/deployed artifact list.
- Add post-deploy smoke test for `/audit/` critical assets.
- Success criteria:
  - no 404 assets on `/audit/`
  - smoke test passes in workflow before promotion.

2. Unify gate policy into one canonical runtime contract.
- Create one loader (single source): `config/per_asset_thresholds.json` OR merged `hf_quality_gates.json` (pick one, not both).
- Refactor `audit_trail/quality_gates.py` to consume the canonical config at runtime.
- Remove hard-coded ML floor disable (`SMART_PICKS_MIN_ML_SCORE = 0.0`) unless explicitly shadow-flagged.
- Success criteria:
  - one config file controls min/max RR + ML thresholds
  - runtime logs print loaded thresholds on boot
  - tests assert exact threshold parity.

3. Make drift and circuit-breaker status auditable and freshness-bound.
- Add explicit freshness gates (e.g., reject stale drift payload > 24h for risk decisions).
- Stamp each class card with:
  - `drift_source_timestamp`
  - `drift_window_n`
  - `breaker_decision_mode` (`enforced`, `shadow`, `fail_open`).
- Success criteria:
  - no class can show `sizing_allowed=true` without fresh drift metadata
  - dashboard cards expose decision provenance.

## P0.5 - Pipeline integrity and observability

4. Add a policy-diff panel on `/audit/`.
- New section: "Configured vs Active Gates".
- Show configured thresholds, runtime-loaded thresholds, and mismatch flags.
- Success criteria:
  - zero mismatch in normal operation
  - visible red banner when mismatch exists.

5. Add per-class data-contract tests for dashboard payload.
- Validate mandatory keys for each class in `asset_class_health`, `walkforward.by_class`, `hf_stats.by_asset_class`.
- Add deterministic generated_at/freshness assertions.
- Success criteria:
  - CI fails when required class block is absent or stale
  - no "No per-asset-class walk-forward data yet" regressions after validated runs.

## P1 - Strategy lifecycle hardening by class

6. Formalize class lifecycle states with enforceable transitions.
- States: `blocked`, `rehab`, `candidate`, `shadow`, `micro_live`, `scaled`.
- Transition requirements bound to measurable gates (n floor, PF/WR, drift, slippage net edge).
- Keep FOREX in rehab until hard criteria met; keep BOND/FUTURES in accumulation until sample floors reached.
- Success criteria:
  - each class card shows state + required next gate
  - transitions are event-logged with reasons.

7. Wire slippage net-edge into class promotion decisions.
- Promotion checks must use net-of-cost metrics, not gross-only PF.
- Reuse existing slippage stress components and expose pass/fail per class.
- Success criteria:
  - class can only move to `micro_live` if net PF and net Sharpe pass floors.

## P2 - Operator UX simplification (without losing power)

8. Add three operator presets on audit page.
- `Incident Mode`: only drift, breaker, stale-feed, and top risk classes.
- `Promotion Mode`: gate checklist per class.
- `Research Mode`: full exploratory controls.
- Success criteria:
  - on-call triage in <2 minutes from page load to decision.

9. Add explicit disagreement banner for live vs committed payload.
- If deployed payload hash != repo payload hash, show warning with both timestamps.
- Success criteria:
  - no silent truth drift between ops chat and dashboard snapshots.

---

## 14-day execution sequence

### Days 1-3
- P0.1 asset-404 fix + asset verifier CI
- P0.2 threshold unification and runtime logging
- Add tests for threshold parity and boot-time config validity

### Days 4-7
- P0.3 drift freshness/provenance stamping
- P0.5 policy-diff panel in dashboard
- Payload contract tests for class blocks + walkforward

### Days 8-11
- P1 lifecycle state machine surface (dashboard + backend tags)
- Net-of-cost promotion checks wired to class transitions

### Days 12-14
- P2 operator presets and payload-hash disagreement banner
- Runbook updates + decision-playbook checks

---

## Test plan additions

1. `tests/test_audit_policy_runtime_parity.py`
- Confirms runtime thresholds equal canonical config values.

2. `tests/test_audit_asset_contracts.py`
- Ensures required keys/blocks for each asset class exist and are fresh.

3. `tests/test_audit_drift_provenance.py`
- Fails if `sizing_allowed=true` and drift metadata is stale/missing.

4. `tests/test_audit_static_assets.py`
- Checks all JS/CSS assets referenced by the audit template resolve.

---

## Notes on Kimi protocol package

The Kimi package contains strong structural ideas (forced gate progression, state-machine framing, class-specific mutation paths). The immediate priority is not to add more strategy breadth first; it is to make the existing audit/runtime policy path consistent and truthful so those strategies can be evaluated without hidden gate drift.

In short: ship truth-layer and gate consistency first, then scale class enhancements.
