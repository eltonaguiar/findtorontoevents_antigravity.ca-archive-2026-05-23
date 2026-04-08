# High Conviction Filter - Documentation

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

## Related Components

- **BLUEPRINT.md**: Documents filter as an active filter preset
- **portfolio_manager.py**: High Conviction portfolio definition (confidence >= 0.60, R:R >= 1.3)
- **passesHighConvictionPick()**: Main filtering function in template.html

## See Also

- [TRADINGVIEW_MCP_GUIDE.md](./TRADINGVIEW_MCP_GUIDE.md) - Paper trading execution
- [AUDIT_DASHBOARD_README.md](./AUDIT_DASHBOARD_README.md) - Dashboard overview