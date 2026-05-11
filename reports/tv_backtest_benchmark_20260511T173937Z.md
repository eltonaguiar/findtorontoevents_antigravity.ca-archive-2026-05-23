# TradingView 6-Strategy Benchmark — 2026-05-11T17:39:37.158251+00:00

**Period:** 2y 1d
**Initial capital:** $10000.0
**Robustness gate (Tier-promotion):** ≥0.6

## Per-symbol summary

| Symbol | Class | Buy-hold % | Winner strategy | Winner return % | Sharpe | MDD % | Trades | Robustness | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| BTC-USD | CRYPTO | 34.64 | ema_cross | 14.89 | 2.85 | -22.05 | 6 | 0.25 | FAIL |
| ETH-USD | CRYPTO | -19.81 | ema_cross | 27.83 | 4.31 | -14.18 | 5 | 0.5 | FAIL |
| SPY | EQUITY | 42.11 | ema_cross | 18.7 | 20.06 | -0.0 | 2 | 0.75 | PASS |
| QQQ | EQUITY | 61.16 | rsi | 17.07 | 9.7 | -5.07 | 6 | 0.75 | PASS |
| GLD | COMMODITY | 100.49 | ema_cross | 67.42 | 0.0 | -0.0 | 1 | 1.0 | PASS |
| USO | COMMODITY | 82.49 | supertrend | 20.71 | 2.66 | -27.58 | 9 | 0.59 | FAIL |
| TLT | BOND | -5.26 | rsi | 6.94 | 6.37 | -3.3 | 6 | 0.0 | FAIL |

## Per-class summary

| Class | Symbols | Avg buy-hold % | Best winners | Any-pass-gate |
|---|---|---|---|---|
| CRYPTO | BTC-USD,ETH-USD | 7.42 | ema_cross | NO |
| EQUITY | SPY,QQQ | 51.63 | rsi,ema_cross | YES |
| COMMODITY | GLD,USO | 91.49 | supertrend,ema_cross | YES |
| BOND | TLT | -5.26 | rsi | NO |

## Implication for /audit Tier-promotion

Per `reports/tradingview_backtest_benchmark_2026-05-11.md` Option B: a /audit Tier-2-cumulative system promoting to Tier-1 must have an analog walk-forward robustness_score ≥0.6. This benchmark establishes the BASELINE — if even the best TA strategy (ema_cross) fails the gate, our composite systems claiming PF 6+ either have genuine multi-strategy edge OR are regime-lucky.

Source backtester: `tradingview-mcp/src/tradingview_mcp/core/services/backtest_service.py` (atilaahmettaner v0.7.0).