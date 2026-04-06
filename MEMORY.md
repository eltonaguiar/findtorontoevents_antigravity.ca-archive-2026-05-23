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

- **Institutional Alpha v2 Strategy (2026-04-06):** Bridged the PnL correlation gap by shifting to **Bayesian Trust-Weighted** signals (60% weight on `trust_score`). Eliminated "Heuristic Drift" by prioritizing historical strategy-symbol affinity over raw technical scores. 
- **Institutional Alpha v2.2 (2026-04-06):** Deployed **DOW Seasonality Multipliers** (Tuesday Trend +10%, Wednesday Curse -25%, Weekend Illiquidity -15%) to `mercury2_scoring.py` based on an 1,879 closed-pick audit (Wednesday win-rate: 20.7%, Tuesday: 50.0%).
- **Multi-Asset Momentum Engine:** Activated and expanded `universe_expander.py` to support Non-Crypto assets (Stocks/ETFs) using `yfinance` for volume spike detection (>1.5x 20-day average). 
- **Kelly Sizing Integration:** Enforced Half-Kelly position sizing with institutional caps (2.0% max concentration) and volatility normalization across all asset classes to mitigate toxic asset exposure.