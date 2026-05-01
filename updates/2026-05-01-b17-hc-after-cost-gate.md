# B17 — HC Button Audit + After-Cost Shadow Gate

**Date:** 2026-05-01  
**Branch:** `feat/b17-hc-after-cost-gate-2026-05-01`  
**Prereq:** B16 (PR #554 merged ✅) — provides `forward_edge_audit_*.json` artifact  
**Risk:** MEDIUM — shadow flag OFF by default; production HC behavior unchanged

---

## What changed

### Audit finding

The HC button audit (run 2026-05-01) showed the existing HC gate is misaligned with after-cost reality:

- **2 of 30** active picks pass the current HC gate
- **Neither** HC-passing pick comes from the B16 after-cost survivors list
- **0 of 30** active picks come from any of the 11 B16 survivor strategies

The existing HC gate filters on `strat_fwd_wr` + score floors that do not track transaction-cost profitability. A pick can show high forward WR in the gate but belong to a strategy that loses money after realistic spread/fee costs.

### B16 survivor context (2026-05-01 artifact)

7 strategies survive both the after-cost filter AND Wilson 95% lb ≥ 50%:

| Strategy | Class | WR | Wilson lb | After-cost/trade |
|---|---|---|---|---|
| st_fear_greed_contrarian | CRYPTO | 78.0% | 68.9% | +0.562% |
| cftc_cot_commercial_signal | COMMODITY | 68.8% | 51.4% | +1.052% |
| MeanReversionBB | CRYPTO | 70.0% | 52.1% | +1.054% |
| atr_percentile_gate | CRYPTO | 95.5% | 78.2% | +0.121% |
| rs-breakout-scout | EQUITY | 77.8% | 54.8% | +2.481% |
| mega_mutation_macd_rsi_m048 | CRYPTO | 88.2% | 65.7% | +4.342% |
| multi_period_rsi_confluence_eth | CRYPTO | 81.8% | 52.3% | +0.517% |

None of these appear in the current active book — a capacity/emission issue separate from the gate.

---

## Files changed

| File | Change |
|---|---|
| `audit_trail/dashboard_generator.py` | Added `_load_fea_lookup()` + `stamp_after_cost_fields()`. Called at end of `_normalize_pick()` to stamp `after_cost_net_per_trade`, `wilson_lb_wr`, `is_ac_survivor` on every active pick. Artifact staleness guard: >25h → null fields. |
| `tools/dashboard_hc_rules.py` | Added `passes_hc_after_cost()` + `filter_hc_after_cost()`. Shadow gate behind `HC_AFTER_COST_GATE_ENABLED=1` env var. Falls back to `passes_high_conviction_pick()` when OFF or fields are None. |
| `tools/hc_gates_python.py` | Mirror of the above for callers using the direct Python gate module. |
| `audit_dashboard/template.html` | Added `📊 Honest Read` button near HC button. Added `#honest-readout-panel` fixed popup with per-class after-cost breakdown. Added JS: `renderHonestReadout()`, `showHonestReadout()`, `hideHonestReadout()`. |
| `tests/test_hc_after_cost_gate.py` | 18 new tests covering: flag-OFF fallback, flag-ON survivor/failure logic, None-fields fallback, BOND floor, filter function, hc_gates_python parity, stamp_after_cost_fields behavior. All pass. |
| `tests/test_hc_gate_audit.py` | Regression snapshot test for HC pass/fail set + B17 field coverage check + survivor consistency check. |
| `tests/data/hc_gate_snapshot.json` | Initial snapshot: 2 picks pass current HC gate. |
| `reports/feedback/B17-claude-primary-2026-05-01.md` | Primary AI review of B17 action item. |
| `reports/feedback/B17-claude-critical-2026-05-01.md` | Adversarial AI review surfacing blockers and mitigations. |

---

## How to enable the shadow gate

```bash
# Set this in the cron environment to run the after-cost gate in shadow mode:
HC_AFTER_COST_GATE_ENABLED=1 python -m audit_trail.dashboard_generator
```

After 14 days of shadow runs, compare the HC-pass set under old vs new gate. Flip default-on only if the new gate's HC-only book 30-day after-cost net beats the old gate.

---

## What this PR does NOT do

- **Does not change production HC behavior** (flag OFF by default).
- **Does not auto-generate daily honest readout docs** — that's a follow-up action (daily cron to run `forward_edge_audit.py` before `dashboard_generator.py`).
- **Does not block picks** based on after-cost reality — information only until the shadow run validates the gate.

---

## Acceptance criteria status

| Criterion | Status |
|---|---|
| Every active pick carries `after_cost_net_per_trade` + `wilson_lb_wr` + `is_ac_survivor` | ⏳ After next dashboard cron run |
| HC button preserves existing behavior when flag OFF | ✅ Verified by 18 tests |
| HC button uses after-cost gate when `HC_AFTER_COST_GATE_ENABLED=1` | ✅ Implemented + tested |
| `📊 Honest Read` panel renders with per-class breakdown | ✅ Template HTML + JS added |
| Regression snapshot test captures current HC pass/fail set | ✅ Snapshot written (2 passes) |

---

## Wire-Up Rule compliance

`stamp_after_cost_fields()` is called from `_normalize_pick()` in `audit_trail/dashboard_generator.py` — a production path. Not opt-in; fields are emitted to every active pick.

`passes_hc_after_cost()` is opt-in (shadow flag) per the 14-day shadow requirement for MEDIUM-risk gate changes.
