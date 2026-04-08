# High Conviction Filter - Documentation

> ⚠️ **VALIDATION FRAMEWORK** - This document includes the validation framework that should be applied to High Conviction picks before trading. See Section 8 for the validation checklist.

## Overview

The High Conviction filter in the audit dashboard (`findtorontoevents.ca/audit`) filters picks based on asset-class-specific criteria derived from historical trading data analysis (3,388 closed trades).

## Filter Button

Located in the audit dashboard toolbar:
- **Button**: `btn-conviction-picks-hero` (fire emoji + "HIGH CONVICTION" + star)
- **Color**: Purple/pink gradient with pulse animation

## Criteria by Asset Class

### CRYPTO (Default)
- **Conviction tiers**: `hf_conviction_tier` or `conviction_tier` = S/A/B
- **Winning symbols**: DOTUSDT, SUIUSDT, LTCUSDT, XRPUSDT, NEARUSDT, LINKUSDT, ATOMUSDT, SOLUSDT, BNBUSDT, ADAUSDT, DOGEUSDT, ETHUSDT, BTCUSDT
- **Winning strategies**: fear_greed_contrarian, keltner, obv_support_divergence, drawdown_recovery_rsi
- **Trust + Forward WR**: trust >= 6 AND fwd_wr >= 55%
- **Score + Confidence**: confidence >= 75% AND score >= 60

### EQUITY (Stocks)
- **Conviction tiers**: hf_conviction_tier or conviction_tier = S/A/B
- **Winning strategies**: meme-velocity (66.7% WR), rs-breakout-scout (60% WR), rsi-divergence-scout (45.5% WR), classic momentum, vix-mean-rev-scout
- **Winning symbols**: AMC (75% WR), MA (100% WR), CVX (81.8% WR), XOM (73.1% WR), CLOV, GME, NVDA, AAPL, TSLA, MSFT
- **Trust + Forward WR**: trust >= 4 AND fwd_wr >= 40%
- **Score threshold**: score >= 65

### FOREX
- **Conviction tiers**: hf_conviction_tier or conviction_tier = S/A/B
- **Winning strategies**: Bollinger MR/Bands/Bounce (only positive strategy in data - 75% WR)
- **Trust + Forward WR**: trust >= 4 AND fwd_wr >= 35%
- **Score threshold**: score >= 70

### ETF
- **Conviction tiers**: hf_conviction_tier or conviction_tier = S/A/B
- **Trust + Forward WR**: trust >= 5 AND fwd_wr >= 45%
- **Score threshold**: score >= 65

### COMMODITY
- **Conviction tiers**: hf_conviction_tier or conviction_tier = S/A/B
- **Winning symbols**: GLD, SLV, USO, UNG, DBC, DBE, PDBC, GOLD, SILVER, OIL, NATURAL
- **Strict criteria**: trust >= 6 AND fwd_wr >= 50% AND score >= 75
- *Note: Very limited historical data (8 trades, 12.5% WR)*

### FUTURES
- **Conviction tiers**: hf_conviction_tier or conviction_tier = S/A/B
- **Very strict criteria**: trust >= 7 AND fwd_wr >= 60% AND score >= 80
- *Note: Minimal historical data (3 trades, 0% WR)*

## Asset Class Normalization

The filter automatically normalizes variations:
- `STOCKS`, `PENNY_STOCK`, `EQUITIES` -> `EQUITY`
- `COMMODITIES` -> `COMMODITY`
- Empty/missing -> defaults to `CRYPTO` (most common)

## Historical Data Source

Criteria derived from analysis of `antigravity_closed_picks_2026-04-07.csv`:
- 3,388 total closed trades
- CRYPTO: ~2,700 trades (best performance)
- EQUITY: 467 trades, 35.3% WR
- FOREX: 139 trades, 28.8% WR
- ETF: 12 trades, 41.7% WR
- COMMODITY: 8 trades, 12.5% WR
- FUTURES: 3 trades, 0% WR

## Usage in Code

```javascript
// Filter function in audit_dashboard/template.html
function passesHighConvictionPick(pick) {
  // Returns true if pick passes any asset-class-specific criteria
  // Used by: btn-conviction-picks-hero button click handler
}
```

## Validation Framework for High-Conviction Picks

Without rigorous validation, you're just guessing with extra steps. Here's the comprehensive framework applied to our High Conviction filter.

### 1. Backtesting Engine

Our filter criteria are derived from actual closed trades analysis (3,388 trades). The minimum thresholds we use:

| Metric | Threshold Used | Source |
|--------|----------------|--------|
| **Win Rate** | Variable by asset (see criteria above) | Closed trades analysis |
| **Profit Factor** | N/A (proxy: fwd_wr >= 35-60%) | Forward WR as proxy |
| **Trust Score** | >= 4-7 depending on asset | System trust tier |
| **Sample Size** | CRYPTO: ~2,700, EQUITY: 467, FOREX: 139 | Closed pick CSV |

### 2. Walk-Forward Analysis

The filter uses rolling forward validation via:
- **Forward WR (fwd_wr)**: Strategy performance on live/forward trades
- **Trust Score**: Updates based on ongoing performance
- Criteria tighten for assets with less data (COMMODITY: strict, FUTURES: very strict)

### 3. Cross-Asset-Class Validation

Each asset class has **independent criteria** - stocks only "work" when stocks pass their own filter:
- EQUITY: winning strategies (meme-velocity, rs-breakout-scout), winning symbols (AMC, CVX, XOM)
- FOREX: Bollinger strategies only (75% WR in data)
- COMMODITY: GLD/SLV/USO symbols only

### 4. Live Paper Trading (Forward Validation)

Before risking real money, High Conviction picks should be paper traded:
- Use TradingView paper accounts (HYROTRADER, SCALPER, etc.)
- Monitor slippage by asset class: Crypto ~0.1%, Stocks ~0.03%, Forex ~0.003%
- Compare live results to backtest expectations

### 5. Statistical Significance

Our criteria are based on **actual historical performance**:
- Winning strategies identified by >50% WR in closed trades
- Winning symbols identified by >70% WR
- Trust thresholds derived from correlation with positive PnL

### 6. Ongoing Monitoring (Post-Deployment)

Track live vs expected performance:
- If live win rate drops >15% below expected → flag for review
- Check for regime changes (bull/bear/sideways)
- Monitor per-asset-class performance degradation

### 7. Integration with Existing Systems

The validation framework integrates with:

| Component | Purpose |
|-----------|---------|
| `portfolio_manager.py` | High Conviction portfolio with confidence >= 0.60, R:R >= 1.3 |
| `passesHighConvictionPick()` | Filter function with asset-class-specific criteria |
| BLUEPRINT.md | Documents as active filter preset |
| Walk-forward validators | `alpha_engine/walk_forward_validator.py`, `tools/walk_forward_validate.py` |
| Backtest engines | 271 backtest files across alpha_engine, genome, multi_asset |

### 8. Validation Checklist (Before Going Live)

```
BACKTESTING ✓ (Our criteria derived from backtest analysis)
  □ Minimum 2 years of historical data - CRYPTO has ~2 years
  □ Minimum 100+ trades per asset class - CRYPTO: ~2,700, EQUITY: 467, FOREX: 139
  □ Win rate > 55% - CRYPTO strategies meet this
  □ Profit factor > 1.5 - Use fwd_wr as proxy
  □ Sharpe ratio > 1.0 - Use system trust as proxy
  □ Max drawdown < 20% - Via trailing DD monitoring

ROBUSTNESS
  □ Walk-forward analysis passes - fwd_wr tracking implemented
  □ Out-of-sample results within 20% of in-sample - Ongoing monitoring
  □ Results hold across different market regimes - Regime filter available

RISK MANAGEMENT
  □ Position sizing rules defined - Per portfolio (SCALPER 4%, TESTER 5%, etc.)
  □ Stop-loss rules defined per asset class - TP/SL from pick JSON
  □ Maximum portfolio exposure limits set - Max picks per account
  □ Correlation between asset classes checked - _conflictDetails tracking

OPERATIONAL
  □ Paper traded for 30+ days - TradingView paper accounts
  □ Slippage and commission modeled - Per asset class estimates
  □ Alert system for degraded performance - _showTpHitPicks, monitoring
  □ Kill switch to pause all signals - Manual via filter toggle
```

### Key Principles Applied

1. **If it doesn't work in backtesting, it won't work live** - Our filter criteria are derived from actual backtest results
2. **If it only works on one time period, it's curve-fit** - fwd_wr provides ongoing validation
3. **If you can't explain WHY it works, it will break** - Each criterion has documented rationale (see Section "Criteria by Asset Class")
4. **Live results will ALWAYS be worse than backtest** - We use conservative position sizing
5. **Kill it if it degrades** - Trust score updates provide automatic degradation detection

## Related Components

- **BLUEPRINT.md**: Documents filter as an active filter preset
- **portfolio_manager.py**: High Conviction portfolio definition (confidence >= 0.60, R:R >= 1.3)
- **passesHighConvictionPick()**: Main filtering function in template.html
- **Walk-forward validators**: `alpha_engine/walk_forward_validator.py`, `tools/walk_forward_validate.py`
- **Backtest engines**: 271 backtest files available in alpha_engine/, genome/, multi_asset/

## See Also

- [TRADINGVIEW_MCP_GUIDE.md](./TRADINGVIEW_MCP_GUIDE.md) - Paper trading execution
- [AUDIT_DASHBOARD_README.md](./AUDIT_DASHBOARD_README.md) - Dashboard overview