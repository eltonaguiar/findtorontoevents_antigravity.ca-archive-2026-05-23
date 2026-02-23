# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-23)

**Core value:** Generate crypto trading picks that consistently beat the market (Sharpe > 2) through rigorous, research-driven ML — not more strategies, but better ones proven by research
**Current focus:** Phase 1 - Audit and Data Foundation

## Current Position

Phase: 1 of 5 (Audit and Data Foundation)
Plan: 1 of 2 in current phase
Status: In progress
Last activity: 2026-02-23 — Plan 01-01 (Audit) completed

Progress: [█░░░░░░░░░] 10%

## Performance Metrics

**Velocity:**
- Total plans completed: 1
- Average duration: ~15 min
- Total execution time: ~0.25 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| Phase 1 | 1 | ~15 min | ~15 min |

**Recent Trend:**
- Last 5 plans: 01-01
- Trend: Starting

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- [Roadmap]: New system vs. improve existing — clean slate chosen; existing systems have too much accumulated complexity
- [Roadmap]: Research-first approach — current systems built feature-first which led to overfitting
- [Roadmap]: Phase 4 (Gainer Detector) depends on Phase 2 not Phase 3 — shares the validation framework but not model training
- [01-01]: All existing crypto ML models discarded — no OOS edge confirmed
- [01-01]: Root cause of v1.2 failure: validation-production gap (validation existed but never gated picks)
- [01-01]: Label construction broken: adaptive positive rate → 45-50% positive labels → coin flip targets
- [01-01]: Reuse: advanced_validation.py, feature_engine.py helpers, realistic_backtester.py, slippage map
- [01-01]: Rebuild: label construction (fixed threshold), pick gate (DSR+CPCV required), timeframes (1h/4h only, drop 15m)
- [01-01]: Only proven signal in codebase: Connors RSI-2 on SPY/QQQ (equity); BTC borderline (p=0.009)

### Pending Todos

None yet.

### Blockers/Concerns

- [Phase 2]: Walk-forward CPCV config (n_splits, embargo length) for 1h crypto data needs empirical calibration during implementation
- [Phase 2]: Fear/Greed historical point-in-time validity needs explicit check — may not be usable for training if values are retroactively revised
- [Phase 3]: GitHub Actions 6h training limit — benchmark on 5 pairs before expanding to 10

## Session Continuity

Last session: 2026-02-23
Stopped at: Completed 01-01-PLAN.md (audit complete, AUDIT.md written, commit 90f6834e)
Resume file: None
