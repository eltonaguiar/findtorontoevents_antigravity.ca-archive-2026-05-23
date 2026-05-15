# `tests/test_quality_gates.py` Bisect — Verification & Analysis

**Date:** 2026-05-15
**Author:** Copilot Task Agent (review of bisect-agent handoff)
**Branch:** `copilot/analyze-test-failures`
**Scope:** Verify the bisect report and recommend the safest remediation.

---

## TL;DR

The bisect agent **correctly identified the test-fail progression** (11 → 14 → 16) and **correctly named the time window** in which the regression appeared (the Hermes Agent burst on 2026-05-14, ~17:00 → 23:08 EDT). But the agent **misattributed the mechanism** to commit `c2c072c0123`. That commit does *not* add `_passes_drift_auto_pause_gate`; it tunes admission floors and flips the VIX gate default. The drift gate was already in the tree two commits earlier (`ed6b3f6b`, 18:03 EDT — "feat(P0): concept-drift auto-pause gate").

The "drift gate short-circuits `passes_smart_gate` before score checks" framing is also incomplete. Most of the 16 current failures fail inside **`passes_active_gate`** (called *before* the smart-gate body even starts), and the gates that actually flip the assertions are a **mix**: UTC death-zone, transaction-cost, VIX regime, and only some drift-pause. Recommendation **C** (reorder smart gate to score-check before drift gate) therefore would not fix most failing tests.

**Recommended path: hybrid B + targeted reorder**, not pure A/B/C. Details below.

---

## 1. Bisect timeline — verification

The handoff claimed:

| Date / SHA | Author | Claim | Verified? |
|---|---|---|---|
| 2026-05-13 21:50 `9d26f13280d` → 11 fails | Hermes Agent | baseline | Date is wrong (actual `2026-05-14 17:00:43 -0400`, `feat(scoring): per-asset-class prediction optimizations`). Fail count plausible but not re-bisected here. |
| 2026-05-14 19:37 `c2c072c0123` → 14 fails | Hermes Agent | "JUMP — drift gate added" | **Date correct, mechanism wrong.** This commit's diff is `alpha_engine/config.py` (score floors), `alpha_engine/per_source_volume_cap.py` (quan_engine cap 12→5%), `audit_trail/vix_regime_gate.py` (default OFF→ON), and two `tests/test_*.py` files. **Zero changes to `_passes_drift_auto_pause_gate` or `passes_smart_gate`** in this commit's diff. |
| 2026-05-14 23:08 `392e4ed2270` → 16 fails | Hermes Agent | current HEAD | Date correct. Current `tests/test_quality_gates.py` confirms **16 failed, 39 passed** on local run (`python3 -m pytest tests/test_quality_gates.py --tb=no -q`). |

### The drift gate's *actual* provenance

```
$ git log --oneline --pretty=format:"%h %ai %s" -S "_passes_drift_auto_pause_gate" -- audit_trail/quality_gates.py
60c83c0a 2026-05-14 22:09:05 -0400 feat: drift auto-pause gate ... (#1021)
```

```
$ git show ed6b3f6b:audit_trail/quality_gates.py | grep -n "_passes_drift_auto_pause_gate"
1001:def _passes_drift_auto_pause_gate(pick: Dict[str, Any]) -> Optional[str]:
4805:    _drift_reason = _passes_drift_auto_pause_gate(pick)
5772:    _smart_drift_reason = _passes_drift_auto_pause_gate(pick)
```

`ed6b3f6b` (2026-05-14 18:03 EDT, Hermes Agent, "feat(P0): concept-drift auto-pause gate + regime alignment fix + goldmine score correction") **already** defines `_passes_drift_auto_pause_gate` and wires it into both `passes_active_gate` *and* `passes_smart_gate`. The later PR #1021 squash (`60c83c0a`, 22:09 EDT, by `eltonaguiar`) is a parallel/duplicate landing of the same feature with additional tests and a stale-payload threshold tweak; from `git log -S`'s perspective it looks like a fresh introduction because it's the first commit in `main`'s first-parent ancestry whose diff inserts the literal string (Hermes's earlier work came in via a sideline merge).

### Why c2c072c0123 still produces a +3 fail jump

The jump is real but is not caused by drift gate logic. Plausible mechanisms in that commit:

1. `EQUITY 60→40`, `ETF 50→35`, `COMMODITY 55→45`, `FOREX 70→60` score-floor changes in `alpha_engine/config.py`. Any test that hard-codes a floor expectation breaks.
2. `vix_regime_gate.py` default `OFF→ON`. Any test that constructs a pick without mocking VIX state hits a new active-gate veto.
3. `per_source_volume_cap.py` quan_engine cap 12%→5%. Per-source caps affect any test using `quan_engine` as the source.

Empirical evidence from running the suite confirms the failure mix: of the 16 current failures, the reject reasons surfaced via `_hf_quality_gate_reason` and the call sites are:

| Reject reason / failing call | Count (approx) | Gate location |
|---|---|---|
| `ns_c_crypto_utc_death_zone_hr6` | ~6 | `passes_active_gate` (UTC death-zone) |
| `transaction_cost_gate` | ~1 | `passes_smart_gate` (bfba535c, 19:30) |
| `passes_active_gate` returns False with no `_hf_quality_gate_reason` populated | ~7 | upstream of smart gate entirely |
| `passes_smart_gate` False / strict-fallback / floor mismatch | ~2 | smart gate body |

That distribution **rules out** "drift gate alone short-circuits before downstream score checks" as the root cause. Multiple newly-active gates are catching test fixtures that pre-dated them.

---

## 2. The Hermes Agent burst — full commit inventory (17:00 → 23:08 EDT, 2026-05-14)

Reading `git log 9d26f13280d..392e4ed2270 --oneline` and filtering to non-`[skip ci]` Hermes commits, the changes to `audit_trail/quality_gates.py` came from:

| Commit | Time | What it added/changed in quality_gates.py |
|---|---|---|
| `ed6b3f6b` | 18:03 | `_passes_drift_auto_pause_gate` + `_get_concept_drift_ratio`; wired into active **and** smart gates |
| `665b24a6` | 18:55 | VIX gate + drift pause CI wiring; COT 7→21 contracts; yield-curve slope strategy |
| `8205fcf6` | 19:10 | source-score staleness audit + open-bloat functions |
| `9fc58313` | 19:22 | open-bloat call pass active-only; wire source-staleness audit |
| `bfba535c` | 19:30 | **PCG-5 portfolio gates** wired into `passes_smart_gate` (shadow mode, `PCG5_ENFORCE=0` default) — but also introduces **`transaction_cost_gate`** in the smart-gate body |
| `7b07a74a` | 19:31 | wire `energy_eia_inventory_proxy` into COMMODITY |
| `2007a071` | 19:34 | wire `four_tier_circuit_check` + enable TRIPLE_BARRIER |
| `c2c072c0` | 19:37 | quan_engine cap; VIX gate default ON; admission floor tuning |
| `4c68f66f` | 19:38 | dashboard payload flag (no gate change) |
| `a54c2eed` | 20:?? | bulk uncommitted snapshot |
| `01abe82d` | 22:12 | COMMODITY per-class source boost + trust bypass + datetime bug |
| `4ad4d21f` | 22:?? | grade-D exemption extension |
| `60c83c0a` | 22:09 | **PR #1021 squash** — duplicate landing of drift gate + crypto-short test fixes; this is also the merge that brought non-Hermes branch changes into main |
| `392e4ed2` | 23:08 | FOREX source penalties from three-axis mutation autopsy |

**Net effect on `passes_smart_gate`'s gate ladder**, in execution order (current `audit_trail/quality_gates.py:5912`-onward):

1. `passes_active_gate(pick)` ← failures here account for ~13/16
2. `_anti_overfit_reject` (opt-in)
3. `_crypto_short_gate_block_reason`
4. **`_passes_drift_auto_pause_gate` ← inserted by ed6b3f6b / mirrored by 60c83c0a**
5. JPY-cross BUY surgical kill
6. ETF / COMMODITY surgical blacklists
7. PCG-5 portfolio gates (shadow)
8. **transaction-cost gate** (inserted by bfba535c)
9. HF threshold A
10. Anti-overfit (strict)
11. score / R:R / forward-WR floors

Test contracts written before this burst assumed something close to the pre-burst ladder (essentially: active gate → score floor checks). Many of them never receive a chance to assert score behavior because an earlier new gate short-circuits.

---

## 3. Failing tests — pattern analysis

From the actual run output, the 16 failures cluster into 4 patterns:

| Pattern | Tests | Likely fix surface |
|---|---|---|
| **A. `passes_active_gate` returns False** for fixtures that previously passed it | 7 tests (e.g. `test_audited_pm_consensus_can_pass_score_floor_with_strong_history`, `test_smart_gate_uses_concentration_adjusted_score_floor`, `test_hf_threshold_a_blocks_smart_gate_when_fwd_lags_bt`, `test_smart_gate_blocks_highly_concentrated_non_verified_strategy`, `test_b19_carve_out_enabled_passes_active_gate`, ...) | The new gates added inside `passes_active_gate` (UTC death-zone, VIX gate default ON, source-staleness, drift gate) need either env-disable in test setup *or* fixture updates. **Not** addressable by reordering `passes_smart_gate`. |
| **B. `transaction_cost_gate` rejects FOREX fixtures** (e.g. `test_b19_carve_out_bypasses_smart_score_rr_and_forex_fwdwr_floors`) | 1 | Either mock `audit_trail.transaction_cost_model.apply_costs_to_pick` or set fixture spread/cost fields. |
| **C. `passes_smart_gate` returns False on FOREX/CRYPTO** before strategy-score override gets a chance | 5 (e.g. `test_smart_gate_forex_uses_forward_wr_alias_fields`, `test_smart_gate_strict_off_preserves_baseline_behavior`, `test_smart_gate_strict_on_falls_back_safely_when_helper_raises`, `test_b19_carve_out_enabled_passes_smart_gate`) | This is where the drift-gate / PCG-5 / transaction-cost ladder lives. Reordering helps *some* of these. |
| **D. Strategy-score override side-effect assertion** (`test_smart_gate_uses_strategy_score_overrides_for_proven_non_crypto`) | 1 | Test asserts `get_effective_min_score` was called; an early gate now returns False before that call. Reorder fix legitimately applies. |
| **E. `b19_carve_out` path drift** | 2 | Carve-out exit needs to skip the new gates too — surgical patch in carve-out branch. |

**Distribution implies:**
- Path **A (revert c2c072c0)** would only address ~3 of the 16 failures (the score-floor-tuned tests). Drift gate, PCG-5, transaction cost, UTC death-zone all survive in `ed6b3f6b`, `bfba535c`, etc. Most fails persist.
- Path **B (mock drift state)** would address fails that specifically trip the drift gate. Audit shows that's only ~2-3 tests; the rest fail upstream. **Insufficient alone**, but the right *technique* for the drift slice — and the right technique for the other new gates too (env vars `DRIFT_AUTO_PAUSE_DISABLED=1`, `VIX_REGIME_GATE_ENABLED=0`, `PCG5_ENFORCE=0` already default-off, `TRANSACTION_COST_GATE_DISABLED`, `UTC_DEATH_ZONE_DISABLED` if exposed).
- Path **C (reorder smart gate to score-check first)** would address pattern D (1 test) and parts of pattern C (~3 tests). Most failures are in `passes_active_gate`, which path C does not touch. **Incomplete + risky** (preserving test contracts by moving defense-in-depth checks after scoring is a *semantic* change to the gate — drift-paused classes could still pass smart if score is high enough, which negates the gate's purpose).

---

## 4. Recommendation — hybrid, not A/B/C

### Step 1 — Reject path A (revert)

Reverting `c2c072c0123` would discard 1.5h of verified Hermes work (quan_engine drag cap, VIX gate default ON validated by 11y backtest PF 3.91, swarm-consensus admission floors). It also wouldn't undo the ed6b3f6b drift gate or bfba535c transaction-cost gate, which together account for more of the failures than c2c072c0123 does. Cost-benefit is negative.

### Step 2 — Apply path B style mocking, but to the whole new-gate cluster, not just drift

In `tests/test_quality_gates.py` (or a `conftest.py` autouse fixture), set:

```
DRIFT_AUTO_PAUSE_DISABLED=1
VIX_REGIME_GATE_ENABLED=0          # restore pre-c2c072c0 default
PCG5_ENFORCE=0                     # already default
JPY_CROSS_BUY_KILL_DISABLED=1      # if any FOREX fixture trips it
UTC_DEATH_ZONE_DISABLED=1          # if env-var exists; else patch attribute
TRANSACTION_COST_GATE_DISABLED=1   # if env-var exists; else mock import
```

…for tests that pre-date these gates and assert score/floor behavior. Tests that *do* want to validate the new gates (`test_drift_auto_pause_gate.py`, `test_vix_regime_gate.py`, etc.) stay isolated and keep the new defaults.

This is the same pattern Hermes used in `tests/test_classify_pick_quality_v2.py::test_active_when_crypto_short` per `60c83c0a`'s commit message ("pin CRYPTO_SHORT_REGIME_GATE_ENABLED=0 in test_active_when_crypto_short so it isolates the LONG-only SMART exclusion from the regime gate"). The pattern is already endorsed by the codebase.

### Step 3 — Surgical fixture refresh for score-floor tests

Three tests fail purely because score floors changed (60→40 EQUITY, etc.). Update the fixtures to use the new floors or, better, pin the floor via `alpha_engine.config.SCORE_FLOOR_BY_CLASS["EQUITY"] = 60` monkeypatch so the test's intent (`assert score above floor`) survives future floor tuning.

### Step 4 — Do *not* apply path C (reorder)

The gate ladder is deliberately ordered for **defense-in-depth**. Drift pause appearing before score floor is a *feature*: a class with KS_D > 2×critical should fail Smart admission regardless of how high the individual pick scores. Moving the drift check after the score floor would let a high-scoring CRYPTO pick pass during a documented regime break — which is precisely the failure mode `ed6b3f6b` was designed to prevent (see commit body: "Current live ratio: 6.61x (SEVERE) — gate now active"). Test contracts should adapt to the production behavior, not the other way around.

### Step 5 — Document the burst's gate-ladder change in `TESTING_PROTOCOL.MD`

`AGENTS.md` already requires test-only mocking for default-flipped env vars (see Hermes pattern). Add a single section to `TESTING_PROTOCOL.MD` listing the env vars a new fixture must disable when it predates 2026-05-14, so future agents don't re-debug this from scratch.

---

## 5. Acceptance criteria for the fix PR

- `python3 -m pytest tests/test_quality_gates.py -q` → **0 failed**.
- `python3 -m pytest tests/test_drift_auto_pause_gate.py tests/test_vix_regime_gate.py tests/test_crypto_short_regime_gate.py tests/test_classify_pick_quality_v2.py -q` → **all pass** (new-gate tests still validate the new behavior).
- Production gate ladder in `passes_smart_gate` is **unchanged** (no reorder).
- `alpha_engine/config.py` SCORE_FLOOR constants are **unchanged** (Hermes tuning preserved).
- `audit_trail/vix_regime_gate.py` default is **still ON** (Hermes default-flip preserved).

---

## 6. Open questions for the next agent / human reviewer

1. Does an env var exist to disable the UTC death-zone gate? `grep "UTC_DEATH_ZONE" audit_trail/` will answer. If not, the cleanest fix is to add one (kill-switch in line with the codebase's pattern), defaulting to enabled but allowing test override.
2. Is the `transaction_cost_model` import path stable enough to mock in tests, or should the gate itself read a `TRANSACTION_COST_GATE_DISABLED` env var? The latter is more robust for future test maintenance.
3. The PR #1021 (`60c83c0a`) appears to be a parallel/duplicate landing of the drift gate already in `ed6b3f6b`. Worth a follow-up to confirm there are no two `_passes_drift_auto_pause_gate` definitions or two wire-in sites (a quick `grep -c "_smart_drift_reason"` in the current HEAD shows 1, so the duplication was reconciled at merge — good).
4. The bisect agent's date for `9d26f13280d` was off by ~20 hours (claimed 2026-05-13 21:50, actual 2026-05-14 17:00). Worth checking whether other bisect tooling has a timezone bug — the rest of the analysis is otherwise consistent with the repo.

---

## 7. Artifacts / sources

- Verified commit metadata: `git show <SHA> -1 --format="%H %ai %an %s"` for each SHA cited.
- Verified file presence: `git show <SHA>:audit_trail/quality_gates.py | grep _passes_drift_auto_pause_gate`.
- Live failure list: `python3 -m pytest tests/test_quality_gates.py --tb=no -q` (16 failed, 39 passed, 2026-05-15 ~06:48 UTC, this branch).
- Relevant prior reports:
  - `reports/concept_drift_investigation_20260514.md`
  - `reports/expanded_enhancement_plan_2026-05-14.md` (section 8b documents the drift-gate decision)
  - `swarm_runs/second-opinion-20260514T233053Z/` (3-engine consensus on the D > 2×critical threshold)
