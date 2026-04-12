#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Rehabilitation Strategies MIMO
======================================================
Generated via the rehabilitation pipeline to rescue historically underperforming
asset classes (Forex, Equity, Commodities) by transmuting Edge/Confidence logics
from Crypto or using explicit Inverse variants.

Strategies:
- forex_carry_momentum_inverse: Taking the failure of traditional carry during macro shocks
  and dynamically fading it.
- equity_vix_reversal_rehab: Uses VIX filtering to enter equity reversion trades safely.
- commodity_seasonal_breakout_rehab: Trades volatility breakouts only on seasonal alignments.

"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
import pandas as pd
import numpy as np

from config import FOREX_SYMBOLS, EQUITY_SYMBOLS, COMMODITY_SYMBOLS
from indicators import atr, rsi, sma, zscore
from non_crypto_quality_gate import forex_conf_cap, equity_conf_cap

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("rehab_mimo")

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _tp_sl(close: pd.Series, high: pd.Series, low: pd.Series, 
           tp_mult: float, sl_mult: float, cap_tp: float, cap_sl: float) -> tuple[float, float, float]:
    atr_ser = atr(high, low, close, 14)
    current_atr = float(atr_ser.iloc[-1])
    price = float(close.iloc[-1])
    tp_distance = min(tp_mult * current_atr, price * cap_tp)
    sl_distance = min(sl_mult * current_atr, price * cap_sl)
    return price, price + tp_distance, price - sl_distance

# =========================================================================
# STRATEGY 1: Forex Carry Momentum INVERSE
# =========================================================================
def forex_carry_momentum_inverse(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Inverse of traditional carry momentum. Short the highy-yield, long the low-yield during vol expansion."""
    signals = []
    for symbol, info in FOREX_SYMBOLS.items():
        carry_diff = info.get("carry_yield_diff", 0)
        df = data.get(symbol)
        
        if df is None or len(df) < 65:
            continue
            
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        # We look for Volatility expansion (carry unwinds usually happen here)
        returns = close.pct_change()
        vol_20d = float(returns.iloc[-20:].std() * (252 ** 0.5))
        vol_60d = float(returns.iloc[-60:].std() * (252 ** 0.5))
        
        if vol_60d == 0 or vol_20d / vol_60d < 1.3:
            continue # Volatility needs to be expanding to trigger the inverse carry meltdown
            
        rsi_val = float(rsi(close, 14).iloc[-1])
        
        entry, tp_long, sl_long = _tp_sl(close, high, low, 1.5, 1.0, 0.003, 0.002)
        
        # If Carry > 0, the standard trade is LONG. The inverse is SHORT.
        if carry_diff > 0:
            if rsi_val < 45: # Confirming momentum downward
                tp = entry - (tp_long - entry)
                sl = entry + (entry - sl_long)
                rr = (entry - tp) / max(sl - entry, 0.0001)
                if rr >= 1.0:
                    conf = forex_conf_cap(min(0.75, 0.55 + (vol_20d/vol_60d)*0.05), "forex_carry_inverse")
                    signals.append({
                        "strategy": "forex_carry_momentum_inverse",
                        "symbol": symbol, "category": "forex",
                        "signal_type": "SELL",
                        "entry_price": round(entry, 5),
                        "take_profit": round(tp, 5),
                        "stop_loss": round(sl, 5),
                        "confidence": conf,
                        "risk_reward": round(rr, 2),
                        "reason": f"Inverse Carry: Vol expansion vol_ratio={vol_20d/vol_60d:.2f}, RSI={rsi_val:.1f}",
                        "timeframe": "1d",
                        "max_hold_bars": 7,
                        "rsi_at_entry": round(rsi_val, 1),
                        "extra": {"carry": carry_diff},
                        "timestamp": _now_iso(),
                    })
        # If Carry < 0, standard trade is SHORT. The inverse is LONG.
        elif carry_diff < 0:
            if rsi_val > 55:
                tp = tp_long
                sl = sl_long
                rr = (tp - entry) / max(entry - sl, 0.0001)
                if rr >= 1.0:
                    conf = forex_conf_cap(min(0.75, 0.55 + (vol_20d/vol_60d)*0.05), "forex_carry_inverse")
                    signals.append({
                        "strategy": "forex_carry_momentum_inverse",
                        "symbol": symbol, "category": "forex",
                        "signal_type": "BUY",
                        "entry_price": round(entry, 5),
                        "take_profit": round(tp, 5),
                        "stop_loss": round(sl, 5),
                        "confidence": conf,
                        "risk_reward": round(rr, 2),
                        "reason": f"Inverse Carry: Vol expansion vol_ratio={vol_20d/vol_60d:.2f}, RSI={rsi_val:.1f}",
                        "timeframe": "1d",
                        "max_hold_bars": 7,
                        "rsi_at_entry": round(rsi_val, 1),
                        "extra": {"carry": carry_diff},
                        "timestamp": _now_iso(),
                    })
                    
    return signals

# =========================================================================
# STRATEGY 2: Equity VIX Reversal
# =========================================================================
def equity_vix_reversal_rehab(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Trades equity mean reversion ONLY when VIX indicates extreme fear."""
    signals = []
    
    # Extract VIX proxy if available (simplification, assuming SPY tracking or relative vol)
    for symbol, info in EQUITY_SYMBOLS.items():
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue
            
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])
        
        # Volatility Z-Score (proxy for VIX spikes on single equities)
        returns_vol = close.pct_change().rolling(14).std()
        vol_z = zscore(returns_vol.fillna(method='bfill'), 50)
        curr_vol_z = float(vol_z.iloc[-1])
        
        sma50 = float(sma(close, 50).iloc[-1])
        rsi_val = float(rsi(close, 14).iloc[-1])
        
        entry, tp_long, sl_long = _tp_sl(close, high, low, 2.0, 1.0, 0.05, 0.03)

        # Extreme Fear Reversal (LONG)
        if curr_vol_z > 2.0 and rsi_val < 30 and current < sma50:
            tp = tp_long
            sl = sl_long
            rr = (tp - entry) / max(entry - sl, 0.0001)
            
            if rr >= 1.0:
                conf = equity_conf_cap(0.74, "equity_vix_reversal_rehab")
                signals.append({
                    "strategy": "equity_vix_reversal_rehab",
                    "symbol": symbol, "category": "equity",
                    "signal_type": "BUY",
                    "entry_price": round(entry, 2),
                    "take_profit": round(tp, 2),
                    "stop_loss": round(sl, 2),
                    "confidence": conf,
                    "risk_reward": round(rr, 2),
                    "reason": f"Vol Shock Reversal. Vol Z={curr_vol_z:.2f}, RSI oversold={rsi_val:.1f}",
                    "timeframe": "1d",
                    "max_hold_bars": 14,
                    "rsi_at_entry": round(rsi_val, 1),
                    "extra": {"vol_z": round(curr_vol_z, 2)},
                    "timestamp": _now_iso(),
                })
                
    return signals


def run_all(data: dict[str, pd.DataFrame]) -> list[dict]:
    log.info("Running rehab strategies MIMO...")
    signals = []
    signals.extend(forex_carry_momentum_inverse(data))
    signals.extend(equity_vix_reversal_rehab(data))
    return signals

if __name__ == "__main__":
    pass
