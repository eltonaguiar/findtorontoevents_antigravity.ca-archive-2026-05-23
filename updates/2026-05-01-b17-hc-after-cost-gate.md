# B17 — HC Button Audit + After-Cost Gating (2026-05-01)

**Goal #1 advance:** answers the operator's "would I have made money?" question on the live /audit dashboard.

## What shipped

### 1. Per-pick after-cost fields (informational, no gate change)

Every active + recently-closed pick now carries two new fields stamped by `_enrich_picks_with_after_cost_fields()` in `audit_trail/dashboard_generator.py`:

| Field | Meaning |
|---|---|
| `after_cost_net_per_trade` | `strat_fwd_expectancy` − class-specific round-trip cost (from `tools/data/transaction_costs.json`). None if expectancy unavailable. |
| `wilson_lb_wr` | Wilson 95% lower bound on the strategy's forward Win Rate (0..1 scale). Answers: "even in the pessimistic case, what's the credible WR?" |

Cost assumptions used:
- CRYPTO 0.30% · EQUITY 0.10% · FOREX 0.08% · COMMODITY 0.15% · ETF 0.10% · BOND 0.05%
- Edit `tools/data/transaction_costs.json` to tune.

### 2. HC after-cost shadow gate (default OFF)

`tools/hc_gates_python.py` now exposes:
- `passes_high_conviction_with_after_cost(pick)` — existing HC gate + optional after-cost check
- `filter_high_conviction_with_after_cost(picks)` — batch version

To enable the additional check:
```bash
HC_AFTER_COST_GATE_ENABLED=1
```
When enabled, a pick must ALSO satisfy:
- `after_cost_net_per_trade > 0` (strategy earns after costs)
- `wilson_lb_wr >= 0.45` (WR is statistically credible at 95% confidence)

**Picks with no expectancy/WR data (new strategies) are allowed through — no silent penalty on untested strategies.**

Run a 14-day shadow comparison before flipping the flag:
```bash
# before and after, compare which picks pass:
HC_AFTER_COST_GATE_ENABLED=0 python tools/hc_gates_python.py  # baseline
HC_AFTER_COST_GATE_ENABLED=1 python tools/hc_gates_python.py  # new set
```

### 3. Honest Readout panel on /audit

New panel between "Maximum Conviction Combo" and "What the Badges Mean" shows per-class after-cost net from the recent closed pool (30-day window). Reads `summary.honest_readout` from the dashboard payload.

Example output after rebuild:
```
CRYPTO  n=50 | WR 40.0% | paper -8.96% | cost -15.0%  → -23.96% net  ❌
EQUITY  n=50 | WR 36.7% | paper -21.08% | cost -5.0%  → -26.08% net  ❌
...
```

### 4. HC gate snapshot test

`tests/test_hc_gate_audit.py` records the current HC pass/fail set on first run. Future gate changes that silently flip picks will be caught. Regenerate the snapshot after intentional gate changes:
```bash
REGEN_HC_SNAPSHOT=1 python -m unittest tests.test_hc_gate_audit
```

**Current state (2026-05-01):** 2/28 active picks pass the HC gate. The HC gate is strict — this is expected given the tight forward-WR + trust + score requirements. B17's after-cost layer adds transparency without making it stricter by default.

## Audit finding

The HC gate snapshot reveals the gate is already very selective (2/28 on the current active book). Before enabling `HC_AFTER_COST_GATE_ENABLED=1`, the operator should:
1. Verify the 2 passing picks are genuine after-cost survivors
2. Confirm no known-good picks (st_fear_greed_contrarian, rs-breakout-scout) are being incorrectly excluded

## Files changed

| File | Change |
|---|---|
| `audit_trail/dashboard_generator.py` | `_load_tx_costs()`, `_wilson_lb_wr()`, `_enrich_picks_with_after_cost_fields()`, `_build_honest_readout_summary()` + wiring in `generate()` |
| `tools/hc_gates_python.py` | `import os` + after-cost gate wrapper functions |
| `audit_dashboard/template.html` | Honest Readout panel |
| `tests/test_hc_after_cost_gate.py` | 23 unit tests (all pass) |
| `tests/test_hc_gate_audit.py` | Snapshot regression test |
| `updates/2026-05-01-b17-hc-after-cost-gate.md` | This doc |
| `reports/feedback/B17-FreeBuff-2026-04-30.md` | Multi-AI feedback |
| `reports/feedback/B17-Codebuff-2026-04-30.md` | Multi-AI feedback |

## Next steps (B17-b)

- After 14 days of `HC_AFTER_COST_GATE_ENABLED=1` shadow run, compare HC pass sets and flip default-ON if the new gate's HC-only 30-day after-cost net beats the old gate
- Expose `_WILSON_LB_WR_FLOOR` via `config/hc_gate_params.json` for operator tuning
- Add Playwright snapshot test for the Honest Readout panel render
