# Liquidity / Slippage Stress Test (B14) — 2026-05-01

**PR:** feat/slippage-stress-test-2026-04-30  
**Item:** B14 from `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`

## What shipped

New offline analysis tool `tools/slippage_stress_test.py` that runs three
scenarios (normal ADV, 2× volume spike, 5× volume spike) on closed picks
from any asset class and computes after-cost net PnL under each.

### Scenarios

| Scenario | ADV | Use case |
|---|---|---|
| normal | Assumed default | Baseline cost reality |
| spike_2x | ADV ÷ 2 | Moderate liquidity stress |
| spike_5x | ADV ÷ 5 | Extreme illiquidity (crisis) |

### Sample run on CRYPTO (n=1,626 closed picks, $500 order)

```
Scenario     WR%   Σ Net PnL%   Avg Net PnL%
Normal      36.6    -30418.42       -18.71
2× Spike    36.6    -30431.92       -18.72
5× Spike    36.6    -30458.58       -18.73
Picks flipping under 2× spike: 0/1,626 (0.0%)
```

**Key finding:** At $500 order size, slippage is NOT the dominant cost
driver for CRYPTO. The strategy alpha deficit (36.6% WR vs 50% needed) is
the real issue — confirmed by B16 forward-edge audit.

## Files changed

| File | Change |
|---|---|
| `tools/slippage_stress_test.py` | New offline stress test tool |
| `tests/test_slippage_stress_test.py` | 13 unit tests — all PASS |
| `reports/slippage_stress_CRYPTO_2026-05-01.json` | Sample run artifact |

## Wire-Up Rule compliance

Offline analysis tool — no production gate changes. Pure analytics.

## Usage

```bash
python tools/slippage_stress_test.py --asset-class CRYPTO --order-size 500
python tools/slippage_stress_test.py --asset-class EQUITY --order-size 2000
python tools/slippage_stress_test.py --asset-class CRYPTO --order-size 50000  # institutional
```

## Acceptance criteria met

- [x] Simulates normal + 2× + 5× volume-spike scenarios
- [x] Computes after-cost net PnL per pick and aggregate
- [x] Identifies picks that flip to loss under spike
- [x] 13 pytest tests passing
- [x] Sample run saved to `reports/`
