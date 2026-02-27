"""
Baby Strat Testing Utilities
============================

STANDARD TESTING FRAMEWORK - Use these functions, don't create your own!

This module provides standardized testing functions for all Baby Strategies.
AI agents should import and use these functions rather than creating custom testing code.

Usage:
    from incubator.testing import run_tier1_backtest, run_tier2_backtest, check_pass_criteria
    
    # Test your strategy
    result = run_tier1_backtest(MyStrategy, 'BTC/USDT', '1h')
    passed, reasons = check_pass_criteria(result)
"""

from .backtest_utils import (
    run_tier1_backtest,
    run_tier2_backtest, 
    run_full_backtest,
    check_pass_criteria,
    load_data,
    get_all_pairs,
    get_tier1_pairs,
    get_timeframes,
    PASS_CRITERIA
)

from .parallel_utils import (
    claim_strategy,
    release_claim,
    get_worker_id,
    is_strategy_claimed
)

__all__ = [
    'run_tier1_backtest',
    'run_tier2_backtest',
    'run_full_backtest',
    'check_pass_criteria',
    'load_data',
    'get_all_pairs',
    'get_tier1_pairs',
    'get_timeframes',
    'PASS_CRITERIA',
    'claim_strategy',
    'release_claim',
    'get_worker_id',
    'is_strategy_claimed'
]
