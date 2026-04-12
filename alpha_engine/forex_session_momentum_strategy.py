"""
Forex Session Momentum Strategy

Research: Forex has PF 2.03 but only 7 trades - severely underperforming.
Root cause: Wrong session timing and no session filtering.

Strategy: Apply session time filtering to forex with trend confirmation.
Target pairs: EURUSD, GBPUSD, USDJPY, AUDUSD, USDCHF
"""

from datetime import datetime, timezone
from typing import List, Dict
import pandas as pd
import numpy as np


# Forex session parameters
FOREX_PARAMS = {
    # Session filtering (UTC hours)
    "best_hours": [0, 1, 2, 8, 9, 10],  # Best performing hours
    "block_hours": [21, 22],             # Worst hours to block
    
    # Trend confirmation
    "ema_fast": 9,
    "ema_slow": 21,
    "rsi_period": 14,
    "rsi_oversold": 35,
    "rsi_overbought": 65,
    
    # Entry thresholds
    "atr_multiplier": 1.5,   # For stop calculation
    "min_risk_reward": 1.5,
    
    # Position management
    "max_spread_pips": 3,    # Max spread to enter
    "session_cap": 5,        # Max signals per session
}


def calculate_ema(df: pd.DataFrame, period: int) -> pd.Series:
    """Calculate Exponential Moving Average."""
    return df['close'].ewm(span=period, adjust=False).mean()


def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate RSI."""
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate ATR for stop sizing."""
    high_low = df['high'] - df['low']
    high_close = np.abs(df['high'] - df['close'].shift())
    low_close = np.abs(df['low'] - df['close'].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()


def get_pip_value(symbol: str) -> float:
    """Get pip value for a forex pair."""
    pip_values = {
        "EURUSD": 0.0001,
        "GBPUSD": 0.0001,
        "USDJPY": 0.01,
        "AUDUSD": 0.0001,
        "USDCHF": 0.0001,
        "USDCAD": 0.0001,
        "NZDUSD": 0.0001,
        "EURGBP": 0.0001,
        "EURJPY": 0.01,
        "GBPJPY": 0.01,
    }
    return pip_values.get(symbol, 0.0001)


def is_best_session() -> bool:
    """Check if current hour is in best performing session."""
    current_hour = datetime.now(timezone.utc).hour
    return current_hour in FOREX_PARAMS["best_hours"]


def is_blocked_session() -> bool:
    """Check if current hour should be blocked."""
    current_hour = datetime.now(timezone.utc).hour
    return current_hour in FOREX_PARAMS["block_hours"]


def generate_forex_session_signals(
    df: pd.DataFrame,
    symbol: str,
    params: Dict = None
) -> List[Dict]:
    """
    Generate forex signals with session filtering and trend confirmation.
    
    Logic:
    - Only trade during best hours (0-2, 8-10 UTC)
    - LONG: EMA9 > EMA21 + RSI < 35 (uptrend + oversold)
    - SHORT: EMA9 < EMA21 + RSI > 65 (downtrend + overbought)
    - Block during worst hours (21-22 UTC)
    """
    if params is None:
        params = FOREX_PARAMS.copy()
    
    if len(df) < params["ema_slow"] + 14:
        return []
    
    # Session filter
    if is_blocked_session():
        return []
    
    # Calculate indicators
    ema_fast = calculate_ema(df, params["ema_fast"])
    ema_slow = calculate_ema(df, params["ema_slow"])
    rsi = calculate_rsi(df, params["rsi_period"])
    atr = calculate_atr(df, 14)
    
    # Get latest values
    current_price = df['close'].iloc[-1]
    current_ema_fast = ema_fast.iloc[-1]
    current_ema_slow = ema_slow.iloc[-1]
    current_rsi = rsi.iloc[-1]
    current_atr = atr.iloc[-1]
    
    pip = get_pip_value(symbol)
    
    signals = []
    
    # Trend direction
    is_uptrend = current_ema_fast > current_ema_slow
    is_downtrend = current_ema_fast < current_ema_slow
    
    # LONG: Uptrend + RSI oversold + good session
    if (is_uptrend and 
        current_rsi < params["rsi_oversold"] and 
        is_best_session()):
        
        entry = current_price
        stop_pips = params["atr_multiplier"] * current_atr / pip
        stop_loss = entry - (stop_pips * pip)
        take_profit = entry + (stop_pips * params["min_risk_reward"] * pip)
        
        signals.append({
            "id": f"forex_session_momentum::{symbol}::{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H%M')}_LONG",
            "symbol": symbol,
            "strategy": "forex_session_momentum",
            "signal_type": "BUY",
            "direction": "LONG",
            "entry_price": float(entry),
            "stop_loss": float(stop_loss),
            "take_profit": float(take_profit),
            "confidence": 0.72,
            "reason": f"Uptrend (EMA9>{current_ema_slow:.4f}) + RSI {current_rsi:.0f} oversold + best session",
            "extra": {
                "ema_fast": float(current_ema_fast),
                "ema_slow": float(current_ema_slow),
                "rsi": float(current_rsi),
                "atr_pips": float(current_atr / pip),
                "session_hour": datetime.now(timezone.utc).hour,
            }
        })
    
    # SHORT: Downtrend + RSI overbought + good session
    elif (is_downtrend and 
          current_rsi > params["rsi_overbought"] and 
          is_best_session()):
        
        entry = current_price
        stop_pips = params["atr_multiplier"] * current_atr / pip
        stop_loss = entry + (stop_pips * pip)
        take_profit = entry - (stop_pips * params["min_risk_reward"] * pip)
        
        signals.append({
            "id": f"forex_session_momentum::{symbol}::{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H%M')}_SHORT",
            "symbol": symbol,
            "strategy": "forex_session_momentum",
            "signal_type": "SELL",
            "direction": "SHORT",
            "entry_price": float(entry),
            "stop_loss": float(stop_loss),
            "take_profit": float(take_profit),
            "confidence": 0.72,
            "reason": f"Downtrend (EMA9<EMA21) + RSI {current_rsi:.0f} overbought + best session",
            "extra": {
                "ema_fast": float(current_ema_fast),
                "ema_slow": float(current_ema_slow),
                "rsi": float(current_rsi),
                "atr_pips": float(current_atr / pip),
                "session_hour": datetime.now(timezone.utc).hour,
            }
        })
    
    return signals


def scan_forex_universe(universe: List[str] = None) -> List[Dict]:
    """Scan forex universe for session momentum signals."""
    if universe is None:
        universe = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "USDCAD", "NZDUSD"]
    
    all_signals = []
    
    # Integration point: fetch real data from forex data source
    # For now, return empty list until data integration
    return all_signals


if __name__ == "__main__":
    print("Forex Session Momentum Strategy")
    print("=" * 50)
    print(f"Best hours (UTC): {FOREX_PARAMS['best_hours']}")
    print(f"Blocked hours: {FOREX_PARAMS['block_hours']}")
    print()
    print("Logic:")
    print("- LONG: EMA9 > EMA21 + RSI < 35 + best session")
    print("- SHORT: EMA9 < EMA21 + RSI > 65 + best session")
    print()
    print("Note: Needs real forex OHLCV data integration")