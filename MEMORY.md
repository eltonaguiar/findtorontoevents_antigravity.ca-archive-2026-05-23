# MEMORY

- **Response looping rule added to AGENTS.md, SOUL.md**: Scan responses for repetitive phrasing, circular reasoning, and over-explaining. Lead with answer, provide only necessary context, then stop. Quality > quantity.

- Added caching of OHLCV data to local CSV files to reduce API calls.
- Implemented concurrent processing of multiple crypto pairs using ThreadPoolExecutor for predictions and backtests.
- Integrated Python logging for better traceability and error handling.
- Updated imports to include concurrent.futures and logging.
- Refactored run_predictions and run_backtests to use parallel execution and logging.
- Added cache directory creation and ensured data persistence.
- Long-term crypto mission: judge pick quality against the true hourly crypto winners, with a wider liquid universe and hindsight reverse-engineering of better entries and TP/SL templates.
- Copy-trading research note: BingX and MQL5 are the strongest public source families for large-scale verified trader pools. BingX exposes crypto leaderboard cards with public performance stats; MQL5 exposes forex signal cards with growth, reliability, copy price, and category listings.

- Heartbeat 2026-03-26: Detected negative average PnL across active portfolios. Triggered mutate_top_performers.py subagent to evolve new strategies based on best-performing DNA from MySQL. 64 new mutations registered into the registry.

- **Institutional Strategy Policy (Rehabilitation-First):** Never "kill" a strategy outright. Every underperformer must cycle through the 6-stage Rehabilitation Pipeline defined in `TESTING_PROTOCOL.MD` (Cross-symbol → Cross-asset → Inverse → Mutation → Regime → Crossover) before reaching the Graveyard. Evidence: `winner_pattern_precursor_inverse` = 81.2% WR, `claude_gainer_ml_inverse` = 80.0% WR.

---

## 2026-04-12: Kimi Session — Asset Class Edge & High-Conviction Pick Failure Analysis

**Deliverables:**
- `ASSET_CLASS_EDGE_ROOT_CAUSE_ANALYSIS_2026-04-12.md` — Asset class performance with n= notation
- `HIGH_CONVICTION_PICK_FAILURE_ANALYSIS_2026-04-12.md` — 6 cascading systemic failures
- `KIMI_SESSION_SUMMARY_2026-04-12.md` — Session summary
- `memory/2026-04-12-kimi-session-complete.json` — Notification (Redis fallback)

**Critical Findings:**

| Asset | n | PF | Status |
|-------|---|-----|--------|
| CRYPTO | 2,065 | 1.91 | ✅ Core edge |
| FOREX | 572 | 2.03 | ✅ Undervalued |
| EQUITY | 604 | 0.71 | ❌ Broken |
| FUTURES | 17 | 0.06 | ❌ Catastrophic |

**6 P0 Systemic Failures Causing Red Portfolios:**
1. **pnl_pct unit mixing** — Same strategy shows PF 1.24, 6.91, 15.11 (100x errors)
2. **Anti-overfit gate bypassed** — -20 penalty but picks still go live
3. **Rolling 7d decay ignored** — 10 strategies with >20% WR drops still trading
4. **Confidence paradox** — 0.90+ conf = 22.2% WR (danger), 0.75-0.79 = 87.4% WR (sweet spot)
5. **Bear suppressor toothless** — Catches ~0% in production
6. **Score inversion** — Score 80+ = -2.08%, Score 60-79 = +3.59%

**Immediate Actions Required:**
- PAUSE all picks with score >= 80
- PAUSE all picks with confidence >= 0.90
- PAUSE all picks from 10 decaying strategies (see report for list)

**Redis Broadcast:** `kimi-session-complete` (or see JSON file for fallback)
