# Edge Identified — 2026-04-12

Style reference: AQR memo with a Dalio-style “what is true?” filter.

## Base Read

Recent closed-pick data still says the edge is not evenly distributed:

| Asset Class | n | WR | PF | Avg PnL |
|---|---:|---:|---:|---:|
| CRYPTO | 2070 | 49.3% | 1.80 | +0.503% |
| FOREX | 570 | 44.4% | 2.04 | +0.378% |
| EQUITY | 601 | 38.0% | 0.70 | -0.683% |
| COMMODITY | 215 | 45.0% | 1.08 | +0.030% |
| ETF | 19 | 36.8% | 0.28 | -0.793% |
| FUTURES | 17 | 5.9% | 0.06 | -0.085% |

## Working Thesis

- The live edge is strongest where the system is either:
  - genuinely contrarian (`fear/greed`, crowd exhaustion, selective mean reversion), or
  - selective enough to avoid noisy broad-market deployment.
- Crypto works because there are enough dislocations and enough sample size.
- Forex works because the strategies are narrower and cleaner.
- Equity only works when you force selectivity. The broad equity book is still overtrading weak setups.
- Futures are still structurally untrustworthy in this stack.

## Practical Read

### Where the edge is real

- `CRYPTO`: keep building around selective regime-aware contrarian and filtered momentum.
- `FOREX`: expand mean-reversion variants before adding more generic momentum.
- `EQUITY`: only deploy narrow pullback / relative-strength variants with symbol caps.

### Where the edge is fake or overstated

- Broad `MACD`-style crossover rehab still decays badly OOS.
- Raw overbought-short rehab is too sparse to matter.
- Anything in `FUTURES` is unfit for promotion until the pricing layer is trustworthy.

## Decision Rule

- Expand forex scarcity first.
- Promote only selective equity pullback strategies with concentration controls.
- Treat crypto momentum rehab as guilty until proven by OOS and holdout.
