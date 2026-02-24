"""
Conservative risk management for ML Battleground.
- 2% risk per trade
- 10% max portfolio drawdown circuit breaker
- Max 5 concurrent positions
- Fractional Kelly (0.25x) sizing
"""
import numpy as np


MAX_RISK_PER_TRADE = 0.02
MAX_DRAWDOWN = 0.10
MAX_CONCURRENT = 5
KELLY_FRACTION = 0.25
MIN_POSITION_SIZE = 0.005  # 0.5% minimum


def position_size(
    win_rate: float,
    avg_win: float,
    avg_loss: float,
    confidence: float = 1.0,
    capital: float = 10000.0,
) -> float:
    """Fractional Kelly position sizing. Returns fraction of capital."""
    if avg_loss <= 0 or avg_win <= 0 or win_rate <= 0 or win_rate >= 1:
        return MIN_POSITION_SIZE

    b = avg_win / avg_loss
    kelly_full = (win_rate * b - (1 - win_rate)) / b
    if kelly_full <= 0:
        return MIN_POSITION_SIZE

    sized = kelly_full * KELLY_FRACTION * confidence
    return max(MIN_POSITION_SIZE, min(sized, MAX_RISK_PER_TRADE))


def can_open_trade(
    active_count: int,
    current_drawdown: float,
) -> tuple[bool, str]:
    """Check if we're allowed to open a new position."""
    if active_count >= MAX_CONCURRENT:
        return False, f"max concurrent positions ({MAX_CONCURRENT}) reached"
    if current_drawdown >= MAX_DRAWDOWN:
        return False, f"drawdown circuit breaker ({MAX_DRAWDOWN:.0%}) triggered"
    return True, "ok"


def calculate_drawdown(equity_curve: list[float]) -> float:
    """Current drawdown from peak."""
    if not equity_curve or len(equity_curve) < 2:
        return 0.0
    peak = max(equity_curve)
    current = equity_curve[-1]
    if peak <= 0:
        return 0.0
    return (peak - current) / peak
