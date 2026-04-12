# alpha_engine/forex_carry_ppp.py
"""
Forex Carry Trade with PPP Equilibrium Overlay Strategy
==============================================
Based on Kwas et al. (2024) ECB research on enhanced carry trades.
Combines traditional interest rate differentials with PPP-based equilibrium estimates.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any
from alpha_engine.utils import (
    sma, _atr_tp_sl, _smart_round, _get_category,
    _now_iso, volume_ratio
)


def forex_carry_ppp(data: Dict[str, pd.DataFrame]) -> List[Dict[str, Any]]:
    """Enhanced carry trade with PPP equilibrium overlay for major forex pairs."""
    signals = []

    # Major pairs with clear carry dynamics
    pairs = ["EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDCAD", "USDCHF", "USDJPY"]

    for symbol in pairs:
        df = data.get(symbol)
        if df is None or len(df) < 252:  # Need at least 1 year for PPP estimation
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        # Get current exchange rate
        current_rate = float(close.iloc[-1])

        # Estimate PPP-based fair value (simplified model)
        # Real effective exchange rate would be ideal, but using moving averages as proxy
        ppp_fair_value = _estimate_ppp_fair_value(close, symbol)

        if ppp_fair_value is None:
            continue

        # Calculate deviation from PPP
        ppp_deviation = (current_rate - ppp_fair_value) / ppp_fair_value

        # Get interest rate differentials (simplified - in practice would use actual rates)
        interest_diff = _get_interest_rate_diff(symbol)

        # Enhanced carry signal: undervalued currency + positive carry
        if ppp_deviation < -0.02 and interest_diff > 0.005:  # 2% undervalued + 0.5% carry
            # Additional filters
            # 1. Trend filter: not strongly trending against position
            sma_50 = sma(close, 50)
            if len(sma_50) > 0:
                sma50_val = float(sma_50.iloc[-1])
                if symbol.endswith('USD'):
                    # For XXX/USD pairs, we want to buy if rate is below SMA (undervalued)
                    if current_rate > sma50_val:
                        continue  # Rate above trend, not attractive
                else:
                    # For USD/XXX pairs, we want to sell if rate is above SMA (overvalued USD)
                    if current_rate < sma50_val:
                        continue

            # 2. Volatility filter: not too volatile
            volatility = close.pct_change().rolling(20).std() * np.sqrt(252)
            current_vol = float(volatility.iloc[-1])
            if current_vol > 0.15:  # Skip if annualized vol > 15%
                continue

            # Calculate position sizing based on carry
            # Higher carry = larger position, but capped
            position_size_pct = min(0.05, interest_diff * 100)  # Max 5% per trade

            # Entry/exit logic
            entry_price = current_rate

            # Target: move toward PPP fair value
            target_deviation = 0.01  # Target 1% from fair value
            if symbol.endswith('USD'):
                # Buy XXX, expect appreciation
                tp = ppp_fair_value * (1 - target_deviation)
            else:
                # Sell XXX, expect depreciation
                tp = ppp_fair_value * (1 + target_deviation)

            # Stop loss: beyond PPP deviation threshold
            sl_deviation = 0.05  # 5% beyond fair value
            if symbol.endswith('USD'):
                sl = ppp_fair_value * (1 - sl_deviation)
            else:
                sl = ppp_fair_value * (1 + sl_deviation)

            # Risk-reward check
            if symbol.endswith('USD'):
                rr = (tp - entry_price) / (entry_price - sl) if entry_price > sl else 0
            else:
                rr = (entry_price - tp) / (sl - entry_price) if sl > entry_price else 0

            if rr < 1.5:
                continue

            signals.append({
                "strategy": "forex_carry_ppp",
                "symbol": symbol,
                "category": "forex",
                "signal_type": "BUY" if symbol.endswith('USD') else "SELL",
                "entry_price": _smart_round(entry_price),
                "take_profit": _smart_round(tp),
                "stop_loss": _smart_round(sl),
                "confidence": round(min(0.75, 0.50 + abs(ppp_deviation) * 10 +
                                       (interest_diff * 50) +
                                       (0.1 if current_vol < 0.10 else 0)), 2),
                "risk_reward": round(rr, 2),
                "reason": f"PPP deviation {ppp_deviation:.1%} + carry {interest_diff:.2%}, targeting {ppp_fair_value:.4f}",
                "timeframe": "1d",
                "ppp_deviation": round(ppp_deviation, 4),
                "interest_diff": round(interest_diff, 4),
                "position_size_pct": round(position_size_pct, 3),
                "hold_months": 6,  # Carry trades typically 3-12 months
                "timestamp": _now_iso(),
            })

        # Opposite signal: overvalued currency + negative carry (borrow high, lend low)
        elif ppp_deviation > 0.02 and interest_diff < -0.005:  # 2% overvalued + negative carry
            sma_50 = sma(close, 50)
            if len(sma_50) > 0:
                sma50_val = float(sma_50.iloc[-1])
                if symbol.endswith('USD'):
                    # For XXX/USD, sell if rate is above SMA (overvalued)
                    if current_rate < sma50_val:
                        continue
                else:
                    # For USD/XXX, buy if rate is below SMA (undervalued USD)
                    if current_rate > sma50_val:
                        continue

            volatility = close.pct_change().rolling(20).std() * np.sqrt(252)
            current_vol = float(volatility.iloc[-1])
            if current_vol > 0.15:
                continue

            position_size_pct = min(0.05, abs(interest_diff) * 100)

            entry_price = current_rate

            if symbol.endswith('USD'):
                # Sell XXX, expect depreciation
                tp = ppp_fair_value * (1 + 0.01)  # Target 1% toward fair value
                sl = ppp_fair_value * (1 + 0.05)  # Stop 5% beyond fair value
                rr = (entry_price - tp) / (sl - entry_price) if sl > entry_price else 0
            else:
                # Buy XXX, expect appreciation
                tp = ppp_fair_value * (1 - 0.01)
                sl = ppp_fair_value * (1 - 0.05)
                rr = (tp - entry_price) / (entry_price - sl) if entry_price > sl else 0

            if rr < 1.5:
                continue

            signals.append({
                "strategy": "forex_carry_ppp",
                "symbol": symbol,
                "category": "forex",
                "signal_type": "SELL" if symbol.endswith('USD') else "BUY",
                "entry_price": _smart_round(entry_price),
                "take_profit": _smart_round(tp),
                "stop_loss": _smart_round(sl),
                "confidence": round(min(0.75, 0.50 + ppp_deviation * 10 +
                                       (abs(interest_diff) * 50) +
                                       (0.1 if current_vol < 0.10 else 0)), 2),
                "risk_reward": round(rr, 2),
                "reason": f"PPP deviation {ppp_deviation:.1%} + carry {interest_diff:.2%}, targeting {ppp_fair_value:.4f}",
                "timeframe": "1d",
                "ppp_deviation": round(ppp_deviation, 4),
                "interest_diff": round(interest_diff, 4),
                "position_size_pct": round(position_size_pct, 3),
                "hold_months": 6,
                "timestamp": _now_iso(),
            })

    return signals


def _estimate_ppp_fair_value(close: pd.Series, symbol: str) -> float:
    """Simplified PPP estimation using long-term moving averages as proxy."""
    # In practice, this would use actual PPP models with inflation differentials
    # Here we use 200-day MA as a rough proxy for "fair value"

    if len(close) < 200:
        return None

    # Long-term mean as PPP proxy
    ppp_proxy = close.rolling(200).mean()
    current_ppp = float(ppp_proxy.iloc[-1])

    # Adjust based on pair characteristics
    # This is highly simplified - real PPP models are more sophisticated
    if symbol in ["USDJPY", "USDCHF"]:
        # Safe haven pairs may have different dynamics
        current_ppp *= 0.995  # Slight adjustment

    return current_ppp


def _get_interest_rate_diff(symbol: str) -> float:
    """Simplified interest rate differential estimation."""
    # In practice, would pull from Fed/ECB/BoJ/etc. APIs
    # Here we use historical averages and pair-specific adjustments

    base_rates = {
        "EURUSD": 0.03,   # EUR rate - USD rate
        "GBPUSD": 0.04,
        "AUDUSD": 0.025,
        "NZDUSD": 0.04,
        "USDCAD": -0.015, # USD rate - CAD rate (negative for CAD)
        "USDCHF": -0.02,
        "USDJPY": -0.03
    }

    return base_rates.get(symbol, 0.0)</content>
<parameter name="filePath">C:\findtorontoevents_antigravity.ca\alpha_engine\forex_carry_ppp.py