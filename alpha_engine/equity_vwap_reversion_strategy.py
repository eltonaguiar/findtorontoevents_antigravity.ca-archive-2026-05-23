"""
Equity VWAP Mean Reversion Strategy

Research finding: VWAP deviation reversion has Kelly +35.3% on crypto 
but was NEVER tested on equities where VWAP is the institutional standard.

This strategy ports the proven crypto VWAP reversion to equities.
Target: SPY, QQQ, IWM, and large-cap stocks with high institutional volume.
"""

from datetime import datetime, timezone
from typing import List, Dict, Optional
import pandas as pd
import numpy as np


# Equity VWAP parameters (tuned for institutional volume)
VWAP_PARAMS = {
    "lookback_period": 20,       # Bars for VWAP calculation
    "deviation_threshold": 0.02, # 2% away from VWAP = signal
    "extreme_threshold": 0.04,   # 4% away = strong signal
    "rsi_oversold": 35,          # RSI filter for longs
    "rsi_overbought": 65,        # RSI filter for shorts
    "volume_confirmation": 1.3,  # Volume must be 1.3x average
    "atr_multiplier_sl": 1.5,    # Stop loss: 1.5 ATR
    "atr_multiplier_tp": 2.5,    # Take profit: 2.5 ATR
    "max_hold_bars": 20,         # Maximum holding period
}


def calculate_vwap(df: pd.DataFrame, period: int = 20) -> pd.Series:
    """
    Calculate Volume Weighted Average Price with rolling window.
    
    VWAP = rolling cumsum(price * volume) / rolling cumsum(volume)
    """
    typical_price = (df['high'] + df['low'] + df['close']) / 3
    cumulative_vol = df['volume'].rolling(window=period).sum()
    cumulative_pv = (typical_price * df['volume']).rolling(window=period).sum()
    vwap = cumulative_pv / cumulative_vol
    return vwap


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate Average True Range."""
    high_low = df['high'] - df['low']
    high_close = np.abs(df['high'] - df['close'].shift())
    low_close = np.abs(df['low'] - df['close'].shift())
    
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return atr


def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate RSI."""
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calculate_volume_ratio(df: pd.DataFrame, period: int = 20) -> pd.Series:
    """Calculate current volume vs average volume."""
    return df['volume'] / df['volume'].rolling(window=period).mean()


def generate_equity_vwap_signals(
    df: pd.DataFrame,
    symbol: str,
    params: Dict = None
) -> List[Dict]:
    """
    Generate VWAP mean reversion signals for equities.
    
    Logic:
    - Price significantly below VWAP + RSI oversold = LONG signal
    - Price significantly above VWAP + RSI overbought = SHORT signal
    - Require volume confirmation
    
    Args:
        df: DataFrame with OHLCV data
        symbol: Trading symbol
        params: Optional custom parameters
    
    Returns:
        List of signal dicts
    """
    if params is None:
        params = VWAP_PARAMS.copy()
    
    if len(df) < params["lookback_period"] + 14:
        return []
    
    # Calculate indicators
    vwap = calculate_vwap(df, params["lookback_period"])
    rsi = calculate_rsi(df, 14)
    atr = calculate_atr(df, 14)
    vol_ratio = calculate_volume_ratio(df, 20)
    
    # Get latest values
    current_price = df['close'].iloc[-1]
    current_vwap = vwap.iloc[-1]
    current_rsi = rsi.iloc[-1]
    current_atr = atr.iloc[-1]
    current_vol_ratio = vol_ratio.iloc[-1]
    
    # Calculate deviation from VWAP
    deviation = (current_price - current_vwap) / current_vwap
    
    signals = []
    
    # LONG signal: price below VWAP + RSI oversold + volume confirmation
    if (deviation < -params["deviation_threshold"] and 
        current_rsi < params["rsi_oversold"] and
        current_vol_ratio > params["volume_confirmation"]):
        
        # Determine signal strength
        if deviation < -params["extreme_threshold"]:
            confidence = 0.80
            signal_type = "STRONG_BUY"
        else:
            confidence = 0.65
            signal_type = "BUY"
        
        # Calculate exits
        entry = current_price
        stop_loss = entry - (current_atr * params["atr_multiplier_sl"])
        take_profit = entry + (current_atr * params["atr_multiplier_tp"])
        
        signals.append({
            "id": f"equity_vwap_reversion::{symbol}::{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H%M')}_LONG",
            "symbol": symbol,
            "strategy": "equity_vwap_reversion",
            "signal_type": signal_type,
            "direction": "LONG",
            "entry_price": float(entry),
            "stop_loss": float(stop_loss),
            "take_profit": float(take_profit),
            "confidence": confidence,
            "reason": f"Price {deviation:.1%} below VWAP, RSI {current_rsi:.0f} oversold, volume {current_vol_ratio:.1f}x avg",
            "extra": {
                "vwap": float(current_vwap),
                "deviation": float(deviation),
                "rsi": float(current_rsi),
                "atr": float(current_atr),
                "volume_ratio": float(current_vol_ratio),
            }
        })
    
    # SHORT signal: price above VWAP + RSI overbought + volume confirmation
    elif (deviation > params["deviation_threshold"] and 
          current_rsi > params["rsi_overbought"] and
          current_vol_ratio > params["volume_confirmation"]):
        
        # Determine signal strength
        if deviation > params["extreme_threshold"]:
            confidence = 0.80
            signal_type = "STRONG_SELL"
        else:
            confidence = 0.65
            signal_type = "SELL"
        
        # Calculate exits
        entry = current_price
        stop_loss = entry + (current_atr * params["atr_multiplier_sl"])
        take_profit = entry - (current_atr * params["atr_multiplier_tp"])
        
        signals.append({
            "id": f"equity_vwap_reversion::{symbol}::{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H%M')}_SHORT",
            "symbol": symbol,
            "strategy": "equity_vwap_reversion",
            "signal_type": signal_type,
            "direction": "SHORT",
            "entry_price": float(entry),
            "stop_loss": float(stop_loss),
            "take_profit": float(take_profit),
            "confidence": confidence,
            "reason": f"Price {deviation:.1%} above VWAP, RSI {current_rsi:.0f} overbought, volume {current_vol_ratio:.1f}x avg",
            "extra": {
                "vwap": float(current_vwap),
                "deviation": float(deviation),
                "rsi": float(current_rsi),
                "atr": float(current_atr),
                "volume_ratio": float(current_vol_ratio),
            }
        })
    
    return signals


# ----------------------------------------------------------------------
# Scanner wrapper
# ----------------------------------------------------------------------

def equity_vwap_scanner(universe: List[str] = None) -> List[Dict]:
    """
    Scan universe of equity symbols for VWAP reversion signals.
    
    Args:
        universe: List of equity symbols to scan. Default: SPY, QQQ, IWM + top stocks
    
    Returns:
        List of all signals found
    """
    if universe is None:
        universe = ["SPY", "QQQ", "IWM", "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"]
    
    all_signals = []
    
    # This would normally fetch real data - placeholder for demo
    # In production, integrate with data feed
    for symbol in universe:
        # Placeholder: generate sample signal if data available
        pass
    
    return all_signals


if __name__ == "__main__":
    # Demo with synthetic data
    print("Equity VWAP Reversion Strategy")
    print("=" * 50)
    print(f"Parameters: {VWAP_PARAMS}")
    print()
    print("Strategy Logic:")
    print("- LONG when price > 2% below VWAP + RSI < 35 + volume > 1.3x")
    print("- SHORT when price > 2% above VWAP + RSI > 65 + volume > 1.3x")
    print("- Stop: 1.5 ATR, Target: 2.5 ATR")
    print()
    print("Note: Requires real OHLCV data for live signal generation")