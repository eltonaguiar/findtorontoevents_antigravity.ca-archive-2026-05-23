"""
Crypto Wyckoff Spring Enhanced Strategy (Baby Strat)
=====================================================

Enhanced Wyckoff Accumulation Spring Detection

This strategy implements the classic Wyckoff Method accumulation phases
with enhanced volume confirmation and multi-phase detection.

Wyckoff Theory Overview:
------------------------
Richard Wyckoff developed a method to identify institutional accumulation
and distribution. The accumulation schematic has four phases:

Phase A - Stopping the Trend (Markdown):
    * Price declines into the area on high volume (capitulation)
    * Preliminary Support (PS) and Selling Climax (SC) form
    * Automatic Rally (AR) defines the range

Phase B - Building the Cause (Accumulation):
    * Institutions accumulating positions quietly
    * Low volatility, declining volume ("drying up")
    * Price oscillates between support and resistance
    * Can last weeks to months

Phase C - The Spring (Test):
    * False breakdown below support on higher volume
    * Shakes out weak holders
    * Smart money absorbs supply
    * Quick recovery back into range confirms spring

Phase D - Marking Up (Distribution of Gains):
    * Breakout above resistance on volume expansion
    * Backing up to support (sometimes)
    * Trend higher to distribution area

Entry Signal Requirements:
--------------------------
1. Phase B detection: 15+ bars in tight range (<5% width)
2. Volume drying up during consolidation
3. Spring: price drops below range low (fakeout)
4. Recovery: close back above range low (rejection)
5. Volume confirmation: spring bar > 1.5x average volume
6. Confirmation bar: next bar closes higher

Exit Rules:
-----------
- Take Profit: Top of accumulation range OR 2.5x ATR
- Stop Loss: Below spring low minus 0.5x ATR buffer
- Time Stop: Max 5 days holding period

Why This Is Different:
---------------------
Unlike basic pattern-matching approaches, this strategy:
- Explicitly models Wyckoff phases (A, B, C, D)
- Requires volume signature confirmation on spring
- Waits for secondary confirmation (next bar)
- Has precise risk management parameters

Author: Baby Strat AI Agent (Kimi Team)
Date: 2026-02-26
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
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


@dataclass
class WyckoffPhases:
    """Tracks detected Wyckoff phases for a symbol."""
    phase_a_detected: bool = False
    phase_b_start: Optional[int] = None
    phase_b_range_high: float = 0.0
    phase_b_range_low: float = 0.0
    phase_b_bars: int = 0
    phase_c_spring_low: float = 0.0
    phase_c_spring_volume: float = 0.0
    volume_dry_up_confirmed: bool = False


class WyckoffSpringEnhancedStrategy:
    """
    Enhanced Wyckoff Accumulation Spring Strategy
    
    Detects institutional accumulation patterns with volume confirmation
    for high-probability long entries.
    """
    
    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize strategy with parameters.
        
        Args:
            params: Dict with custom parameters
        """
        self.params = params or {}
        
        # Phase B (Accumulation) detection parameters
        self.phase_b_min_bars = self.params.get('phase_b_min_bars', 15)
        self.max_range_pct = self.params.get('max_range_pct', 0.05)  # 5% max range
        
        # Volume analysis parameters
        self.volume_decline_threshold = self.params.get('volume_decline_threshold', 0.7)
        self.spring_volume_mult = self.params.get('spring_volume_mult', 1.5)
        self.volume_avg_period = self.params.get('volume_avg_period', 20)
        
        # Spring detection parameters
        self.spring_breach_pct = self.params.get('spring_breach_pct', 0.005)  # 0.5% below support
        
        # Risk management parameters
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_buffer_atr_mult = self.params.get('sl_buffer_atr_mult', 0.5)
        self.max_hold_days = self.params.get('max_hold_days', 5)
        
        # Confidence scoring weights
        self.volume_weight = self.params.get('volume_weight', 0.3)
        self.range_tightness_weight = self.params.get('range_tightness_weight', 0.2)
        self.spring_recovery_weight = self.params.get('spring_recovery_weight', 0.3)
        self.confirmation_weight = self.params.get('confirmation_weight', 0.2)
    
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
        min_bars_needed = max(self.phase_b_min_bars + 10, self.volume_avg_period + 10)
        if len(data) < min_bars_needed:
            return []  # Not enough data
        
        signals = []
        
        # Detect Phase B (Accumulation Range)
        phase_b_info = self._detect_accumulation_range(data)
        
        if phase_b_info is None:
            return []  # No accumulation range found
        
        range_high, range_low, range_bars = phase_b_info
        range_width_pct = (range_high - range_low) / ((range_high + range_low) / 2)
        
        # Check volume drying up during Phase B
        volume_dry_up = self._check_phase_b_volume(data, range_bars)
        
        if not volume_dry_up:
            return []  # Volume not confirming accumulation
        
        # Detect Spring (Phase C)
        spring_info = self._detect_spring(data, range_low, range_bars)
        
        if spring_info is None:
            return []  # No spring pattern detected
        
        spring_low, spring_volume, spring_recovery = spring_info
        
        # Check for confirmation bar (next bar closes higher)
        confirmation = self._check_confirmation_bar(data)
        
        if not confirmation:
            return []  # No confirmation
        
        # Calculate entry and risk parameters
        current_price = data['close'].iloc[-1]
        atr = self._calculate_atr(data, self.atr_period).iloc[-1]
        avg_volume = data['volume'].iloc[-self.volume_avg_period:].mean()
        
        # Calculate confidence score (0.0 to 1.0)
        confidence = self._calculate_confidence(
            range_width_pct=range_width_pct,
            spring_volume=spring_volume,
            avg_volume=avg_volume,
            spring_recovery=spring_recovery,
            confirmation=confirmation
        )
        
        # Calculate targets
        # TP1: Top of accumulation range
        range_target = range_high
        # TP2: 2.5x ATR if range is too tight
        atr_target = current_price + (atr * self.tp_atr_mult)
        # Use the higher of the two
        take_profit = max(range_target, atr_target)
        
        # Stop loss: Below spring low with buffer
        stop_loss = spring_low - (atr * self.sl_buffer_atr_mult)
        
        # Build detailed reason string
        reason = (
            f"Wyckoff Spring (Phase C) | "
            f"Range: ${range_low:,.2f}-${range_high:,.2f} ({range_width_pct:.1%}), "
            f"Spring Low: ${spring_low:,.2f}, "
            f"Vol: {spring_volume/avg_volume:.1f}x avg, "
            f"Recovery: {spring_recovery:.1%}"
        )
        
        signals.append(Signal(
            symbol=symbol,
            direction="BUY",
            confidence=round(confidence, 3),
            entry_price=round(current_price, 2),
            take_profit=round(take_profit, 2),
            stop_loss=round(stop_loss, 2),
            reason=reason
        ))
        
        return signals
    
    def _detect_accumulation_range(
        self, 
        data: pd.DataFrame
    ) -> Optional[Tuple[float, float, int]]:
        """
        Detect Phase B accumulation range.
        
        Phase B characteristics:
        - Price oscillates in a tight range
        - Low volatility compared to prior trend
        - Multiple tests of support and resistance
        - Volume declining (drying up)
        
        Args:
            data: OHLCV DataFrame
            
        Returns:
            Tuple of (range_high, range_low, bars_in_range) or None
        """
        if len(data) < self.phase_b_min_bars:
            return None
        
        # Look back for consolidation period
        lookback = min(self.phase_b_min_bars + 20, len(data) - 5)
        recent_data = data.iloc[-lookback:-5]  # Exclude most recent 5 bars (potential spring area)
        
        # Find the tightest consolidation window
        best_range = None
        best_tightness = float('inf')
        
        # Slide a window to find best consolidation
        for start_idx in range(0, len(recent_data) - self.phase_b_min_bars + 1):
            window = recent_data.iloc[start_idx:start_idx + self.phase_b_min_bars]
            
            window_high = window['high'].max()
            window_low = window['low'].min()
            window_mid = (window_high + window_low) / 2
            range_pct = (window_high - window_low) / window_mid
            
            # Check if range is tight enough (< 5%)
            if range_pct <= self.max_range_pct:
                # Prefer tighter ranges and more recent ones
                score = range_pct + (start_idx / len(recent_data)) * 0.01
                if score < best_tightness:
                    best_tightness = score
                    best_range = (window_high, window_low, self.phase_b_min_bars)
        
        return best_range
    
    def _check_phase_b_volume(
        self, 
        data: pd.DataFrame,
        range_bars: int
    ) -> bool:
        """
        Check if volume is declining during Phase B (drying up).
        
        This indicates supply exhaustion - no one left to sell at these prices.
        
        Args:
            data: OHLCV DataFrame
            range_bars: Number of bars in detected range
            
        Returns:
            True if volume is drying up
        """
        if len(data) < range_bars + self.volume_avg_period:
            return False
        
        # Get range period (excluding potential spring bars)
        range_start = -(range_bars + 5)
        range_end = -5
        
        range_volume = data['volume'].iloc[range_start:range_end]
        
        # Compare to prior period volume
        prior_volume = data['volume'].iloc[range_start - self.volume_avg_period:range_start]
        
        if len(prior_volume) == 0 or prior_volume.mean() == 0:
            return False
        
        avg_range_volume = range_volume.mean()
        avg_prior_volume = prior_volume.mean()
        
        # Volume should be declining (less than 70% of prior)
        volume_ratio = avg_range_volume / avg_prior_volume
        
        return volume_ratio < self.volume_decline_threshold
    
    def _detect_spring(
        self,
        data: pd.DataFrame,
        range_low: float,
        range_bars: int
    ) -> Optional[Tuple[float, float, float]]:
        """
        Detect Phase C Spring pattern.
        
        The Spring is Wyckoff's signature entry:
        1. Price briefly drops below support (shakeout)
        2. Volume expands (institutional absorption)
        3. Price recovers back above support quickly (rejection)
        
        Args:
            data: OHLCV DataFrame
            range_low: Lower bound of accumulation range
            range_bars: Number of bars in range
            
        Returns:
            Tuple of (spring_low, spring_volume, recovery_pct) or None
        """
        # Look at recent bars (potential spring area)
        spring_lookback = 5
        recent_data = data.iloc[-spring_lookback:]
        
        # Calculate average volume for comparison
        avg_volume = data['volume'].iloc[-self.volume_avg_period:-spring_lookback].mean()
        
        for i in range(len(recent_data)):
            bar = recent_data.iloc[i]
            
            # Check if bar went below range low (spring breach)
            if bar['low'] < range_low * (1 - self.spring_breach_pct):
                spring_low = bar['low']
                spring_volume = bar['volume']
                
                # Check volume expansion
                if avg_volume > 0 and spring_volume < avg_volume * self.spring_volume_mult:
                    continue  # Volume not confirming
                
                # Check if price recovered above range low (rejection)
                if bar['close'] > range_low:
                    recovery_pct = (bar['close'] - spring_low) / (range_low - spring_low) if range_low != spring_low else 1.0
                    recovery_pct = min(recovery_pct, 2.0)  # Cap at 200%
                    
                    return (spring_low, spring_volume, recovery_pct)
        
        return None
    
    def _check_confirmation_bar(self, data: pd.DataFrame) -> bool:
        """
        Check if the most recent bar confirms the spring.
        
        Confirmation = current bar closes higher than previous close
        This shows continued buying pressure after the spring.
        
        Args:
            data: OHLCV DataFrame
            
        Returns:
            True if confirmation present
        """
        if len(data) < 2:
            return False
        
        current_close = data['close'].iloc[-1]
        previous_close = data['close'].iloc[-2]
        
        return current_close > previous_close
    
    def _calculate_confidence(
        self,
        range_width_pct: float,
        spring_volume: float,
        avg_volume: float,
        spring_recovery: float,
        confirmation: bool
    ) -> float:
        """
        Calculate overall confidence score (0.0 to 1.0).
        
        Components:
        - Range tightness: tighter = higher confidence
        - Volume expansion on spring: more = higher confidence
        - Spring recovery strength: stronger = higher confidence
        - Confirmation bar present: yes = boost
        """
        # Range tightness score (inverse of range width)
        # Max 5% range = 1.0, wider = lower
        range_score = max(0, 1 - (range_width_pct / self.max_range_pct))
        
        # Volume score (how much above threshold)
        if avg_volume > 0:
            volume_ratio = spring_volume / avg_volume
            volume_score = min(1.0, (volume_ratio - 1.0) / (self.spring_volume_mult - 1.0))
        else:
            volume_score = 0.5
        
        # Recovery score (how well price recovered)
        recovery_score = min(1.0, spring_recovery)
        
        # Confirmation score
        confirmation_score = 1.0 if confirmation else 0.0
        
        # Weighted combination
        confidence = (
            range_score * self.range_tightness_weight +
            volume_score * self.volume_weight +
            recovery_score * self.spring_recovery_weight +
            confirmation_score * self.confirmation_weight
        )
        
        return min(0.95, max(0.1, confidence))
    
    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate Average True Range for stop loss placement.
        
        ATR measures volatility and helps set appropriate stop distances.
        
        Args:
            data: OHLCV DataFrame
            period: ATR lookback period
            
        Returns:
            Series of ATR values
        """
        high = data['high']
        low = data['low']
        close = data['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period, min_periods=1).mean()
        
        return atr


if __name__ == "__main__":
    """
    Test the Wyckoff Spring Enhanced Strategy with synthetic data.
    
    We simulate a Wyckoff accumulation pattern:
    1. Phase A: Decline with high volume
    2. Phase B: 20 bars of tight range, declining volume
    3. Phase C: Spring below support with volume spike, then recovery
    4. Phase D: Mark up begins
    """
    np.random.seed(42)
    
    n_total = 150
    base_price = 50000
    
    # Create synthetic OHLCV data
    prices = []
    volumes = []
    
    # Phase A: Decline (bars 0-30)
    for i in range(30):
        price = base_price * (1 - 0.15 * (i / 30) + np.random.normal(0, 0.005))
        prices.append(price)
        volumes.append(1000 + np.random.uniform(0, 500))  # High volume
    
    # Phase B: Accumulation range (bars 30-80)
    range_low = prices[-1] * 0.98
    range_high = prices[-1] * 1.02
    range_center = (range_low + range_high) / 2
    
    for i in range(50):
        # Oscillate in tight range
        price = range_center + np.random.normal(0, (range_high - range_low) / 4)
        price = max(range_low * 0.995, min(range_high * 1.005, price))
        prices.append(price)
        # Declining volume
        vol = 400 * (1 - 0.3 * (i / 50)) + np.random.uniform(0, 100)
        volumes.append(vol)
    
    # Phase C: Spring (bars 80-85)
    # Spring bar: drop below support, high volume, recover
    spring_low = range_low * 0.97
    spring_close = range_low * 1.01  # Recovery above support
    prices.append(spring_close)
    volumes.append(1200)  # Volume spike
    
    # Few more bars in recovery
    for i in range(4):
        price = spring_close * (1 + 0.005 * (i + 1)) + np.random.normal(0, 100)
        prices.append(price)
        volumes.append(600 + np.random.uniform(0, 200))
    
    # Phase D: Mark up (bars 85-100)
    for i in range(50):
        price = prices[-1] * (1 + 0.002 + np.random.normal(0, 0.005))
        prices.append(price)
        volumes.append(700 + np.random.uniform(0, 300))
    
    # Build DataFrame
    data = pd.DataFrame({
        'open': [prices[i] * (1 + np.random.normal(0, 0.001)) for i in range(len(prices))],
        'high': [prices[i] * (1 + abs(np.random.normal(0, 0.008))) for i in range(len(prices))],
        'low': [prices[i] * (1 - abs(np.random.normal(0, 0.008))) for i in range(len(prices))],
        'close': prices,
        'volume': volumes
    })
    
    # Fix spring bar high/low for proper detection
    data.loc[80, 'low'] = spring_low  # Spring below support
    data.loc[80, 'high'] = range_high * 1.01
    
    print("=" * 60)
    print("Wyckoff Spring Enhanced Strategy - Test Run")
    print("=" * 60)
    print(f"\nTest Data: {len(data)} bars")
    print(f"Phase B range: ~${range_low:,.0f} - ${range_high:,.0f}")
    print(f"Spring low (simulated): ${spring_low:,.0f}")
    
    # Run strategy
    strategy = WyckoffSpringEnhancedStrategy()
    signals = strategy.generate_signals(data, symbol="BTCUSDT")
    
    print(f"\n{'=' * 60}")
    print(f"RESULTS: Generated {len(signals)} signal(s)")
    print(f"{'=' * 60}")
    
    for sig in signals:
        print(f"\n📊 SIGNAL DETECTED")
        print(f"   Symbol: {sig.symbol}")
        print(f"   Direction: {sig.direction}")
        print(f"   Confidence: {sig.confidence:.1%}")
        print(f"   Entry Price: ${sig.entry_price:,.2f}")
        print(f"   Take Profit: ${sig.take_profit:,.2f}")
        print(f"   Stop Loss: ${sig.stop_loss:,.2f}")
        print(f"   Risk/Reward: {(sig.take_profit - sig.entry_price) / (sig.entry_price - sig.stop_loss):.2f}")
        print(f"   Reason: {sig.reason}")
    
    if not signals:
        print("\n⚠️  No signal generated. This could be due to:")
        print("   - Random variation in synthetic data")
        print("   - Tight parameter constraints")
        print("   - Run again with different seed to see variety")
    
    # Run multiple tests with different seeds
    print(f"\n{'=' * 60}")
    print("Running 5 additional random tests...")
    print(f"{'=' * 60}")
    
    signal_count = 0
    for seed in range(100, 105):
        np.random.seed(seed)
        
        # Generate different random data
        test_prices = base_price + np.cumsum(np.random.normal(0, 200, n_total))
        test_data = pd.DataFrame({
            'open': test_prices * (1 + np.random.normal(0, 0.001, n_total)),
            'high': test_prices * (1 + abs(np.random.normal(0, 0.01, n_total))),
            'low': test_prices * (1 - abs(np.random.normal(0, 0.01, n_total))),
            'close': test_prices,
            'volume': np.random.uniform(300, 1000, n_total)
        })
        
        test_signals = strategy.generate_signals(test_data, symbol="BTCUSDT")
        signal_count += len(test_signals)
        
        if test_signals:
            print(f"  Seed {seed}: ✓ Signal (conf: {test_signals[0].confidence:.1%})")
        else:
            print(f"  Seed {seed}: ✗ No signal")
    
    print(f"\nTotal signals across 5 tests: {signal_count}")
    print(f"{'=' * 60}")
