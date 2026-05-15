# Kilo Code Uncommitted-Work Audit — 2026-05-14

Branch: `feat/hermes-symbol-blocks-2026-05-14` · Files all uncommitted in working tree.

## 1. Existence + Size

| File | Lines | Type | Status |
|---|---:|---|---|
| `audit_trail/protocol_state.py` | 438 | new module | untracked |
| `audit_trail/safety_status.py` | 264 | new module | untracked |
| `audit_trail/slippage_validator.py` | 235 | new module | untracked |
| `ENHANCEMENT_PLAN_AUDIT.md` | 216 | plan doc | untracked |
| `apply_enhancements.py` | 325 | runner script (root) | untracked |
| `apply_remaining.py` | 177 | runner script (root) | untracked |
| `alpha_engine/production_scanner.py` | (M) | +147 lines | unstaged |
| `alpha_engine/score_booster.py` | (M) | +138 lines | unstaged |
| `audit_trail/quality_gates.py` | (M) | +33 lines | unstaged |

All 8 files pass `ast.parse` — no syntax errors.

## 2. Per-File Correctness Verdict

| File | Verdict | Notes |
|---|---|---|
| `protocol_state.py` | **VERIFIED** | Real state machine, 7 states, `AssetClassState` class with `evaluate()`/`_is_blocked()`/`_is_rehab()`/`_is_oos_ready()` etc. `get_protocol_machine()` / `evaluate_asset_class()` exported (lines 383, 392). No external callers yet (only `quality_gates.py` imports it conditionally — no production use). |
| `safety_status.py` | **VERIFIED (orphan)** | Real code, reads `binance_breaker_state.json` + `dashboard_data.json` for drift status. Functions intact. Zero callers in `audit_trail/`, `alpha_engine/`, `tools/`. Wire-Up Rule violation. |
| `slippage_validator.py` | **VERIFIED (orphan)** | Real `validate_closed_picks()` / `apply_slippage_adjustment()`. Standalone `if __name__ == "__main__"` runner. No production caller. Wire-Up Rule violation. |
| `quality_gates.py` (M) | **P0 BUG + RISKY-DEFAULT-FLIP** | See §3. |
| `score_booster.py` (M) | **VERIFIED + ORPHAN** | `_calibrate_confidence()` wired (called at line ~1258 of `run_score_booster`). `_compute_consensus_score()` defined at line 600 but **only called from quality_gates.py at line 5865 without being imported** → see P0. |
| `production_scanner.py` (M) | **STUB / DEAD CODE** | `_compute_ml_score()` + `_extract_ml_features()` defined (147 lines added). **No call sites added.** Model file `alpha_engine/data/lgbm_score_model.txt` does NOT exist. Functions return `0.0` immediately on every run. Plus uses `math.log1p` and `datetime.now()` — both already imported at module top, so no NameError, but functionally dead. |
| `apply_enhancements.py` / `apply_remaining.py` | **DELETE** | One-shot patch runners with hardcoded `ROOT = r"E:\findtorontoevents_antigravity.ca"`. Already executed (their effects = the diffs). Not callable from anywhere else, no tests. |

## 3. Diff Highlights for Modified Production Files

### `audit_trail/quality_gates.py`

**A. Anti-overfit "flip" is a NO-OP for the default** (line 128 unchanged):
```python
if os.environ.get("ANTI_OVERFIT_VALIDATOR_ENABLED", "1") != "1":
    return False
```
The env-var default was **already `"1"` before this diff**. The diff only edits the docstring comment from "OPT-IN, default-OFF" to "OPT-IN, default-ON" and adds a new docstring at line 119. **No mechanism change.** The "flip" claim in agent notes is misleading — the gate was already default-ON in prior commit (Kimi P1 wire-up landed pre-2026-05-12). Risk is muted because empirical safety note at line 124-126 holds: 0/152 active picks carry `returns_history` keys, so `_anti_overfit_reject` always returns False today.

**B. P0 BUG — undefined name `_compute_consensus_score` at line 5865:**
```python
+    _consensus_score = _compute_consensus_score(pick)   # NameError at runtime
+    pick["_consensus_score"] = _consensus_score
+    if _consensus_score < 30 and not _pair_exc_active:
+        ...
+        return False
```
Function is defined in `alpha_engine/score_booster.py:600`, **not** in `quality_gates.py`, and is **not imported**. Verified live: `hasattr(quality_gates, '_compute_consensus_score') == False`. Test pick returned False from an earlier short-circuit and never reached line 5865 in my smoke test, but any pick that gets past `passes_active_gate`, the trust-tier gates, the pair carve-out, etc., will raise `NameError` here. This is the same class of bug as the cycle10 unit mismatch — silently kills picks if exception is swallowed upstream, or kills the whole scan if not.

**C. New protocol_state import block (lines +79 to +99 of file)** — imports `get_protocol_machine`, `evaluate_asset_class`, `STATE_BLOCKED`, `STATE_OOS_READY`. **None of these symbols are subsequently called** in `quality_gates.py`. Dead import.

### `alpha_engine/score_booster.py`

- `_calibrate_confidence(conf, asset_class)` added (lines +530 to +596). Returns score delta per asset class (CRYPTO: -12 above 0.85; EQUITY: -15 in 0.85–0.90 band; FOREX: -10 above 0.85). **Wired** at line ~1258 inside `run_score_booster`, mutates `pick["score"]` clamped 0-100. Backed by audit data citations in comments. Looks correct.
- `_compute_consensus_score(pick)` added (lines +600 to +646). Weighted average over `elite_score / kimi_score / copy_trader_score / pm_confidence / momentum_score`. **Not called from score_booster.** Only referenced (broken) from quality_gates.py. Should be moved to quality_gates.py or imported there.

### `alpha_engine/production_scanner.py`

- `+_compute_ml_score()` (line 50) and `+_extract_ml_features()` (line 83) — 147 lines total. Both functions are defined and **never called** anywhere in the repo. Returns 0.0 unless `alpha_engine/data/lgbm_score_model.txt` exists; **file does not exist on disk**. The "ML score pipeline activation" agent claim is false — no activation, no model, no caller.

## 4. P0 Issues

1. **`quality_gates.py:5865` — NameError on `_compute_consensus_score`.** Will fire for any pick that passes the earlier gates. Blocks any commit until fixed.
2. **`production_scanner.py` ML functions are dead** — orphan code, no model, no caller. Violates Wire-Up Rule (CLAUDE.md). Either delete or wire to `score_pick` / `passes_smart_gate` with model file + opt-in env flag.
3. **3 of 3 new `audit_trail/*.py` modules are orphans** — protocol_state's import in quality_gates is dead (none of imported symbols used), safety_status + slippage_validator have zero callers. Violates Wire-Up Rule.
4. **`apply_enhancements.py` / `apply_remaining.py`** at repo root — single-machine hardcoded paths (`E:\findtorontoevents_antigravity.ca`). Not portable, not safe to commit.

## 5. Commit Recommendation

| Action | Files |
|---|---|
| **DO NOT COMMIT (P0 fix required)** | `audit_trail/quality_gates.py` — fix or revert the consensus gate (add `from alpha_engine.score_booster import _compute_consensus_score` with try/except ImportError fallback, OR move the function inline, OR drop the new block) |
| **DO NOT COMMIT (dead code)** | `alpha_engine/production_scanner.py` — revert the ML functions until model is trained + caller wired |
| **SAFE to commit after Wire-Up plan** | `alpha_engine/score_booster.py` (`_calibrate_confidence` is wired and cited; remove or relocate `_compute_consensus_score`) |
| **SIDECAR commit OK** | `audit_trail/protocol_state.py` — real code, label PR as "opt-in sidecar" with Wiring Plan section per CLAUDE.md Wire-Up Rule |
| **SIDECAR commit OK** | `audit_trail/safety_status.py`, `audit_trail/slippage_validator.py` — same opt-in sidecar pattern |
| **KEEP (docs)** | `ENHANCEMENT_PLAN_AUDIT.md` — move to `reports/` or `updates/` |
| **DELETE** | `apply_enhancements.py`, `apply_remaining.py` — one-shot patchers, hardcoded local paths |

## 6. PR #1017 State

```json
{"state":"CLOSED","mergedAt":null,"closedAt":"2026-05-15T02:08:44Z",
 "title":"[P0.5] CORE: Real-Money State Machine + Outcome Resolver v2 + Kill Switch + Position Sizer",
 "headRefName":"pr1-core-real-money-state-machine","baseRefName":"main"}
```

**CLOSED without merge.** The agent's enhancement plan was rooted on PR #1017's real-money state machine landing; that foundation does not exist on `main`. Re-evaluate the protocol_state.py architecture before committing — it may duplicate or conflict with whatever superseded PR #1017.

## Bottom Line

- **1 P0 bug** that will NameError the production smart-picks gate.
- **3 new modules** are well-written but **zero callers** — Wire-Up Rule violations.
- **production_scanner.py changes** are pure dead code with a missing model file.
- **`_calibrate_confidence` in score_booster.py is the only fully-wired, citation-backed contribution** worth keeping as-is.
- **Anti-overfit default flip is a docstring change only** — the runtime default was already ON.
- **PR #1017 closed unmerged** — the foundational assumption of this work session is invalid.
