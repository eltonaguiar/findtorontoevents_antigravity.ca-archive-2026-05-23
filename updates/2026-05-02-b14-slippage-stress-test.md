# B14 — Liquidity / Slippage Stress Test

**Date:** 2026-05-02  
**Branch:** `feat/b14-slippage-stress-test-2026-05-02`  
**Risk:** LOW (offline analysis tool, no production caller)

## What shipped

New tool `tools/slippage_stress_test.py` answering: **"Would these strategies
still be profitable if slippage doubled during a vol spike?"**

For every (strategy, asset_class) pocket with n ≥ min_n closed picks:

| Scenario | Cost applied per trade |
|---|---|
| **BASE** | Round-trip cost_pct from `transaction_costs.json` |
| **STRESS** | cost_pct × `--stress-multiplier` (default 2.0) |

Classifies each pocket as:
- **Stress survivor** — positive sum PnL even at 2× cost
- **Stress victim** — passes base cost, wiped out by stress
- **DANGER** banner when zero stress survivors exist

## Sample output (min-n=50, live data 2026-05-02)

```
9 pockets with n ≥ 50
Base survivors: 3 | Stress survivors: 1 | Stress victims: 2

Stress survivors: st_fear_greed_contrarian@CRYPTO (+138% after 2× cost)
Stress victims:   luxalgo_confluence@CRYPTO, strong consensus@CRYPTO
```

Consistent with B16's finding: only CRYPTO `st_fear_greed_contrarian` survives
both after-cost AND stress tests at current sample sizes.

## Files changed

| File | Change |
|---|---|
| `tools/slippage_stress_test.py` | New tool |
| `tests/test_slippage_stress_test.py` | 28 tests — all pass |
| `reports/feedback/B14-self-review-codebuff-proxy-2026-05-02.md` | Multi-AI review #1 |
| `reports/feedback/B14-self-review-deepseek-proxy-2026-05-02.md` | Multi-AI review #2 |
| `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` | Queue status updated |

## Wire-Up Rule compliance

**OPT-IN SIDECAR** — offline read-only tool.

Wiring plan: `tools/forward_edge_audit.py` (function `run_audit()`) will call
`run_stress_test()` as a sub-step to add a `stress_results` section alongside
the existing after-cost audit output. Target follow-up PR: `feat/b14-b16-integration`.

## Usage

```bash
# Default: all classes, n≥10, 2× stress, print to stdout
python tools/slippage_stress_test.py

# Save report + JSON artifact
python tools/slippage_stress_test.py --save

# 3× stress, n≥20
python tools/slippage_stress_test.py --stress-multiplier 3.0 --min-n 20

# CRYPTO only
python tools/slippage_stress_test.py --asset-class CRYPTO
```

## Prerequisites

- `tools/data/transaction_costs.json` (already on main from B16)
- `audit_dashboard/data/dashboard_data.json` (primary data source)

## Next steps

- Wire into `forward_edge_audit.py` as a sub-step (follow-up PR)
- Add to the daily cron that runs forward_edge_audit (same workflow step)
