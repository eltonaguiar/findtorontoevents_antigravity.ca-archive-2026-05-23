# TradingView 6-Strategy Benchmark vs /audit Tier-2 Systems — 2026-05-11

**Source:** `tradingview-mcp/src/tradingview_mcp/core/services/backtest_service.py` (atilaahmettaner/tradingview-mcp v0.7.0, in-repo). Pure-Python backtester, Yahoo Finance OHLCV, 6 canonical strategies, 2y daily.
**Goal:** baseline benchmark for "what a smart-TA strategy yields" vs claimed /audit Tier-2 metrics.

## Baseline — buy-hold vs best TA strategy across 3 classes

| Symbol | Class | 2y buy-hold | Best TA strategy | Best return | Sharpe | MDD |
|---|---|---|---|---|---|---|
| BTC-USD | CRYPTO | **+33.84%** | ema_cross | +14.89% | 2.85 | -22.05% |
| SPY | EQUITY | **+41.96%** | ema_cross | +18.70% | 20.06 | -0.00% |
| GLD | COMMODITY | **+100.31%** | ema_cross | +67.42% | 0.00 (calc artifact) | -0.00% |

**Key finding: every TA strategy underperforms buy-hold across all 3 classes.** The "best" technical strategy (EMA cross) captures 32-67% of buy-hold return, never the full move.

## BTC-USD full 2y ranking

| Rank | Strategy | Return | Sharpe | PF | WR | MDD | Trades |
|---|---|---|---|---|---|---|---|
| 1 | ema_cross | +14.89% | 2.85 | 1.69 | 33.3% | -22.05% | 6 |
| 2 | macd | +6.88% | 1.03 | 1.21 | 33.3% | -30.19% | 27 |
| 3 | bollinger | +3.62% | 1.11 | 1.21 | 69.2% | -20.29% | 13 |
| 4 | donchian | 0.00% | 0.00 | 0.00 | 0% | 0% | 0 |
| 5 | rsi | -0.32% | 0.62 | 1.11 | 77.8% | -28.69% | 9 |
| 6 | supertrend | -34.30% | -2.44 | 0.64 | 25.0% | -42.39% | 12 |

⚠ **None of the 6 strategies meet `docs/PERFORMANCE_CHARTER.md` Tier 2 (PF≥1.5 / WR≥50 / MDD≤20 / n≥100).** Most fail on n alone.

## Walk-forward verdict for the "winner" (ema_cross BTC-USD)

```
n_splits: 4 (train_ratio 0.7)
avg_train_return: -4.89%
avg_test_return: 0%
robustness_score: 0.25
verdict: WEAK — significant out-of-sample degradation, likely overfitted
```

**Even the best in-sample TA strategy fails walk-forward on BTC.** This is the floor for "what a basic TA approach delivers."

## Cross-reference to /audit 6 Tier-2 verified systems

Source: `audit_dashboard/data/dashboard_data.json::systems`

| System | (class \| n \| timeframe) | WR | PF | MDD | vs TradingView best |
|---|---|---|---|---|---|
| claude_gainer_st | (CRYPTO \| 3,472 \| cumul) | 78.5% | 6.12 | 13.98% | **3.6× PF**, 2.4× WR, large n |
| aggregated_picks | (CRYPTO \| 441 \| cumul) | 77.3% | 6.42 | 14.43% | **3.8× PF** |
| copy_trader_intel | (COMMODITY+CRYPTO \| 739 \| cumul) | 50.0% | 1.84 | **2.23%** | 1.1× PF, MDD 10× tighter |
| multi_asset_cot | (COMMODITY \| 130 \| cumul) | 86.9% | **19.19** | 17.83% | **11.4× PF** ← extreme outlier |
| signal_validation | (CRYPTO+FOREX \| 502 \| cumul) | 55.7% | 2.22 | 13.14% | 1.3× PF |
| ml_crypto_pred_v12 | (CRYPTO \| 123 \| cumul) | 55.6% | 2.53 | 11.0% | 1.5× PF (STALE 2.5mo) |

## Interpretation — 3 hypotheses for why our claims > TradingView baseline

| H | Hypothesis | Evidence | Test |
|---|---|---|---|
| **H1** | Real composite edge (multi-strategy + multi-symbol smart selection) | aggregated_picks is literally an aggregator across systems; claude_gainer_st picks across many CRYPTO symbols | Walk-forward by_class shows positive decay for ETF/EQUITY; CRYPTO -1.1pp marginal |
| **H2** | Regime-lucky bull window | claude_gainer_st last_signal 2026-05-09; current VIX_NORMAL + BTC.D RISING_STRONG = risk-on regime; system likely calibrated on bull data | Run forward-only OOS test on multi-regime windows (need historical regime data) |
| **H3** | Backtest overfitting / data leakage | multi_asset_cot PF 19.19 on n=130 is statistically suspicious — PF >5 in finance is rare | DB integrity check (need DB_STOCKS_PASSWORD); recompute PF from raw at_raw_picks |

## Recommended next backtests (using this tool)

Cheap, additive, no production risk:

```python
from tradingview_mcp.core.services.backtest_service import compare_strategies, walk_forward_backtest

# Per-class benchmark grid
for sym, cls in [('BTC-USD','CRYPTO'), ('ETH-USD','CRYPTO'), ('SPY','EQUITY'),
                  ('QQQ','EQUITY'), ('GLD','COMMODITY'), ('USO','COMMODITY'),
                  ('TLT','BOND')]:
    r = compare_strategies(symbol=sym, period='2y', interval='1d', initial_capital=10000)
    # Compare to our system PF/WR/MDD per class

# Walk-forward each "best" strategy per symbol — overfit detection
for sym, strat in [('BTC-USD','ema_cross'), ('SPY','ema_cross'), ...]:
    wf = walk_forward_backtest(symbol=sym, strategy=strat, period='2y',
                                interval='1d', n_splits=4)
    # robustness_score < 0.5 = overfit warning
```

## Adoption recommendation for /audit

### Option A — Integrate `tradingview-mcp.backtest_service` as benchmark layer (LOW risk, HIGH value)

Add to `audit_trail/dashboard_generator.py`:
- Run `compare_strategies` for top 2 symbols per asset class (5 classes × 2 = 10 backtest runs, ~30s)
- Surface the BEST TA strategy + 2y return on the dashboard as a "TA baseline"
- Per-system metric becomes "beats TA baseline by X%" — Tier promotion criterion

### Option B — Use `walk_forward_backtest` as overfit gate (LOW risk, HIGH value)

For each promotion candidate (any system claiming PF ≥ 1.5):
1. Identify top 3 symbols by trade count
2. Run walk_forward_backtest on each (n_splits=4)
3. Average robustness_score
4. Promotion gate: robustness_score ≥ 0.6 (vs ema_cross BTC's 0.25)

This directly addresses xai swarm concern "is this real edge or regime artifact?"

### Option C — Strategy composition advisor (MEDIUM risk)

Use 6-strategy framework as base + add /audit picks as mutation layer:
- Run our claude_gainer_st strategy ALONGSIDE TradingView ema_cross on same OHLCV
- Compare signals — agreement = high conviction, disagreement = mutation candidate

## Next concrete autonomous action

(Cheap, additive, no production gate changes:)

1. Build `tools/run_tv_backtest_benchmark.py` — runs the 10-run grid + saves to `reports/tv_backtest_benchmark_<UTC>.json`. Read-only data.
2. Wire output into `audit_dashboard/template.html` as a new panel comparing each Tier-2 system vs TA baseline + buy-hold.
3. Run per-system walk_forward and surface robustness_score on dashboard.

Standing by for greenlight. None of A/B/C require touching `BLOCKED_ASSET_STRATEGY_PAIRS` or `passes_active_gate` — pure additive analytics.

## Verifiable claims log

All numbers reproducible:

```bash
cd /e/findtorontoevents_antigravity.ca
python -c "
import sys
sys.path.insert(0, 'tradingview-mcp/src')
from tradingview_mcp.core.services.backtest_service import compare_strategies, walk_forward_backtest
import json
r = compare_strategies(symbol='BTC-USD', period='2y', interval='1d', initial_capital=10000)
print(json.dumps(r, indent=2))
"
```

Source file: `tradingview-mcp/src/tradingview_mcp/core/services/backtest_service.py:414` (compare_strategies), `:481` (walk_forward_backtest).

Module is in our repo at `tradingview-mcp/` (atilaahmettaner v0.7.0, MIT license per `tradingview-mcp/LICENSE`). MCP integration `tradingview-analysis` currently shows "Failed to connect" but direct python import works.
