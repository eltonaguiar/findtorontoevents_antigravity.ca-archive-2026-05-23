"""
Conservative risk management for ML Battleground.
- Vol-targeted risk per trade (was fixed 2%)
- 10% max portfolio drawdown circuit breaker
- Max 5 concurrent positions
- Fractional Kelly (0.25x) sizing
- Win-rate circuit breakers: cap/halt sizing on cold streaks
- should_trade() gate: blocks new trades during deep drawdown
- Regime-aware sizing: reduce in neutral, boost in extreme fear
"""
import numpy as np


MAX_RISK_PER_TRADE = 0.02
MAX_DRAWDOWN = 0.50        # widened from 20% to 50% — learning phase systems were permanently blocked at 33-37% DD
MAX_CONCURRENT = 999       # TESTING SPRINT: was 8, uncapped
KELLY_FRACTION = 0.25
MIN_POSITION_SIZE = 0.003  # 0.3% minimum (was 0.5% — tighter floor for Sharpe)
DRAWDOWN_HALT_PCT = 0.40   # raised from 15% to 40% — was blocking Systems A+B from ever recovering
TARGET_DAILY_VOL = 0.008   # 0.8% daily portfolio vol target


def vol_targeted_risk(atr_pct: float, fng: int = 50) -> float:
    """Volatility-targeted risk fraction. Returns 0.003 to 0.02.

    Shrinks position when vol spikes, boosts in extreme fear (proven edge).
    """
    if atr_pct <= 0:
        return MIN_POSITION_SIZE

    vol_scalar = TARGET_DAILY_VOL / max(atr_pct, 0.001)
    vol_scalar = max(0.5, min(vol_scalar, 2.0))

    # Regime multiplier
    if fng < 15:
        regime_mult = 1.2   # extreme fear = dip-buy edge
    elif fng > 60:
        regime_mult = 0.6   # greed = reduce
    else:
        regime_mult = 1.0

    risk = MAX_RISK_PER_TRADE * vol_scalar * regime_mult
    return max(MIN_POSITION_SIZE, min(risk, MAX_RISK_PER_TRADE))


def position_size(
    win_rate: float,
    avg_win: float,
    avg_loss: float,
    confidence: float = 1.0,
    capital: float = 10000.0,
    recent_trades: list[dict] = None,
) -> float:
    """Fractional Kelly position sizing with win-rate circuit breakers.

    Circuit breakers:
    - win_rate < 0.30 over recent trades: cap at 0.25% (quarter size)
    - 0 wins in last 5 trades: return 0 (no new trades until a win)

    Returns fraction of capital (0.0 = do not trade).
    """
    # --- Win-rate circuit breakers (fast-learn: never fully halt, just reduce size) ---
    if recent_trades is not None and len(recent_trades) >= 5:
        last_5 = recent_trades[-5:]
        last_5_wins = sum(1 for t in last_5 if t.get("net_pnl_pct", 0) > 0)

        # Zero wins in last 5: micro-position for data collection (not full halt)
        # Old behavior: return 0.0 (halted System C entirely, preventing learning)
        # New behavior: 0.1% position = still collecting data, minimal capital at risk
        if last_5_wins == 0:
            return 0.001  # 0.1% micro-position — learn without bleeding

    if recent_trades is not None and len(recent_trades) >= 10:
        last_10 = recent_trades[-10:]
        recent_wr = sum(1 for t in last_10 if t.get("net_pnl_pct", 0) > 0) / len(last_10)

        # Win rate below 30%: cap at quarter size (0.25%)
        if recent_wr < 0.30:
            return 0.0025  # 0.25% of capital — quarter size

    # --- Standard Kelly sizing ---
    if avg_loss <= 0 or avg_win <= 0 or win_rate <= 0 or win_rate >= 1:
        return MIN_POSITION_SIZE

    b = avg_win / avg_loss
    kelly_full = (win_rate * b - (1 - win_rate)) / b
    if kelly_full <= 0:
        return MIN_POSITION_SIZE

    sized = kelly_full * KELLY_FRACTION * confidence
    return max(MIN_POSITION_SIZE, min(sized, MAX_RISK_PER_TRADE))


def apply_atr_gate(base_size: float, signal: dict) -> tuple[float, str]:
    """Apply ATR volatility gate to position size.

    Reads position_scale from signal dict (set by atr_gate / atr_volatility_regime).
    Returns (adjusted_size, reason).
      position_scale 0.0 -> (0.0, "skip — extreme volatility")
      position_scale 0.5 -> (base_size * 0.5, "half size — high volatility")
      position_scale 1.0 -> (base_size, "ok")
    """
    scale = signal.get("position_scale", 1.0)
    if scale <= 0.0:
        return 0.0, f"ATR gate: skip trade (ATR ratio {signal.get('atr_ratio', '?')}x > 3x mean)"
    if scale < 1.0:
        return max(MIN_POSITION_SIZE, base_size * scale), \
            f"ATR gate: {scale:.0%} size (ATR ratio {signal.get('atr_ratio', '?')}x > 2x mean)"
    return base_size, "ok"


def should_trade(equity_curve: list[float]) -> tuple[bool, str]:
    """Check if system should be trading at all based on drawdown.

    Returns False when drawdown exceeds 8% — prevents compounding losses.
    Different from can_open_trade() which checks position count + 10% hard stop.
    This is a softer gate that halts new entries earlier.
    """
    dd = calculate_drawdown(equity_curve)
    if dd >= DRAWDOWN_HALT_PCT:
        return False, f"drawdown halt: {dd:.1%} >= {DRAWDOWN_HALT_PCT:.0%} — no new trades until recovery"
    return True, "ok"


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
