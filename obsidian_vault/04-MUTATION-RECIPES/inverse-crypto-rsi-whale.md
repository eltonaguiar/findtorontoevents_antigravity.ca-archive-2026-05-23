---
tags: [mutation-recipe, inverse-example, crypto, rsi]
created: 2026-05-14
related: [inverse-strategies, asset-classes/crypto]
---

# Recipe: inverse_crypto_rsi_whaleconfirmed_v1

## Strategy Profile

- **Name:** inverse_crypto_rsi_whaleconfirmed_v1
- **Parent:** crypto_rsi_whaleconfirmed_v1
- **Mutation:** INVERSE
- **Win Rate:** 81.8%
- **Asset class:** CRYPTO
- **Special feature:** Whale transaction confirmation filter (likely on-chain data)

## Parent Logic Hypothesis

crypto_rsi_whaleconfirmed_v1 probably combines:
1. RSI threshold signals (overbought/oversold)
2. Whale transaction detection (large wallet movements)
3. Confirmation logic: only trade if whale activity aligns with RSI signal

Example parent:
```
IF RSI < 30 AND whale_buy_volume > threshold THEN LONG
IF RSI > 70 AND whale_sell_volume > threshold THEN SHORT
```

Inverse flips to:
```
IF RSI < 30 AND whale_buy_volume > threshold THEN SHORT  (counterintuitive)
IF RSI > 70 AND whale_sell_volume > threshold THEN LONG   (fade whales)
```

**Interpretation:** Whales often geticted in counter-trend moves; inverse fades whale-heavy periods.

## Why 81.8% WR Is Exceptional

- Indicates strong contrarian edge against smart-money flows
- Whale confirmation filter likely reduces false signals
- RSI provides mean-reversion baseline; inverse amplifies by opposing whale consensus

## Deployment Checklist

- [ ] Verify parent strategy active and WR < 40% (if not already killed)
- [ ] Generate inverse_crypto_rsi_whaleconfirmed_v1
- [ ] Enforce crypto blacklist (TRX, MATIC excluded)
- [ ] Walkforward (3 OOS windows)
- [ ] Forward test 30 days
- [ ] Metrics check: WR>55%? PF>1.5? → Promote

## Caveats

⚠️ **On-chain data dependency:** Whale detection requires blockchain API integration. Ensure inverse mutation does not break data pipeline.

⚠️ **High-frequency risk:** Whale-confirmed signals may be rare; ensure sufficient trade frequency (n≥100) before evaluation.

---

*Parent: [[04-MUTATION-RECIPES/overview]]*
