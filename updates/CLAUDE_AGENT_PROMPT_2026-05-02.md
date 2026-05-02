# Claude Agent Action Prompt — Foolproof Action Plan v2.1 Implementation

**Context:** You are continuing implementation of the Foolproof Action Plan v2.1 (2026-05-02). A prior agent (Codebuff/Buffy) has already made the following changes. Your job is to **review, validate, and execute the remaining Phase 0 items** from the Action Plan.

---

## ✅ ALREADY COMPLETED (by prior agent)

Read these evidence documents FIRST to understand what was done and why:

1. `updates/2026-05-02-corrected-gate-config-v21.md` — Gate config v2.1 + feature flags + safety reverts
2. `updates/2026-05-02-signal-quality-ml-integration.md` — ML predictor threshold alignment
3. `updates/2026-05-02-daily-edge-report.md` — New daily edge detection script
4. `updates/2026-05-02-outcome-resolver-consolidation.md` — Duplicate audit + consolidation plan

### Files Modified

| File | What Changed | Safety Status |
|---|---|---|
| `config/hf_quality_gates.json` | Version 2.1: R:R 1.5-2.0, ml_score >= 0.90, Kelly by band, 120h tracking, soft rollout, **enabled=false** | SAFE — disabled until soft rollout |
| `config/feature_flags.json` | ml_gatekeeper=true, what_if_analysis=true, smart_picks_explainability=true, policy v4 | ACTIVE |
| `audit_trail/quality_gates.py` | MAX_RR=3.5 (NOT 2.0), MIN_ML_SCORE=0.0 (NOT 0.90) — **PENDING comments only** | SAFE — constants unchanged to avoid immediate breaking enforcement |
| `forward_testing/signal_quality_ml.py` | quality_threshold 0.6 → 0.90 | ACTIVE — internal ML parameter |
| `alpha_engine/hf_quality_gate.py` | R:R band-aware Kelly + backward-compatible fallback | SAFE — fallback to 0.25 when bands absent |
| `alpha_engine/real_money_tracker.py` | MAX_RR 3.5 → 2.0 | SAFE — virtual/paper portfolio only |

### Files Created

| File | Purpose |
|---|---|
| `scripts/daily_edge_report.py` | Daily composite edge score report (PSR 40%, Sharpe 25%, WR 20%, skew 15%) |

---

## 🎯 YOUR MISSION: Execute Remaining Phase 0 Items

### Priority 1: Validate Current State (MUST DO FIRST)

```
1. Read all 4 evidence .MD files in updates/ to understand current state
2. Read the modified files above to verify they match the evidence docs
3. Run syntax validation: python3 -m py_compile on all .py files, json.load on .json files
4. Check git diff to confirm no unintended changes
```

### Priority 2: Enable Soft Rollout (Week 1 — Log-Only)

```
1. In config/hf_quality_gates.json, change "enabled": false → true IN A TEST/SHADOW BRANCH ONLY
2. Run the daily edge report: python scripts/daily_edge_report.py --dry-run
3. Check that gate rejections are logged but NOT enforced on live traffic
4. Verify the abort trigger logic works: any asset class PF < 0.80 for 5+ days should flag
5. Document the Week 1 log-only results in a new .MD file: updates/2026-05-02-soft-rollout-week1.md
```

### Priority 3: Wire Up Daily Edge Report to Dashboard

```
1. The daily_edge_report.py outputs to audit_dashboard/data/edge_report.json
2. Find where the audit dashboard reads data files (audit_dashboard/template.html or dashboard_generator.py)
3. Add a read of edge_report.json to display the composite edge score per asset class
4. Add a "danger zone" alert panel when any asset class is WEAK tier for 3+ consecutive days
5. Test with: python tools/serve_local.py then open http://localhost:5173/audit/
```

### Priority 4: Outcome Resolver Consolidation (Foolproof §6.3)

```
1. There are 2 outcome_resolver.py files:
   - alpha_engine/outcome_resolver.py (CANONICAL — ~2,700 lines, imported by production)
   - copy_trader_intel/outcome_resolver.py (LEGACY DUPLICATE — ~120 lines)
2. Read both files. Determine if copy_trader_intel/outcome_resolver.py is EVER imported by production code.
3. Search the entire repo for: "from copy_trader_intel.outcome_resolver" or "import copy_trader_intel.outcome_resolver"
4. If NO production imports → delete the duplicate and update any references
5. If YES production imports → create a compatibility shim that delegates to the canonical version
6. Document the consolidation in updates/2026-05-02-outcome-resolver-consolidation-executed.md
```

### Priority 5: Activate PENDING Constants (After Week 1 Validation)

```
1. ONLY after Week 1 log-only shows improvement in treatment vs control:
   - audit_trail/quality_gates.py: SMART_PICKS_MAX_RR 3.5 → 2.0
   - audit_trail/quality_gates.py: SMART_PICKS_MIN_ML_SCORE 0.0 → 0.90
2. Remove the "PENDING Phase 0 Week 2-3" comments
3. Add a log message: "Foolproof v2.1 Phase 0 Week 2+ — gate constants activated after validation"
4. Update the evidence doc to reflect activation date and validation metrics
```

---

## ⚠️ CRITICAL SAFETY RULES

1. **NEVER change `audit_trail/quality_gates.py` constants without Week 1 validation.** The prior agent intentionally reverted these to avoid immediate breaking enforcement.
2. **NEVER set `enabled=true` in `hf_quality_gates.json` on main branch without soft rollout.** Use a feature branch or shadow environment.
3. **NEVER run alpha_engine/smart_picks_engine.py or check_active_picks.py automatically.** These have heavy side effects. Only run when explicitly asked.
4. **ALWAYS write evidence .MD files** for every change in `updates/` with: what was changed, why, and how it was verified.
5. **ALWAYS run python3 -m py_compile** on any .py file you modify before saving.

---

## 📋 FILES YOU MUST READ TO START

```
updates/2026-05-02-corrected-gate-config-v21.md
updates/2026-05-02-signal-quality-ml-integration.md
updates/2026-05-02-daily-edge-report.md
updates/2026-05-02-outcome-resolver-consolidation.md
config/hf_quality_gates.json
config/feature_flags.json
audit_trail/quality_gates.py (lines 510-520 for PENDING constants)
alpha_engine/hf_quality_gate.py
scripts/daily_edge_report.py
```

---

## 🔍 QUICK CONTEXT FROM ACTION PLAN

| Section | Status | Next Action |
|---|---|---|
| §4 Corrected Gate Config | Config updated, constants PENDING | Activate after Week 1 validation |
| §6.1 ML Signal Quality | Threshold aligned to 0.90 | Wire into production pipeline |
| §6.2 Feature Flags | 3 flags enabled | Verify consumers read them |
| §6.3 Outcome Resolver | Audited, plan written | Execute consolidation |
| §9 Daily Edge Report | Script created | Wire into dashboard |
| §11.1 Phase 0 Emergency | In progress | Execute remaining items |

---

**Begin by reading the evidence docs, validating current state, then proceed with Priority 2 (Week 1 log-only soft rollout).**
