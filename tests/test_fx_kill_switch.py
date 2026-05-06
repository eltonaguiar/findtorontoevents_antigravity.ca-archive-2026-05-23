
"""
Unit tests for FX Kill Switch Enforcer.

Run with: python -m pytest tests/test_fx_kill_switch.py -v
"""

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from alpha_engine.fx_kill_switch import (
    is_forex_strategy,
    check_strategy_for_kill,
    _compute_profit_factor,
    _compute_decay,
    get_killed_strategies,
    _PF_KILL_THRESHOLD,
    _DECAY_KILL_THRESHOLD,
    _MIN_TRADES_FOR_PF_KILL,
    _MIN_TRADES_FOR_ZERO_WR_KILL,
    _KNOWN_TOXIC_FOREX_STRATEGIES,
)


class TestIsForexStrategy:
    """Test FOREX strategy detection."""
    
    def test_detects_forex_in_name(self):
        assert is_forex_strategy("forex_rsi2_mean_reversion") is True
        assert is_forex_strategy("myfxbook_retail_contrarian") is True
        assert is_forex_strategy("fx_momentum_v2") is True
    
    def test_detects_currency_pairs(self):
        assert is_forex_strategy("eur_usd_breakout") is True
        assert is_forex_strategy("gbpjpy_scalp") is True
        assert is_forex_strategy("usdcad_trend") is True
    
    def test_detects_usd_strategies(self):
        assert is_forex_strategy("usd_index_trend") is True
        assert is_forex_strategy("usd_momentum") is True
    
    def test_rejects_crypto_strategies(self):
        assert is_forex_strategy("btc_momentum") is False
        assert is_forex_strategy("eth_usdt_scalp") is False
        assert is_forex_strategy("sol_breakout") is False
    
    def test_rejects_equity_strategies(self):
        assert is_forex_strategy("aapl_momentum") is False
        assert is_forex_strategy("spy_sma_cross") is False
    
    def test_rejects_commodity_strategies(self):
        assert is_forex_strategy("gold_momentum") is False
        assert is_forex_strategy("oil_mean_reversion") is False


class TestComputeProfitFactor:
    """Test profit factor calculation."""
    
    def test_basic_pf_calculation(self):
        trades = [
            {'pnl_pct': 2.0},
            {'pnl_pct': 1.5},
            {'pnl_pct': -0.5},
            {'pnl_pct': -1.0},
        ]
        pf = _compute_profit_factor(trades)
        assert pf == pytest.approx(3.5 / 1.5)
    
    def test_all_winners(self):
        trades = [{'pnl_pct': 1.0}, {'pnl_pct': 2.0}]
        pf = _compute_profit_factor(trades)
        assert pf == float('inf')


class TestCheckStrategyForKill:
    """Test kill decision logic."""
    
    def test_known_toxic_immediate_kill(self):
        for strategy in _KNOWN_TOXIC_FOREX_STRATEGIES:
            should_kill, reason = check_strategy_for_kill(strategy)
            assert should_kill is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
