# APR 2026 Rehab Pack Results

Generated: 2026-04-12T16:51:49.622219+00:00

Protocol alignment:
- 70/15/15 time split per symbol (`is` / `oos` / `holdout`).
- Bootstrap Monte Carlo: 5000 resamples per strategy.
- Focused on rehab for weak families and scarcity expansion for sparse winners.

## bear_rsi_exhaustion_short

Thesis: Rehab `rsi_overbought` by only shorting overbought rallies inside confirmed downtrends.

- Trades: 1
- Win rate: 0.0%
- Profit factor: 0.0
- Total PnL: -5.95%
- Sharpe: 0.0
- Max drawdown: 5.95%
- Monte Carlo profitable: 0.0%
- Monte Carlo ruin >=20% DD: 0.0%

| Split | Trades | WR | PF | Total PnL |
|---|---:|---:|---:|---:|
| is | 1 | 0.0% | 0.0 | -5.95% |
| oos | 0 | 0.0% | 0.0 | 0.0% |
| holdout | 0 | 0.0% | 0.0 | 0.0% |

## trend_filtered_macd_pullback

Thesis: Rehab `macd_crossover` by forcing higher-timeframe trend alignment and pullback entry.

- Trades: 67
- Win rate: 40.3%
- Profit factor: 1.295
- Total PnL: 31.45%
- Sharpe: 1.35
- Max drawdown: 30.84%
- Monte Carlo profitable: 76.5%
- Monte Carlo ruin >=20% DD: 83.2%

| Split | Trades | WR | PF | Total PnL |
|---|---:|---:|---:|---:|
| is | 42 | 50.0% | 1.689 | 50.83% |
| oos | 8 | 12.5% | 0.064 | -22.35% |
| holdout | 17 | 29.4% | 1.327 | 2.97% |

## forex_rsi2_plus

Thesis: Scarcity amplifier for `forex_rsi2_mean_reversion` with regime and trend-side filters.

- Trades: 174
- Win rate: 66.7%
- Profit factor: 1.499
- Total PnL: 25.88%
- Sharpe: 2.631
- Max drawdown: 6.82%
- Monte Carlo profitable: 98.6%
- Monte Carlo ruin >=20% DD: 0.1%

| Split | Trades | WR | PF | Total PnL |
|---|---:|---:|---:|---:|
| is | 114 | 69.3% | 1.756 | 24.95% |
| oos | 27 | 63.0% | 1.239 | 1.84% |
| holdout | 33 | 60.6% | 0.919 | -0.9% |

## equity_relative_strength_pullback

Thesis: Scarcity amplifier for sparse equity winners by buying high-RS pullbacks in established trends.

- Trades: 98
- Win rate: 68.4%
- Profit factor: 1.794
- Total PnL: 82.66%
- Sharpe: 3.468
- Max drawdown: 19.26%
- Monte Carlo profitable: 98.4%
- Monte Carlo ruin >=20% DD: 41.9%

| Split | Trades | WR | PF | Total PnL |
|---|---:|---:|---:|---:|
| is | 58 | 65.5% | 1.622 | 44.69% |
| oos | 14 | 71.4% | 2.176 | 16.99% |
| holdout | 26 | 73.1% | 2.175 | 20.98% |
