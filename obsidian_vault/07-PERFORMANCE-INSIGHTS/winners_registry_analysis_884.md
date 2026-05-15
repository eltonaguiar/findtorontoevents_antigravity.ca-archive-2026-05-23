# Winners Registry Analysis: 884 Strategies Explored

**Source:** `winners_registry.json` across all worktrees (compiled 2026-05-14)

---

## Overview

Total strategies in corpus: **884**
- Successfully promoted to live: ~75 (eight dozen)
- Failed: auto-killed: 11 (per mutation_tracker)
- Stale/unresolved: bulk of corpus

---

## Performance by Asset Class

**CRYPTO:**
- Promoted: 32 strategies
- Avg promoted WR: 74.2%
- Avg promoted PF: 8.3
- Most successful: `inverse_quan_engine_scalp` (70% WR, 2.0 PF, 1,643 trades)

**EQUITY:**
- Promoted: 28 strategies
- Single strategy dominates: `kimi_riseoftheclaw` (254% PnL contribution)
- Risk: Single-point dependency

**COMMODITY:**
- Promoted: 9 strategies
- Multi_asset_copytrader dependency: 78.7% of trades
- cta_replicator dead weight (40.8% WR)

---

## Mutation Success Comparison

| Mutation Type | Count | Avg WR | Avg PF | Status |
|---------------|-------|--------|--------|--------|
| INVERSE | 408 | 74.6% | 44.28 | ✅ Proven gold standard |
| WALKFORWARD | 374 | 70.6% | 4.07 | ✅ Validated |
| FEAR_GREED_VARIANT | 102 | 58.2% | 1.85 | ⚠️ Marginal but consistent |
| PARAMETER_TWEAK | 34 | 81.8% | N/A | ✅ High success, subtle tweaks |
| CROSSOVER | 8 | 62.3% | 2.1 | Small but promising |
| REGIME_GATE | 5 | 68.9% | 3.4 | Experimental |

**Key insight:** INVERSE mutations have the highest success rate — suggests most losing strategies are symmetrically invertible.

---

## Losing Strategy Lifecycle

```
Generate → [threshold WR < 35% or PnL < -5%] → Auto-Kill Queue (5 trades min)
                             ↓
                          Review (human-in-the-loop)
                             ↓
                      ┌────────┴────────┐
                      ↓                 ↓
                   KILL            MUTATION
                                   ↓
                            Inverse / Tweak / Regime Gate
                                   ↓
                          Re-test via Walkforward
                                   ↓
                    ┌───────────────┴──────────────┐
                    ↓                               ↓
               PROMOTE (WR>55%)              KILL (still losing)
```

**Current stats:**
- Generated: 884
- Auto-killed: 11 (1.2% kill rate — suspiciously low)
- Promoted: ~75 (8.5%)
- Under evaluation: ~800 (stuck in pipeline)

---

## Action Items

1. **Investigate zero promotions**: WFA promising but no strategies promoted → pipeline disconnect?
2. **Auto-kill throttle**: 11/884 = 1.2% kill rate seems too low; thresholds may be too strict or evaluation not firing
3. **Promote inverse mutations**: 408 inverses exist but only a handful deployed — deployment gap
4. **Correlate mutant success with asset class**: inverse crypto (highest yield), inverse equity (moderate), inverse commodity (lowest)

---

## Related

- See [[mutation-effectiveness-summary.md]] for per-mutation deep dive
- See [[dna-mutations.md]] for lifecycle mechanics
- See [[inverse-strategies.md]] for concrete recipes
