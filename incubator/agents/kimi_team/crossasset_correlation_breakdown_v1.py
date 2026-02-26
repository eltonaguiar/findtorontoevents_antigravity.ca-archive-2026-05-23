"""
Cross-Asset Correlation Breakdown Strategy v1
============================================

Baby Strat Entry: Cross-Asset Correlation Breakdown

Core Concept:
This strategy detects when crypto decouples from traditional markets (simulated S&P 500),
which often signals unique crypto-specific moves that generate alpha independent of
macro trends.

Why This Is Unique:
- No existing strategy uses cross-asset correlation breakdown
- Most crypto strategies are crypto-only, missing macro context
- Captures macro-uncorrelated alpha during regime shifts
- Exploits the "crypto narrative" effect when BTC moves independently

Entry Logic:
- BUY: Correlation breakdown + BTC up / SPX down + volume confirmation + trend support
- SELL: Correlation breakdown + BTC down / SPX up + volume confirmation + trend resistance

Risk Management:
- Take Profit: 3x ATR (larger target for trend moves)
- Stop Loss: 1.5x ATR
- Max hold: 72 hours (3 days)

Author: Kimi Team
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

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


class CorrelationBreakdownStrategy:
    """
    Cross-Asset Correlation Breakdown Strategy
    
    Detects when BTC decouples from traditional markets (SPX) to capture
    crypto-specific moves that are independent of macro trends.
    
    Parameters:
    -----------
    correlation_period : int
        Period for rolling correlation calculation (default: 20)
    correlation_threshold_high : float
        Previous correlation level to consider "normally correlated" (default: 0.5)
    correlation_threshold_low : float
        Breakdown threshold when correlation drops below this (default: 0.2)
    volume_multiplier : float
        Volume threshold for high conviction moves (default: 2.0 = 2x average)
    sma_period : int
        Period for trend confirmation SMA (default: 20)
    atr_period : int
        Period for ATR calculation (default: 14)
    tp_atr_mult : float
        Take profit multiplier of ATR (default: 3.0)
    sl_atr_mult : float
        Stop loss multiplier of ATR (default: 1.5)
    max_hold_hours : int
        Maximum position hold time in hours (default: 72)
    """
    
    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize strategy with parameters.
        
        Args:
            params: Dict with strategy configuration parameters
        """
        self.params = params or {}
        
        # Correlation parameters
        self.correlation_period = self.params.get('correlation_period', 20)
        self.correlation_threshold_high = self.params.get('correlation_threshold_high', 0.5)
        self.correlation_threshold_low = self.params.get('correlation_threshold_low', 0.2)
        
        # Volume and trend parameters
        self.volume_multiplier = self.params.get('volume_multiplier', 2.0)
        self.sma_period = self.params.get('sma_period', 20)
        
        # Risk management parameters
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 3.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.max_hold_hours = self.params.get('max_hold_hours', 72)
        
        # SPX simulation parameters (correlation and occasional divergence)
        self.spx_correlation = self.params.get('spx_correlation', 0.7)
        self.spx_divergence_prob = self.params.get('spx_divergence_prob', 0.1)
    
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
        # Minimum data requirement: correlation_period + some buffer
        min_required = max(self.correlation_period, self.sma_period, self.atr_period) + 10
        if len(data) < min_required:
            return []  # Not enough data
        
        # Simulate S&P 500 data (in production, this would come from data bridge)
        spx_data = self._simulate_spx_data(data)
        
        # Calculate rolling correlation between BTC and SPX
        correlation = self._calculate_correlation(
            data['close'], 
            spx_data['close'], 
            self.correlation_period
        )
        
        # Calculate technical indicators
        atr = self._calculate_atr(data, self.atr_period)
        sma = data['close'].rolling(window=self.sma_period).mean()
        avg_volume = data['volume'].rolling(window=self.correlation_period).mean()
        
        # Get current values
        current_price = data['close'].iloc[-1]
        current_spx = spx_data['close'].iloc[-1]
        current_corr = correlation.iloc[-1]
        prev_corr = correlation.iloc[-2]
        current_atr = atr.iloc[-1]
        current_sma = sma.iloc[-1]
        current_volume = data['volume'].iloc[-1]
        current_vol_avg = avg_volume.iloc[-1]
        
        # Calculate price changes for relative strength analysis
        btc_change = (current_price - data['close'].iloc[-2]) / data['close'].iloc[-2] * 100
        spx_change = (current_spx - spx_data['close'].iloc[-2]) / spx_data['close'].iloc[-2] * 100
        
        signals = []
        
        # === BUY SIGNAL CONDITIONS ===
        # 1. Previous correlation was > 0.5 (normally correlated)
        # 2. Current correlation drops below 0.2 (breakdown in progress)
        # 3. BTC is UP while SPX is DOWN (crypto showing relative strength)
        # 4. BTC volume > 2x average (high conviction move)
        # 5. BTC above 20-period SMA (trend confirmation)
        
        buy_correlation_condition = (
            prev_corr > self.correlation_threshold_high and 
            current_corr < self.correlation_threshold_low
        )
        buy_relative_strength = btc_change > 0 and spx_change < 0
        buy_volume_condition = current_volume > (current_vol_avg * self.volume_multiplier)
        buy_trend_condition = current_price > current_sma
        
        if (buy_correlation_condition and 
            buy_relative_strength and 
            buy_volume_condition and 
            buy_trend_condition):
            
            direction = "BUY"
            # Confidence based on how severe the correlation breakdown is
            confidence = (self.correlation_threshold_high - current_corr) / self.correlation_threshold_high
            confidence = min(confidence, 0.95)
            
            # Risk management: 3x ATR for TP, 1.5x ATR for SL
            tp = current_price + (current_atr * self.tp_atr_mult)
            sl = current_price - (current_atr * self.sl_atr_mult)
            
            signals.append(Signal(
                symbol=symbol,
                direction=direction,
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Correlation breakdown ({prev_corr:.2f}→{current_corr:.2f}) | "
                    f"BTC +{btc_change:.2f}% vs SPX {spx_change:.2f}% | "
                    f"Vol {current_volume/current_vol_avg:.1f}x avg | Above SMA"
                )
            ))
        
        # === SELL SIGNAL CONDITIONS ===
        # 1. Previous correlation was > 0.5 (normally correlated)
        # 2. Current correlation drops below 0.2 (breakdown in progress)
        # 3. BTC is DOWN while SPX is UP (crypto showing weakness)
        # 4. BTC volume > 2x average (high conviction move)
        # 5. BTC below 20-period SMA (trend confirmation)
        
        sell_correlation_condition = (
            prev_corr > self.correlation_threshold_high and 
            current_corr < self.correlation_threshold_low
        )
        sell_relative_strength = btc_change < 0 and spx_change > 0
        sell_volume_condition = current_volume > (current_vol_avg * self.volume_multiplier)
        sell_trend_condition = current_price < current_sma
        
        if (sell_correlation_condition and 
            sell_relative_strength and 
            sell_volume_condition and 
            sell_trend_condition):
            
            direction = "SELL"
            # Confidence based on how severe the correlation breakdown is
            confidence = (self.correlation_threshold_high - current_corr) / self.correlation_threshold_high
            confidence = min(confidence, 0.95)
            
            # Risk management: 3x ATR for TP, 1.5x ATR for SL
            tp = current_price - (current_atr * self.tp_atr_mult)
            sl = current_price + (current_atr * self.sl_atr_mult)
            
            signals.append(Signal(
                symbol=symbol,
                direction=direction,
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Correlation breakdown ({prev_corr:.2f}→{current_corr:.2f}) | "
                    f"BTC {btc_change:.2f}% vs SPX +{spx_change:.2f}% | "
                    f"Vol {current_volume/current_vol_avg:.1f}x avg | Below SMA"
                )
            ))
        
        return signals
    
    def _simulate_spx_data(self, btc_data: pd.DataFrame) -> pd.DataFrame:
        """
        Simulate S&P 500 price data based on BTC with correlation and occasional divergence.
        
        In production, this would be replaced with actual SPX data from data_bridge.
        The simulation creates a moderately correlated series that occasionally
        diverges to generate correlation breakdown signals.
        
        Args:
            btc_data: DataFrame with BTC OHLCV data
            
        Returns:
            DataFrame with simulated SPX OHLCV data
        """
        n = len(btc_data)
        btc_returns = btc_data['close'].pct_change().fillna(0)
        
        # Generate correlated noise
        np.random.seed(42)  # For reproducibility
        independent_noise = np.random.normal(0, 0.005, n)
        
        # SPX returns = correlation * BTC returns + noise + occasional divergence
        spx_returns = []
        divergence_active = False
        
        for i in range(n):
            # 10% chance of divergence starting if not already diverged
            if not divergence_active and np.random.random() < self.spx_divergence_prob:
                divergence_active = True
                divergence_duration = np.random.randint(5, 20)  # 5-20 bars of divergence
                divergence_counter = 0
            
            if divergence_active:
                # During divergence, SPX moves opposite or uncorrelated to BTC
                divergence_return = np.random.normal(0, 0.01)
                spx_ret = divergence_return + independent_noise[i] * 0.5
                
                divergence_counter += 1
                if divergence_counter >= divergence_duration:
                    divergence_active = False
            else:
                # Normal correlation regime
                spx_ret = (self.spx_correlation * btc_returns.iloc[i] + 
                          (1 - self.spx_correlation) * independent_noise[i])
            
            spx_returns.append(spx_ret)
        
        spx_returns = np.array(spx_returns)
        
        # Generate SPX prices starting from 4500 (typical SPX level)
        spx_prices = 4500 * np.exp(np.cumsum(spx_returns))
        
        # Create SPX DataFrame with OHLCV structure
        spx_data = pd.DataFrame({
            'open': spx_prices * (1 + np.random.normal(0, 0.0005, n)),
            'high': spx_prices * (1 + abs(np.random.normal(0, 0.003, n))),
            'low': spx_prices * (1 - abs(np.random.normal(0, 0.003, n))),
            'close': spx_prices,
            'volume': np.random.uniform(1000000, 5000000, n)  # SPX has much higher volume
        })
        
        return spx_data
    
    def _calculate_correlation(
        self,
        series1: pd.Series,
        series2: pd.Series,
        period: int
    ) -> pd.Series:
        """
        Calculate rolling correlation between two price series.
        
        This is the core indicator for the strategy - measures how closely
        BTC and SPX are moving together. Correlation breakdown signals
        potential crypto-specific moves.
        
        Args:
            series1: First price series (e.g., BTC close)
            series2: Second price series (e.g., SPX close)
            period: Rolling window period for correlation
            
        Returns:
            Series of rolling correlation coefficients (-1 to 1)
        """
        # Calculate returns for correlation (correlation of prices is less meaningful)
        returns1 = series1.pct_change()
        returns2 = series2.pct_change()
        
        # Rolling correlation
        correlation = returns1.rolling(window=period, min_periods=period//2).corr(returns2)
        
        # Fill NaN values with 0 (neutral correlation when insufficient data)
        correlation = correlation.fillna(0)
        
        return correlation
    
    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate Average True Range for volatility-based risk management.
        
        ATR measures market volatility and is used to set dynamic stop losses
        and take profits that adapt to current market conditions.
        
        Args:
            data: DataFrame with OHLC data
            period: Period for ATR calculation
            
        Returns:
            Series of ATR values
        """
        high = data['high']
        low = data['low']
        close = data['close']
        
        # True Range = max(high-low, |high-prev_close|, |low-prev_close|)
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        # Average True Range
        atr = tr.rolling(window=period, min_periods=1).mean()
        
        return atr
    
    def get_strategy_info(self) -> Dict:
        """
        Return strategy metadata for documentation and tracking.
        
        Returns:
            Dict with strategy information
        """
        return {
            'name': 'Cross-Asset Correlation Breakdown',
            'version': '1.0',
            'author': 'Kimi Team',
            'description': 'Detects crypto decoupling from traditional markets',
            'category': 'Macro-Aware / Cross-Asset',
            'unique_selling_point': 'Only strategy using BTC-SPX correlation breakdown',
            'entry_conditions': {
                'BUY': [
                    'Previous correlation > 0.5 (normally correlated)',
                    'Current correlation < 0.2 (breakdown)',
                    'BTC up while SPX down (relative strength)',
                    'Volume > 2x average (high conviction)',
                    'BTC above 20 SMA (trend confirmation)'
                ],
                'SELL': [
                    'Previous correlation > 0.5 (normally correlated)',
                    'Current correlation < 0.2 (breakdown)',
                    'BTC down while SPX up (relative weakness)',
                    'Volume > 2x average (high conviction)',
                    'BTC below 20 SMA (trend confirmation)'
                ]
            },
            'risk_management': {
                'take_profit': f'{self.tp_atr_mult}x ATR',
                'stop_loss': f'{self.sl_atr_mult}x ATR',
                'max_hold_hours': self.max_hold_hours
            },
            'parameters': {
                'correlation_period': self.correlation_period,
                'correlation_threshold_high': self.correlation_threshold_high,
                'correlation_threshold_low': self.correlation_threshold_low,
                'volume_multiplier': self.volume_multiplier,
                'sma_period': self.sma_period,
                'atr_period': self.atr_period
            }
        }


if __name__ == "__main__":
    """
    Quick test with sample data demonstrating correlation breakdown signals.
    
    This test:
    1. Generates synthetic BTC price data with trend and volume spikes
    2. Simulates SPX data with correlation and occasional divergence
    3. Runs the strategy to detect correlation breakdown signals
    4. Prints signal details with correlation values
    """
    print("=" * 70)
    print("Cross-Asset Correlation Breakdown Strategy - Test Run")
    print("=" * 70)
    
    np.random.seed(42)
    n = 200  # More bars to get meaningful correlation calculations
    
    # Generate synthetic BTC data with trend and volume spikes
    returns = np.random.normal(0.0005, 0.02, n)
    
    # Add a trend period in the middle (bars 80-120)
    returns[80:120] += 0.005
    
    prices = 50000 * np.exp(np.cumsum(returns))
    
    # Generate volume with occasional spikes
    base_volume = np.random.uniform(100, 1000, n)
    volume_spikes = np.random.choice([1.0, 3.0], n, p=[0.9, 0.1])  # 10% chance of 3x volume
    volumes = base_volume * volume_spikes
    
    sample_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + abs(np.random.normal(0, 0.01, n))),
        'low': prices * (1 - abs(np.random.normal(0, 0.01, n))),
        'close': prices,
        'volume': volumes
    })
    
    # Initialize strategy with default parameters
    strategy = CorrelationBreakdownStrategy()
    signals = strategy.generate_signals(sample_data, symbol="BTCUSDT")
    
    # Print strategy info
    info = strategy.get_strategy_info()
    print(f"\nStrategy: {info['name']} v{info['version']}")
    print(f"Category: {info['category']}")
    print(f"USP: {info['unique_selling_point']}")
    
    print(f"\nGenerated {len(signals)} signals from {len(sample_data)} bars")
    print("-" * 70)
    
    # Print each signal with full details
    for i, sig in enumerate(signals[:5], 1):
        print(f"\n📊 Signal #{i}: {sig.direction} {sig.symbol}")
        print(f"   Confidence: {sig.confidence:.1%}")
        print(f"   Entry: ${sig.entry_price:,.2f}")
        print(f"   TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"   R:R = {(abs(sig.take_profit - sig.entry_price) / abs(sig.stop_loss - sig.entry_price)):.1f}:1")
        print(f"   Reason: {sig.reason}")
    
    if len(signals) > 5:
        print(f"\n... and {len(signals) - 5} more signals")
    
    # Print correlation statistics
    spx_data = strategy._simulate_spx_data(sample_data)
    correlation = strategy._calculate_correlation(
        sample_data['close'], 
        spx_data['close'], 
        strategy.correlation_period
    )
    
    print("\n" + "=" * 70)
    print("Correlation Statistics:")
    print(f"   Mean correlation: {correlation.mean():.3f}")
    print(f"   Min correlation: {correlation.min():.3f}")
    print(f"   Max correlation: {correlation.max():.3f}")
    print(f"   Std correlation: {correlation.std():.3f}")
    print("=" * 70)
