"""
Strategy Guard - Prevents disabled strategies from generating picks
Reads from stabilization/disabled_strategies.json
"""

import json
from pathlib import Path
from functools import wraps
from datetime import datetime

DISABLED_FILE = Path("stabilization/disabled_strategies.json")


def get_disabled_strategies():
    """Load list of disabled strategy names"""
    if not DISABLED_FILE.exists():
        return set()
    
    try:
        with open(DISABLED_FILE, 'r') as f:
            data = json.load(f)
        return set(data.get("disabled", []))
    except Exception:
        return set()


def is_strategy_disabled(strategy_name):
    """Check if a strategy is disabled"""
    disabled = get_disabled_strategies()
    return strategy_name in disabled


def filter_strategies(strategy_dict):
    """Filter out disabled strategies from a dictionary"""
    disabled = get_disabled_strategies()
    filtered = {k: v for k, v in strategy_dict.items() if k not in disabled}
    removed = [k for k in strategy_dict if k in disabled]
    return filtered, removed


def log_filtered_strategies(removed):
    """Log which strategies were filtered out"""
    if removed:
        print(f"[GUARD] Filtered {len(removed)} disabled strategies: {', '.join(removed)}")


class StrategyGuard:
    """Context manager for strategy filtering"""
    
    def __init__(self, strategies_dict):
        self.original = strategies_dict.copy()
        self.filtered, self.removed = filter_strategies(strategies_dict)
    
    def __enter__(self):
        if self.removed:
            print(f"[STRATEGY GUARD] {len(self.removed)} strategies disabled: {self.removed}")
        return self.filtered
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass  # No cleanup needed


# The 9 strategies disabled by emergency triage
DISABLED_BY_TRIAGE = {
    "double_top_bottom_detector",
    "halloween_effect",
    "monthly_seasonality",
    "fourier_cycle_detector",
    "smart_money_fvg",
    "m2_liquidity_lag",
    "price_touch_recurrence",
    "cross_sectional_momentum",
    "community_ict_fvg_selective"
}
