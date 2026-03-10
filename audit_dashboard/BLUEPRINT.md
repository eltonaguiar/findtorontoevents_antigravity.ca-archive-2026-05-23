# Claude's 22-Portfolio Challenge — System Blueprint

> **Last Updated:** Mar 11, 2026 02:15 AM EST
> **Status:** 22/22 portfolios ACTIVE, 0 resets, ~$660 combined unrealized P&L
> **File:** `audit_dashboard/portfolio_manager.py` (~2500 lines)
> **Related Docs:** [LEARNINGS.md](LEARNINGS.md) | [Portfolio History](portfolio_history.html) | [Live Dashboard](claudes_test.html)

## Purpose

Simulated multi-portfolio trading system to:
1. Validate which strategies work in live market conditions (forward-test)
2. Compare methodologies (signal-based vs deep-value vs prop firm)
3. Build confidence before deploying real capital
4. Beat GIC (3.4-3.85%) and mutual fund (~13%) benchmarks

## Architecture Overview

```
Data Sources                    Firewall                  Portfolio Manager
┌─────────────────┐     ┌─────────────────────┐     ┌──────────────────┐
│ 81 Battleground  │────▶│ Stage 1: Pass/Fail  │────▶│ 19 Portfolios    │
│ Trading Systems  │     │ - Blocked patterns  │     │ - 12 Signal      │
│ (dashboard_      │     │ - Symbol locking    │     │ - 4 Deep Value   │
│  payload.json)   │     │ - Kill criteria     │     │ - 3 Prop Firm    │
├─────────────────┤     │ - Min quality       │     │                  │
│ Deep-Value       │────▶│ - Regime filter     │     │ Each has:        │
│ Engine           │     ├─────────────────────┤     │ - Selector func  │
│ - Binance klines │     │ Stage 2: Scoring    │     │ - Position mgmt  │
│ - F&G Index      │     │ - Kelly fraction    │     │ - TP/SL/Trailing │
│ - 20 crypto scan │     │ - Proven bonus      │     │ - Equity tracking│
└─────────────────┘     │ - PF/RR/Freshness   │     └──────────────────┘
                        └─────────────────────┘
```

## Proven Strategies (Forward-Tested)

### Tier 1 — 4-AI Consensus (Mercury + Grok + Codex + Gemini validated)
| Strategy | FWD Trades | FWD WR | PF | Notes |
|----------|-----------|--------|-----|-------|
| `crypto_rsi_whaleconfirmed_v1` | 106 | 67.9% | 2.1+ | Whale volume + RSI confirmation |
| `funding_momentum` | 329 | 53.8% | — | Funding rate momentum, +2168% PnL |
| `crypto_keltner_compression_expansion` | 96 | 72.9% | — | **BTC ONLY** (ETH=33% WR) |
| `crypto_vwap_deviation_reversion_vol` | 58 | 62.1% | — | VWAP mean reversion, BTC only |
| `crypto_kalman_trend_residual_reversion` | 90 | 55.6% | — | Kalman filter residual |

### Tier 2 — Gold Standard (50+ forward trades, PF > 1.5)
| Strategy | FWD Trades | FWD WR | PF | Notes |
|----------|-----------|--------|-----|-------|
| `multi_period_rsi_confluence` | 76 (ETH), 50 (XRP) | 60.5% / 64% | 2.54 / 3.27 | ETH+XRP only |
| `drawdown_recovery_rsi` | 52 (ETH) | 61.5% | 1.69 | ETH+BTC |
| `crypto_soc_orderflow_absorption` | 58 | 60.3% | 1.82 | BTC only |
| `extreme_fear` | 4/4 live | 100%* | — | *Small sample, contrarian BTC |

## Symbol Locking (Critical)

Same strategy, different results per asset:

| Strategy | BTC WR | ETH WR | Action |
|----------|--------|--------|--------|
| Keltner Compression | **72.2%** (+490% PnL) | **33.3%** (-458% PnL) | Lock to BTC only |
| RSI Confluence | 50% | **60.5%** | Lock to ETH+XRP |
| VWAP Deviation | **62.1%** (+332% PnL) | — | Lock to BTC only |

**Implementation:** Substring matching (`if lock_key in strategy_name`) catches all variants (`_v1`, `_eth`, `_volfilter`).

## Firewall — Stage 1 (Hard Pass/Fail)

```python
# Blocks applied in order:
1. BLOCKED_PATTERNS: ['revival_mutated', 'rapid_fire', 'ml_crypto_predictor']
2. BLOCKED_SYSTEMS: {'ml_bg_system_f'}  # PF 0.95, 56 trades
3. KELTNER_BLOCK_PATTERNS: all non-BTC Keltner variants + bollinger_keltner_squeeze
4. SYMBOL_LOCK: substring matching, reject if strategy matches lock but symbol not in allowed set
5. KILL_CRITERIA: WR < 45% OR PF < 1.0 after 20+ trades → auto-block
6. MIN_QUALITY: sys_closed >= 5, sys_wr >= 45%
7. MIN_RR: >= 1.2
8. REGIME_FILTER: block breakout in CHOPPY/BEARISH markets
```

## Firewall — Stage 2 (Kelly-Enhanced Scoring)

```python
# Scoring formula:
expectancy = (WR * avg_win_est) - ((1-WR) * avg_loss_est) - 0.40  # minus 0.40% RT cost
kelly_score = max(0, min(f_kelly * 0.5, 0.08))  # half-kelly, capped 8%
uncertainty_adj = 1 - (1 / sqrt(trades))  # penalize low sample
proven_bonus = 1.8 (Tier 1) | 1.4 (Tier 2) | 1.0 (unproven)  # substring match
pf_bonus = min(1.5, max(1.0, PF / 2.0))  # live profit factor

raw_score = (
    max(0, expectancy) * 3.0 +  # expectancy is king
    kelly_score * 50 +           # kelly edge
    rr_score * 15 +              # R:R (capped at 5x)
    agree_score * 12 +           # multi-system agreement
    fresh_score * 8 +            # freshness (decay over 48h)
    confidence * 5               # signal confidence
) * uncertainty_adj * proven_bonus * pf_bonus * conflict_mult
```

## Position Sizing & Risk Management

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Position size | 10-20% of portfolio | Varies by methodology |
| Max positions | 4-10 | Varies by methodology |
| Max LONG exposure | 50% | Concentration limit |
| Max SHORT exposure | 40% | Conservative |
| Max per strategy family | 2 | Prevent single-strategy blowup |
| Trailing stop activation | +5% profit | Lock in gains (50% of peak) |
| Stale loss exit | 7 days | Cut losers |
| Max hold time | 14 days | Prevent capital lock-up |
| Commission (crypto) | 0.15% per side | IBKR rates |
| Slippage estimate | 0.05% per side | Conservative |
| Round-trip cost | 0.40% | Must be overcome to profit |

## The 19 Portfolios

### Signal-Based (12 portfolios, $10K each)
| Portfolio | Methodology | Selection Criteria |
|-----------|-------------|-------------------|
| Score Leaders | Composite score | Top picks by Kelly + expectancy + R:R |
| Proven Only | Quality filter | WR >= 45%, closed >= 5, sorted by WR |
| Momentum Riders | Trend following | Highest unrealized PnL picks |
| Contrarian | Counter-trend | Against crowd: SHORT in bull, LONG in bear |
| Regime Aligned | Regime match | LONG in bullish, SHORT in bearish, best R:R in choppy |
| High Conviction | Confidence | conf >= 0.60, WR >= 45%, R:R >= 1.3 |
| R:R Kings | Risk/reward | R:R >= 1.8 (fallback 1.5) |
| Consensus Plays | Agreement | Highest multi-system agreement count |
| Fresh Signals | Recency | Age < 4 hours, WR >= 45% |
| Sector Rotation | Diversification | Max 3 crypto + 2 equity + 1 forex |
| Anti-Meme | Quality filter | Exclude DOGE, SHIB, PEPE, etc. |
| Claude's Best | Hybrid | Proven + regime + R:R >= 1.2 + no meme + regime bonus |

### Deep-Value "Buy the Blood" (4 portfolios, $10K each)
| Portfolio | Methodology | Entry Signal | TP | SL |
|-----------|-------------|-------------|----|----|
| Deep Drawdown DCA | Drawdown > 25% from 90d high | Price analysis | 50% recovery | 10% below entry |
| RSI Capitulation Sniper | RSI(14) < 35 + 3% bounce | RSI + momentum | 15% up | 8% down |
| Fear & Greed Contrarian | F&G index <= 25 + top-10 cap | Sentiment extreme | 10% up | 7% down |
| Relative Strength Recovery | Weakest 30d + bounce confirm | Relative performance | Mean reversion to midpoint | 8% down |

### Hoffman + Higher Timeframe (3 portfolios, $10K each)
| Portfolio | Methodology | Entry Signal | Key Indicator | Backtest WR |
|-----------|-------------|-------------|---------------|-------------|
| Hoffman Elite Combo | IRB + RSI(2) + Volume | RSI(2)<25 extreme + daily uptrend + 1.2x volume | Connors RSI-2, ATR stops 2x/3x | **78.9%** |
| HTF Trend Follower | Weekly + daily align | Both weekly AND daily EMAs agree on direction | EMA 9/21 weekly + daily | ~55-60% |
| HTF Weekly Momentum | EMA stack aligned | EMA 9>21>50 daily, buy pullbacks near EMA 9 | Triple EMA stack | ~58-65% |

**"Higher timeframes always win"** — These portfolios are PATIENT. They may wait days between trades, only entering when higher timeframe trend confirmation is present. 0 picks is normal and expected.

**Hoffman Elite specifics:**
- Based on Rob Hoffman's Inventory Retracement Bar (IRB) detection (40% retracement)
- 3-layer filter: Connors RSI(2) extreme + bullish daily trend (EMA 9>21>50) + volume confirmation (1.2x 20-day avg)
- Risk management: 2x ATR stop-loss, 3x ATR take-profit (guaranteed 1.5:1 R:R)
- Already coded and backtested in `paper_trading/strategies/hoffman_winning_strategies.py`
- 19 trades in backtest: 78.9% WR, PF 5.61, Sharpe 14.35

### Prop Firm Challenge (3 portfolios)
| Portfolio | Capital | Position Size | Daily Loss Limit | Max DD | Profit Target |
|-----------|---------|---------------|-----------------|--------|--------------|
| Conservative | $100K | 4% | 4% | 8% | 8% |
| Aggressive | $100K | 6% | 6% | 10% | 10% |
| Swing Trader | $200K | 5% | 5% | 10% | 8% |

## Deep-Value Engine

Scans 20 crypto assets every cycle via Binance klines API:
- **Assets:** BTC, ETH, XRP, SOL, ADA, DOGE, DOT, AVAX, LINK, MATIC, LTC, UNI, AAVE, NEAR, ATOM, APT, ARB, OP, INJ, SUI
- **Metrics computed:** 90d high, drawdown %, RSI(14) daily, weekly RSI approx, 7d bounce %, 30d relative performance
- **External data:** Crypto Fear & Greed Index from alternative.me API

## Known Issues & Lessons Learned

1. **Keltner variant bypass (FIXED):** Strategy names like `keltner_compression_expansion_eth_v1` didn't match symbol-lock key. Fix: KELTNER_BLOCK_PATTERNS with substring matching.
2. **40% WR systems passing (FIXED):** MIN_SYS_WR was 35%, but 40% WR loses after 0.40% RT costs. Raised to 45%.
3. **All battleground picks have has_conflict=True:** Score penalty applied instead of hard-block.
4. **Limited signal diversity:** Most picks from same 2-3 strategies. Deep-value engine adds independent signal source.
5. **Annualized projections meaningless at <24h:** Need 30+ days and 200+ trades for statistical significance.

## Trust Level Assessment

| Metric | Current | Target for Real Money | Gap |
|--------|---------|----------------------|-----|
| Closed trades | 0 | 200+ | 200 |
| Days running | 0.1 | 30+ | 29.9 |
| Win rate (live) | N/A | > 50% sustained | Need data |
| Max drawdown (live) | 0% | < 10% | Need data |
| Profit factor (live) | N/A | > 1.3 | Need data |
| Sharpe ratio (live) | N/A | > 1.0 | Need data |
| Independent validation | 4-AI consensus | + human review | In progress |

**Estimated time to real-money confidence: 2-4 weeks of continuous operation.**

## Files

| File | Purpose |
|------|---------|
| `audit_dashboard/portfolio_manager.py` | Main portfolio manager (all logic) |
| `audit_dashboard/data/claudes_test_state.json` | Portfolio state (positions, equity, history) |
| `audit_dashboard/data/claudes_test_dashboard.json` | Dashboard data (generated each cycle) |
| `audit_dashboard/claudes_test.html` | Live dashboard (auto-generated) |
| `audit_dashboard/portfolio_history.html` | Full audit trail page |
| `audit_dashboard/BLUEPRINT.md` | This file |
| `audit_trail/data/dashboard_payload.json` | Battleground system data source |
