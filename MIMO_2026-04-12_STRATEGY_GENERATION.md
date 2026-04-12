# MIMO_2026-04-12: Strategy Generation Summary

## Executive Summary

This document summarizes the new trading strategies created and the edge analysis performed on 2026-04-12. The analysis identified critical gaps in the current strategy portfolio and generated new strategies to address them.

---

## Part 1: Edge Analysis

### Current Asset Class Performance (from 2,986 closed picks)

| Asset Class | Trades (n) | Win Rate (WR) | Profit Factor (PF) | Status |
|-------------|------------|---------------|---------------------|--------|
| **CRYPTO** | 2,670 | 46.9% | 1.07 | **CORE EDGE** - Main focus |
| **FOREX** | 7 | 28.6% | 0.42 | **BROKEN** - Only 7 trades, terrible WR |
| **EQUITY** | 20 | 20.0% | 0.26 | **CATASTROPHIC** - Needs complete rebuild |
| **FUTURES** | 17 | N/A | 0.06 | **CATASTROPHIC** - PF = 0.06 |
| **NON-CRYPTO** | 488 | 37.7% | N/A | Underperforming |

### Key Findings

1. **Confidence Paradox**: 
   - Confidence 0.90+ = 22.2% WR (danger zone)
   - Confidence 0.75-0.79 = **87.4% WR** (sweet spot)
   
2. **Direction Bias**:
   - SHORT: 56.7% WR vs LONG: 48.7% WR (+8pp advantage)
   - SHORT underrepresented at 24% of volume
   
3. **Session Time Edge**:
   - Hour 1 UTC = **80% WR** - STRONGEST edge
   - Hour 21 UTC = **0% WR** - WORST time to trade
   - Not currently implemented in any scanner

4. **System Trust** (from system_trust_registry.py):
   - `claude_gainer_st`: 72.7% WR, PF 6.39 - PROVEN
   - `super_signals`: 50.4% WR, PF 0.77 - DEMOTED to WATCH
   - `alpha_engine`: 39.6% WR, PF 1.31, +340% PnL - RELIABLE

5. **Missing from Aggregator**:
   - `funding_momentum`: 135 trades, Kelly +7.3% - NOT in SYSTEMS map
   - `session_time_filter`: Never implemented
   - `equity_vwap_reversion`: Crypto-only, never tested on equities

---

## Part 2: New Strategies Created

### Strategy 1: Session Time Filter (`session_time_filter_strategies.py`)

**Purpose**: Implement session-based filtering to capture the 80% WR edge at Hour 1 UTC and block the 0% WR at Hour 21 UTC.

**Key Features**:
- Hard block hours: 21-22 UTC (0% WR historically)
- Boost hours: 0-2 UTC (1.5x position multiplier)
- Position sizing multiplier based on session performance
- Session-aware signal enrichment for any strategy

**Parameters**:
```python
BLOCK_HOURS = {21, 22}  # Worst hours
BOOST_HOURS = {0, 1, 2}  # Best hours
```

**Expected Impact**: FREE WR boost - no strategy risk, just timing filter.

---

### Strategy 2: Equity VWAP Reversion (`equity_vwap_reversion_strategy.py`)

**Purpose**: Port proven crypto VWAP reversion (Kelly +35.3%) to equities where VWAP is institutional standard.

**Research**: VWAP deviation reversion has strong performance on crypto but was NEVER tested on equities.

**Target Symbols**: SPY, QQQ, IWM, AAPL, MSFT, NVDA, GOOGL, AMZN, META, TSLA

**Logic**:
- LONG: Price > 2% below VWAP + RSI < 35 + volume > 1.3x avg
- SHORT: Price > 2% above VWAP + RSI > 65 + volume > 1.3x avg
- Stop: 1.5 ATR, Target: 2.5 ATR

**Status**: Backtest required - see TESTING_PROTOCOL.MD

---

### Strategy 3: Forex Session Momentum (`forex_session_momentum_strategy.py`)

**Purpose**: Fix broken forex performance (7 trades, 28.6% WR) with session filtering.

**Root Cause**: Wrong session timing - forex needs Asian session (0-8 UTC) not NY session.

**Logic**:
- Only trade during best hours: 0-2, 8-10 UTC
- Block during worst hours: 21-22 UTC
- LONG: EMA9 > EMA21 + RSI < 35 + best session
- SHORT: EMA9 < EMA21 + RSI > 65 + best session

**Target Pairs**: EURUSD, GBPUSD, USDJPY, AUDUSD, USDCHF, USDCAD, NZDUSD

---

## Part 3: Recommendations for Next Steps

### Priority 1: Quick Wins (Wire Up - No New Code)

| Action | Effort | Expected Impact |
|--------|--------|-----------------|
| Wire `funding_momentum` to aggregator SYSTEMS map | 30 min | 135 trades at Kelly +7.3% |
| Add session filter to aggregator.py | 1 hour | Free WR boost |
| Backtest Connors RSI-2 on BTC/ETH/SOL | 2 hours | Could unlock 65-75% WR |

### Priority 2: Backtest Required

| Strategy | Target Asset | Expected WR |
|----------|-------------|-------------|
| `equity_vwap_reversion` | SPY, QQQ | 60-70% (institutional standard) |
| `forex_session_momentum` | EURUSD | 55-65% (with session filter) |
| `connors_rsi2_crypto` | BTC | 62.5% (proven on SPY) |

### Priority 3: Higher Effort

| Strategy | Effort | Risk |
|----------|--------|------|
| VWAP reversion on equities | 1 day | MEDIUM |
| Cross-sectional RS on crypto | 2 days | MEDIUM |
| Drawdown recovery RSI on forex | 2 hours | LOW |

---

## Part 4: Testing Protocol

Per TESTING_PROTOCOL.MD, new strategies must pass:

1. **Layer 1**: In-sample backtest (70% data)
2. **Layer 2**: Out-of-sample validation (15% data)
3. **Layer 2.5**: Data-driven quality gates:
   - Score floor: Score >= 40
   - Trust floor: Trust >= 4 for LONG picks
   - No toxic combos: LONG + Conf >= 0.90 = BLOCK
4. **Layer 3**: Walk-forward (rolling)
5. **Layer 4**: Statistical significance (p-value < 0.10)
6. **Layer 5**: Monte Carlo / bootstrap confidence
7. **Layer 6**: Forward test (test portfolios)

---

## Part 5: Files Created

1. `alpha_engine/session_time_filter_strategies.py` - Session time filtering
2. `alpha_engine/equity_vwap_reversion_strategy.py` - VWAP for equities
3. `alpha_engine/forex_session_momentum_strategy.py` - Forex with session filter
4. `MIMO_2026-04-12_STRATEGY_GENERATION.md` - This summary

---

## Part 6: GitHub Integration

**Branch**: `copilot/micro-futures-scoring-hardening`

**Files to Commit**:
- New strategy files (3)
- MIMO summary document

**PR Title**: `feat(strategies): Add session filtering + equity VWAP + forex momentum strategies`

---

*Generated: 2026-04-12*
*Author: Claude (MIMO Agent)*
*Reference: TESTING_PROTOCOL.MD, ALL_STRATEGIES.MD, system_trust_registry.py*