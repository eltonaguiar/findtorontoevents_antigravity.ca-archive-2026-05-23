"""
Crypto Session Handoff Momentum Strategy
=========================================

Created by: grok_3
Date: 2026-02-26
Baby Strat #13

Strategy Logic:
- Detect when one trading session establishes a strong directional move
- Bet on continuation into the next session
- "Session momentum" = last 5 bars' cumulative return direction and strength
- "Session volume" = last 5 bars' average volume vs 20-bar average
- BUY when: 5-bar momentum > +3%, volume > 1.5x avg, RSI 50-70, price > EMA-21
- SELL when: 5-bar momentum < -3%, volume > 1.5x avg, RSI 30-50, price < EMA-21
- TP: 2.0x ATR, SL: 1.5x ATR

Unique Value Proposition:
Crypto trades 24/7 across global sessions (Asia, London, NY). Strong moves in one
session tend to continue into the next as momentum traders pile in. This strategy
captures that session handoff effect using bar-based proxies for session behavior.

Academic backing: Eross et al. (2019) - intraday seasonality in cryptocurrency markets.
Corbet et al. (2020) - crypto market microstructure.

Parameters (5): momentum_window=5, momentum_threshold=0.03, volume_mult=1.5,
                ema_period=21, rsi_momentum_low=50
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


class SessionHandoffMomentumStrategy:
    """
    Crypto Session Handoff Momentum Strategy

    Detects strong directional moves over a short window (proxy for session
    momentum) and bets on continuation when volume confirms participation
    and RSI is in the momentum sweet spot (not exhausted).

    Logic:
    - Compute 5-bar cumulative return as session momentum proxy
    - Compare recent volume to 20-bar average for participation confirmation
    - RSI must be in momentum zone (50-70 for longs, 30-50 for shorts)
    - EMA-21 acts as trend direction filter
    - Confidence scaled by momentum magnitude + volume ratio + RSI position
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dictionary with keys like 'momentum_window', 'volume_mult', etc.
        """
        self.params = params or {}
        self.momentum_window = self.params.get('momentum_window', 5)
        self.momentum_threshold = self.params.get('momentum_threshold', 0.03)
        self.volume_mult = self.params.get('volume_mult', 1.5)
        self.ema_period = self.params.get('ema_period', 21)
        self.rsi_period = self.params.get('rsi_period', 14)
        self.rsi_momentum_low = self.params.get('rsi_momentum_low', 50)
        self.rsi_momentum_high = self.params.get('rsi_momentum_high', 70)
        self.rsi_bear_low = self.params.get('rsi_bear_low', 30)
        self.rsi_bear_high = self.params.get('rsi_bear_high', 50)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.volume_avg_window = self.params.get('volume_avg_window', 20)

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
        min_bars = max(self.volume_avg_window, self.ema_period, self.rsi_period + 5,
                       self.momentum_window + 5, self.atr_period + 5)
        if len(data) < min_bars:
            return []

        # Calculate indicators
        rsi = self._calculate_rsi(data['close'])
        atr = self._calculate_atr(data)
        ema = self._calculate_ema(data['close'], self.ema_period)
        session_momentum = self._calculate_session_momentum(data['close'])
        volume_ratio = self._calculate_volume_ratio(data['volume'])

        current_price = float(data['close'].iloc[-1])
        current_rsi = float(rsi.iloc[-1])
        current_atr = float(atr.iloc[-1])
        current_ema = float(ema.iloc[-1])
        current_momentum = float(session_momentum.iloc[-1])
        current_vol_ratio = float(volume_ratio.iloc[-1])

        if any(np.isnan(v) for v in [current_rsi, current_atr, current_ema,
                                      current_momentum, current_vol_ratio]):
            return []

        signals = []

        # Volume confirmation required for both directions
        volume_confirmed = current_vol_ratio > self.volume_mult

        # --- BUY: strong bullish session momentum + continuation setup ---
        if (current_momentum > self.momentum_threshold
                and volume_confirmed
                and self.rsi_momentum_low <= current_rsi <= self.rsi_momentum_high
                and current_price > current_ema):

            # Confidence: momentum strength + volume ratio + RSI position
            mom_score = min((current_momentum - self.momentum_threshold) / self.momentum_threshold, 1.0)
            vol_score = min((current_vol_ratio - self.volume_mult) / self.volume_mult, 1.0)
            rsi_score = (current_rsi - self.rsi_momentum_low) / (self.rsi_momentum_high - self.rsi_momentum_low)
            confidence = 0.4 * mom_score + 0.35 * vol_score + 0.25 * rsi_score
            confidence = float(np.clip(confidence, 0.05, 0.95))

            tp = current_price + (current_atr * self.tp_atr_mult)
            sl = current_price - (current_atr * self.sl_atr_mult)

            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Session handoff BUY: {self.momentum_window}-bar momentum={current_momentum:.2%} "
                    f"> {self.momentum_threshold:.1%}, vol ratio={current_vol_ratio:.1f}x, "
                    f"RSI={current_rsi:.1f}, price > EMA-{self.ema_period}"
                )
            ))

        # --- SELL: strong bearish session momentum + continuation setup ---
        elif (current_momentum < -self.momentum_threshold
              and volume_confirmed
              and self.rsi_bear_low <= current_rsi <= self.rsi_bear_high
              and current_price < current_ema):

            mom_score = min((abs(current_momentum) - self.momentum_threshold) / self.momentum_threshold, 1.0)
            vol_score = min((current_vol_ratio - self.volume_mult) / self.volume_mult, 1.0)
            rsi_score = (self.rsi_bear_high - current_rsi) / (self.rsi_bear_high - self.rsi_bear_low)
            confidence = 0.4 * mom_score + 0.35 * vol_score + 0.25 * rsi_score
            confidence = float(np.clip(confidence, 0.05, 0.95))

            tp = current_price - (current_atr * self.tp_atr_mult)
            sl = current_price + (current_atr * self.sl_atr_mult)

            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Session handoff SELL: {self.momentum_window}-bar momentum={current_momentum:.2%} "
                    f"< -{self.momentum_threshold:.1%}, vol ratio={current_vol_ratio:.1f}x, "
                    f"RSI={current_rsi:.1f}, price < EMA-{self.ema_period}"
                )
            ))

        return signals

    def _calculate_session_momentum(self, prices: pd.Series) -> pd.Series:
        """
        Calculate session momentum as cumulative return over momentum_window bars.

        Returns percentage return over the window.
        """
        shifted = prices.shift(self.momentum_window)
        momentum = (prices - shifted) / shifted
        return momentum

    def _calculate_volume_ratio(self, volume: pd.Series) -> pd.Series:
        """
        Calculate ratio of recent average volume to longer-term average.

        Recent = momentum_window bars, baseline = volume_avg_window bars.
        """
        recent_avg = volume.rolling(window=self.momentum_window, min_periods=1).mean()
        baseline_avg = volume.rolling(window=self.volume_avg_window, min_periods=1).mean()
        ratio = recent_avg / baseline_avg.replace(0, np.nan)
        return ratio

    def _calculate_ema(self, prices: pd.Series, period: int) -> pd.Series:
        """Calculate Exponential Moving Average."""
        return prices.ewm(span=period, adjust=False).mean()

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

    # Generate synthetic OHLCV data with session-like momentum bursts
    # Insert momentum bursts at specific points to test detection
    btc_returns = np.random.normal(0.0005, 0.02, n)

    # Insert bullish session bursts (5 consecutive up bars)
    for start in [40, 100, 180]:
        for j in range(5):
            btc_returns[start + j] = 0.012  # ~6% over 5 bars

    # Insert bearish session bursts
    for start in [70, 150, 230]:
        for j in range(5):
            btc_returns[start + j] = -0.012  # ~-6% over 5 bars

    btc_prices = 50000 * np.exp(np.cumsum(btc_returns))

    # Generate volume with spikes during momentum bursts
    base_volume = np.random.uniform(500, 2000, n)
    for start in [40, 70, 100, 150, 180, 230]:
        for j in range(5):
            base_volume[start + j] *= 3.0  # Volume spikes during sessions

    test_data = pd.DataFrame({
        'open': btc_prices * (1 + np.random.normal(0, 0.002, n)),
        'high': btc_prices * (1 + abs(np.random.normal(0, 0.012, n))),
        'low': btc_prices * (1 - abs(np.random.normal(0, 0.012, n))),
        'close': btc_prices,
        'volume': base_volume
    })

    strategy = SessionHandoffMomentumStrategy()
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
    print(f"=== Session Handoff Momentum Strategy ===")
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
