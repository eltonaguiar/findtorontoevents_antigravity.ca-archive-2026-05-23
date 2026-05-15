---
tags: [symbols, risk-profile, stable-vs-variance]
created: 2026-05-14
related: [blocked-symbols, asset-classes]
---

# Stable vs High-Variance Symbol Analysis

## Purpose

Categorize symbols by **risk/variance profile** to inform position sizing, strategy matching, and capital allocation.

## Two-Tier Classification

| Category | Examples | Characteristics | Suitable Strategies |
|----------|----------|-----------------|---------------------|
| **STABLE** | BTC, ETH (major caps), GC=F (gold), GLD (gold ETF) | Lower intraday volatility, higher liquidity, less prone to manipulation | Trend-following, risk-management friendly, suitable for larger positions |
| **HIGH-VARIANCE** | TRX, MATIC (meme coins), KC=F (coffee), SI=F (silver), JPY crosses | Extreme moves, low liquidity, prone to whipsaws, pump-and-dump susceptible | Mean-reversion, scalping only; require tight stops, small sizing |

## Stable Assets (Safe Havens)

### BTCUSDT, ETHUSDT

- High market cap, deep order books
- Lower (but still significant) crypto volatility relative to altcoins
- Preferred base for crypto portfolio (60–80% allocation)

### GLD, GC=F

- Gold-backed instruments: low correlation to risk assets
- Safe-haven properties
- Lower ATR compared to other commodities

### Major FOREX Pairs (excluding JPY crosses)

- EURUSD, GBPUSD, USDCHF — high liquidity, tight spreads
- More stable than exotic pairs

## High-Variance Assets (Danger Zone)

### TRX, MATIC (Crypto Meme Coins)

- **Action:** PERMANENT BLOCK (see [[blocked-symbols]])
- Reason: Catastrophic losses, pump-and-dump manipulation, liquidity gaps

### KC=F (Coffee), SI=F (Silver)

- Agricultural and silver commodities: high volatility, low open interest
- Susceptible to supply-shock whipsaws
- **Action:** BLACKLIST (part of commodity bleeders)

### JPY Crosses (USDJPY, EURJPY, etc.)

- Session overlap volatility: Tokyo-London-New York handoffs
- Holiday gaps (Japanese holidays) cause unexpected slippage
- **Action:** BLOCK until session-gate mutation applied

## Position Sizing Guidelines

Based on symbol variance:

```
Stable asset (BTC, GLD, EURUSD):
  Max position: 5% of portfolio per trade
  Stop distance: 2× ATR
  Allowable drawdown: 2% per trade

High-variance asset (TRX, MATIC, KC=F):
  Max position: 0.5% of portfolio (10x smaller!)
  Stop distance: 1× ATR
  Allowable drawdown: 0.2% per trade
```

## Strategy-Symbol Matching

Match strategy type to symbol profile:

| Strategy Type | Best Symbol Profile | Avoid |
|---------------|-------------------|-------|
| Trend-following | Stable (BTC, GC=F) | High-variance (meme coins) |
| Mean-reversion | Both, but size small on high-variance | Overlay on stable assets (whipsaw risk) |
| Scalping | High-variance (tight spreads) | Stable (low intraday movement) |
| Momentum burst | High-variance (explosive moves) | Stable (slow movement) |

## Action Items

- [ ] Tag all symbols in registry as STABLE or HIGH_VARIANCE
- [ ] Enforce position size limits per category in risk engine
- [ ] Auto-block new strategy allocations to HIGH_VARIANCE symbols until risk limits raised
- [ ] Quarterly review: reclassify symbols whose volatility profile has shifted

---

*Parent: [[05-SYMBOLS/overview]]*
