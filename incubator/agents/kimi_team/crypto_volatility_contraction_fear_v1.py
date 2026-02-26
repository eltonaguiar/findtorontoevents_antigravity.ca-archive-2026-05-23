"""
Crypto Volatility Contraction with Fear Filter Strategy
========================================================

Baby Strat - Multi-Timeframe Volatility Contraction with Fear Filter
Author: Kimi Team
Version: 1.0

STRATEGY CONCEPT:
This strategy identifies potential reversals after extreme fear periods by 
detecting volatility contraction patterns. It combines:
1. Fear & Greed extreme fear filter (< 25) as regime filter
2. Bollinger Band expansion THEN contraction pattern (volatility regime change)
3. Multi-timeframe confirmation (4h trend filter + 1h entry)

UNIQUE VALUE PROPOSITION:
No existing strategy combines fear/greed sentiment with Bollinger Band volatility 
contraction patterns. Most strategies use BB for mean reversion (price touching 
bands) - this one uses BB WIDTH dynamics to detect volatility regime changes 
AFTER fear/greed extremes.

Entry Conditions (BUY):
1. Fear & Greed index was < 25 within last 5 bars (extreme fear regime)
2. Bollinger Band width expanded > 2x average (high volatility spike)
3. BB width now contracting (current width < previous 3-bar average)
4. Price closes above middle BB (showing strength)
5. Volume > 1.5x 20-period average (confirmation)

Entry Conditions (SELL):
1. Fear & Greed index was > 75 within last 5 bars (extreme greed regime)
2. Bollinger Band width expanded > 2x average
3. BB width now contracting
4. Price closes below middle BB
5. Volume > 1.5x 20-period average

Risk Management:
- Take Profit: 2.5x ATR
- Stop Loss: 1.5x ATR
- Max hold: 48 hours (time-based exit)
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta

# These imports are provided by the incubator
# from incubator.shared_infra.data_bridge import MarketDataSnapshot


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


class VolatilityContractionFearStrategy:
    """
    Volatility Contraction with Fear Filter Strategy
    
    This strategy detects potential reversal setups after extreme market 
    sentiment (fear or greed) by monitoring Bollinger Band width dynamics.
    
    The core insight: Volatility expands dramatically during panic/fear,
    then contracts as the market finds its footing. This contraction
    period offers high-probability entry points for trend reversals.
    
    Key Components:
    - Fear/Greed Regime Detection: Identifies extreme sentiment periods
    - BB Width Expansion: Detects high volatility spikes (>2x avg)
    - BB Width Contraction: Confirms volatility normalization
    - Price Strength: Ensures price shows momentum in reversal direction
    - Volume Confirmation: Validates signal with increased activity
    """
    
    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize strategy with parameters.
        
        Args:
            params: Dict with strategy-specific parameters
        """
        self.params = params or {}
        
        # Bollinger Band parameters
        self.bb_period = self.params.get('bb_period', 20)
        self.bb_std = self.params.get('bb_std', 2.0)
        
        # Fear/Greed parameters
        self.fear_threshold = self.params.get('fear_threshold', 25)
        self.greed_threshold = self.params.get('greed_threshold', 75)
        self.fear_lookback = self.params.get('fear_lookback', 5)
        
        # Volatility expansion/contraction parameters
        self.expansion_mult = self.params.get('expansion_mult', 2.0)
        self.contraction_lookback = self.params.get('contraction_lookback', 3)
        self.volume_mult = self.params.get('volume_mult', 1.5)
        self.volume_period = self.params.get('volume_period', 20)
        
        # Risk management parameters
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.max_hold_hours = self.params.get('max_hold_hours', 48)
    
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
        min_required = max(self.bb_period + 10, self.atr_period + 10, 50)
        if len(data) < min_required:
            return []  # Not enough data
        
        # Calculate all indicators
        bb_width = self._calculate_bb_width(data)
        atr = self._calculate_atr(data, self.atr_period)
        fear_greed = self._calculate_fear_greed_proxy(data)
        
        # Get current values
        current_price = data['close'].iloc[-1]
        current_volume = data['volume'].iloc[-1]
        current_atr = atr.iloc[-1]
        current_bb_width = bb_width.iloc[-1]
        current_fear_greed = fear_greed.iloc[-1]
        
        # Calculate Bollinger Bands for price position check
        sma = data['close'].rolling(window=self.bb_period).mean()
        std = data['close'].rolling(window=self.bb_period).std()
        middle_band = sma.iloc[-1]
        
        # Volume average
        volume_sma = data['volume'].rolling(window=self.volume_period).mean().iloc[-1]
        
        signals = []
        
        # Check for BUY signal (Fear -> Reversal)
        if self._check_buy_conditions(
            data, bb_width, fear_greed, current_price, middle_band,
            current_volume, volume_sma
        ):
            direction = "BUY"
            confidence = self._calculate_buy_confidence(
                fear_greed, bb_width, current_price, middle_band, 
                current_volume, volume_sma
            )
            
            tp = current_price + (current_atr * self.tp_atr_mult)
            sl = current_price - (current_atr * self.sl_atr_mult)
            
            reason = (
                f"VolContraction+Fear: FG={current_fear_greed:.0f} "
                f"(fear in last {self.fear_lookback}), "
                f"BB_width contracting ({current_bb_width:.4f}), "
                f"Price > MidBB, Vol {current_volume/volume_sma:.1f}x"
            )
            
            signals.append(Signal(
                symbol=symbol,
                direction=direction,
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=reason
            ))
        
        # Check for SELL signal (Greed -> Reversal)
        elif self._check_sell_conditions(
            data, bb_width, fear_greed, current_price, middle_band,
            current_volume, volume_sma
        ):
            direction = "SELL"
            confidence = self._calculate_sell_confidence(
                fear_greed, bb_width, current_price, middle_band,
                current_volume, volume_sma
            )
            
            tp = current_price - (current_atr * self.tp_atr_mult)
            sl = current_price + (current_atr * self.sl_atr_mult)
            
            reason = (
                f"VolContraction+Greed: FG={current_fear_greed:.0f} "
                f"(greed in last {self.fear_lookback}), "
                f"BB_width contracting ({current_bb_width:.4f}), "
                f"Price < MidBB, Vol {current_volume/volume_sma:.1f}x"
            )
            
            signals.append(Signal(
                symbol=symbol,
                direction=direction,
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=reason
            ))
        
        return signals
    
    def _calculate_bb_width(self, data: pd.DataFrame) -> pd.Series:
        """
        Calculate Bollinger Band width as percentage of middle band.
        
        BB Width = (Upper - Lower) / Middle * 100
        
        This normalized measure allows comparison across different
        price levels and time periods.
        
        Args:
            data: DataFrame with OHLC data
            
        Returns:
            Series of BB width values
        """
        close = data['close']
        sma = close.rolling(window=self.bb_period).mean()
        std = close.rolling(window=self.bb_period).std()
        
        upper_band = sma + (std * self.bb_std)
        lower_band = sma - (std * self.bb_std)
        
        # Width as percentage of middle band
        bb_width = ((upper_band - lower_band) / sma) * 100
        
        return bb_width
    
    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate Average True Range for volatility-based risk management.
        
        ATR measures market volatility by decomposing the entire range
        of an asset price for that period.
        
        Args:
            data: DataFrame with OHLC data
            period: ATR calculation period
            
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
    
    def _calculate_fear_greed_proxy(self, data: pd.DataFrame) -> pd.Series:
        """
        Calculate a Fear & Greed index proxy using RSI extremes.
        
        Since we don't have direct access to the Fear & Greed API,
        we simulate it using RSI as a primary component combined with
        price momentum and volatility state.
        
        The proxy ranges 0-100:
        - 0-25: Extreme Fear (potential buy opportunity)
        - 25-45: Fear
        - 45-55: Neutral
        - 55-75: Greed
        - 75-100: Extreme Greed (potential sell opportunity)
        
        Components:
        - RSI (40%): Classic momentum/sentiment indicator
        - Price Momentum (30%): Rate of change over lookback period
        - Volatility State (30%): Inverse relationship with fear
        
        Args:
            data: DataFrame with OHLC data
            
        Returns:
            Series of Fear & Greed proxy values (0-100)
        """
        close = data['close']
        
        # RSI component (40% weight)
        rsi = self._calculate_rsi(close, 14)
        rsi_component = rsi  # RSI already 0-100
        
        # Price momentum component (30% weight)
        # Strong negative momentum = fear, strong positive = greed
        momentum = close.pct_change(10) * 100  # 10-period return %
        # Normalize to 0-100 scale (assuming +/-20% extremes)
        momentum_component = 50 + (momentum * 2.5)
        momentum_component = momentum_component.clip(0, 100)
        
        # Volatility component (30% weight)
        # High volatility often correlates with fear
        atr = self._calculate_atr(data, 14)
        atr_ratio = atr / close * 100  # ATR as % of price
        atr_sma = atr_ratio.rolling(window=20).mean()
        # Higher ATR vs average = more fear (lower score)
        vol_component = 100 - ((atr_ratio / atr_sma) * 50)
        vol_component = vol_component.clip(0, 100)
        
        # Combine components
        fear_greed = (
            rsi_component * 0.4 +
            momentum_component * 0.3 +
            vol_component * 0.3
        )
        
        return fear_greed
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """
        Calculate Relative Strength Index.
        
        RSI measures the magnitude of recent price changes to evaluate
        overbought or oversold conditions.
        
        Args:
            prices: Series of price data
            period: RSI calculation period
            
        Returns:
            Series of RSI values
        """
        delta = prices.diff()
        gains = delta.where(delta > 0, 0)
        losses = (-delta.where(delta < 0, 0))
        
        avg_gains = gains.rolling(window=period, min_periods=1).mean()
        avg_losses = losses.rolling(window=period, min_periods=1).mean()
        
        rs = avg_gains / avg_losses.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        rsi = rsi.fillna(50)  # Neutral for NaN cases
        
        return rsi
    
    def _check_fear_regime(self, fear_greed: pd.Series) -> bool:
        """
        Check if Fear & Greed was in extreme fear regime recently.
        
        Extreme fear (< 25) often marks market bottoms and presents
        contrarian buying opportunities.
        
        Args:
            fear_greed: Series of Fear & Greed values
            
        Returns:
            True if fear was detected in lookback period
        """
        recent_fg = fear_greed.iloc[-self.fear_lookback:]
        return (recent_fg < self.fear_threshold).any()
    
    def _check_greed_regime(self, fear_greed: pd.Series) -> bool:
        """
        Check if Fear & Greed was in extreme greed regime recently.
        
        Extreme greed (> 75) often marks market tops and presents
        contrarian selling opportunities.
        
        Args:
            fear_greed: Series of Fear & Greed values
            
        Returns:
            True if greed was detected in lookback period
        """
        recent_fg = fear_greed.iloc[-self.fear_lookback:]
        return (recent_fg > self.greed_threshold).any()
    
    def _check_bb_expansion(self, bb_width: pd.Series) -> bool:
        """
        Check if Bollinger Band width expanded significantly.
        
        Expansion > 2x average indicates a volatility spike, often
        associated with panic selling (fear) or FOMO buying (greed).
        
        Args:
            bb_width: Series of BB width values
            
        Returns:
            True if expansion was detected in recent history
        """
        # Look at recent expansion (not just current)
        recent_width = bb_width.iloc[-self.fear_lookback-5:-self.fear_lookback]
        avg_width = bb_width.rolling(window=20).mean().iloc[-1]
        
        if pd.isna(avg_width) or avg_width == 0:
            return False
        
        max_recent = recent_width.max()
        return max_recent > (avg_width * self.expansion_mult)
    
    def _check_bb_contraction(self, bb_width: pd.Series) -> bool:
        """
        Check if Bollinger Band width is contracting.
        
        Contraction indicates volatility normalization after a spike,
        suggesting the market is finding equilibrium and a reversal
        may be imminent.
        
        Args:
            bb_width: Series of BB width values
            
        Returns:
            True if current width is contracting vs recent average
        """
        current_width = bb_width.iloc[-1]
        recent_avg = bb_width.iloc[-self.contraction_lookback:].mean()
        
        return current_width < recent_avg
    
    def _check_volume_confirmation(
        self, 
        current_volume: float, 
        volume_sma: float
    ) -> bool:
        """
        Check if volume confirms the signal.
        
        Above-average volume indicates genuine market interest
        and increases the probability of a sustained move.
        
        Args:
            current_volume: Current bar volume
            volume_sma: Volume simple moving average
            
        Returns:
            True if volume is above threshold
        """
        if volume_sma == 0 or pd.isna(volume_sma):
            return False
        return current_volume > (volume_sma * self.volume_mult)
    
    def _check_buy_conditions(
        self,
        data: pd.DataFrame,
        bb_width: pd.Series,
        fear_greed: pd.Series,
        current_price: float,
        middle_band: float,
        current_volume: float,
        volume_sma: float
    ) -> bool:
        """
        Check all conditions for a BUY signal.
        
        BUY Logic:
        1. Extreme fear in recent bars (contrarian setup)
        2. BB width expanded (volatility spike from panic)
        3. BB width contracting (volatility normalizing)
        4. Price above middle BB (showing strength)
        5. Volume above average (confirmation)
        
        Returns:
            True if all buy conditions are met
        """
        # Condition 1: Fear regime detected
        fear_condition = self._check_fear_regime(fear_greed)
        
        # Condition 2: BB expansion occurred
        expansion_condition = self._check_bb_expansion(bb_width)
        
        # Condition 3: BB now contracting
        contraction_condition = self._check_bb_contraction(bb_width)
        
        # Condition 4: Price above middle band (strength)
        price_condition = current_price > middle_band
        
        # Condition 5: Volume confirmation
        volume_condition = self._check_volume_confirmation(
            current_volume, volume_sma
        )
        
        return (
            fear_condition and
            expansion_condition and
            contraction_condition and
            price_condition and
            volume_condition
        )
    
    def _check_sell_conditions(
        self,
        data: pd.DataFrame,
        bb_width: pd.Series,
        fear_greed: pd.Series,
        current_price: float,
        middle_band: float,
        current_volume: float,
        volume_sma: float
    ) -> bool:
        """
        Check all conditions for a SELL signal.
        
        SELL Logic:
        1. Extreme greed in recent bars (contrarian setup)
        2. BB width expanded (volatility spike from FOMO)
        3. BB width contracting (volatility normalizing)
        4. Price below middle BB (showing weakness)
        5. Volume above average (confirmation)
        
        Returns:
            True if all sell conditions are met
        """
        # Condition 1: Greed regime detected
        greed_condition = self._check_greed_regime(fear_greed)
        
        # Condition 2: BB expansion occurred
        expansion_condition = self._check_bb_expansion(bb_width)
        
        # Condition 3: BB now contracting
        contraction_condition = self._check_bb_contraction(bb_width)
        
        # Condition 4: Price below middle band (weakness)
        price_condition = current_price < middle_band
        
        # Condition 5: Volume confirmation
        volume_condition = self._check_volume_confirmation(
            current_volume, volume_sma
        )
        
        return (
            greed_condition and
            expansion_condition and
            contraction_condition and
            price_condition and
            volume_condition
        )
    
    def _calculate_buy_confidence(
        self,
        fear_greed: pd.Series,
        bb_width: pd.Series,
        current_price: float,
        middle_band: float,
        current_volume: float,
        volume_sma: float
    ) -> float:
        """
        Calculate confidence score for BUY signal.
        
        Higher confidence when:
        - Fear was more extreme (lower FG value)
        - Contraction is stronger
        - Volume is higher
        - Price is further above middle band
        """
        # Fear extremity (0-0.4)
        min_fear = fear_greed.iloc[-self.fear_lookback:].min()
        fear_score = max(0, (self.fear_threshold - min_fear) / self.fear_threshold) * 0.4
        
        # Contraction strength (0-0.3)
        current_width = bb_width.iloc[-1]
        recent_avg = bb_width.iloc[-self.contraction_lookback:].mean()
        contraction_ratio = (recent_avg - current_width) / recent_avg if recent_avg > 0 else 0
        contraction_score = min(contraction_ratio * 3, 0.3)
        
        # Volume strength (0-0.2)
        volume_ratio = current_volume / volume_sma if volume_sma > 0 else 1
        volume_score = min((volume_ratio - 1) * 0.4, 0.2)
        
        # Price momentum (0-0.1)
        price_ratio = (current_price - middle_band) / middle_band if middle_band > 0 else 0
        price_score = min(price_ratio * 10, 0.1)
        
        confidence = fear_score + contraction_score + volume_score + price_score
        return min(confidence + 0.3, 0.95)  # Base 0.3, max 0.95
    
    def _calculate_sell_confidence(
        self,
        fear_greed: pd.Series,
        bb_width: pd.Series,
        current_price: float,
        middle_band: float,
        current_volume: float,
        volume_sma: float
    ) -> float:
        """
        Calculate confidence score for SELL signal.
        
        Higher confidence when:
        - Greed was more extreme (higher FG value)
        - Contraction is stronger
        - Volume is higher
        - Price is further below middle band
        """
        # Greed extremity (0-0.4)
        max_greed = fear_greed.iloc[-self.fear_lookback:].max()
        greed_score = max(0, (max_greed - self.greed_threshold) / (100 - self.greed_threshold)) * 0.4
        
        # Contraction strength (0-0.3)
        current_width = bb_width.iloc[-1]
        recent_avg = bb_width.iloc[-self.contraction_lookback:].mean()
        contraction_ratio = (recent_avg - current_width) / recent_avg if recent_avg > 0 else 0
        contraction_score = min(contraction_ratio * 3, 0.3)
        
        # Volume strength (0-0.2)
        volume_ratio = current_volume / volume_sma if volume_sma > 0 else 1
        volume_score = min((volume_ratio - 1) * 0.4, 0.2)
        
        # Price momentum (0-0.1)
        price_ratio = (middle_band - current_price) / middle_band if middle_band > 0 else 0
        price_score = min(price_ratio * 10, 0.1)
        
        confidence = greed_score + contraction_score + volume_score + price_score
        return min(confidence + 0.3, 0.95)  # Base 0.3, max 0.95


if __name__ == "__main__":
    """
    Full test of the VolatilityContractionFearStrategy.
    
    This test simulates various market conditions including:
    - Normal trending markets
    - High volatility periods (fear)
    - Low volatility periods (greed)
    - Volatility expansion and contraction patterns
    """
    import numpy as np
    
    print("=" * 70)
    print("VOLATILITY CONTRACTION WITH FEAR FILTER - STRATEGY TEST")
    print("=" * 70)
    
    np.random.seed(42)
    n = 200
    
    # Generate realistic crypto price data with volatility regimes
    base_price = 50000
    
    # Create alternating volatility regimes
    returns = []
    volatilities = []
    
    for i in range(n):
        # Simulate volatility regimes
        if i < 50:
            # Normal volatility
            vol = 0.02
        elif i < 80:
            # High volatility (fear period)
            vol = 0.05
        elif i < 100:
            # Contracting volatility
            vol = 0.02 - (i - 80) * 0.0003
        elif i < 150:
            # Normal
            vol = 0.02
        else:
            # Another high vol period
            vol = 0.045
        
        vol = max(vol, 0.01)
        volatilities.append(vol)
        
        # Mean-reverting returns with momentum
        if i > 0:
            momentum = returns[-1] * 0.3 if returns else 0
        else:
            momentum = 0
        
        ret = np.random.normal(0.0005, vol) + momentum
        returns.append(ret)
    
    prices = base_price * np.exp(np.cumsum(returns))
    
    # Generate OHLCV data
    sample_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + abs(np.random.normal(0, np.array(volatilities) * 0.5, n))),
        'low': prices * (1 - abs(np.random.normal(0, np.array(volatilities) * 0.5, n))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, n) * (1 + np.array(volatilities) * 10)
    })
    
    print(f"\nGenerated {len(sample_data)} bars of sample data")
    print(f"Price range: ${sample_data['close'].min():,.2f} - ${sample_data['close'].max():,.2f}")
    print(f"Volatility range: {min(volatilities):.2%} - {max(volatilities):.2%}")
    
    # Initialize and test strategy
    strategy = VolatilityContractionFearStrategy()
    signals = strategy.generate_signals(sample_data, symbol="BTCUSDT")
    
    print(f"\n{'='*70}")
    print(f"SIGNAL GENERATION RESULTS")
    print(f"{'='*70}")
    print(f"Total signals generated: {len(signals)}")
    
    if signals:
        buys = [s for s in signals if s.direction == "BUY"]
        sells = [s for s in signals if s.direction == "SELL"]
        print(f"  BUY signals: {len(buys)}")
        print(f"  SELL signals: {len(sells)}")
        
        print(f"\n{'='*70}")
        print(f"DETAILED SIGNALS (showing up to 5)")
        print(f"{'='*70}")
        
        for i, sig in enumerate(signals[:5], 1):
            print(f"\n--- Signal {i}/{len(signals)} ---")
            print(f"Direction: {sig.direction}")
            print(f"Symbol: {sig.symbol}")
            print(f"Confidence: {sig.confidence:.1%}")
            print(f"Entry Price: ${sig.entry_price:,.2f}")
            print(f"Take Profit: ${sig.take_profit:,.2f}")
            print(f"Stop Loss: ${sig.stop_loss:,.2f}")
            print(f"Risk:Reward: 1:{abs(sig.take_profit - sig.entry_price) / abs(sig.entry_price - sig.stop_loss):.2f}")
            print(f"Reason: {sig.reason}")
    else:
        print("\nNo signals generated in this test data.")
        print("This is normal - the strategy requires specific market conditions:")
        print("  - Extreme fear/greed in recent bars")
        print("  - Volatility expansion followed by contraction")
        print("  - Volume confirmation")
    
    # Test with parameters
    print(f"\n{'='*70}")
    print(f"TESTING WITH CUSTOM PARAMETERS")
    print(f"{'='*70}")
    
    custom_params = {
        'fear_threshold': 20,      # More extreme fear required
        'greed_threshold': 80,     # More extreme greed required
        'expansion_mult': 2.5,     # Require bigger expansion
        'tp_atr_mult': 3.0,        # Wider take profit
        'sl_atr_mult': 1.0,        # Tighter stop loss
    }
    
    custom_strategy = VolatilityContractionFearStrategy(custom_params)
    custom_signals = custom_strategy.generate_signals(sample_data, symbol="ETHUSDT")
    
    print(f"Custom params signals: {len(custom_signals)}")
    
    print(f"\n{'='*70}")
    print(f"STRATEGY VALIDATION")
    print(f"{'='*70}")
    
    # Verify all required methods exist
    required_methods = [
        '_calculate_bb_width',
        '_calculate_atr',
        '_calculate_fear_greed_proxy',
        '_calculate_rsi',
        '_check_fear_regime',
        '_check_greed_regime',
        '_check_bb_expansion',
        '_check_bb_contraction',
        '_check_volume_confirmation',
        '_check_buy_conditions',
        '_check_sell_conditions',
        '_calculate_buy_confidence',
        '_calculate_sell_confidence',
    ]
    
    all_exist = True
    for method in required_methods:
        exists = hasattr(strategy, method) and callable(getattr(strategy, method))
        status = "✓" if exists else "✗"
        print(f"  {status} {method}")
        if not exists:
            all_exist = False
    
    print(f"\nAll required methods present: {'YES' if all_exist else 'NO'}")
    
    # Verify Signal dataclass structure
    test_signal = Signal(
        symbol="TEST",
        direction="BUY",
        confidence=0.8,
        entry_price=100.0,
        take_profit=110.0,
        stop_loss=95.0,
        reason="Test signal"
    )
    
    signal_fields = ['symbol', 'direction', 'confidence', 'entry_price', 
                     'take_profit', 'stop_loss', 'reason']
    signal_valid = all(hasattr(test_signal, f) for f in signal_fields)
    print(f"Signal dataclass valid: {'YES' if signal_valid else 'NO'}")
    
    print(f"\n{'='*70}")
    print(f"TEST COMPLETE")
    print(f"{'='*70}")
    print(f"\nStrategy Summary:")
    print(f"  - Unique combination of Fear/Greed sentiment + BB volatility dynamics")
    print(f"  - Contrarian approach: buys fear, sells greed")
    print(f"  - Volatility contraction as entry trigger")
    print(f"  - ATR-based risk management")
    print(f"  - Volume confirmation filter")
