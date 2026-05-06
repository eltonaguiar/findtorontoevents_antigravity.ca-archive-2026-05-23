# Independent Swarm Analysis: Performance Trajectory + Intervention Plans
**Date:** 2026-05-06
**Context:** Claude (kimi-k2.6) previously ran two swarms on findtorontoevents.ca/audit. Buffy (Codebuff/deepseek-v4-pro) is running an INDEPENDENT swarm with bigger models (cerebras/gpt-oss-120b + inception/mercury-2) to provide orthogonal analysis.

## Mission

The audit dashboard tracks 17,000+ trades across 7 asset classes. Performance is summarily terrible outside of BOND (n=8, statistically meaningless) and COMMODITY (PF 1.08, near-breakeven). CRYPTO drags the entire system down with PF 0.49 on 15,749 closed trades.

However, we have TWO critical breakthroughs from prior swarm analysis:

1. **The -0.91 inverse backtest/forward correlation** — backtested WR is INVERSELY correlated with forward performance. Strategies that look amazing in backtest (WR 80-100%) are the WORST performers forward. Strategies with moderate backtest WR (55-70%) sometimes IMPROVE forward. This suggests systematic look-ahead bias and unrealistic assumptions in the backtesting framework.

2. **P0/P1 bugs verified independently by Buffy** — drawdown_recovery_rsi (backtest WR 100% → forward 16.7%) is STILL actively promoted with sym_track_wr=81.2% on dashboard; "super signal" picks show identical forward_wr=36.5 (suspicious); many picks lack sym_track_wr entirely.

### Current Asset Class State (live dashboard data, verified)

| Asset Class | WR | PF | Closed | Active | PnL | avgW | avgL | Expectancy |
|-------------|-----|-----|--------|--------|------|------|------|------------|
| BOND | 57.1% | 25.90 | 8 | ? | +4.9 | 1.29 | 0.07 | 0.71 |
| COMMODITY | 45.0% | 1.08 | 214 | ? | +6.5 | 0.97 | 0.74 | 0.03 |
| CRYPTO | 45.7% | 0.49 | 15,749 | ? | -25,803 | 3.53 | 6.03 | -1.66 |
| EQUITY | 37.7% | 0.70 | 611 | ? | -413.7 | 4.51 | 3.89 | -0.72 |
| ETF | 33.3% | 0.19 | 20 | ? | -25.1 | 1.16 | 3.09 | -1.67 |
| FOREX | 42.3% | 0.49 | 685 | ? | -717.0 | 2.53 | 3.75 | -1.09 |
| FUTURES | 5.9% | 0.08 | 18 | ? | -96.1 | 8.60 | 6.54 | -5.65 |

### Key Files (for reference — these are the actual codebase files)
- `alpha_engine/elite_scorer.py` — Method C scoring (P0-A + P0-B fixes applied today)
- `alpha_engine/walk_forward_backtester.py` — Walk-forward validation
- `alpha_engine/unified_backtest.py` — Unified backtest engine
- `alpha_engine/forward_validator.py` — Forward validation
- `audit_trail/quality_gates.py` — Strategy promotion/demotion gates
- `audit_trail/dashboard_generator.py` — Dashboard data generation
- `alpha_engine/check_active_picks.py` — Active pick status tracking
- `alpha_engine/smart_picks_engine.py` — Smart picks scoring
- `tools/mutation_analysis.py` — Strategy mutation analysis
- `alpha_engine/data/closed_picks.json` — Closed trade history

## Questions to Answer

### Section 1: Performance Trajectory Analysis
1. Based on the asset class data, which classes are TRENDING BETTER vs TRENDING WORSE over the last 30-90 days? (CRYPTO's avg_loss: 6.03 vs avg_win: 3.53 explains the -1.66 expectancy — this pattern persists across most classes where average losses exceed average wins even when WR is reasonable)
2. Given the r=-0.91 inverse correlation, what's the ACTUAL forward edge by asset class after stripping out overfit strategies?
3. Which asset classes show evidence of REGIME DEPENDENCY (only work in specific market conditions)?
4. For COMMODITY (nearest to Tier 2, PF 1.08, WR 45%), what specifically would push it over the line? What 5pp WR lift is needed?

### Section 2: Dead Asset Class Intervention Plans
For each asset class with PF < 1.0 (CRYPTO, EQUITY, ETF, FOREX, FUTURES), provide:
1. **Root cause diagnosis**: Why does this class fail? Is it strategy quality, market structure, data quality, or execution assumptions?
2. **Intervention plan**: Specific, actionable steps to either:
   a) Revive the class (what baseline algorithms WOULD work?)
   b) Kill and replace (what new strategies should we test?)
   c) Give up and redirect resources (which classes are hopeless?)
3. **Baseline edge research**: For each class, what are the PROVEN sources of edge in institutional trading? (e.g., FOREX has carry trade, momentum, mean reversion on specific pairs; EQUITY has value, momentum, quality factors)
4. **Resource allocation recommendation**: If we have 100 units of development effort, how should we distribute across classes?

### Section 3: Backtest Framework Root Cause Fix Verification
The prior swarm found r=-0.91. The proposed fixes are:
1. Purged K-Fold Cross-Validation with embargo
2. Realistic cost model (slippage, market impact, latency)
3. Regime-aware splits
4. Feature stability checks
5. Label leakage fix in compute_backtest_forward_correlation.py

**Independently assess**: Which of these would have the BIGGEST impact? In what ORDER should they be implemented? What are the SECOND-ORDER effects (e.g., after fixing the cost model, strategies that currently look profitable will become unprofitable — what's the net effect on system PF?)

### Section 4: Strategy × Symbol Compatibility
The prior swarm proposed building a Strategy × Symbol Compatibility Matrix using closed trade history. Independently assess:
1. Is this the right approach, or are there better alternatives?
2. What minimum sample size per cell? (prior swarm said n≥30)
3. How should we handle the cold-start problem for new symbols?
4. What's the RIGHT way to determine if edge is symbol-specific vs cross-symbol?

## Output Format
Structure your response with clear sections, severity ratings (P0/P1/P2), and SPECIFIC file references where possible. Prioritize ACTIONABLE recommendations over theoretical analysis. Be critical and independent — don't just agree with the prior swarms; find gaps in their analysis.
