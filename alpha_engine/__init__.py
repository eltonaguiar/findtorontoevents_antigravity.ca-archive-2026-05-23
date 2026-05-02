"""Alpha Engine -- institutional-grade trading strategy infrastructure.

Modules:
- track_calculator: per-(strategy,symbol,direction) forward WR%
- statistical_rigor: PSR, DSR, bootstrap CI, MTRL
- decay_tracker: auto-demotion based on rolling Sharpe decline
- hedge_fund_quality_gate: per-asset-class quality gates
- outcome_resolver: trade outcome resolution engine
"""
from alpha_engine.track_calculator import TrackCalculator, get_track_wr, find_asymmetries
from alpha_engine.statistical_rigor import StrategyValidator, batch_validate, ValidationResult
from alpha_engine.decay_tracker import DecayTracker, StrategyStatus

__version__ = "2.0.0"
__all__ = [
    "TrackCalculator",
    "get_track_wr",
    "find_asymmetries",
    "StrategyValidator",
    "batch_validate",
    "ValidationResult",
    "DecayTracker",
    "StrategyStatus",
]
