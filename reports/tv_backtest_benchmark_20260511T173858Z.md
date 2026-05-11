# TradingView 6-Strategy Benchmark — 2026-05-11T17:38:58.328131+00:00

**Period:** 2y 1d
**Initial capital:** $10000.0
**Robustness gate (Tier-promotion):** ≥0.6

## Per-symbol summary

| Symbol | Class | Buy-hold % | Winner strategy | Winner return % | Sharpe | MDD % | Trades | Robustness | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| BTC-USD | CRYPTO | 34.57 | ema_cross | 14.89 | 2.85 | -22.05 | 6 | 0.25 | FAIL |
| SPY | EQUITY | 42.13 | ema_cross | 18.7 | 20.06 | -0.0 | 2 | 0.75 | PASS |
| GLD | COMMODITY | 100.53 | ema_cross | 67.42 | 0.0 | -0.0 | 1 | 1.0 | PASS |

## Per-class summary

| Class | Symbols | Avg buy-hold % | Best winners | Any-pass-gate |
|---|---|---|---|---|
| CRYPTO | BTC-USD | 34.57 | ema_cross | NO |
| EQUITY | SPY | 42.13 | ema_cross | YES |
| COMMODITY | GLD | 100.53 | ema_cross | YES |

## Implication for /audit Tier-promotion

Per `reports/tradingview_backtest_benchmark_2026-05-11.md` Option B: a /audit Tier-2-cumulative system promoting to Tier-1 must have an analog walk-forward robustness_score ≥0.6. This benchmark establishes the BASELINE — if even the best TA strategy (ema_cross) fails the gate, our composite systems claiming PF 6+ either have genuine multi-strategy edge OR are regime-lucky.

Source backtester: `tradingview-mcp/src/tradingview_mcp/core/services/backtest_service.py` (atilaahmettaner v0.7.0).