---
tags: 
aliases: ["Backtest Bond Yield Curve 2026 05 12 0610Z"]
created: 2026-05-14
source: reports/backtest_bond_yield_curve_2026_05_12_0610Z.md
---

# Backtest - BOND Yield Curve Inversion

**Generated:** 2026-05-12 06:11 UTC
**Spread source:** yfinance ^TNX-^IRX (10Y-3M PROXY)

## Per-symbol results

| Symbol | n | WR% | PF | MDD% | Expectancy% | Verdict |
|---|---:|---:|---:|---:|---:|:---|
| TLT | 117 | 46.15 | 1.09 | 18.26 | 0.059 | WARN |
| IEF | 118 | 47.46 | 1.104 | 7.71 | 0.032 | WARN |

## Overall

- **n:** 235
- **WR:** 46.81%
- **PF:** 1.095
- **MDD:** 18.26%
- **Expectancy/trade:** 0.045%
- **Verdict:** WARN  (PASS = PF>=1.5, WARN = 1.0-1.5, FAIL = <1.0)

## Best 5 trades
- 2022-10-07 -> 2022-10-13 SHORT pnl=+2.58% (TP)
- 2023-03-21 -> 2023-04-04 LONG pnl=+2.52% (TP)
- 2022-03-14 -> 2022-03-22 SHORT pnl=+2.25% (TP)
- 2022-09-29 -> 2022-10-07 SHORT pnl=+2.22% (TP)
- 2022-11-10 -> 2022-11-16 LONG pnl=+2.19% (TP)

## Worst 5 trades
- 2025-04-22 -> 2025-04-23 SHORT pnl=-2.05% (SL)
- 2022-05-13 -> 2022-05-19 SHORT pnl=-1.87% (SL)
- 2022-12-16 -> 2022-12-19 LONG pnl=-1.83% (SL)
- 2022-04-21 -> 2022-04-26 SHORT pnl=-1.82% (SL)
- 2023-01-18 -> 2023-01-20 LONG pnl=-1.79% (SL)