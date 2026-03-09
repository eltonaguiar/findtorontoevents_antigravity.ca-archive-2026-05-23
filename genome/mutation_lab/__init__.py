"""Mutation Lab — Strategy evolution pipeline.

SCOUT -> MUTATE+BACKTEST -> PROMOTE pipeline that backtests all DNA
mutations on real Binance 4h klines before they go live.

Stages:
  1. SCOUT:   Query audit DB for top-15 winners & bottom-15 losers
  2. MUTATE:  Generate mutations (A=amplify, B=flip, C=fix) and backtest
              each on BTCUSDT, ETHUSDT, SOLUSDT (750 bars of 4h data)
  3. PROMOTE: Apply quality gates, register winners in strategy_registry.db,
              write final picks to genome/data/mutation_lab_picks.json

Quality gates: WR >= 45%, Sharpe >= 0.5, max_dd < 20%, min_trades >= 5
"""

__version__ = "2.0.0"
