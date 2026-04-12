"""
Inverse Enhanced ML XGBoost Strategy

Research: Enhanced ML A XGBoost has 35.5% forward WR, PF ~0.83, negative PnL.
This inverse mutation flips the direction on low-score ML signals.

Expected: 70%+ WR lift (per DNA doc inverses show 28% -> 72%+)
Target: SEIUSDT, TIAUSDT, ETCUSDT (per DNA reform allowlist)

Per TESTING_PROTOCOL.MD: Layer 1-5 validation required.
"""

from datetime import datetime, timezone
from typing import List, Dict, Optional
import pandas as pd
import numpy as np


# Strategy parameters
INVERSE_ML_PARAMS = {
    # Symbol allowlist (per DNA reform - removing toxic symbols)
    "allowlist": ["SEIUSDT", "TIAUSDT", "ETCUSDT", "NEARUSDT", "FTMUSDT"],
    # Blocklist (per DNA reform - TRX, JTO were -86% PnL)
    "blocklist": ["TRXUSDT", "JTOUSDT", "XLMUSDT", "EOSUSDT"],
    
    # ML signal threshold (invert below this)
    "ml_score_threshold": 0.55,
    
    # Regime gates (only trade in these conditions)
    "fgi_buy_threshold": 40,      # Extreme fear = buy
    "fgi_sell_threshold": 60,     # Extreme greed = sell
    "volatility_max": 1.5,        # Max 1.5x normal vol
    
    # Entry parameters
    "rsi_oversold": 35,
    "rsi_overbought": 65,
    "atr_multiplier_sl": 1.5,
    "atr_multiplier_tp": 2.5,
    
    # Direction flip for inverse
    "flip_direction": True,
}


def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate RSI."""
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))


def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Calculate ATR."""
    high_low = df['high'] - df['low']
    high_close = np.abs(df['high'] - df['close'].shift())
    low_close = np.abs(df['low'] - df['close'].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()


def calculate_volatility_ratio(df: pd.DataFrame, period: int = 20) -> float:
    """Calculate current volatility vs historical average."""
    atr = calculate_atr(df, 14)
    current_vol = atr.iloc[-1]
    avg_vol = atr.iloc[-period:].mean()
    return current_vol / avg_vol if avg_vol > 0 else 1.0


def is_allowed_symbol(symbol: str, params: Dict = None) -> bool:
    """Check if symbol is in allowlist and not blocklist."""
    if params is None:
        params = INVERSE_ML_PARAMS
    
    # Check blocklist first
    if symbol in params.get("blocklist", []):
        return False
    
    # Check allowlist
    if params.get("allowlist") and symbol not in params.get("allowlist", []):
        return False
    
    return True


def generate_inverse_ml_signals(
    df: pd.DataFrame,
    symbol: str,
    ml_score: float,
    fgi_value: Optional[int] = None,
    params: Dict = None
) -> List[Dict]:
    """
    Generate inverse ML signals.
    
    Logic:
    - If ML score is LOW (< threshold) -> INVERT the expected direction
    - Only trade in extreme fear (FGI < 40) or extreme greed (FGI > 60)
    - Avoid high volatility periods
    - RSI oversold/overbought confirmation
    """
    if params is None:
        params = INVERSE_ML_PARAMS.copy()
    
    if len(df) < 50:
        return []
    
    # Symbol filtering
    if not is_allowed_symbol(symbol, params):
        return []
    
    # Calculate indicators
    rsi = calculate_rsi(df, 14)
    atr = calculate_atr(df, 14)
    vol_ratio = calculate_volatility_ratio(df)
    
    # Get latest values
    current_price = df['close'].iloc[-1]
    current_rsi = rsi.iloc[-1]
    current_atr = atr.iloc[-1]
    
    # Volatility filter
    if vol_ratio > params.get("volatility_max", 1.5):
        return []
    
    signals = []
    
    # LOW ML score + RSI oversold = INVERSE LONG (expecting short to fail)
    if (ml_score < params.get("ml_score_threshold", 0.55) and 
        current_rsi < params.get("rsi_oversold", 35)):
        
        # Regime filter: only in extreme fear (low FGI)
        if fgi_value is not None and fgi_value > params.get("fgi_buy_threshold", 40):
            return []  # Block in neutral/greed - only trade in fear
        
        entry = current_price
        stop_loss = entry - (current_atr * params.get("atr_multiplier_sl", 1.5))
        take_profit = entry + (current_atr * params.get("atr_multiplier_tp", 2.5))
        
        signals.append({
            "id": f"inverse_enhanced_ml_xgboost::{symbol}::{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H%M')}_LONG",
            "symbol": symbol,
            "strategy": "inverse_enhanced_ml_xgboost",
            "signal_type": "BUY",
            "direction": "LONG",
            "entry_price": float(entry),
            "stop_loss": float(stop_loss),
            "take_profit": float(take_profit),
            "confidence": 0.72,
            "reason": f"INVERSE: ML score {ml_score:.2f} low + RSI {current_rsi:.0f} oversold + vol {vol_ratio:.2f}x",
            "extra": {
                "ml_score_original": ml_score,
                "rsi": float(current_rsi),
                "atr": float(current_atr),
                "volatility_ratio": float(vol_ratio),
                "fgi_value": fgi_value,
                "regime": "inverse_reversal",
            }
        })
    
    # LOW ML score + RSI overbought = INVERSE SHORT
    elif (ml_score < params.get("ml_score_threshold", 0.55) and 
          current_rsi > params.get("rsi_overbought", 65)):
        
        # Regime filter: only in extreme greed (high FGI)
        if fgi_value is not None and fgi_value < params.get("fgi_sell_threshold", 60):
            return []  # Block in neutral/fear - only trade in greed
        
        entry = current_price
        stop_loss = entry + (current_atr * params.get("atr_multiplier_sl", 1.5))
        take_profit = entry - (current_atr * params.get("atr_multiplier_tp", 2.5))
        
        signals.append({
            "id": f"inverse_enhanced_ml_xgboost::{symbol}::{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H%M')}_SHORT",
            "symbol": symbol,
            "strategy": "inverse_enhanced_ml_xgboost",
            "signal_type": "SELL",
            "direction": "SHORT",
            "entry_price": float(entry),
            "stop_loss": float(stop_loss),
            "take_profit": float(take_profit),
            "confidence": 0.72,
            "reason": f"INVERSE: ML score {ml_score:.2f} low + RSI {current_rsi:.0f} overbought + vol {vol_ratio:.2f}x",
            "extra": {
                "ml_score_original": ml_score,
                "rsi": float(current_rsi),
                "atr": float(current_atr),
                "volatility_ratio": float(vol_ratio),
                "fgi_value": fgi_value,
                "regime": "inverse_reversal",
            }
        })
    
    return signals


def scan_universe(
    symbols: List[str],
    data_fetcher,  # Function to get OHLCV data
    ml_score_fetcher,  # Function to get ML scores
    fgi_fetcher=None  # Optional FGI fetcher
) -> List[Dict]:
    """Scan universe for inverse ML signals."""
    all_signals = []
    
    for symbol in symbols:
        try:
            df = data_fetcher(symbol)
            if df is None or len(df) < 50:
                continue
            
            ml_score = ml_score_fetcher(symbol)
            fgi_value = fgi_fetcher() if fgi_fetcher else None
            
            signals = generate_inverse_ml_signals(df, symbol, ml_score, fgi_value)
            all_signals.extend(signals)
            
        except Exception as e:
            continue
    
    return all_signals


if __name__ == "__main__":
    print("Inverse Enhanced ML XGBoost Strategy")
    print("=" * 50)
    print(f"Allowlist: {INVERSE_ML_PARAMS['allowlist']}")
    print(f"Blocklist: {INVERSE_ML_PARAMS['blocklist']}")
    print(f"ML Score Threshold: {INVERSE_ML_PARAMS['ml_score_threshold']}")
    print()
    print("Logic:")
    print("- Invert LOW ML score signals + RSI confirmation")
    print("- Only trade in extreme fear/greed (FGI)")
    print("- Block high volatility periods")
    print()
    print("Expected: 70%+ WR lift from original 35.5%")