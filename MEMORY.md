# MEMORY

- Added caching of OHLCV data to local CSV files to reduce API calls.
- Implemented concurrent processing of multiple crypto pairs using ThreadPoolExecutor for predictions and backtests.
- Integrated Python logging for better traceability and error handling.
- Updated imports to include concurrent.futures and logging.
- Refactored run_predictions and run_backtests to use parallel execution and logging.
- Added cache directory creation and ensured data persistence.
