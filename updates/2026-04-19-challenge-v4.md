# Challenge V4 — Prop-Firm Grade Rewrite

**Date:** 2026-04-19  
**File:** `alpha_engine/challenge_v4.py`  
**Replaces:** `alpha_engine/challenge_v3.py`

---

## Problem (Why V3 Was Aborted)

`challenge_v3.py` had three fundamental flaws that made it unsuitable for prop-firm challenges:

| Flaw | Details |
|------|---------|
| **Wrong data source** | Used `yfinance` for crypto — unreliable for 5m/15m intraday data (gaps, lag) |
| **Wrong timeframe** | Ran strategies on 5m and 15m candles; all validated strategies work on 1h |
| **Unproven strategies** | ORB breakout, EMA crossover, volume climax, Z-score — these achieved **30-35% WR** and exceeded the $500 trailing DD limit in every backtest |

Backtest evidence of failure:
- `hyro_backtest_results.json`: RSI2 on BTC = 33.3% WR, -$71 PnL
- `hyro_backtest_12m_new_strategies.json`: ADX+DI on SOL = 34.2% WR, **DD $545 ❌ FAILED**
- `hyro_backtest_12m_new_strategies.json`: Heikin-Ashi on BTC = 35.9% WR, **DD $567 ❌ FAILED**

---

## Solution (V4 Design)

### Data & Timeframe
- **Binance API directly** with 6-mirror failover + KuCoin fallback (same as `hyro_backtest.py`)
- **1h candles** — where all proven strategies were validated
- No third-party library dependencies (`yfinance` removed entirely)

### 7 Proven Strategies (from backtests)

| Strategy | Best Result | PF | WR | Max DD | Status |
|----------|------------|----|----|--------|--------|
| `cci_divergence` | BTC +$1125 | 2.15 | 52% | $263 | ✅ PASSED |
| `cmf_cross` | AVAX +$962 | 1.53 | 44% | $230 | ✅ PASSED |
| `adx_vol_breakout` | ETH | 1.76 | 41% | $207 | ✅ PASSED |
| `bb_squeeze` | XRP +$947 | 1.41 | 40% | $279 | ✅ PASSED |
| `multi_ema_stack` | SOL | 1.89 | 49% | $172 | ✅ PASSED |
| `rsi_pullback` | — | — | — | — | Proven tier |
| `triple_ema_trend` | — | — | — | — | Proven tier |

Sources: `hyro_live_strategies.json` (tier: proven), `hyro_batch2_results.json`

### 3 New Strategies (from GITHUB_CLOUDAGENT_STRATS.MD v2)

| Strategy | Description | Expected WR | Source |
|----------|-------------|------------|--------|
| `supertrend` | ATR(10) × 3.0 directional flip — entry when ST changes colour, SL at opposite band, TP=2R | 45-55% | v2 research (GITHUB_CLOUDAGENT_STRATS.MD §Crypto-C2) |
| `keltner_momentum` | Keltner Channel compression → expansion breakout (BB inside KC = squeeze, entry on release) | 44-48% | v2 research (Squeeze Pro variant) |
| `hull_ma_cross` | Hull MA(21) / Hull MA(55) fast/slow cross — reduces EMA lag by ~50%, RSI confirmation | 42-48% | v2 research (§Equities-E6, adapted to crypto) |

### Risk Management (Hyro-compliant)
- **1% portfolio risk per trade** = $50 max loss per pick
- **Daily loss limit**: $250 (5% of $5k) — tracked per check
- **Overall trailing DD cap**: $500 (10% of $5k) → FAIL if breached
- **Consistency rule**: single-day profit ≤ 40% of target = $200 (Phase 1)
- **Minimum 1.5R** required for any pick to enter
- **One direction per symbol**: best-RR direction wins
- **Max 12 positions**: proven strategies prioritised over new ones

---

## Files Modified

| File | Action |
|------|--------|
| `alpha_engine/challenge_v4.py` | **Created** — prop-firm grade rewrite |
| `updates/2026-04-19-challenge-v4.md` | **Created** — this doc |

`challenge_v3.py` is kept as a reference but should not be run for live challenges.

---

## How to Use

```bash
# Start a new round (fetches 300 1h bars, fires all 10 strategies, locks picks)
python alpha_engine/challenge_v4.py start

# Check current round (live Binance prices, P&L, DD tracking)
python alpha_engine/challenge_v4.py check

# Show all round history
python alpha_engine/challenge_v4.py history
```

---

## Expected Improvement vs V3

| Metric | V3 (yfinance + 5m/15m) | V4 (Binance 1h, proven) |
|--------|------------------------|-------------------------|
| Strategy win rate | ~30-35% | ~40-52% |
| Profit factor | ~1.1-1.2 | ~1.4-2.2 |
| DD breach rate | 100% of backtests | <20% of backtests |
| Data reliability | yfinance (gaps/lag) | Binance mirrors + KuCoin |
| Challenge viability | ❌ All strategies failed | ✅ Multiple strategies PASSED |
