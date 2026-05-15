---
tags: 
aliases: ["Portfolio Snapshot 2026 05 12 2115Est"]
created: 2026-05-14
source: reports/portfolio_snapshot_2026-05-12_2115EST.md
---

# Portfolio snapshot — 2026-05-12 21:15 EST (4 paper accounts)

Captured from TV CDP. 22 active positions + V4 9 pending LIMITs.

## Aggregate

| Account | Balance | Equity | Realized | Unrealized | Active | Margin used |
|---|---|---|---|---|---|---|
| theswarm | $100,234 | $100,308 | +$234 | +$74 | 15 | $27,242 |
| zerounderscore | $95,323 | $95,405 | -$4,676 | +$81 | 4 | $4,768 |
| The Leap Crypto | $100,069 | $100,112 | +$69 | +$42 | 3 | $910 |
| V4 | $1,022 | $1,025 | +$22 | +$3.82 | 1 + 9 pending | $160 + $811 res |
| **TOTAL** | **$296,648** | **$296,850** | **-$4,351** | **+$200** | **23 + 9 pending** | **$33k** |

Unrealized across all accounts net +$200. Realized historical -$4,351 dominated by pre-session zerounderscore drawdown.

## theswarm — 15 positions

Winners (PnL > +$25):
- BINANCE:RUNEUSDT Long +$74.99 (+5.10%) ★★ — biggest winner
- NASDAQ:TSLA Short +$110.34 (+2.75%) ★★ — biggest dollar
- BINANCE:ADAUSDT Short +$49.49 (+1.62%) ★
- BINANCE:BNBUSDT Long +$27.69 (+2.79%) ★
- AMEX:GLD Long +$26.28 (+0.51%)

Losers (PnL < -$15):
- BINANCE:DOTUSDT Short -$64.49 (-3.22%) ✗ biggest drag
- NASDAQ:TLT Long -$40.98 (-0.53%)
- CME_MINI:MES1! Short -$36.25 (-0.10%)
- BINANCE:DOGEUSDT Short -$29.43 (-0.99%)
- NASDAQ:NVDA Short -$21.42 (-0.54%)
- BINANCE:POLUSDT Short -$16.50 (-1.12%)

Marginal:
- BINANCE:BTCUSDT Long +$2.50, AMZN +$0.77, AUDJPY -$4.57, USDCAD -$3.98

Direction split: 7 LONG / 8 SHORT. Mostly balanced.

## zerounderscore — 4 positions

| Sym | Side | Entry | Last | PnL | % |
|---|---|---|---|---|---|
| NYSE:LLY | Long | 958.45 | 989.87 | +$31.42 | +3.28% ★ |
| BINANCE:ADAUSDT | Short | 0.2785 | 0.2738 | +$61.09 | +1.69% ★ |
| BINANCE:ARBUSDT | Long | 0.1394 | 0.1400 | +$15.60 | +0.43% |
| NYSE:BAC | Long | 51.22 | 50.78 | -$26.40 | -0.86% |

Direction: 3 LONG / 1 SHORT. LLY mega-cap healthcare = standout.

Note: ONDO + APT picks from Round 1 are no longer in active table — either hit TP/SL or filled out via prior cleanup.

## The Leap Crypto — 3 positions (Coinbase USDC perps)

All 3 in green:
- COINBASE:ETHUSDC.P Short +$20.77 (+0.69%) ★
- COINBASE:DOGEUSDC.P Long +$14.76 (+0.74%)
- COINBASE:BTCUSDC.P Short +$7.37 (+0.18%)

Macro thesis (BTC topping in $79-84k range) playing out — short BTC + ETH winning, DOGE alt-beta diversifier hedging.

## V4 — 1 active + 9 LIMITs pending

Active:
- NYSE:KO Long 2 @ 78.12, last 80.03, +$3.82 (+2.44%)

Pending LIMITs (fill at Wed open):
- Value batch (round 2): F, VZ, PFE, USB, UNM, KMI
- Edge batch (round 3): CORN, DBA, SOFI

Will fill at Wed Apr 13 9:30 EST open IF limit prices hit.

## Key observations

1. **Short-bias still winning > long-bias.** TSLA-S ($110), ADA-S theswarm ($49) + ADA-S zerounderscore ($61) + ETH-S Leap ($20) + BTC-S Leap ($7) = ~$248 from shorts. Compared to RUNE-L ($75) + BNB-L ($27) + LLY-L ($31) + GLD-L ($26) + DOGE-L Leap ($14) = ~$173 from longs. Shorts contributing 59% of unrealized winners.

2. **DOT-S theswarm is the dominant drag** (-$64). DOT-S thesis was "lagging L1 no narrative" but price moved 1.337 → 1.380 (+3.2%). The stop at 1.404 is 2 cents away. Worth tightening SL or closing now.

3. **TLT-L theswarm slow bleed** (-$41 / -0.53%). Bond thesis "ISM<50 precedes Fed pivot" not playing — TLT closed at 84.99 vs 85.45 entry. SL 82.99 = 2.4% away. Time decay risk if Fed delays cuts further.

4. **MES-S theswarm slow bleed** (-$36 / -0.10%). Equity hedge against the EQUITY longs in book. Trading slightly red but SPY hasn't broken in either direction yet.

5. **Leap Crypto is the cleanest book** — 3/3 in green, BTC topping thesis intact, ~$42 unrealized on $910 margin = 4.6% return on capital deployed.

6. **zerounderscore LLY pick** (+$31 on 1 share) is the standout — healthcare quality at scale, +3.28% one position. May be peer-added (wasn't in my session's slate).

7. **V4 utilization 95%** — tight. Should leave it as-is until Wed fills settle, then re-evaluate.

## What's about to break

- DOT-S theswarm: -3.22% on -2.0 max-acceptable, SL 2¢ away → likely stops out tomorrow if DOT continues up
- DOGE-S theswarm: -0.99% but DOGE has been ripping; positions could converge to SL
- NVDA-S theswarm: -0.54% but bullish equity regime; risk skewed against the short
- POL-S theswarm: -1.12% and POL has been treading water; small loss but small position

## Pending swarm second opinion

Dispatched general-purpose agent with full state + market context + memory rules. Awaiting close/hold/add per-position verdict + top-3 ADD candidates + portfolio-direction assessment + honest swarm-methodology verdict.
