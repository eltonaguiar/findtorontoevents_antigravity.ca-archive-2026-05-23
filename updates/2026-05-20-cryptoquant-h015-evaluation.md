# H-015 CryptoQuant Exchange-Flow API: Cost-Benefit Evaluation

**Date:** 2026-05-20  
**Session:** Buffy (DeepSeek v4 Pro)  
**Decision Context:** Whether to purchase CryptoQuant exchange-flow API ($30-200/mo) to unlock H-015 (exchange netflow cross-sectional) — the highest-upside CRYPTO signal after 9 free-data hypotheses were killed by sign instability

---

## 1. What H-015 Proposes

| Field | Value |
|-------|-------|
| Asset class | CRYPTO |
| Family | exchange_netflow_cross_sectional |
| Signal | Per-coin `netflow_z` = strictly-past 30-day z-score of (exchange inflow - outflow). Each day rank ~10 majors: LONG the 2 with largest OUTFLOW (accumulation), SHORT the 2 with largest INFLOW (distribution). Market-neutral daily-rebalanced spread. |
| Required data | Exchange-attributed wallet flow (labeling which wallets belong to Binance, Coinbase, etc.) for BTC, ETH, SOL, BNB, XRP, ADA, AVAX, LINK, DOGE, LTC |
| Data source needed | CryptoQuant Advanced/Pro tier or Glassnode Standard tier |

---

## 2. What We Already Know From Free Data

**H-019 already tested the SAME economic prior** (exchange netflow cross-sectional) using free Dune Analytics `cex.flows` Spellbook data — 12 EVM coins, ~18 months, 5409 resolved coin-day records:

| Metric | H-019 (Free Dune cex.flows) |
|--------|---------------------------|
| Windows scored | 37 |
| Strong windows (|eff|≥0.30) | 12 |
| Sign stability | 11 positive / 1 negative → FAILS same-sign |
| is_admissible() | **False** |
| Gross edge per trade | **3.385 bps** |
| Net edge after 30bps cost | **-26.615 bps** |
| Cost survival | **-786%** (30 bps cost >> 3.4 bps gross) |
| Verdict | REJECTED — harness kill #10 |

**Key insight:** The exchange netflow signal is directionally weak (WR=48.5% pooled) and economically thin. 3.4 bps gross edge per trade cannot clear a 30 bps round-trip cost even if the sign were perfectly stable.

---

## 3. What CryptoQuant Would Add

| Dimension | Free Dune cex.flows | CryptoQuant Pro ($200/mo) |
|-----------|---------------------|---------------------------|
| Wallet attribution quality | Spellbook community-labeled (<1yr history) | CryptoQuant proprietary labeled (5yr+ history) |
| Non-EVM coverage | EVM only (no BTC, SOL, XRP) | BTC, ETH, SOL, BNB, XRP, ADA, all majors |
| History depth | ~18 months | 5+ years |
| Data latency | 24h lag | Near-real-time |
| Exchange reserve data | Not available | Available (total exchange balances) |
| Spot inflow/outflow | Available | Higher fidelity |
| Additional signals | None | Exchange reserve, whale ratio, MVRV, SOPR, funding rates |

---

## 4. Cost-Benefit Analysis for H-015 Specifically

### Scenario A: Optimistic (CryptoQuant doubles the gross edge)

If better wallet attribution and non-EVM coverage (BTC/SOL which are the highest-volume coins) doubles the gross edge from 3.4 bps to **~7 bps**:
- Net edge: 7 - 30 = **-23 bps** after round-trip cost
- Cost survival: 0% (still negative)
- **Verdict: Still fails the cost gate**

### Scenario B: Very optimistic (3x gross, 10 bps)
- Net edge: 10 - 30 = **-20 bps**
- **Verdict: Still fails**

### Scenario C: Unrealistic (10x gross, 34 bps)
- Net edge: 34 - 30 = **+4 bps**
- Cost survival: ~12% (needs 60%)
- **Verdict: Still fails both harness and cost gate**

**Fundamental problem:** Even with perfect data, the cross-sectional exchange-flow spread is an ultra-thin signal (single-digit bps per day) that cannot survive 30 bps crypto round-trip costs. The mechanism is real (transfers to exchanges DO precede selling) but the alpha is arbitraged down to institutional levels where the edge is 1-3 bps — only viable with sub-5bps institutional fee tiers.

---

## 5. But: CryptoQuant Has Value Beyond H-015

While H-015 alone does NOT justify the purchase, CryptoQuant Pro data enables:

| Use Case | Value |
|----------|-------|
| **Exchange reserve trends** (BTC on exchanges rising/falling) | Macro regime filter: bull market = declining exchange reserves |
| **Whale ratio** (top-10 inflow share) | Whale distribution detection — useful as a risk-off gate |
| **Funding rate aggregation** across exchanges | Already have this for free from Binance, but cross-exchange view adds robustness |
| **MVRV Z-score** (market-value-to-realized-value) | Top/bottom cycle detection — replaces free altcoin season indicators |
| **SOPR** (spent output profit ratio) | Could power H-018 retest with Glassnode alternative |
| **Exchange netflow as regime gate** | Rather than a directional signal, use netflow direction as a risk-on/risk-off filter for OTHER crypto strategies |

---

## 6. Alternative: Glassnode Standard ($29/mo)

Glassnode Standard at $29/mo offers:
- Realized profit/loss and SOPR for BTC+ETH (free tier), 8+ assets on Standard
- Exchange balances and net position change
- MVRV, NUPL, reserve risk
- Better academic pedigree (Liu & Tsyvinski 2021, Checkmate 2021)

**Glassnode at $29/mo is a better value proposition** than CryptoQuant at $200/mo for the specific use of exchange-flow / on-chain signals. For H-018 (SOPR cross-sectional) and potential SOPR-based regime filters, Glassnode is the more cost-effective feed.

---

## 7. Recommendation

### For H-015 specifically: **DO NOT BUY**

The free-data test (H-019) conclusively showed the exchange netflow cross-sectional signal is too thin (3.4 bps gross) to survive crypto round-trip costs (30 bps). Paid data at any price cannot fix this structural cost-math problem. H-015 should be moved from `UNTESTED` to `NOT_VIABLE — cost-gate impossible at retail fee tiers`.

### For CRYPTO edge hunting broadly: **CONSIDER Glassnode Standard at $29/mo**

Glassnode unlocks:
1. **H-018 retest** with real SOPR/realized-profit data (registered construction)
2. **Regime filters** (MVRV Z-score, NUPL, exchange reserve delta) to gate existing crypto strategies — potentially improving the 0/9 kill streak by keeping strategies out of hostile regimes
3. **Lower cost** ($29/mo vs $200/mo) makes it a low-risk experiment

### If the operator wants CryptoQuant specifically:
- **Start with Basic tier ($30/mo)** to evaluate data quality
- Use it for regime detection (exchange reserves, whale ratio), not for directional alpha
- Only upgrade to Pro ($200/mo) if Basic-tier data produces a measurable improvement in live crypto strategy win rates over a 60-day shadow period

---

## 8. Bottom Line

| Question | Answer |
|----------|--------|
| Does H-015 justify CryptoQuant? | **No** — signal too thin, pre-tested on free data |
| Is exchange-flow data useful at all? | Yes, as a **regime filter**, not a directional signal |
| Best paid-data option for CRYPTO? | **Glassnode Standard $29/mo** — lower cost, SOPR+H-018, regime metrics |
| Next step | Operator decision on Glassnode $29/mo trial. If yes: pre-register Glassnode-based regime gate hypothesis, shadow-test for 60 days |
