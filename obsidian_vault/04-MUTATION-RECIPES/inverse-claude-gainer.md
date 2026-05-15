---
tags: [mutation-recipe, inverse-example, claude-gainer]
created: 2026-05-14
related: [claude-gainer-family, inverse-strategies]
---

# Recipe: inverse_claude_gainer

## Strategy Profile

- **Name:** inverse_claude_gainer_1h
- **Parent:** claude_gainer_1h (hourly timeframe variant)
- **Mutation:** INVERSE
- **Win Rate:** 78.7%
- **Trades:** Not disclosed (likely moderate frequency)
- **Status:** PROVEN inverse variant

## Parent Context

Claude Gainer strategies are part of the broader claude_gainer family (see [[claude-gainer-family]]). The "1h" suffix indicates 1-hour timeframe.

Parent claude_gainer_1h likely:
```
Signal: Long if fear_greed < 40 AND volume surge > 2x avg
         Short if fear_greed > 60 AND volume surge > 2x avg
```

Inverse flips directional calls while keeping volume surge filter intact.

## Why This Works

Claude Gainer appears to be a **fear/greed sentiment + volume surge** strategy. Original likely goes LONG on panics (fear) and SHORT on euphoria (greed). If that logic is inverted, inverse becomes LONG on greed, SHORT on fear — which statistically may work better in sustained trends.

## Application Pattern

Take any claude_gainer_X variant and apply inverse:

```
1. claude_gainer_st  (short-term)
   → inverse_claude_gainer_st

2. claude_gainer_1h  (hourly)
   → inverse_claude_gainer_1h (78.7% WR proven)

3. claude_gainer_4h  (4-hour)
   → inverse_claude_gainer_4h (if exists, validate)
```

## Deployment Path

1. Generate inverse variants of ALL claude_gainer family strategies
2. Run walkforward (3 windows)
3. Forward test 30 days
4. Promote if WR > 55% AND PF > 1.5

## Note on Revival

Original claude_gainer_st was marked killed (stale data), then revived when fresh analysis showed 66.7% WR on 81 trades. This shows:
- Stale kills are reversible
- Claude Gainer family has surviving members worth keeping

---

*Parent: [[04-MUTATION-RECIPES/overview]] — Related: [[03-STRATEGIES/claude-gainer-family]]*
