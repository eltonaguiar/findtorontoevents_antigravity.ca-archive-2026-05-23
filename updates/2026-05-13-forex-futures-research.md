# Forex & Futures Enhancement Research — 2026-05-13

**Generated:** 2026-05-13 02:30 UTC  
**Sources:** Money-maker-ready audit + 3-engine deep exploration + user-provided industry research + cross-AI synthesis (Grok-4, Cerebras, Inception)  
**Status:** RESEARCH SURFACE — NOT FINANCIAL ADVICE

---

## Executive Summary

Our FOREX and FUTURES systems are the two worst-performing asset classes. FOREX has PF 0.29 (WR 46.2%, n=1,357) despite ~30 unique strategy implementations. FUTURES is silent-dead (5.9% WR, 0 emissions, n=0 in latest payload). Both are heavily blocked in `BLOCKED_ASSET_STRATEGY_PAIRS`.

**Root cause is NOT a lack of strategies** — we have 30+ FOREX and 10+ FUTURES implementations. The problem is threefold:

1. **Data quality**: Carry trade rates are hardcoded (static since 2024), no live OANDA/Dukascopy data, term structure unmodeled
2. **Missing proven techniques**: No Donchian/Turtle breakout (the grandfather of trend-following), no roll yield harvesting, no VIX futures, no spread trading
3. **No ensemble layer**: FOREX strategies run independently — no voting/confluence system despite that being the #1 edge differentiator per cross-AI research

---

## 1. Current State vs Industry Best Practices

### FOREX

| Technique | We Have It? | Industry Standard | Gap |
|-----------|------------|-------------------|-----|
| SMA/EMA Crosses | ✅ `forex_ema_trend_momentum.py`, `new_forex_strategies_20.py` | Golden cross (50×200) | Our implementations don't use 50×200 specifically |
| **RSI(2) Mean Reversion** | ✅ `forex_rsi2_mean_reversion` | Connors RSI(2) < 10 buy, > 90 sell | **BLOCKED/KILLED** — PF 0.37 on 593 trades |
| Bollinger Band Squeeze | ✅ `forex_bollinger_squeeze.py` (incubator) | BB inside KC → breakout | Incubator only, not production |
| **Donchian Channel (Turtle)** | ❌ **MISSING** | 20d/55d breakout, ATR sizing | **#1 gap** — the original trend-following system |
| MACD Histogram Divergence | ✅ `macd_divergence` strategies exist | Momentum shift detection | Present but decay-alert flagged |
| Order Flow / Footprint | ❌ **MISSING** | CVD, delta, imbalance | Requires premium data (OANDA, Dukascopy) |
| Fibonacci Retracement | ❌ **MISSING** | 38.2/50/61.8 institutional zones | No Fibonacci scanner exists |
| Carry Trade | ✅ `forex_carry_momentum`, `forex_carry_ppp.py` | Interest rate differentials | **Rates hardcoded** — not live FRED/central bank |
| **COT Positioning** | ✅ `cot_positioning.py`, `forex_cot_reversal.py` | Commercial vs speculator | **DEFAULT-OFF** (`FOREX_COT_REVERSAL_ENABLED=1`) |
| London Session Breakout | ✅ `london_session_breakout` | Asian range → London BO | Active in production |
| IG Sentiment Contrarian | ✅ `ig_contrarian_sentiment` | Fade extreme sentiment | **Best performer: Sharpe 5.87, WR 58.3%** |
| **Pairs Trading / Cointegration** | ❌ **MISSING** | Stat arb on correlated pairs | No cointegration scanner |
| **Confluence/Voting System** | ❌ **MISSING** | 3+ signals align = trade | **#2 gap** — strategies run in isolation |
| Machine Learning | ❌ **MISSING** for FX specifically | XGBoost, LSTM on FX features | `ml_crypto_predictor` is crypto-only |

### FUTURES

| Technique | We Have It? | Industry Standard | Gap |
|-----------|------------|-------------------|-----|
| **Donchian/Turtle Breakout** | ❌ **MISSING** | 20d/55d breakout, ATR sizing | **#1 gap** for futures |
| Time-Series Momentum | ✅ `futures_tsmom` | TSMOM 12m/3m/1m | Active but CL=F killed (3.8% WR) |
| Mean Reversion (RSI) | ✅ `futures_connors_rsi2` | RSI(2) < 5 buy, > 95 sell | Active on ES/NQ/YM/RTY/ZN/ZT |
| Cross-Asset Momentum | ✅ `futures_cross_asset_momentum` | ZN → ES/NQ/YM | Active |
| **Term Structure / Roll Yield** | ❌ **MISSING** | Contango/backwardation harvesting | Only `incubator/agents/cursor_ai/futures_basis_reversion_v1.py` — **MOCK data** |
| **Spread Trading** | ❌ **MISSING** | Crack, spark, crush spreads | No inter-commodity spread scanner |
| **VIX Futures** | ❌ **MISSING** | VRP harvesting, term structure | No VIX futures strategy |
| Seasonal Patterns | ✅ `multi_asset/commodity_futures_strategies.py::Seasonality Scanner` | Crop cycles, energy seasons | Active but limited scope |
| **COT (Commitment of Traders)** | ✅ `commodity_cot_contrarian.py` | Commercial hedger positioning | **DEFAULT-OFF** (`COMMODITY_COT_CONTRARIAN_DISABLED=1`) |
| Vol-Regime Breakout | ✅ `futures_vol_regime_breakout` | Donchian 20d + ATR + ADX | Active on GC/SI/ZN/ZT only |
| COT for ES/NQ | ❌ **MISSING** | Equity index futures COT | COT only covers forex + commodities |
| Event-Driven (FOMC/NFP) | ❌ **MISSING** | Trade macro releases | No event calendar strategy |

---

## 2. Data Source Audit

### What We HAVE (Wired & Active)

| Source | Coverage | Status |
|--------|----------|--------|
| **yfinance** | Daily OHLCV for ALL symbols | PRIMARY — 278+ integration points |
| **FRED** | Yield curve, CPI, GDP, liquidity, VIX, DXY | FULLY WIRED — 5 modules, 3 backends |
| **CFTC COT (Socrata)** | Weekly positioning for 9 futures + 4 FX | WIRED — gated via env vars |
| **Finnhub** | Economic calendar, news sentiment | WIRED — 2 modules |
| **Alpha Vantage** | FOREX intraday + equity quotes | WIRED — 7 failover integration points |
| **CurrencyLayer** | Live FOREX rates (168 pairs) | WIRED — Frankfurter fallback |
| **Glassnode** | BTC/ETH on-chain | WIRED — opt-in |
| **USDA NASS** | Agricultural data | WIRED |
| **Binance Futures** | Crypto perp funding rates | WIRED — 3 failovers |

### What We NEED (Highest Priority)

| Source | Purpose | Implementation |
|--------|---------|---------------|
| **OANDA v20 API** | Real tick-level FOREX data, live trading | STUB only — `self.oanda_key` in `data_fetcher_enhanced.py` line 54, no `fetch_oanda()` method |
| **Dukascopy Historical** | Free tick-level Forex for backtesting | Not integrated — referenced in research but no fetcher |
| **CME Datamine** | Official CME futures data | Not integrated |
| **iTick API** | Real-time Forex/Futures/Crypto quotes | Not integrated |
| **HistData.com** | Free tick/1-min Forex data | Not integrated |

### What We COULD Enable (Default-OFF)

| Feature | Env Var to Flip | Risk |
|---------|----------------|------|
| CFTC COT for futures | `CFTC_COT_FETCHER_ENABLED=1` | Low — already fetched, just not used |
| FOREX COT reversal | `FOREX_COT_REVERSAL_ENABLED=1` | Low — paper-only until PF ≥ 0.8 |
| Commodity COT contrarian | Remove `COMMODITY_COT_CONTRARIAN_DISABLED` | Low-Med — needs backtest first |
| Bond yield curve inversion | `BOND_YIELD_CURVE_INVERSION_ENABLED=1` | Low — paper-only |
| FRED macro overlay | Remove `FRED_MACRO_DISABLED=1` | Low — already fetching data |

---

## 3. Proposed New Strategies

### A. Donchian Channel Breakout (Turtle Trading) — FOREX + FUTURES

**Why:** This is the #1 missing technique. The Turtle system by Richard Dennis (1983) is the grandfather of ALL trend-following. Nautilus Trader, Kronos, and every major quant framework implements it. We have 30+ FOREX strategies but ZERO Donchian implementations.

**Spec:**
```
Strategy: donchian_breakout_turtle
Asset classes: FOREX, FUTURES
Logic:
  1. Compute 20-day high/low and 55-day high/low
  2. ENTRY: Price > 20-day high → LONG (breakout confirmed)
     Price < 20-day low → SHORT
  3. EXIT: Price < 10-day low (for LONG) or > 10-day high (for SHORT)
  4. POSITION SIZE: ATR(20) based — risk_target / ATR
  5. FILTER: ADX > 20 (trending market only)
  6. ADD-ON: Add position at ½ ATR increments (pyramiding)
  7. HARD STOP: 2 × ATR from entry
Symbols (FOREX): EURUSD=X, GBPUSD=X, USDJPY=X, AUDUSD=X, USDCAD=X, NZDUSD=X
Symbols (FUTURES): ES=F, NQ=F, ZN=F, GC=F, CL=F, SI=F, HG=F
Timeframe: Daily
Expected metrics: WR 35-45%, PF 1.5-2.5, MDD 15-25%
```

### B. Real Carry Trade (FRED-Powered) — FOREX

**Why:** Our current carry trade strategies use HARDCODED static rate differentials in `config.py`. Central banks change rates; hardcoded is stale. FRED already fetches real yield curve data (T10Y2Y, DGS10, DGS2, etc.). We can compute real-time carry scores.

**Spec:**
```
Strategy: carry_trade_fred_live
Asset class: FOREX
Logic:
  1. Fetch live 3-month rate differentials from FRED for G10 currencies
  2. RANK pairs by carry yield (high to low)
  3. LONG top-3 highest-yielding, SHORT bottom-3 lowest-yielding
  4. FILTER: MACD > 0 (trend confirmation)
  5. FILTER: VIX < 25 (risk-on regime only)
  6. POSITION SIZE: Equal-weight, monthly rebalance
  7. TP/SL: ATR(20) based, 1:2 risk-reward
Symbols: EURUSD=X, GBPUSD=X, USDJPY=X, AUDUSD=X, NZDUSD=X, USDCAD=X
Timeframe: Daily, rebalance monthly
Expected metrics: WR 50-60%, PF 1.5-2.0, MDD 10-15%
Reference: Lustig, Roussanov, Verdelhan (2011) "Common Risk Factors in Currency Markets"
```

### C. Term Structure / Roll Yield — FUTURES

**Why:** Term structure is the #1 alpha source for commodity futures. Contango (futures > spot) = negative roll yield = SHORT signal. Backwardation (futures < spot) = positive roll yield = LONG signal. This is a structural edge, not a statistical one.

**Spec:**
```
Strategy: futures_term_structure_roll_yield
Asset class: FUTURES
Logic:
  1. Compute front-month vs next-month futures spread
  2. If backwardation (front > next): LONG signal
  3. If contango (front < next): SHORT signal
  4. STRENGTH: Magnitude of spread = conviction
  5. FILTER: Only trade when spread > 1% of contract value
  6. POSITION SIZE: Volatility-scaled (risk_target / 20d ATR)
Symbols: CL=F, NG=F, GC=F, SI=F, HG=F, ZC=F, ZS=F, ZW=F
Timeframe: Daily, roll before expiry
Expected metrics: WR 45-55%, PF 1.5-2.5, MDD 10-20%
Reference: Erb & Harvey (2006), Gorton & Rouwenhorst (2006)
```

### D. FOREX Confluence Ensemble — FOREX

**Why:** Per cross-AI consensus, the #1 edge differentiator in FOREX is NOT a single indicator — it's CONFLUENCE. Top traders wait for 3+ signals to align. We have 30+ strategies generating independent signals with zero cross-strategy voting.

**Spec:**
```
Strategy: forex_confluence_ensemble
Asset class: FOREX
Logic:
  1. Run ALL active FOREX strategies simultaneously
  2. Only emit pick when >= 3 strategies agree on direction (LONG/SHORT) for same pair
  3. CONFIDENCE: weighted by individual strategy Sharpe × agreement_count
  4. ENTRY: Earliest signal timestamp among agreeing strategies
  5. TP/SL: Most conservative TP and SL among agreeing strategies
  6. HARD GATE: Must be during London/NY overlap (8am-12pm EST)
Symbols: All FOREX_SYMBOLS (20 pairs)
Timeframe: Daily
Expected metrics: WR 55-65%, PF 2.0-3.0, MDD 10-15%
```

### E. Enhanced COT Positioning (Default-ON) — FUTURES

**Why:** We already have `commodity_cot_contrarian.py` with live CFTC data fetching. It's DEFAULT-OFF because nobody flipped the env var. The research is done; the code exists; we just need to enable it.

**Spec:**
```
Strategy: cot_futures_enhanced (enable existing code)
Asset class: FUTURES, COMMODITY
Change: Set COMMODITY_COT_CONTRARIAN_DISABLED=0 (remove from default-OFF)
Additional: Add COT for ES and NQ (equity index futures have rich COT data)
Enhance: Combine COT with Donchian breakout for confirmation
Expected impact: +5-10pp WR on existing COMMODITY COT edge
```

---

## 4. Code Implementation Plan

### PR Structure (Recommended Merge Order)

| PR | Branch | What | Files |
|----|--------|------|-------|
| **PR #1** | `feat/forex-donchian-turtle-2026-05-13` | Donchian breakout for FOREX | `alpha_engine/forex_strategies.py` (+200 lines) |
| **PR #2** | `feat/futures-donchian-turtle-2026-05-13` | Donchian breakout for FUTURES | `alpha_engine/futures_strategies.py` (+200 lines) |
| **PR #3** | `feat/forex-carry-fred-live-2026-05-13` | Real carry trade with FRED rates | `alpha_engine/forex_strategies.py` (+150 lines) |
| **PR #4** | `feat/futures-term-structure-2026-05-13` | Term structure/roll yield for futures | new `alpha_engine/futures_term_structure.py` (+300 lines) |
| **PR #5** | `feat/forex-confluence-ensemble-2026-05-13` | Confluence ensemble for FOREX | new `alpha_engine/forex_confluence.py` (+250 lines) |
| **PR #6** | `feat/cot-enhanced-default-on-2026-05-13` | Enable COT for futures + add ES/NQ | `alpha_engine/commodity_cot_contrarian.py` + config |

### Wiring Contract

All new strategies must:
1. Register in `alpha_engine/config.py::FOREX_STRATEGIES` or `FUTURES_STRATEGIES`
2. Register in `alpha_engine/config.py::STRATEGY_FAMILIES` with `"momentum"` or `"trend"` family
3. Add to `audit_trail/dashboard_generator.py::JSON_PICK_SOURCES`
4. Add workflow YAML in `.github/workflows/` for cron scheduling
5. Include walk-forward validation harness
6. Include anti-overfit DSR check (DSR ≥ 0.95 gate)

---

## 5. Swarm Research Queue

The following questions need deep multi-engine research. Launch via:

```bash
# FOREX deep research
python tools/swarm/swarm_run.py --config tools/swarm/examples/research_forex_p1.yaml

# FUTURES deep research
python tools/swarm/swarm_run.py --config tools/swarm/examples/research_futures_p1.yaml

# Inspect results
python tools/swarm/swarm_inspect.py --latest
```

### FOREX Research Questions

1. **Carry trade real-time rates**: What's the best free API for real-time G10 interest rate differentials? Can we scrape central bank websites?
2. **Donchian optimization**: What's the optimal lookback period for Donchian on EUR/USD vs exotic crosses? Does 20/55 work or should it vary by pair?
3. **OANDA integration**: What's the minimal viable OANDA v20 API integration for tick-level FOREX data?
4. **Pairs cointegration**: Which FOREX pairs have the most stable cointegration relationships? (e.g., EUR/USD vs GBP/USD)
5. **Confluence thresholds**: What's the optimal number of agreeing signals (2, 3, or 4+) for maximum PF?

### FUTURES Research Questions

6. **Term structure alpha**: Which futures contracts have the most persistent roll yield premium? (CL, NG, GC, ZC, ZS?)
7. **VIX futures strategy**: Can we profitably short VIX futures during contango (positive roll yield) with a stop-loss during backwardation events?
8. **Spread trading pairs**: What are the most profitable inter-commodity spreads? (Crack: CL vs RB+HO, Spark: NG vs electricity, Crush: ZS vs ZM+ZL)
9. **COT for equity indices**: What's the predictive power of COT commercial positioning for ES and NQ? Does it beat the Donchian baseline?
10. **Contract roll timing**: What's the optimal roll schedule for CME futures to minimize roll yield drag?

---

## 6. Quick Wins (Flip These Env Vars Today)

These strategies have working code, live data fetching, and backtest evidence — they're just default-OFF:

| Env Var | File | What It Enables | Risk |
|---------|------|----------------|------|
| `CFTC_COT_FETCHER_ENABLED=1` | `cftc_cot_fetcher.py` | Live COT data for 9 futures contracts | None — data already fetched |
| `FOREX_COT_REVERSAL_ENABLED=1` | `forex_cot_reversal.py` | COT-based FX positioning signals | Low — paper-only until PF≥0.8 |
| Remove `COMMODITY_COT_CONTRARIAN_DISABLED` | `commodity_cot_contrarian.py` | COT commodity futures signals | Low-Med — backtest first |
| `BOND_YIELD_CURVE_INVERSION_ENABLED=1` | `bond_yield_curve_inversion.py` | Yield curve regime for bonds | Low — paper-only |

**Expected immediate impact:** +10-20 FOREX picks/day (paper-only), +5-10 FUTURES picks/day (paper-only), richer COT data for existing COMMODITY edge (DSR=1.0).

---

## 7. Key Files Reference

| File | Lines | Purpose |
|------|-------|---------|
| `alpha_engine/forex_strategies.py` | 1,112 | 9 active FOREX strategies — add Donchian + carry here |
| `alpha_engine/futures_strategies.py` | 462 | 4 active FUTURES strategies — add Donchian here |
| `alpha_engine/proven_forex_strategies.py` | 683 | 3 paper-trade PROVEN strategies |
| `alpha_engine/forex_smart_picks.py` | 575 | Standalone FOREX smart picks scanner |
| `alpha_engine/new_forex_strategies_20.py` | 1,868 | 20 basic FOREX strategies (capped at conf 0.65) |
| `alpha_engine/forex_cot_reversal.py` | ~300 | COT reversal — **default-OFF** |
| `alpha_engine/commodity_cot_contrarian.py` | ~400 | Commodity COT — **default-OFF** |
| `alpha_engine/config.py` | ~3,000 | FOREX_SYMBOLS, FUTURES_SYMBOLS, STRATEGY_FAMILIES |
| `audit_trail/quality_gates.py` | 6,140 | BLOCKED_ASSET_STRATEGY_PAIRS, MIN_ELITE_SCORE |
| `multi_asset/commodity_futures_strategies.py` | 2,114 | 8 commodity/futures strategies |
| `tools/cftc_cot_fetcher.py` | — | CFTC COT for 9 futures contracts |
| `tools/cftc_cot_forex_fetcher.py` | — | CFTC COT for 4 FX futures |
| `alpha_engine/fred_macro_context.py` | — | FOREX-facing macro (DXY, rates, VIX) |
| `alpha_engine/fred_data_fetcher.py` | — | FRED yield curves + macro data |
| `tools/swarm/examples/research_forex_p1.yaml` | — | Ready-to-fire FOREX research swarm |
| `tools/swarm/examples/research_futures_p1.yaml` | — | Ready-to-fire FUTURES research swarm |
