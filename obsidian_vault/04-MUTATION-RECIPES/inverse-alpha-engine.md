---
tags: [mutation-recipe, inverse-specific, alpha-engine-target]
created: 2026-05-14
related: [alpha-engine-crisis, inverse-quan-engine-scalp, asset-classes/crypto]
---

# Recipe: inverse_alpha_engine

## Parent Strategy

- **Name:** alpha_engine
- **Asset class:** CRYPTO (primary), also used in EQUITY, FOREX
- **Performance:** WR 34.5%, P&L -51.64%
- **Status:** KILL (auto-kill thresholds met)

## Mutation Type

INVERSE — flip all directional signals

## Transformation Specification

### Step 1: Extract Signal Logic

From alpha_engine codebase (hypothetical):

```python
def alpha_engine_signals(df):
    signals = {}
    for ts, row in df.iterrows():
        if row['rsi'] < 30 and row['volume'] > threshold:
            signals[ts] = {"direction": "LONG", "confidence": 0.8}
        elif row['rsi'] > 70 and row['macd'] < 0:
            signals[ts] = {"direction": "SHORT", "confidence": 0.7}
        # etc.
    return signals
```

### Step 2: Invert Direction

```python
def inverse_alpha_engine_signals(df):
    signals = {}
    for ts, row in df.iterrows():
        # FLIP EVERYTHING
        if row['rsi'] < 30 and row['volume'] > threshold:
            signals[ts] = {"direction": "SHORT", "confidence": 0.8}  # LONG→SHORT
        elif row['rsi'] > 70 and row['macd'] < 0:
            signals[ts] = {"direction": "LONG", "confidence": 0.7}   # SHORT→LONG
        # Keep parameters (RSI thresholds, volume threshold) IDENTICAL
    return signals
```

### Step 3: Retain Original Parameters

DO NOT change:
- RSI thresholds (30, 70)
- Volume multiplier
- MACD settings
- Stop-loss positions (% or ATR-based)
- Take-profit ratios

Only flip **direction**, nothing else.

## Action Items (Deployment Checklist)

- [ ] Generate inverse_alpha_engine strategy record in Winners Registry
- [ ] Parent ID: alpha_engine (lineage tracking)
- [ ] Mutation type: INVERSE
- [ ] Asset class: CRYPTO (primary), tag: CRYPTO,POSITION_INVERSE
- [ ] Enforce blacklist: TRXUSDT, MATICUSDT blocked at resolver level
- [ ] Run walkforward analysis (3× 30-day OOS windows)
- [ ] Forward test in sandbox for 30 days minimum
- [ ] Promotion check: WR>55%? PF>1.5? trades≥100?
- [ ] If promoted: allocate 10% of crypto capital initially

## Expected Performance (Prior from Inverse Population)

Based on 408-inverse-strategy population:

- **95% CI for WR:** [72%, 77%]
- **95% CI for PF:** [42, 46]
- **Expected trades:** 1,500+ (inherits alpha_engine activity level)

## Success Criteria (Go/No-Go)

- **Go:** WR ≥ 55% AND PF ≥ 1.5 AND max DD < 20% on forward test → PROMOTE → allocate 10%
- **Hold:** WR 50–55% on forward test → extend forward test another 30 days
- **No-Go:** WR < 50% on forward test → KILL inverse_alpha_engine, try other mutation (e.g., threshold tweak combined with inverse?)

## Related

- [[inverse-quan-engine-scalp|Proven inverse implementation — use as template]]
- [[asset-classes/CRYPTO|Crypto audit context]]
- [[05-SYMBOLS/blocked-symbols|Ensure TRX/MATIC blocked]]

---

*Parent: [[04-MUTATION-RECIPES/overview]] — Target: [[alpha-engine-crisis]]*
