# Volume Momentum Bundle

## Overview
**Bundle ID:** volume_momentum_bundle_20260227
**Rank:** 3
**Quality Score:** 7.5/10

Volume-filtered momentum strategies combining price action with unusual volume activity.

## Strategy Composition
- **crypto_volume_spike_momentum_v1** - Volume spike + momentum continuation
- **funding_momentum** - Funding rate filtered trend following

## Classification
- **Symbol Scope:** Single symbol (BTC-focused)
- **Timeframe Scope:** Single timeframe (1h optimized)
- **Direction Bias:** Short-only (bearish momentum)

## Performance Metrics

### Backtest Results (Historical)
- **Sharpe Ratio:** 2.8259
- **Win Rate:** 47.22%
- **Max Drawdown:** 3.37%
- **Total Trades:** 36
- **Total Return:** 5.83%

### Forward Testing (Live Paper)
- **Status:** Active paper trading
- **Start Date:** 2026-02-27
- **Forward Sharpe:** 7.085828 (Strong outperformance)
- **Forward Win Rate:** 57.14%
- **Forward Max DD:** 1.23%
- **Forward Trades:** 7
- **Current P&L:** 3.5038

## Trading Logic
1. **Volume Spike Momentum:** Requires both significant price movement AND unusual volume activity
2. **Funding Rate Filter:** Uses negative funding rates to identify when shorts are over-leveraged
3. **Momentum Continuation:** Enters on volume-confirmed momentum signals

## Risk Management
- **Low drawdown:** 3.37% historical, 1.23% forward
- **Volume confirmation** reduces false signals
- **Funding rate filter** provides additional market regime confirmation

## Market Conditions
**Optimal:** High momentum periods with volume confirmation
**Challenging:** Low volume environments (volume filter will prevent entries)

## Key Advantages
- **Strong forward performance:** Sharpe 7.09 in live paper testing
- **Volume confirmation** ensures high-quality setups
- **Dual strategy approach** provides robustness

## Forward Testing Insights
- **7 trades executed** with 57% win rate
- **Positive P&L** (+3.50%) despite recent market volatility
- **Lower drawdown** in forward vs backtest (1.23% vs 3.37%)

## Next Steps
1. Continue monitoring forward performance
2. Analyze trade examples for pattern recognition
3. Consider expanding to additional symbols if BTC performance sustains</content>
<parameter name="filePath">e:\findtorontoevents_antigravity.ca\VOLUME_MOMENTUM_BUNDLE.md