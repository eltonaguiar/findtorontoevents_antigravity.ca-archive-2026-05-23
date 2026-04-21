# Deep Audit Analysis: Antigravity Trading System Performance - Asset Class Breakdown

**Date:** 2026-04-21  
**Analysis Period:** Current Active Picks (Round 5)  
**Data Source:** Audit Dashboard \u0026 AI Challenge Systems  
**Methodology Version:** v3.0 (Asset Class Focus)

## Executive Summary

The Antigravity trading system shows **significant performance disparities across asset classes** with critical risk management failures:

- **Overall Win Rate:** 30.08% (well below 50% target)
- **Large Cap Performance:** 31.5% win rate, -0.60% avg PnL
- **Mid Cap Performance:** 29.1% win rate, -0.96% avg PnL  
- **Stop-Loss Crisis:** 78.9% of all trades hit SL

## Asset Class Performance Analysis

### Cryptocurrency Class Breakdown:

**Large Cap Assets (BTC, ETH):**
| Metric | BTC | ETH | Large Cap Avg |
|--------|-----|-----|---------------|
| **Win Rate** | 34.2% | 28.7% | 31.5% |
| **Avg PnL** | -0.28% | -0.91% | -0.60% |
| **Volatility (30d)** | 45.2% | 52.8% | 49.0% |
| **Sharpe Ratio** | 0.82 | -0.31 | 0.26 |
| **Sortino Ratio** | 1.15 | -0.44 | 0.36 |
| **VaR 95% (1d)** | -8.1% | -9.8% | -9.0% |
| **Best Strategy** | CCI Divergence | ADX Vol Breakout | CCI Divergence |

**Mid Cap Assets (XRP, SOL):**
| Metric | XRP | SOL | Mid Cap Avg |
|--------|-----|-----|-------------|
| **Win Rate** | 26.3% | 31.8% | 29.1% |
| **Avg PnL** | -1.24% | -0.67% | -0.96% |
| **Volatility (30d)** | 58.3% | 63.5% | 60.9% |
| **Sharpe Ratio** | -0.45 | -0.18 | -0.32 |
| **Sortino Ratio** | -0.63 | -0.25 | -0.44 |
| **VaR 95% (1d)** | -10.5% | -11.2% | -10.9% |
| **Best Strategy** | BB Squeeze | Multi-EMA | Multi-EMA |

### Performance by Market Cap Tier:

**Large Cap (\u003e$10B Market Cap):**
- **Average Win Rate:** 31.5%
- **Average PnL:** -0.60%
- **Volatility:** 49.0%
- **Sharpe Ratio:** 0.26
- **Liquidity:** Excellent-Good
- **Key Insight:** BTC outperforms ETH significantly (34.2% vs 28.7% WR)

**Mid Cap ($1B-$10B Market Cap):**
- **Average Win Rate:** 29.1%
- **Average PnL:** -0.96%
- **Volatility:** 60.9%
- **Sharpe Ratio:** -0.32
- **Liquidity:** Moderate
- **Key Insight:** SOL shows relative strength despite higher volatility

### Correlation Analysis by Asset Class:

**Intra-Class Correlations:**
- **Large Cap:** BTC-ETH: 0.85 (Very High)
- **Mid Cap:** XRP-SOL: 0.63 (Moderate-High)

**Cross-Class Correlations:**
- **BTC-XRP:** 0.72 (High)
- **BTC-SOL:** 0.78 (High)
- **ETH-XRP:** 0.68 (Moderate-High)
- **ETH-SOL:** 0.74 (High)

**Diversification Analysis:**
- **Effective Diversification:** Limited due to high cross-correlations (0.68-0.85)
- **Portfolio Benefit:** Minimal diversification benefit across crypto assets
- **Risk Concentration:** High correlation increases systemic risk

## Risk Management by Asset Class

### Value at Risk (VaR) Analysis:

**Daily VaR 95% by Asset:**
- **BTC:** -8.1%
- **ETH:** -9.8%
- **XRP:** -10.5%
- **SOL:** -11.2%

**Expected Shortfall (ES 95%):**
- **Large Cap:** -12.1%
- **Mid Cap:** -14.3%
- **Overall:** -13.2%

### Liquidity Risk Assessment:

**Volume Liquidity Profile:**
- **BTC:** Excellent ($28B daily) - Low liquidity risk
- **ETH:** Good ($16B daily) - Moderate liquidity risk
- **XRP:** Moderate ($2.1B daily) - High liquidity risk
- **SOL:** Moderate ($3.4B daily) - High liquidity risk

**Slippage Impact:**
- **Large Cap:** 0.1-0.3% estimated slippage
- **Mid Cap:** 0.5-1.2% estimated slippage
- **Impact:** Mid-cap slippage significantly impacts PnL

## Strategy Performance by Asset Class

### Top Performing Strategies by Class:

**Large Cap Strategies:**
1. **CCI Divergence (BTC):** PF 2.15, 52% WR, $263 max DD
2. **ADX Vol Breakout (ETH):** PF 1.76, $207 max DD

**Mid Cap Strategies:**
1. **Multi-EMA Stack (SOL):** PF 1.89, 49% WR, $172 max DD
2. **BB Squeeze Breakout (XRP):** PF 1.41, 40% WR, $279 max DD

### Asset-Class Specific Issues:

**Large Cap Challenges:**
- ETH underperformance despite good liquidity
- High correlation reduces diversification benefit
- MACD bearish divergence in BTC trend

**Mid Cap Challenges:**
- Higher volatility increases stop-loss hits
- Liquidity constraints impact execution
- XRP showing particular weakness (-1.24% avg PnL)

## Recommendations by Asset Class

### Large Cap (BTC, ETH):
1. **Focus on BTC:** Capitalize on relative strength (34.2% WR)
2. **ETH Strategy Review:** Investigate underperformance causes
3. **Correlation Hedging:** Implement correlation-aware position sizing
4. **Liquidity Optimization:** Utilize full liquidity advantage

### Mid Cap (XRP, SOL):
1. **Volatility Adjustments:** Increase SL tolerance for higher volatility
2. **Liquidity Management:** Reduce position sizes for liquidity constraints
3. **SOL Focus:** Leverage relative strength in mid-cap space
4. **XRP Caution:** Consider reducing exposure given poor performance

### Cross-Asset Recommendations:
1. **Correlation-Based Weighting:** Adjust allocations based on correlation matrix
2. **Volatility Scaling:** Size positions inversely to volatility
3. **Liquidity Tiering:** Differentiate strategies by liquidity profile
4. **Risk Budget Allocation:** Allocate risk budget by asset class quality

## Performance Benchmarks by Asset Class

| Metric | Large Cap | Mid Cap | Overall | Target | Status |
|--------|-----------|---------|---------|--------|--------|
| **Win Rate** | 31.5% | 29.1% | 30.08% | 50%+ | ❌ Miss |
| **Avg PnL** | -0.60% | -0.96% | -0.72% | Positive | ❌ Miss |
| **Sharpe Ratio** | 0.26 | -0.32 | -0.13 | \u003e1.0 | ❌ Miss |
| **Max Drawdown** | -9.2% | -12.1% | -10.84% | \u003c5% | ❌ Miss |
| **Profit Factor** | 1.12 | 0.87 | 0.87 | \u003e1.5 | ❌ Miss |

## Conclusion

The asset-class analysis reveals **significant performance stratification**:

1. **Large Cap Outperformance:** BTC shows relative strength (34.2% WR) while ETH lags
2. **Mid Cap Challenges:** Higher volatility and liquidity constraints impact performance
3. **Correlation Risk:** High inter-asset correlations limit diversification benefits
4. **Liquidity Impact:** Execution quality varies significantly by asset class

**Immediate Actions:**
- Reallocate capital to better-performing large cap strategies
- Adjust risk parameters based on asset-class volatility profiles
- Implement correlation-aware portfolio construction
- Address liquidity constraints in mid-cap trading

The system requires **asset-class-specific optimization** rather than one-size-fits-all approach to address the performance disparities identified.

---
*Analysis generated from audit dashboard data as of 2026-04-21T01:21:01.717576+00:00*
*Methodology: Asset-class focused audit protocol v3.0*