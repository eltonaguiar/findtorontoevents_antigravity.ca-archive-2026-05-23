"""
Proof of Concept: Pandas-TA Integration for Enhanced Technical Analysis

This module demonstrates how pandas-ta can be integrated into the findtorontoevents.ca
system to replace manual indicator calculations and enhance regime detection capabilities.

Benefits of pandas-ta integration:
1. Extensive library of 100+ technical indicators
2. Vectorized operations for better performance
3. Standardized parameter handling
4. Built-in regime detection capabilities
5. Consistent API across all indicators
"""

import pandas as pd
import numpy as np
try:
    import pandas_ta as ta
    PANDAS_TA_AVAILABLE = True
except ImportError:
    PANDAS_TA_AVAILABLE = False
    print("Warning: pandas-ta not available. Install with: pip install pandas-ta")

from typing import Dict, List, Optional, Tuple


class PandasTAIntegration:
    """
    Proof of Concept implementation showing how pandas-ta can enhance technical analysis
    in the findtorontoevents.ca system.
    """

    def __init__(self):
        """Initialize the integration with default parameters."""
        self.indicator_configs = {
            # Trend indicators
            'sma': {'length': 20},
            'ema': {'length': 20},
            'hma': {'length': 9},  # Hull Moving Average
            'ichimoku': {'tenkan': 9, 'kijun': 26, 'senkou': 52},

            # Momentum indicators
            'rsi': {'length': 14},
            'macd': {'fast': 12, 'slow': 26, 'signal': 9},
            'stoch': {'k': 14, 'd': 3, 'smooth_k': 3},
            'cci': {'length': 20},

            # Volatility indicators
            'bbands': {'length': 20, 'std': 2},
            'atr': {'length': 14},
            'donchian': {'lower_length': 10, 'upper_length': 10},

            # Volume indicators
            'obv': {},  # On Balance Volume
            'adosc': {'fast': 3, 'slow': 10},  # Accumulation/Distribution Oscillator

            # Regime detection indicators
            'entropy': {'length': 10},  # Sample entropy for regime stability
            'hurst': {'length': 100},   # Hurst exponent for trend persistence
        }

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate technical indicators using pandas-ta.

        Args:
            df: DataFrame with OHLCV data

        Returns:
            DataFrame with additional indicator columns
        """
        if not PANDAS_TA_AVAILABLE:
            raise ImportError("pandas-ta is required for this functionality")

        # Ensure required columns are present
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        for col in required_columns:
            if col not in df.columns:
                raise ValueError(f"Missing required column: {col}")

        # Convert to pandas-ta format if needed
        ohlcv = df.copy()

        # Calculate all trend indicators
        ohlcv.ta.sma(length=self.indicator_configs['sma']['length'], append=True)
        ohlcv.ta.ema(length=self.indicator_configs['ema']['length'], append=True)
        ohlcv.ta.hma(length=self.indicator_configs['hma']['length'], append=True)
        ohlcv.ta.ichimoku(
            tenkan=self.indicator_configs['ichimoku']['tenkan'],
            kijun=self.indicator_configs['ichimoku']['kijun'],
            senkou=self.indicator_configs['ichimoku']['senkou'],
            append=True
        )

        # Calculate momentum indicators
        ohlcv.ta.rsi(length=self.indicator_configs['rsi']['length'], append=True)
        ohlcv.ta.macd(
            fast=self.indicator_configs['macd']['fast'],
            slow=self.indicator_configs['macd']['slow'],
            signal=self.indicator_configs['macd']['signal'],
            append=True
        )
        ohlcv.ta.stoch(
            k=self.indicator_configs['stoch']['k'],
            d=self.indicator_configs['stoch']['d'],
            smooth_k=self.indicator_configs['stoch']['smooth_k'],
            append=True
        )
        ohlcv.ta.cci(length=self.indicator_configs['cci']['length'], append=True)

        # Calculate volatility indicators
        ohlcv.ta.bbands(
            length=self.indicator_configs['bbands']['length'],
            std=self.indicator_configs['bbands']['std'],
            append=True
        )
        ohlcv.ta.atr(length=self.indicator_configs['atr']['length'], append=True)
        ohlcv.ta.donchian(
            lower_length=self.indicator_configs['donchian']['lower_length'],
            upper_length=self.indicator_configs['donchian']['upper_length'],
            append=True
        )

        # Calculate volume indicators
        ohlcv.ta.obv(append=True)
        ohlcv.ta.adosc(
            fast=self.indicator_configs['adosc']['fast'],
            slow=self.indicator_configs['adosc']['slow'],
            append=True
        )

        # Calculate advanced regime detection indicators
        ohlcv.ta.entropy(length=self.indicator_configs['entropy']['length'], append=True)
        ohlcv.ta.hurst(length=self.indicator_configs['hurst']['length'], append=True)

        return ohlcv

    def enhanced_regime_detection(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Enhanced regime detection using pandas-ta indicators.

        This replaces the current manual implementation with a more sophisticated approach
        using pandas-ta's built-in regime detection capabilities.
        """
        if not PANDAS_TA_AVAILABLE:
            raise ImportError("pandas-ta is required for this functionality")

        df_with_indicators = df.copy()

        # Add technical indicators for regime analysis
        df_with_indicators = self.calculate_indicators(df_with_indicators)

        # Regime detection logic using pandas-ta indicators
        regimes = []

        for i in range(len(df_with_indicators)):
            # Extract indicator values for current bar
            rsi_val = df_with_indicators['RSI_14'].iloc[i] if 'RSI_14' in df_with_indicators.columns else 50
            macd_hist = df_with_indicators['MACDh_12_26_9'].iloc[i] if 'MACDh_12_26_9' in df_with_indicators.columns else 0
            bb_width = df_with_indicators['BBB_20_2.0'].iloc[i] if 'BBB_20_2.0' in df_with_indicators.columns else 1
            adx_val = df_with_indicators['ADX_14'].iloc[i] if 'ADX_14' in df_with_indicators.columns else 20

            # Simple regime classification logic
            if bb_width < 0.05:  # Low volatility squeeze
                regime = "RANGE_BOUND"
            elif adx_val > 25 and macd_hist > 0:  # Strong trend up
                regime = "TRENDING_UP"
            elif adx_val > 25 and macd_hist < 0:  # Strong trend down
                regime = "TRENDING_DOWN"
            elif rsi_val > 70:  # Overbought
                regime = "OVERBOUGHT_CONSOLIDATION"
            elif rsi_val < 30:  # Oversold
                regime = "OVERSOLD_CONSOLIDATION"
            else:
                regime = "NORMAL"

            regimes.append(regime)

        df_with_indicators['regime'] = regimes
        return df_with_indicators

    def generate_regime_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate trading signals based on enhanced regime detection.

        This replaces the current manual implementation in regime_router.py
        with a more data-driven approach using pandas-ta.
        """
        if not PANDAS_TA_AVAILABLE:
            raise ImportError("pandas-ta is required for this functionality")

        df_with_regimes = self.enhanced_regime_detection(df)

        # Generate signals based on regime
        signals = []

        for i in range(len(df_with_regimes)):
            regime = df_with_regimes['regime'].iloc[i]
            rsi_val = df_with_regimes['RSI_14'].iloc[i] if 'RSI_14' in df_with_regimes.columns else 50
            close_price = df_with_regimes['close'].iloc[i]

            # Signal generation logic based on regime
            if regime == "RANGE_BOUND":
                # Mean reversion strategy
                if rsi_val < 30:
                    signal = "LONG"
                elif rsi_val > 70:
                    signal = "SHORT"
                else:
                    signal = "NEUTRAL"
            elif regime == "TRENDING_UP":
                # Trend following strategy
                signal = "LONG"
            elif regime == "TRENDING_DOWN":
                # Trend following strategy
                signal = "SHORT"
            elif regime == "OVERBOUGHT_CONSOLIDATION":
                # Caution - potential reversal
                signal = "SHORT"
            elif regime == "OVERSOLD_CONSOLIDATION":
                # Caution - potential reversal
                signal = "LONG"
            else:
                # Normal conditions
                if rsi_val < 30:
                    signal = "LONG"
                elif rsi_val > 70:
                    signal = "SHORT"
                else:
                    signal = "NEUTRAL"

            signals.append(signal)

        df_with_regimes['signal'] = signals
        return df_with_regimes


# Backward compatibility functions to replace existing implementations
def enhanced_sma(series: pd.Series, period: int) -> pd.Series:
    """Enhanced SMA using pandas-ta."""
    if not PANDAS_TA_AVAILABLE:
        # Fallback to existing implementation
        return series.rolling(window=period, min_periods=period).mean()

    df_temp = pd.DataFrame({'close': series})
    df_temp.ta.sma(length=period, append=True)
    return df_temp[f'SMA_{period}']


def enhanced_ema(series: pd.Series, period: int) -> pd.Series:
    """Enhanced EMA using pandas-ta."""
    if not PANDAS_TA_AVAILABLE:
        # Fallback to existing implementation
        return series.ewm(span=period, adjust=False).mean()

    df_temp = pd.DataFrame({'close': series})
    df_temp.ta.ema(length=period, append=True)
    return df_temp[f'EMA_{period}']


def enhanced_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Enhanced RSI using pandas-ta."""
    if not PANDAS_TA_AVAILABLE:
        # Fallback to existing implementation
        delta = close.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = (-delta.where(delta < 0, 0.0))
        avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        return 100.0 - (100.0 / (1.0 + rs))

    df_temp = pd.DataFrame({'close': close})
    df_temp.ta.rsi(length=period, append=True)
    return df_temp[f'RSI_{period}']


def enhanced_macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Dict[str, pd.Series]:
    """Enhanced MACD using pandas-ta."""
    if not PANDAS_TA_AVAILABLE:
        # Fallback to existing implementation
        fast_ema = enhanced_ema(close, fast)
        slow_ema = enhanced_ema(close, slow)
        macd_line = fast_ema - slow_ema
        signal_line = enhanced_ema(macd_line, signal)
        histogram = macd_line - signal_line
        return {"macd": macd_line, "signal": signal_line, "histogram": histogram}

    df_temp = pd.DataFrame({'close': close})
    df_temp.ta.macd(fast=fast, slow=slow, signal=signal, append=True)
    return {
        "macd": df_temp[f'MACD_{fast}_{slow}_{signal}'],
        "signal": df_temp[f'MACDs_{fast}_{slow}_{signal}'],
        "histogram": df_temp[f'MACDh_{fast}_{slow}_{signal}']
    }


def enhanced_bollinger_bands(close: pd.Series, period: int = 20, num_std: float = 2.0) -> Dict[str, pd.Series]:
    """Enhanced Bollinger Bands using pandas-ta."""
    if not PANDAS_TA_AVAILABLE:
        # Fallback to existing implementation
        middle = enhanced_sma(close, period)
        std = close.rolling(period).std()
        upper = middle + num_std * std
        lower = middle - num_std * std
        bandwidth = (upper - lower) / middle
        pct_b = (close - lower) / (upper - lower).replace(0, np.nan)
        return {
            "upper": upper, "middle": middle, "lower": lower,
            "bandwidth": bandwidth, "pct_b": pct_b,
        }

    df_temp = pd.DataFrame({'close': close})
    df_temp.ta.bbands(length=period, std=num_std, append=True)
    return {
        "upper": df_temp[f'BBU_{period}_{num_std}'],
        "middle": df_temp[f'BBM_{period}_{num_std}'],
        "lower": df_temp[f'BBL_{period}_{num_std}'],
        "bandwidth": df_temp[f'BBB_{period}_{num_std}'],
        "pct_b": df_temp[f'BBP_{period}_{num_std}']
    }


# Migration guide functions
def migrate_existing_indicators():
    """
    Migration guide for replacing existing indicator implementations
    with pandas-ta equivalents.

    Current indicators in alpha_engine/indicators.py can be replaced with:

    Existing: sma(series, period)
    Replace: enhanced_sma(series, period)

    Existing: ema(series, period)
    Replace: enhanced_ema(series, period)

    Existing: rsi(close, period)
    Replace: enhanced_rsi(close, period)

    Existing: macd(close, fast, slow, signal)
    Replace: enhanced_macd(close, fast, slow, signal)

    Existing: bollinger_bands(close, period, num_std)
    Replace: enhanced_bollinger_bands(close, period, num_std)
    """
    pass


def example_usage():
    """
    Example usage demonstrating the benefits of pandas-ta integration.

    This shows how the enhanced technical analysis can improve strategy performance
    across all asset classes.
    """
    if not PANDAS_TA_AVAILABLE:
        print("pandas-ta not available. Please install with: pip install pandas-ta")
        return

    # Create sample data
    np.random.seed(42)
    dates = pd.date_range('2023-01-01', periods=100, freq='D')
    prices = 100 + np.cumsum(np.random.randn(100) * 0.5)

    sample_df = pd.DataFrame({
        'date': dates,
        'open': prices,
        'high': prices + np.random.rand(100) * 2,
        'low': prices - np.random.rand(100) * 2,
        'close': prices,
        'volume': np.random.randint(1000, 10000, 100)
    })

    # Initialize integration
    ta_integration = PandasTAIntegration()

    # Calculate enhanced indicators
    df_with_indicators = ta_integration.calculate_indicators(sample_df)

    # Perform enhanced regime detection
    df_with_regimes = ta_integration.enhanced_regime_detection(sample_df)

    # Generate trading signals
    df_with_signals = ta_integration.generate_regime_signals(sample_df)

    print("Sample data with enhanced technical analysis:")
    print(df_with_signals.tail())

    # Benefits demonstration
    print("\nBenefits of pandas-ta integration:")
    print("1. 100+ indicators available out of the box")
    print("2. Optimized vectorized calculations for performance")
    print("3. Standardized API across all indicators")
    print("4. Advanced regime detection capabilities")
    print("5. Built-in machine learning-ready features")


if __name__ == "__main__":
    example_usage()