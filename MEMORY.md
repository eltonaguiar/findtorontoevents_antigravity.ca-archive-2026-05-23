# MEMORY

- Added caching of OHLCV data to local CSV files to reduce API calls.
- Implemented concurrent processing of multiple crypto pairs using ThreadPoolExecutor for predictions and backtests.
- Integrated Python logging for better traceability and error handling.
- Updated imports to include concurrent.futures and logging.
- Refactored run_predictions and run_backtests to use parallel execution and logging.
- Added cache directory creation and ensured data persistence.
- Long-term crypto mission: judge pick quality against the true hourly crypto winners, with a wider liquid universe and hindsight reverse-engineering of better entries and TP/SL templates.
