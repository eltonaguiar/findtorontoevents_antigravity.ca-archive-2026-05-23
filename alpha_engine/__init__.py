"""
Alpha Engine - Multi-Strategy Quantitative Research Platform

A Renaissance-grade research system for discovering, validating, and deploying
alpha-generating strategies with robust risk controls.

Modules:
    data        - Data loaders (price, fundamentals, macro, sentiment, insider)
    features    - Feature factory (14 factor families)
    strategies  - Strategy generators (rules, ML, hybrid)
    backtest    - Backtesting engine with realistic costs
    validation  - Walk-forward, purged CV, Monte Carlo, stress tests
    ensemble    - Meta-learner and regime-aware allocation
    reporting   - Report generation and pick lists
"""

__version__ = "1.0.0"
__author__ = "Alpha Architect"

# Export newly added strategy classes for external discovery
from alpha_engine.options_volatility_strategies import OptionsVolatilityStrategy
from alpha_engine.defi_yield_farming import DeFiYieldFarmingStrategy
from alpha_engine.nft_momentum import NFTMomentumStrategy
from alpha_engine.news_sentiment_strategies import NewsSentimentStrategy
from alpha_engine.cross_chain_dex_arbitrage import CrossChainDEXArbitrageStrategy

# RL adaptive baby strategy and risk‑parity optimizer
from baby_strategies.rl_adaptive_strategy import RLAdaptiveStrategy
from crypto_portfolio_optimizer.optimizer import RiskParityOptimizer
