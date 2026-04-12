# alpha_engine/equity_bb_zscore_mr.py
"""
Equity Bollinger Band Z-Score Mean-Reversion Strategy
==============================================
Based on Huang (2016) OU process research and Berkowitz (1988) VWAP studies.
Adapted single-asset mean-reversion using Bollinger Bands and Z-score.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any
from alpha_engine.utils import (
    sma, _atr_tp_sl, _smart_round, _get_category,
    _now_iso, volume_ratio, bb_upper, bb_lower
)


def equity_bb_zscore_mr(data: Dict[str, pd.DataFrame]) -> List[Dict[str, Any]]:
    """Bollinger Band Z-score mean-reversion for equity indices."""
    signals = []

    # Focus on major equity indices
    symbols = ["SPY", "QQQ", "IWM", "DIA"]

    for symbol in symbols:
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        # Calculate Bollinger Bands (20-period, 2 SD)
        bb_upper_20 = bb_upper(close, 20, 2)
        bb_lower_20 = bb_lower(close, 20, 2)
        sma_20 = sma(close, 20)

        # Calculate Z-score: (price - mean) / std
        current_close = float(close.iloc[-1])
        current_sma = float(sma_20.iloc[-1])
        rolling_std = close.rolling(20).std()
        current_std = float(rolling_std.iloc[-1])

        if current_std == 0:
            continue

        z_score = (current_close - current_sma) / current_std

        # Mean-reversion signal: price below lower BB (Z-score < -1.5)
        if z_score < -1.5:
            # Additional filters
            # 1. Volume confirmation
            vol_r = float(volume_ratio(volume).iloc[-1])
            if vol_r < 1.1:
                continue

            # 2. Not in strong downtrend (SMA 50 > SMA 200)
            sma_50 = sma(close, 50)
            sma_200 = sma(close, 200)
            if len(sma_50) > 0 and len(sma_200) > 0:
                sma50_val = float(sma_50.iloc[-1])
                sma200_val = float(sma_200.iloc[-1])
                if sma50_val < sma200_val:
                    continue  # Skip if in strong downtrend

            # 3. RSI not oversold (avoid capitulation)
            from alpha_engine.utils import rsi
            rsi_14 = rsi(close, 14)
            current_rsi = float(rsi_14.iloc[-1])
            if current_rsi < 20:  # Too oversold, might be capitulation
                continue

            # Calculate entry/exit
            entry_price = current_close
            tp_mult = 1.5  # Target 1.5x the distance to mean
            sl_mult = 1.0  # Stop at 1x the distance beyond lower BB

            # Target profit: move back to mean (Z-score = 0)
            target_price = current_sma
            tp = min(target_price, entry_price * 1.08)  # Cap at 8% gain

            # Stop loss: below lower BB by additional 1 SD
            lower_bb = float(bb_lower_20.iloc[-1])
            sl = lower_bb * 0.98  # 2% below lower BB

            rr = (tp - entry_price) / (entry_price - sl) if entry_price > sl else 0
            if rr < 1.2:
                continue

            signals.append({
                "strategy": "equity_bb_zscore_mr",
                "symbol": symbol,
                "category": "equity",
                "signal_type": "BUY",
                "entry_price": _smart_round(entry_price),
                "take_profit": _smart_round(tp),
                "stop_loss": _smart_round(sl),
                "confidence": round(min(0.70, 0.40 + abs(z_score) * 0.1 +
                                       (0.1 if vol_r > 1.3 else 0) +
                                       (0.1 if current_rsi > 25 else 0)), 2),
                "risk_reward": round(rr, 2),
                "reason": f"Z-score {z_score:.2f} (< -1.5), targeting mean reversion to {current_sma:.2f}, Vol {vol_r:.1f}x",
                "timeframe": "1d",
                "z_score": round(z_score, 2),
                "bb_position": "below_lower",
                "hold_days": 5,  # Mean-reversion typically 3-7 days
                "timestamp": _now_iso(),
            })

        # Optional: Short signals when Z-score > +1.5 (overbought)
        elif z_score > 1.5:
            vol_r = float(volume_ratio(volume).iloc[-1])
            if vol_r < 1.1:
                continue

            # Not in strong uptrend
            if len(sma_50) > 0 and len(sma_200) > 0:
                sma50_val = float(sma_50.iloc[-1])
                sma200_val = float(sma_200.iloc[-1])
                if sma50_val > sma200_val:
                    continue  # Skip if in strong uptrend

            # RSI not overbought
            current_rsi = float(rsi_14.iloc[-1])
            if current_rsi > 80:
                continue

            entry_price = current_close
            target_price = current_sma
            tp = max(target_price, entry_price * 0.92)  # Cap at 8% loss for shorts

            upper_bb = float(bb_upper_20.iloc[-1])
            sl = upper_bb * 1.02  # 2% above upper BB

            rr = (entry_price - tp) / (sl - entry_price) if sl > entry_price else 0
            if rr < 1.2:
                continue

            signals.append({
                "strategy": "equity_bb_zscore_mr",
                "symbol": symbol,
                "category": "equity",
                "signal_type": "SELL",
                "entry_price": _smart_round(entry_price),
                "take_profit": _smart_round(tp),
                "stop_loss": _smart_round(sl),
                "confidence": round(min(0.70, 0.40 + z_score * 0.1 +
                                       (0.1 if vol_r > 1.3 else 0) +
                                       (0.1 if current_rsi < 75 else 0)), 2),
                "risk_reward": round(rr, 2),
                "reason": f"Z-score {z_score:.2f} (> +1.5), targeting mean reversion to {current_sma:.2f}, Vol {vol_r:.1f}x",
                "timeframe": "1d",
                "z_score": round(z_score, 2),
                "bb_position": "above_upper",
                "hold_days": 5,
                "timestamp": _now_iso(),
            })

    return signals</content>
<parameter name="filePath">C:\findtorontoevents_antigravity.ca\alpha_engine\equity_bb_zscore_mr.py