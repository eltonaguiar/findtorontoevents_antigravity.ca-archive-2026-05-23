# GITHUB CLOUD AGENT — Overlooked Strategy Types Research

Date: 2026-04-18  
Scope: Deep subagent research on strategy types beyond the current Antigravity stack (`alpha_engine/config.py`, `alpha_engine/antigravity_strategies.py`).

## 1) Current Coverage Snapshot (Already Strong)

The repo already has broad coverage across:

- momentum
- trend
- volume
- sentiment
- on_chain
- structure
- volatility
- carry
- regime
- mean_reversion
- community
- earnings

This means new work should focus on **orthogonal alpha sources**, not more RSI/EMA variants.

---

## 2) Overlooked / Underrepresented Strategy Types

Below are strategy *types* (not minor parameter mutations) that appear missing or weakly represented.

### 1. ETF Flow Pressure / Create-Redeem Footprint
- **Edge hypothesis:** AP hedge/rebalance flow creates short-horizon pressure in ETF constituents.
- **Data needed:** ETF shares outstanding deltas, holdings/weights, constituent ADV/liquidity.
- **Best markets:** US equities.
- **Main failure mode:** Crowding and stale holdings files.

### 2. Index Reconstitution / Rebalance Front-Run
- **Edge hypothesis:** Predictable passive index adds/deletes create forced flow dislocations.
- **Data needed:** Pro-forma index lists, index rule calendars, liquidity filters.
- **Best markets:** Small/mid-cap equities.
- **Main failure mode:** Alpha decay around widely known events.

### 3. Auction Imbalance (Open/Close)
- **Edge hypothesis:** Auction imbalance direction reveals institutional one-way flow.
- **Data needed:** Open/close imbalance feeds, auction print stats, intraday tape.
- **Best markets:** US equities.
- **Main failure mode:** Late offsetting orders flipping signal.

### 4. Dealer Positioning (GEX / Vanna / Charm Lite)
- **Edge hypothesis:** Dealer gamma posture can pin spot or accelerate moves.
- **Data needed:** Option OI by strike/expiry, greeks estimates, IV term structure.
- **Best markets:** Indexes + mega-cap equities.
- **Main failure mode:** Event shocks overwhelm dealer-flow mechanics.

### 5. Spot-Perp Direct Basis Arbitrage (Execution Alpha)
- **Edge hypothesis:** Spot/perp dislocation can be harvested independent of directional view.
- **Data needed:** Multi-venue spot/perp prices, fees, borrow/funding, latency-aware execution.
- **Best markets:** Crypto majors.
- **Main failure mode:** Fee/slippage and transfer latency erase edge.

### 6. Correlation Breakdown Pairs (Non-Cointegration)
- **Edge hypothesis:** Rolling-correlation collapses/normalizations provide reversion/dispersion trades.
- **Data needed:** Rolling covariance/correlation matrices, regime filters, volatility normalization.
- **Best markets:** Crypto majors, FX majors.
- **Main failure mode:** Correlation instability across regimes.

### 7. Volatility Forecasting Allocation (GARCH / HAR-RV Sizer)
- **Edge hypothesis:** Position sizing using forecast vol outperforms static risk sizing.
- **Data needed:** Return series, realized vol, forecast model state (GARCH/HAR-RV).
- **Best markets:** Crypto, FX, equity index products.
- **Main failure mode:** Structural breaks causing stale vol forecasts.

### 8. Liquidity Toxicity Regime Filter (VPIN/Kyle Lambda Upgrade)
- **Edge hypothesis:** Toxic order-flow regimes predict short-horizon adverse selection.
- **Data needed:** Tick/trade-sign data, order-book depth, signed volume imbalance.
- **Best markets:** Crypto perps, liquid futures.
- **Main failure mode:** Spoofing/noise contamination in thin sessions.

### 9. Cross-Venue Lead/Lag Execution
- **Edge hypothesis:** Faster venue price discovery leads lagging venue instruments.
- **Data needed:** Synchronized multi-venue ticks/orderbooks, latency metrics, routing logic.
- **Best markets:** Crypto majors.
- **Main failure mode:** Infrastructure latency disadvantage.

### 10. Stablecoin / Fiat-Rail Stress Signal
- **Edge hypothesis:** Mint/burn flows + peg stress front-run crypto risk regime changes.
- **Data needed:** Stablecoin supply changes, peg deviations, exchange inflow/outflow.
- **Best markets:** Crypto.
- **Main failure mode:** False positives from treasury operations.

### 11. Prediction-Market Implied Probability Spread
- **Edge hypothesis:** Event-odds repricing leaks into correlated assets before consensus shifts.
- **Data needed:** Polymarket/Kalshi odds + depth, event-to-asset mapping.
- **Best markets:** Macro-linked equities/FX/crypto narratives.
- **Main failure mode:** Thin-market manipulation and noisy events.

### 12. Corporate Buyback Blackout / Reopen
- **Edge hypothesis:** Removal and return of corporate buyback bid shifts near-term drift.
- **Data needed:** Earnings calendars, blackout windows, buyback intensity history.
- **Best markets:** US equities.
- **Main failure mode:** Macro tape dominates micro corporate flow.

### 13. COT Crowding Extremes (Weekly Swing Layer)
- **Edge hypothesis:** CFTC extreme positioning predicts squeeze/reversal risk.
- **Data needed:** COT positioning history, OI context, trend filter.
- **Best markets:** FX, commodities, index futures.
- **Main failure mode:** Trends can persist at “extreme” readings.

### 14. Capital-Structure Relative Value (Credit vs Equity Proxy)
- **Edge hypothesis:** Credit stress reprices before equity in many regimes.
- **Data needed:** Credit spread proxies/CDS/credit ETF data + equity returns.
- **Best markets:** Equities and macro risk baskets.
- **Main failure mode:** Credit data latency and sparse coverage.

### 15. Intraday Minute-Level Time Anomalies
- **Edge hypothesis:** Repeatable minute windows (open/close transitions, event windows) create measurable expectancy.
- **Data needed:** Minute bars/ticks, exchange calendar tags, event timestamps.
- **Best markets:** Equities, futures, crypto.
- **Main failure mode:** Regime drift and calendar-specific instability.

---

## 3) Priority Ranking for This Codebase (ROI First)

1. COT Crowding Extremes  
2. Prediction-Market Probability Spread  
3. ETF Flow Pressure  
4. Index Reconstitution/Rebalance  
5. Stablecoin/Fiat-Rail Stress  
6. Volatility Forecasting Allocation (GARCH/HAR-RV)  
7. Spot-Perp Direct Basis Arbitrage  
8. Auction Imbalance  
9. Correlation Breakdown Pairs  
10. Dealer Positioning (GEX Lite)

---

## 4) Recommended Integration Pattern

For each selected type:

1. Add a dedicated strategy module in `alpha_engine/` (new source system name, no alias collision).
2. Register in `STRATEGY_FAMILIES` with a genuinely orthogonal family mapping.
3. Enforce strict walk-forward and out-of-sample validation (avoid threshold over-tuning).
4. Add data-quality guards before signal generation (missing feed, stale timestamps, spread spikes).
5. Roll out behind allocation caps and monitor realized slippage vs backtest assumptions.

---

## 5) Research Lens / References Used

Subagent synthesis was aligned to practical frameworks commonly used in:

- AQR-style factor/flow thinking (cross-asset, crowding, carry/dispersion logic)
- Quant microstructure literature (Kyle/VPIN adverse-selection concepts)
- Volatility forecasting literature (GARCH/HAR-RV risk targeting)
- Institutional event-flow playbooks (rebalances, auctions, buyback windows)
- Prediction-market integration for event-implied priors (Polymarket/Kalshi style signals)

