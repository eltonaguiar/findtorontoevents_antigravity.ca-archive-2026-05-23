# B14 — Liquidity / Slippage Stress Test (2026-05-01)

## What shipped

`tools/slippage_stress_test.py` — an offline analysis tool that reads
closed picks from `audit_dashboard/data/dashboard_data.json`, applies
realistic transaction costs, and stress-tests with a 2× volume-spike
scenario to answer: **"would these CRYPTO sidecars survive a bad-liquidity day?"**

## Why this matters

From `reports/REMAINING_ACTION_ITEMS_2026_04_30.md §B14`:

> Currently zero slippage realism in the backtest. Vol-target Kelly sidecar
> (PR #525/#527) not yet shadow-started. Liquidity / slippage stress test
> needed before any live flip.

The tool implements the concrete recommendations from §6.5 / §6.8: CRYPTO
paper PnL of −8.96% over recent 50 picks flips to **−23.96% after 30bp**
costs — and worse still under 2× stress. This quantifies exactly how much
edge is needed before a live-capital flip.

## Usage

```bash
# CRYPTO stress report (default)
python tools/slippage_stress_test.py

# EQUITY stress report
python tools/slippage_stress_test.py --asset-class EQUITY

# Raw JSON for programmatic consumption
python tools/slippage_stress_test.py --json

# Custom output directory
python tools/slippage_stress_test.py --output-dir reports/
```

Output lands at `reports/slippage_stress_<class>_<date>.md`.

## Files

| File | Description |
|---|---|
| `tools/slippage_stress_test.py` | Main analysis tool |
| `tools/data/transaction_costs.json` | Per-class round-trip bps config |
| `tests/test_slippage_stress_test.py` | Unit tests (8 test classes, 18 cases) |

## Wire-Up Rule compliance

This is an **opt-in sidecar** (offline tool, no production caller).

Wiring plan:
- **B17** (HC button audit + after-cost gating) consumes
  `tools/data/transaction_costs.json` when computing `after_cost_net_per_trade`
  per pick. PR target: `audit_trail/dashboard_generator.py` →
  `_enrich_pick()` function.
- **B16** (forward-only edge audit) will call `slippage_stress_test.run_stress_test()`
  as a sub-step to emit the after-cost view per strategy.

## Acceptance criteria (met)

- [x] Tool reads closed picks from `dashboard_data.json`.
- [x] Applies class-specific bps from `transaction_costs.json`.
- [x] Stress scenario = 2× base cost (matches §B14 spec).
- [x] Outputs per-strategy: paper WR/PF/ΣPnL → base-cost → stress.
- [x] Flags strategies that flip negative under stress.
- [x] `transaction_costs.json` is tunable without code changes.
- [x] 18 unit tests covering cost math, aggregation, report format.
