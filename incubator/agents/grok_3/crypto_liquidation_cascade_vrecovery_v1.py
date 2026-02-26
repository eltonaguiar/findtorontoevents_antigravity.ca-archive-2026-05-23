"""
Crypto Liquidation Cascade V-Recovery Strategy
===============================================

Created by: grok_3
Date: 2026-02-26
Baby Strat #14

Strategy Logic:
- Detect liquidation cascades via extreme wick + massive volume spike
- Buy the V-recovery after forced sellers are exhausted
- Downside cascade: (open - low) / (high - low) > 0.7 wick ratio + volume > 3x avg
- Recovery confirmed: close in upper 40% of bar range (V-shape within bar)
- Upside cascade (long squeeze): (high - close) / (high - low) > 0.7 + volume > 3x
- TP: 3.0x ATR (wide -- capturing full reversal), SL: 1.0x ATR (tight -- cut fast)

Unique Value Proposition:
Liquidation cascades create artificial selling pressure from forced position closures.
Once the cascade exhausts, prices snap back violently. This strategy identifies those
exact moments using wick analysis and volume spikes as proxies for cascade events.

Academic backing: Brunnermeier & Pedersen (2009) - margin spirals and liquidation.
Madhavan (2000) - market microstructure.

Parameters (5): wick_ratio_threshold=0.7, volume_spike_mult=3.0, recovery_pct=0.4,
                tp_atr_mult=3.0, sl_atr_mult=1.0
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""
    symbol: str           # e.g., "BTCUSDT"
    direction: str        # "BUY" or "SELL"
    confidence: float     # 0.0 to 1.0
    entry_price: float    # Suggested entry
    take_profit: float    # Target price
    stop_loss: float      # Stop price
    reason: str           # Why this signal


class LiquidationCascadeVRecoveryStrategy:
    """
    Crypto Liquidation Cascade V-Recovery Strategy

    Detects liquidation cascade events via extreme wicks combined with volume
    spikes, then enters in the recovery direction once the V-bounce forms.

    Logic:
    - Downside cascade: huge lower wick (wick ratio > 0.7) + volume > 3x average
    - V-recovery: close recovers into upper portion of bar range
    - RSI confirms oversold condition from the cascade
    - Upside cascade (long squeeze): huge upper wick + volume spike + close in lower range
    - Confidence scaled by wick extremity + volume spike magnitude + recovery quality
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dictionary with keys like 'wick_ratio_threshold', 'volume_spike_mult', etc.
        """
        self.params = params or {}
        self.wick_ratio_threshold = self.params.get('wick_ratio_threshold', 0.7)
        self.volume_spike_mult = self.params.get('volume_spike_mult', 3.0)
        self.recovery_pct = self.params.get('recovery_pct', 0.4)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.0)
        self.atr_period = self.params.get('atr_period', 14)
        self.rsi_period = self.params.get('rsi_period', 14)
        self.volume_avg_window = self.params.get('volume_avg_window', 20)
        self.rsi_oversold = self.params.get('rsi_oversold', 35)
        self.rsi_overbought = self.params.get('rsi_overbought', 65)
        self.lookback = self.params.get('lookback', 2)  # check current + previous bar

    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume]
            symbol: Trading pair being analyzed

        Returns:
            List of Signal objects (empty if no signal)
        """
        min_bars = max(self.volume_avg_window + 5, self.atr_period + 5, self.rsi_period + 5)
        if len(data) < min_bars:
            return []

        # Calculate indicators
        rsi = self._calculate_rsi(data['close'])
        atr = self._calculate_atr(data)
        vol_avg = data['volume'].rolling(window=self.volume_avg_window, min_periods=1).mean()

        current_price = float(data['close'].iloc[-1])
        current_rsi = float(rsi.iloc[-1])
        current_atr = float(atr.iloc[-1])

        if any(np.isnan(v) for v in [current_rsi, current_atr]):
            return []

        signals = []

        # Check current bar and previous bar for cascade events
        for offset in range(min(self.lookback, len(data))):
            idx = len(data) - 1 - offset
            if idx < 1:
                continue

            bar_open = float(data['open'].iloc[idx])
            bar_high = float(data['high'].iloc[idx])
            bar_low = float(data['low'].iloc[idx])
            bar_close = float(data['close'].iloc[idx])
            bar_volume = float(data['volume'].iloc[idx])
            bar_vol_avg = float(vol_avg.iloc[idx])

            bar_range = bar_high - bar_low
            if bar_range <= 0:
                continue

            volume_ratio = bar_volume / bar_vol_avg if bar_vol_avg > 0 else 0
            volume_spike = volume_ratio >= self.volume_spike_mult

            # --- DOWNSIDE CASCADE: huge lower wick + volume spike ---
            lower_wick_ratio = (min(bar_open, bar_close) - bar_low) / bar_range
            close_position = (bar_close - bar_low) / bar_range  # 1.0 = closed at high

            downside_cascade = (
                lower_wick_ratio >= self.wick_ratio_threshold
                and volume_spike
                and close_position >= (1.0 - self.recovery_pct)  # close in upper portion
            )

            # --- UPSIDE CASCADE (long squeeze): huge upper wick + volume spike ---
            upper_wick_ratio = (bar_high - max(bar_open, bar_close)) / bar_range
            close_from_top = (bar_high - bar_close) / bar_range  # 1.0 = closed at low

            upside_cascade = (
                upper_wick_ratio >= self.wick_ratio_threshold
                and volume_spike
                and close_from_top >= (1.0 - self.recovery_pct)  # close in lower portion
            )

            # --- BUY signal: downside cascade with V-recovery ---
            if downside_cascade and current_rsi < self.rsi_oversold:
                # Confidence: wick extremity + volume spike + recovery quality
                wick_score = min((lower_wick_ratio - self.wick_ratio_threshold) / (1.0 - self.wick_ratio_threshold), 1.0)
                vol_score = min((volume_ratio - self.volume_spike_mult) / self.volume_spike_mult, 1.0)
                recovery_score = close_position  # higher = better recovery
                confidence = 0.35 * wick_score + 0.35 * vol_score + 0.3 * recovery_score
                confidence = float(np.clip(confidence, 0.05, 0.95))

                tp = current_price + (current_atr * self.tp_atr_mult)
                sl = current_price - (current_atr * self.sl_atr_mult)

                cascade_bar = "current" if offset == 0 else f"{offset} bar(s) ago"
                signals.append(Signal(
                    symbol=symbol,
                    direction="BUY",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=(
                        f"Liquidation cascade V-recovery BUY ({cascade_bar}): "
                        f"lower wick ratio={lower_wick_ratio:.2f} > {self.wick_ratio_threshold}, "
                        f"vol spike={volume_ratio:.1f}x, close pos={close_position:.2f}, "
                        f"RSI={current_rsi:.1f}"
                    )
                ))
                break  # Only one signal per bar

            # --- SELL signal: upside cascade (long squeeze) ---
            elif upside_cascade and current_rsi > self.rsi_overbought:
                wick_score = min((upper_wick_ratio - self.wick_ratio_threshold) / (1.0 - self.wick_ratio_threshold), 1.0)
                vol_score = min((volume_ratio - self.volume_spike_mult) / self.volume_spike_mult, 1.0)
                recovery_score = close_from_top  # higher = more rejection
                confidence = 0.35 * wick_score + 0.35 * vol_score + 0.3 * recovery_score
                confidence = float(np.clip(confidence, 0.05, 0.95))

                tp = current_price - (current_atr * self.tp_atr_mult)
                sl = current_price + (current_atr * self.sl_atr_mult)

                cascade_bar = "current" if offset == 0 else f"{offset} bar(s) ago"
                signals.append(Signal(
                    symbol=symbol,
                    direction="SELL",
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=(
                        f"Long squeeze V-rejection SELL ({cascade_bar}): "
                        f"upper wick ratio={upper_wick_ratio:.2f} > {self.wick_ratio_threshold}, "
                        f"vol spike={volume_ratio:.1f}x, rejection={close_from_top:.2f}, "
                        f"RSI={current_rsi:.1f}"
                    )
                ))
                break  # Only one signal per bar

        return signals

    def _calculate_rsi(self, prices: pd.Series) -> pd.Series:
        """Calculate Relative Strength Index."""
        delta = prices.diff()
        gains = delta.where(delta > 0, 0)
        losses = -delta.where(delta < 0, 0)
        avg_gains = gains.rolling(window=self.rsi_period, min_periods=1).mean()
        avg_losses = losses.rolling(window=self.rsi_period, min_periods=1).mean()
        rs = avg_gains / avg_losses
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def _calculate_atr(self, data: pd.DataFrame) -> pd.Series:
        """Calculate Average True Range."""
        high = data['high']
        low = data['low']
        close = data['close']
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=self.atr_period, min_periods=1).mean()
        return atr


# ==============================================================================
# TESTING - Required: Verify your strategy works
# ==============================================================================

if __name__ == "__main__":
    """Expanding-window backtest with synthetic data."""

    np.random.seed(42)
    n = 300

    # Generate synthetic data with liquidation-like events
    btc_returns = np.random.normal(0.0005, 0.03, n)

    # Insert some liquidation-like crash events
    for i in [50, 120, 200, 250]:
        btc_returns[i] = -0.08  # Big down move

    btc_prices = 50000 * np.exp(np.cumsum(btc_returns))

    test_data = pd.DataFrame({
        'open': btc_prices * (1 + np.random.normal(0, 0.002, n)),
        'high': btc_prices * (1 + abs(np.random.normal(0, 0.015, n))),
        'low': btc_prices * (1 - abs(np.random.normal(0, 0.025, n))),
        'close': btc_prices,
        'volume': np.random.uniform(500, 5000, n)
    })

    # Add volume spikes and extreme lower wicks at liquidation events
    for i in [50, 120, 200, 250]:
        test_data.loc[i, 'volume'] *= 5          # Massive volume spike
        test_data.loc[i, 'low'] *= 0.93          # Big lower wick (cascade)
        # Ensure close is in upper portion of range (V-recovery)
        bar_low = test_data.loc[i, 'low']
        bar_high = test_data.loc[i, 'high']
        test_data.loc[i, 'close'] = bar_low + 0.75 * (bar_high - bar_low)
        test_data.loc[i, 'open'] = bar_low + 0.85 * (bar_high - bar_low)

    strategy = LiquidationCascadeVRecoveryStrategy()
    all_signals = []
    min_bars = 30

    for end_idx in range(min_bars, len(test_data)):
        window = test_data.iloc[:end_idx + 1]
        sigs = strategy.generate_signals(window, symbol="BTCUSDT")
        for s in sigs:
            all_signals.append((end_idx, s))

    # Print results
    buy_count = sum(1 for _, s in all_signals if s.direction == "BUY")
    sell_count = sum(1 for _, s in all_signals if s.direction == "SELL")
    print(f"=== Liquidation Cascade V-Recovery Strategy ===")
    print(f"Bars analyzed: {n - min_bars}")
    print(f"Total signals: {len(all_signals)} (BUY: {buy_count}, SELL: {sell_count})")
    print(f"Signal rate: {len(all_signals) / (n - min_bars) * 100:.1f}%")

    if all_signals:
        avg_conf = np.mean([s.confidence for _, s in all_signals])
        print(f"Avg confidence: {avg_conf:.3f}")

    for bar_idx, sig in all_signals[:5]:
        print(f"\n  Bar {bar_idx}: {sig.direction} {sig.symbol}")
        print(f"    Confidence: {sig.confidence:.1%}")
        print(f"    Entry: ${sig.entry_price:,.2f}")
        print(f"    TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"    Reason: {sig.reason}")

    if len(all_signals) > 5:
        print(f"\n  ... and {len(all_signals) - 5} more signals")
