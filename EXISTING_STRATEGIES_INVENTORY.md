# Existing Strategies Inventory
## What Has Already Been Built - Reference for AI Agents

**Last Updated:** February 26, 2026  
**Purpose:** Prevent duplicate strategy creation  
**Rule:** Check this file before creating any new strategy

---

## 🎯 QUICK REFERENCE - Strategy Categories

| Category | Count | Status | File Location |
|----------|-------|--------|---------------|
| **Tier 1 Validated** | 5 | Production | `KIMI_CLAW_RESEARCH_FEB162026/strategies_tier1.py` |
| **ML Battleground** | 5 systems | Active | `ml_battleground/system_*/` |
| **Alpha Engine** | 114 strategies | Mixed | `alpha_engine/` |
| **Crypto Specific** | 12 strategies | Active | `alpha_engine/crypto_strategies.py` |
| **Forex Specific** | 6 strategies | Active | `alpha_engine/forex_strategies.py` |
| **Mercury 2** | 1 system (XGBoost) | Best Performer | `crypto_signal_engine/` |
| **Documented (100 Alg)** | 100 cataloged | Partial | `100_ALGORITHMS_MASTER_CATALOG.md` |
| **Stock Competition** | 11 algorithms | Backtested | `alpha_engine/algorithm_competition/` |

---

## ✅ TIER 1 VALIDATED STRATEGIES (Do NOT Duplicate)

These 5 strategies survived forward-testing. They are the gold standard.

### 1. Funding Rate Arbitrage
- **Type:** Crypto arbitrage
- **Logic:** Long spot, short perp when funding rate extremely negative
- **Win Rate:** 88% viability score
- **Status:** PRODUCTION
- **Where:** `KIMI_CLAW_RESEARCH_FEB162026/strategies_tier1.py`
- **Duplicate Risk:** HIGH - don't create another funding rate strategy

### 2. Pairs Trading (Cointegration)
- **Type:** Statistical arbitrage
- **Logic:** Find cointegrated pairs, trade mean reversion of spread
- **Win Rate:** 79% viability
- **Status:** PRODUCTION
- **Where:** `KIMI_CLAW_RESEARCH_FEB162026/strategies_tier1.py`
- **Duplicate Risk:** HIGH

### 3. Betting Against Beta (BAB)
- **Type:** Equity factor
- **Logic:** Long low-beta stocks, short high-beta stocks
- **Win Rate:** 77% viability
- **Status:** PRODUCTION
- **Where:** `KIMI_CLAW_RESEARCH_FEB162026/strategies_tier1.py`
- **Duplicate Risk:** MEDIUM (equity only)

### 4. Flash Crash Reversal
- **Type:** Event-driven
- **Logic:** Buy after extreme downside moves with volume spike
- **Win Rate:** 71% viability
- **Status:** PRODUCTION
- **Where:** `KIMI_CLAW_RESEARCH_FEB162026/strategies_tier1.py`
- **Duplicate Risk:** HIGH - many similar strategies exist

### 5. Quality Minus Junk (QMJ)
- **Type:** Equity factor
- **Logic:** Long high-quality stocks, short low-quality
- **Win Rate:** 75% viability
- **Status:** PRODUCTION
- **Where:** `KIMI_CLAW_RESEARCH_FEB162026/strategies_tier1.py`
- **Duplicate Risk:** MEDIUM

---

## 🔬 ML BATTLEGROUND SYSTEMS (Do NOT Duplicate Core Logic)

These 5 coordinated systems work together. Don't recreate them.

### System A: "The Filter" (ML-Filtered Strategy Signals)
- **Logic:** ML filters traditional strategy signals (MACD, RSI, etc.)
- **Assets:** Crypto
- **Where:** `ml_battleground/system_a_filter/`
- **Status:** Active
- **Duplicate Risk:** HIGH

### System B: "The Regime" (PRIMARY - 56.6% WR, Sharpe 9.91)
- **Logic:** HMM regime detection + strategy routing
- **Assets:** Crypto
- **Where:** `ml_battleground/system_b_regime/`
- **Status:** PRIMARY SYSTEM
- **Duplicate Risk:** HIGH - this is the best performer

### System C: "The Neural Net" (Deep Learning)
- **Logic:** GRU-Attention neural network
- **Assets:** Crypto
- **Where:** `ml_battleground/system_c_deeplearn/`
- **Status:** Active
- **Duplicate Risk:** HIGH

### System D: "The Carry Trade" (Independent)
- **Logic:** Funding rate contrarian carry
- **Assets:** Crypto
- **Where:** `ml_battleground/system_d_carry/`
- **Status:** Active
- **Duplicate Risk:** HIGH

### System E: "The Momentum" (Independent)
- **Logic:** Cross-sectional momentum
- **Assets:** Crypto
- **Where:** `ml_battleground/system_e_momentum/`
- **Status:** Active
- **Duplicate Risk:** HIGH

---

## 📊 MERCURY 2 (Best Performer - Do NOT Duplicate)

**Status:** BEATING MARKET | 94% Win Rate | +44.32% avg

### Architecture
- **Models:** XGBoost Ensemble (3 classifiers: Conservative/Aggressive/Balanced)
- **Features:** 12 features (returns, RSI, MACD, ATR, volume, trend, sentiment)
- **Assets:** 20 crypto pairs (BTC, ETH, SOL, etc.)
- **Logic:** 
  - LONG: Contrarian dip-buy (default)
  - SHORT: RSI > 70 + below 200SMA
  - TP: 2× ATR
  - SL: 1.5× ATR
  - Max hold: 24 hours
- **Where:** `crypto_signal_engine/`
- **Duplicate Risk:** VERY HIGH - this is the current best system

---

## 🚀 CRYPTO STRATEGIES (14 Total - Check Before Creating)

Located in: `alpha_engine/crypto_strategies.py` + `incubator/agents/web_ai/`

| # | Strategy | Type | Logic | Duplicate Risk |
|---|----------|------|-------|----------------|
| 1 | BTC Ichimoku Cloud | Trend | Weekly-equivalent Ichimoku on daily | MEDIUM |
| 2 | BTC 200-Day SMA Bounce | Mean Reversion | Buy bounces near 200d SMA | HIGH |
| 3 | Fear & Greed Contrarian | Sentiment | Buy extreme fear (<25) | HIGH |
| 4 | Funding Rate Extreme Reversal | Mean Reversion | Buy when funding <-0.01% | VERY HIGH |
| 5 | Wyckoff Accumulation Spring | Technical | Detect accumulation pattern | MEDIUM |
| 6 | Smart Money FVG | Technical | Buy at unfilled fair value gaps | MEDIUM |
| 7 | RSI Hidden Divergence | Momentum | Hidden bullish divergence | HIGH |
| 8 | Crypto Breakout + Volume | Momentum | 30-day breakout with 3× volume | HIGH |
| 9 | StochRSI Oversold Bounce | Mean Reversion | StochRSI crossover | HIGH |
| 10 | Hurst Mean Reversion | Statistical | Hurst <0.4 + lower BB | MEDIUM |
| 11 | Entropy-Adaptive RSI | Adaptive | Shannon entropy thresholds | MEDIUM |
| 12 | CoinGecko Trending + Volume | Momentum | Trending coins + volume | MEDIUM |
| 13 | **ATRRegimeRSI** | Vol-Regime + Mean Rev | ATR regime gatekeeper + RSI <35 in low-vol only | MEDIUM |
| 14 | **FearGreed_Reversion** | Sentiment + Mean Rev | Fear<25 / Greed>75 with SMA(20)+volume confirmation and 5% risk cap | HIGH |

---

## 💱 FOREX STRATEGIES (6 Total)

Located in: `alpha_engine/forex_strategies.py`

| # | Strategy | Type | Logic | Duplicate Risk |
|---|----------|------|-------|----------------|
| 1 | Carry Trade with Momentum | Carry | Long high-yield + momentum | HIGH |
| 2 | 200-Day SMA Mean Reversion | Mean Reversion | Fade extreme deviations | HIGH |
| 3 | JPY Risk-Off Regime | Macro | Short JPY during risk-off | MEDIUM |
| 4 | DXY Correlation Regime | Macro | Trade EUR/USD based on DXY | MEDIUM |
| 5 | London Breakout Session | Session | London session volatility | MEDIUM |
| 6 | Bollinger Squeeze Momentum | Volatility | BB squeeze breakouts | HIGH |

---

## 📈 STOCK STRATEGIES (From Competition)

Located in: `alpha_engine/algorithm_competition/`

| Algorithm | Type | Description | Duplicate Risk |
|-----------|------|-------------|----------------|
| Meta Learner (God-Mode) | Ensemble | Regime-aware aggregator | VERY HIGH |
| Classic Momentum | Momentum | 6-month momentum, skip month | HIGH |
| Trend Following | Trend | Above 50/200 MA | HIGH |
| Breakout Momentum | Momentum | 52-week highs + volume | HIGH |
| Bollinger Mean Reversion | Mean Reversion | BB oversold/overbought | HIGH |
| Short-Term Reversal | Mean Reversion | 5-day losers | HIGH |
| Quality Compounders | Quality | High ROE/ROIC | MEDIUM |
| Value + Quality | Value | Undervalued + quality | MEDIUM |
| Dividend Aristocrats | Dividend | 25+ years dividend growth | LOW |
| Earnings Drift (PEAD) | Event | Post-earnings drift | MEDIUM |
| Consecutive Beats | Momentum | 3+ positive periods | MEDIUM |
| ML Ranker (LightGBM) | ML | Composite ranking | HIGH |

---

## ⚠️ STRATEGIES WITH HIGH DUPLICATE RISK

**DO NOT create strategies similar to these:**

1. **RSI-based mean reversion** - 5+ implementations exist
2. **MACD crossover** - 3+ implementations exist
3. **Bollinger Bands** - 4+ implementations exist
4. **Simple moving average crossovers** - 6+ implementations exist
5. **Funding rate arbitrage** - Already in Tier 1
6. **XGBoost ensemble for crypto** - Mercury 2 already does this
7. **Basic momentum (past returns)** - Competition has this
8. **Basic breakout** - Breakout Arena exists

---

## ✅ WHITE SPACE - Areas to Explore

**These areas have FEWER existing strategies:**

### Alternative Data (Underexplored)
- On-chain metrics ( whale movements, exchange flows)
- Social sentiment (Twitter, Reddit, Discord) with NLP
- Options flow data
- Order book microstructure
- Cross-exchange arbitrage signals

### Advanced ML (Underexplored)
- Reinforcement Learning for position sizing
- Transformer architectures for time series
- Graph neural networks (market as graph)
- Multi-task learning (predict direction + volatility)
- Uncertainty quantification (predict confidence intervals)

### Cross-Asset (Underexplored)
- Crypto-equity correlations
- Forex-crypto carry relationships
- Commodity-crypto inflation hedges
- Inter-market spreads

### Risk Management (Underexplored)
- Dynamic position sizing based on Kelly criterion
- Portfolio-level heat management
- Drawdown control systems
- Correlation breakdown detection

### Exotic (Underexplored)
- Options strategies for crypto
- Volatility surface arbitrage
- Calendar spreads
- Cross-margin optimization

---

## 🎨 UNIQUE ANGLES TO TRY

Instead of "RSI mean reversion", try:
- ✅ "RSI mean reversion ONLY during high funding regimes"
- ✅ "RSI mean reversion with on-chain whale confirmation"
- ✅ "RSI divergence on 4h timeframe with 1h momentum confirmation"

Instead of "momentum strategy", try:
- ✅ "Momentum only in trending regimes (detected via Hurst)"
- ✅ "Momentum with smart money divergence detection"
- ✅ "Cross-sectional momentum within sectors (DeFi, L1, etc.)"

Instead of "breakout strategy", try:
- ✅ "Breakout with volume profile confirmation"
- ✅ "Breakout only after consolidation period (measured via volatility)"
- ✅ "False breakout detection via order book analysis"

---

## 🔍 HOW TO CHECK FOR DUPLICATES

Before creating a strategy:

1. **Check this file** - Is the core idea already listed?
2. **Check `strategy_catalog.md`** - More detailed descriptions
3. **Check `100_ALGORITHMS_MASTER_CATALOG.md`** - Theoretical algorithms
4. **Use the fingerprinter** - Code similarity check

**If similarity > 90%:** REJECT and iterate
**If similarity 70-90%:** Consider modification
**If similarity < 70%:** Likely safe to proceed

---

## 📝 STRATEGY NAMING CONVENTION

To avoid confusion, use this format:

```
{asset_class}_{core_indicator}_{unique_twist}_{version}

Examples:
- crypto_rsi_fundingconfirmed_v1.py
- crossasset_btcspx_correlation_v2.py
- onchain_whale_momentum_v1.py
- defi_sector_relative_v1.py
```

---

## 🚨 REMEMBER

> **"The best strategy is one that complements existing systems, not duplicates them."**

Before creating:
- [ ] Checked this inventory?
- [ ] Checked for code similarity?
- [ ] Identified what's different/unique?
- [ ] Can explain why this adds value vs existing?

**When in doubt, ask:** "Does this strategy generate signals that are uncorrelated with Systems A-E?"
