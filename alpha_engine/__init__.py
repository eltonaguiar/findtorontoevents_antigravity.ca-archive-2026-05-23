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

# Lazy imports -- these pull in heavy dependencies (numpy, data_providers, etc.)
# that lightweight CI scripts (momentum_catcher, hindsight_learner, etc.) don't need.
# Importing them eagerly causes "No module named numpy" in workflows that only
# install requests.  Wrap each in try/except so the package stays importable
# even when optional deps are absent.

try:
    from alpha_engine.options_volatility_strategies import OptionsVolatilityStrategy
except ImportError:
    OptionsVolatilityStrategy = None

try:
    from alpha_engine.defi_yield_farming import DeFiYieldFarmingStrategy
except ImportError:
    DeFiYieldFarmingStrategy = None

try:
    from alpha_engine.nft_momentum import NFTMomentumStrategy
except ImportError:
    NFTMomentumStrategy = None

try:
    from alpha_engine.news_sentiment_strategies import NewsSentimentStrategy
except ImportError:
    NewsSentimentStrategy = None

try:
    from alpha_engine.cross_chain_dex_arbitrage import CrossChainDEXArbitrageStrategy
except ImportError:
    CrossChainDEXArbitrageStrategy = None

try:
    from baby_strategies.rl_adaptive_strategy import RLAdaptiveStrategy
except ImportError:
    RLAdaptiveStrategy = None

try:
    from crypto_portfolio_optimizer.optimizer import RiskParityOptimizer
except ImportError:
    RiskParityOptimizer = None
