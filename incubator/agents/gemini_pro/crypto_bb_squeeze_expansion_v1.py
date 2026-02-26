"""
Bollinger Band Width Squeeze -> Expansion Strategy
===================================================

Created by: gemini_pro
Date: 2026-02-26
Baby Strat #11

Strategy Logic:
- Calculate BB (20-period, 2 std) and BB Width = (upper - lower) / middle
- Track BB Width percentile over 120 bars to detect squeezes (coil phase)
- BUY when: recent squeeze (width in bottom 10th pctile within 5 bars),
  width expansion ratio > 1.5, price breaks above upper BB, volume > 1.3x avg
- SELL when: same squeeze conditions, price breaks below lower BB, volume > 1.3x avg
- TP: 3.0x ATR (wide -- catching explosive moves), SL: 1.5x ATR
- Confidence: scaled by squeeze tightness + expansion rate

Unique Value Proposition:
Standard BB strategies buy/sell at band touches. This strategy does NOT do that.
Instead, it detects the rare squeeze-then-expansion pattern where price coils
tightly (low volatility) and then explodes. 80%+ of major moves are preceded by
squeezes (Bollinger, 2001). This captures directional breakouts, not mean reversion.

Academic backing: John Bollinger's "Bollinger on Bollinger Bands" (2001) -- squeeze
patterns precede explosive moves. Keltner Channel squeeze concept (Carter, 2012).

Parameters (5): bb_period=20, bb_std=2.0, squeeze_percentile=10,
                expansion_ratio=1.5, lookback_for_squeeze=5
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


class BBSqueezeExpansionStrategy:
    """
    Bollinger Band Width Squeeze -> Expansion Strategy

    Detects when BB width reaches its lowest percentile (squeeze/coil phase),
    then triggers when width starts expanding -- catching the explosive move
    out of consolidation. This is a volatility breakout strategy, NOT a
    standard BB mean-reversion strategy.

    Logic:
    - BB Width = (upper - lower) / middle
    - BB Width percentile = rank of current width in last 120 bars
    - Width expansion = current width / width 3 bars ago
    - BUY: recent squeeze + expansion starting + price > upper BB + volume spike
    - SELL: recent squeeze + expansion starting + price < lower BB + volume spike
    - Confidence weighted by squeeze tightness and expansion magnitude
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dictionary with keys like 'bb_period', 'bb_std', etc.
        """
        self.params = params or {}
        self.bb_period = self.params.get('bb_period', 20)
        self.bb_std = self.params.get('bb_std', 2.0)
        self.squeeze_percentile = self.params.get('squeeze_percentile', 10)
        self.expansion_ratio = self.params.get('expansion_ratio', 1.5)
        self.lookback_for_squeeze = self.params.get('lookback_for_squeeze', 5)
        self.width_percentile_window = self.params.get('width_percentile_window', 120)
        self.expansion_lag = self.params.get('expansion_lag', 3)
        self.volume_avg_period = self.params.get('volume_avg_period', 20)
        self.volume_mult = self.params.get('volume_mult', 1.3)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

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
        min_bars = max(
            self.width_percentile_window + self.bb_period,
            self.volume_avg_period + 5,
            self.atr_period + 5,
            self.expansion_lag + self.bb_period + 5
        )
        if len(data) < min_bars:
            return []

        # Calculate indicators
        bb_upper, bb_middle, bb_lower = self._calculate_bollinger(data['close'])
        bb_width = self._calculate_bb_width(bb_upper, bb_middle, bb_lower)
        width_percentiles = self._calculate_width_percentiles(bb_width)
        atr = self._calculate_atr(data)
        avg_volume = data['volume'].rolling(window=self.volume_avg_period, min_periods=1).mean()

        # Check for NaN at the current bar
        idx = len(data) - 1
        if (np.isnan(bb_upper.iloc[idx]) or np.isnan(bb_width.iloc[idx])
                or np.isnan(atr.iloc[idx]) or np.isnan(width_percentiles.iloc[idx])):
            return []

        current_price = float(data['close'].iloc[idx])
        current_atr = float(atr.iloc[idx])
        current_volume = float(data['volume'].iloc[idx])
        current_avg_vol = float(avg_volume.iloc[idx])
        current_upper = float(bb_upper.iloc[idx])
        current_lower = float(bb_lower.iloc[idx])
        current_width = float(bb_width.iloc[idx])

        signals = []

        # --- Check for recent squeeze within lookback window ---
        squeeze_detected = False
        min_pctile_in_window = 100.0
        for look_back in range(0, min(self.lookback_for_squeeze, len(width_percentiles))):
            pctile_idx = idx - look_back
            if pctile_idx < 0:
                break
            pctile_val = float(width_percentiles.iloc[pctile_idx])
            if not np.isnan(pctile_val):
                min_pctile_in_window = min(min_pctile_in_window, pctile_val)
                if pctile_val <= self.squeeze_percentile:
                    squeeze_detected = True

        if not squeeze_detected:
            return []

        # --- Check for width expansion ---
        expansion_idx = idx - self.expansion_lag
        if expansion_idx < 0 or np.isnan(bb_width.iloc[expansion_idx]):
            return []
        width_ago = float(bb_width.iloc[expansion_idx])
        if width_ago <= 0:
            return []
        expansion = current_width / width_ago

        if expansion < self.expansion_ratio:
            return []

        # --- Check volume confirmation ---
        if current_avg_vol <= 0:
            return []
        volume_ratio = current_volume / current_avg_vol
        volume_confirmed = volume_ratio >= self.volume_mult

        if not volume_confirmed:
            return []

        # --- Compute confidence ---
        # Lower percentile = tighter squeeze = higher confidence
        squeeze_score = max(0.0, (self.squeeze_percentile - min_pctile_in_window) / self.squeeze_percentile)
        # Higher expansion = more explosive = higher confidence
        expansion_score = min(1.0, (expansion - self.expansion_ratio) / self.expansion_ratio)
        # Volume boost
        volume_score = min(1.0, (volume_ratio - self.volume_mult) / self.volume_mult)

        confidence = 0.45 * squeeze_score + 0.35 * expansion_score + 0.20 * volume_score
        confidence = float(np.clip(confidence, 0.05, 0.95))

        # --- BUY: price breaks above upper BB (upside breakout) ---
        if current_price > current_upper:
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
                    f"BB Squeeze Expansion BUY: width pctile={min_pctile_in_window:.1f}% "
                    f"(squeeze <{self.squeeze_percentile}%), expansion={expansion:.2f}x "
                    f"(>{self.expansion_ratio}x), price ${current_price:,.2f} > upper BB "
                    f"${current_upper:,.2f}, vol={volume_ratio:.1f}x avg"
                )
            ))

        # --- SELL: price breaks below lower BB (downside breakout) ---
        elif current_price < current_lower:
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
                    f"BB Squeeze Expansion SELL: width pctile={min_pctile_in_window:.1f}% "
                    f"(squeeze <{self.squeeze_percentile}%), expansion={expansion:.2f}x "
                    f"(>{self.expansion_ratio}x), price ${current_price:,.2f} < lower BB "
                    f"${current_lower:,.2f}, vol={volume_ratio:.1f}x avg"
                )
            ))

        return signals

    def _calculate_bollinger(self, prices: pd.Series):
        """Calculate Bollinger Bands (upper, middle, lower)."""
        middle = prices.rolling(window=self.bb_period, min_periods=self.bb_period).mean()
        std = prices.rolling(window=self.bb_period, min_periods=self.bb_period).std()
        upper = middle + (std * self.bb_std)
        lower = middle - (std * self.bb_std)
        return upper, middle, lower

    def _calculate_bb_width(
        self,
        upper: pd.Series,
        middle: pd.Series,
        lower: pd.Series
    ) -> pd.Series:
        """Calculate Bollinger Band Width = (upper - lower) / middle."""
        width = (upper - lower) / middle
        width = width.replace([np.inf, -np.inf], np.nan)
        return width

    def _calculate_width_percentiles(self, bb_width: pd.Series) -> pd.Series:
        """
        Calculate the rolling percentile rank of BB Width over the
        percentile window. Returns values 0-100.
        """
        def pctile_rank(x):
            if len(x) < 10 or np.isnan(x.iloc[-1]):
                return np.nan
            current = x.iloc[-1]
            count_below = np.sum(x.iloc[:-1] < current)
            total = len(x) - 1
            return (count_below / total) * 100.0

        percentiles = bb_width.rolling(
            window=self.width_percentile_window,
            min_periods=max(20, self.width_percentile_window // 2)
        ).apply(pctile_rank, raw=False)
        return percentiles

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
    n = 400

    # Generate synthetic OHLCV data with squeeze-then-expansion phases
    # Phase 1 (0-100): normal volatility
    # Phase 2 (100-200): tightening / squeeze (low volatility)
    # Phase 3 (200-300): explosive expansion (high volatility breakout)
    # Phase 4 (300-400): another squeeze then expansion
    prices = np.zeros(n)
    prices[0] = 50000.0
    volatility = np.zeros(n)

    for i in range(1, n):
        if 100 <= i < 180:
            # Squeeze phase: very low volatility
            vol = 50 + 30 * np.sin(i * 0.1)
            volatility[i] = vol
        elif 180 <= i < 220:
            # Expansion phase: explosive upside breakout
            vol = 800 + 200 * (i - 180) / 40
            volatility[i] = vol
            prices[i] = prices[i - 1] + 150 + np.random.normal(0, vol)
            continue
        elif 280 <= i < 340:
            # Another squeeze phase
            vol = 40 + 20 * np.sin(i * 0.15)
            volatility[i] = vol
        elif 340 <= i < 380:
            # Expansion phase: explosive downside breakout
            vol = 700 + 150 * (i - 340) / 40
            volatility[i] = vol
            prices[i] = prices[i - 1] - 120 + np.random.normal(0, vol)
            continue
        else:
            vol = 300
            volatility[i] = vol

        prices[i] = prices[i - 1] + np.random.normal(0, vol)

    # Generate volume with spikes during expansion
    base_vol = np.random.uniform(100, 500, n)
    for i in range(180, 220):
        base_vol[i] *= 2.5  # Volume spike during upside expansion
    for i in range(340, 380):
        base_vol[i] *= 2.5  # Volume spike during downside expansion

    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + np.abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': base_vol
    })

    strategy = BBSqueezeExpansionStrategy()
    all_signals = []
    min_bars = 150  # Need enough for 120-bar percentile window + BB period

    for end_idx in range(min_bars, len(test_data)):
        window = test_data.iloc[:end_idx + 1]
        sigs = strategy.generate_signals(window, symbol="BTCUSDT")
        for s in sigs:
            all_signals.append((end_idx, s))

    # Print results
    buy_count = sum(1 for _, s in all_signals if s.direction == "BUY")
    sell_count = sum(1 for _, s in all_signals if s.direction == "SELL")
    print(f"=== BB Squeeze Expansion Strategy ===")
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
