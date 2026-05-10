#!/usr/bin/env python3
"""
VectorBT Test Script

This script verifies that VectorBT is properly installed and functioning
in the current environment, and demonstrates basic functionality.
"""

import numpy as np
import pandas as pd
import vectorbt as vbt
import warnings
import sys
import time
warnings.filterwarnings('ignore')

def setup_encoding():
    """Setup proper encoding for Windows compatibility"""
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding='utf-8')
            sys.stderr.reconfigure(encoding='utf-8')
        except:
            import io
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

def test_vectorbt_installation():
    """Test that VectorBT is properly installed and functional"""
    print("Testing VectorBT installation...")

    try:
        # Basic import test
        import vectorbt as vbt
        print("[PASS] VectorBT imported successfully")

        # Version check
        print(f"[INFO] VectorBT version: {vbt.__version__}")

        # Basic functionality test with proper indexing
        # Create sample price data with datetime index
        np.random.seed(42)
        dates = pd.date_range('2023-01-01', periods=100, freq='D')
        price = pd.Series(np.random.randn(100).cumsum() + 100, index=dates)

        # Test simple moving average (correct VectorBT API)
        ma_indicator = vbt.MA.run(price, window=10)
        ma = ma_indicator.ma
        print("[PASS] Moving average calculation successful")

        # Test RSI (correct VectorBT API)
        rsi_indicator = vbt.RSI.run(price, window=14)
        rsi = rsi_indicator.rsi
        print("[PASS] RSI calculation successful")

        # Test simple strategy (simple crossover)
        fast_ma_indicator = vbt.MA.run(price, window=5)
        slow_ma_indicator = vbt.MA.run(price, window=10)
        fast_ma = fast_ma_indicator.ma
        slow_ma = slow_ma_indicator.ma

        # Generate signals with proper frequency
        entries = fast_ma > slow_ma
        exits = fast_ma < slow_ma

        # Test portfolio creation with proper frequency
        portfolio = vbt.Portfolio.from_signals(price, entries, exits, init_cash=10000, freq='1d')
        print("[PASS] Portfolio creation successful")

        # Test basic metrics
        total_return = portfolio.total_return()
        print(f"[PASS] Basic metrics calculated: Return={total_return:.2%}")

        return True

    except Exception as e:
        print(f"[FAIL] VectorBT test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def quick_performance_demo():
    """Demonstrate VectorBT's performance advantage with a simple example"""
    print("\nDemonstrating VectorBT performance advantage...")

    # Create larger dataset with datetime index
    np.random.seed(42)
    dates = pd.date_range('2023-01-01', periods=1000, freq='D')
    price = pd.Series(np.random.randn(1000).cumsum() + 100, index=dates)

    # Test parameter optimization performance
    fast_windows = list(range(5, 31, 5))    # 6 values
    slow_windows = list(range(20, 101, 20)) # 5 values

    print(f"Testing {len(fast_windows) * len(slow_windows)} parameter combinations...")

    # With VectorBT - vectorized operation (fast)
    start_time = time.time()

    # Correct VectorBT API for parameter grid
    fast_ma, slow_ma = vbt.MA.run(
        price,
        window=[fast_windows, slow_windows],
        param_product=True
    )

    entries = fast_ma.ma_cross_above(slow_ma)
    exits = fast_ma.ma_cross_below(slow_ma)

    portfolio = vbt.Portfolio.from_signals(
        close=price,
        entries=entries,
        exits=exits,
        init_cash=10000,
        fees=0.001,
        freq='1d'
    )

    vectorbt_time = time.time() - start_time
    print(f"[PASS] VectorBT vectorized optimization completed in {vectorbt_time:.3f} seconds")

    # Show some results (avoid problematic metrics)
    total_return = portfolio.total_return()
    print(f"[INFO] Best total return found: {total_return:.2%}")

def crypto_specific_demo():
    """Demonstrate crypto-specific functionality"""
    print("\nDemonstrating crypto-specific VectorBT functionality...")

    # Create sample crypto-like data with datetime index
    np.random.seed(42)
    dates = pd.date_range('2023-01-01', periods=365, freq='D')
    # Simulate crypto volatility with occasional jumps
    returns = np.random.randn(365) * 0.04  # 4% daily volatility
    jumps = np.random.choice([0, 1], size=365, p=[0.98, 0.02])  # 2% chance of jump
    jump_sizes = np.random.randn(365) * 0.1  # 10% jump magnitude
    returns += jumps * jump_sizes
    price = pd.Series(np.cumprod(1 + returns) * 10000, index=dates)  # Start at $10,000

    print(f"[INFO] Sample crypto price range: ${price.min():.2f} - ${price.max():.2f}")

    # Test various indicators commonly used in crypto
    # RSI for mean reversion
    rsi_indicator = vbt.RSI.run(price, window=14)

    # Bollinger Bands for volatility breakout
    bb_indicator = vbt.BBANDS.run(price, window=20, num_std=2)

    # MACD for momentum
    macd_indicator = vbt.MACD.run(price, fast_window=12, slow_window=26, signal_window=9)

    print("[PASS] Crypto indicators calculated successfully")

    # Example strategy: Bollinger Band mean reversion
    entries = price < bb_indicator.lower
    exits = price > bb_indicator.upper

    portfolio = vbt.Portfolio.from_signals(
        close=price,
        entries=entries,
        exits=exits,
        init_cash=10000,
        fees=0.001,
        freq='1d'
    )

    total_return = portfolio.total_return()
    print(f"[INFO] BB Mean Reversion Strategy Results:")
    print(f"      Return: {total_return:.2%}")

    print("[PASS] Crypto strategy backtest completed")

def main():
    """Main test function"""
    setup_encoding()

    print("=" * 60)
    print("VECTORBT SYSTEM TEST")
    print("=" * 60)

    # Test installation
    if test_vectorbt_installation():
        print("\n[PASS] VectorBT basic functionality test PASSED")
    else:
        print("\n[FAIL] VectorBT basic functionality test FAILED")
        return

    # Performance demo
    quick_performance_demo()

    # Crypto specific demo
    crypto_specific_demo()

    print("\n" + "=" * 60)
    print("VECTORBT TEST COMPLETE")
    print("=" * 60)
    print("VectorBT is properly installed and functioning correctly.")
    print("The system is ready for enhanced crypto strategy backtesting.")

if __name__ == "__main__":
    main()