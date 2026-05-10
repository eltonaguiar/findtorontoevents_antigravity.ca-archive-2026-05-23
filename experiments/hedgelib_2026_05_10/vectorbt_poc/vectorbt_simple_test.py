#!/usr/bin/env python3
"""
Simple VectorBT Test Script

This script verifies that VectorBT is properly installed and functioning
in the current environment with basic operations.
"""

import numpy as np
import pandas as pd
import vectorbt as vbt
import warnings
import sys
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

def test_basic_functionality():
    """Test basic VectorBT functionality without complex parameter optimization"""
    print("Testing basic VectorBT functionality...")

    try:
        # Import test
        import vectorbt as vbt
        print("[PASS] VectorBT imported successfully")
        print(f"[INFO] VectorBT version: {vbt.__version__}")

        # Create sample data with datetime index
        np.random.seed(42)
        dates = pd.date_range('2023-01-01', periods=100, freq='D')
        price = pd.Series(np.random.randn(100).cumsum() + 100, index=dates)

        # Test MA indicator
        ma_indicator = vbt.MA.run(price, window=10)
        print("[PASS] Simple MA indicator created")

        # Test RSI indicator
        rsi_indicator = vbt.RSI.run(price, window=14)
        print("[PASS] RSI indicator created")

        # Test BBANDS indicator
        bb_indicator = vbt.BBANDS.run(price, window=20, num_std=2)
        print("[PASS] Bollinger Bands indicator created")

        # Simple strategy test
        # Buy when price > upper BB, sell when price < lower BB
        entries = price > bb_indicator.upper
        exits = price < bb_indicator.lower

        # Create portfolio
        portfolio = vbt.Portfolio.from_signals(
            close=price,
            entries=entries,
            exits=exits,
            init_cash=10000,
            fees=0.001,
            freq='1d'
        )

        print("[PASS] Portfolio created with basic strategy")

        # Test simple metrics
        total_return = portfolio.total_return()
        print(f"[PASS] Total return calculated: {total_return:.2%}")

        # Test trades access
        trades = portfolio.trades
        print(f"[INFO] Number of trades executed: {len(trades)}")

        return True

    except Exception as e:
        print(f"[FAIL] Basic functionality test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_crypto_scenario():
    """Test a simple crypto-specific scenario"""
    print("\nTesting crypto-specific scenario...")

    try:
        # Create crypto-like price series
        np.random.seed(42)
        dates = pd.date_range('2023-01-01', periods=365, freq='D')

        # Simulate crypto characteristics: higher volatility, occasional jumps
        returns = np.random.randn(365) * 0.05  # 5% daily volatility

        # Add occasional large moves (crypto characteristic)
        jump_days = np.random.choice(range(365), size=10, replace=False)
        returns[jump_days] = np.random.randn(10) * 0.15  # 15% jump days

        price = pd.Series(np.cumprod(1 + returns) * 20000, index=dates)  # Start at $20,000

        print(f"[INFO] Price range: ${price.min():.2f} - ${price.max():.2f}")

        # Simple moving average crossover strategy
        fast_ma = vbt.MA.run(price, window=10)
        slow_ma = vbt.MA.run(price, window=50)

        # Entry: fast MA crosses above slow MA
        entries = fast_ma.ma_cross_above(slow_ma)
        # Exit: fast MA crosses below slow MA
        exits = fast_ma.ma_cross_below(slow_ma)

        # Create portfolio
        portfolio = vbt.Portfolio.from_signals(
            close=price,
            entries=entries,
            exits=exits,
            init_cash=10000,
            fees=0.001,
            freq='1d'
        )

        total_return = portfolio.total_return()
        num_trades = len(portfolio.trades)

        print(f"[PASS] Crypto MA crossover strategy:")
        print(f"      Return: {total_return:.2%}")
        print(f"      Trades: {num_trades}")

        return True

    except Exception as e:
        print(f"[FAIL] Crypto scenario test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main test function"""
    setup_encoding()

    print("=" * 60)
    print("SIMPLE VECTORBT SYSTEM TEST")
    print("=" * 60)

    # Test basic functionality
    if test_basic_functionality():
        print("\n[PASS] Basic VectorBT functionality test PASSED")
    else:
        print("\n[FAIL] Basic VectorBT functionality test FAILED")
        return

    # Test crypto scenario
    if test_crypto_scenario():
        print("\n[PASS] Crypto scenario test PASSED")
    else:
        print("\n[FAIL] Crypto scenario test FAILED")
        return

    print("\n" + "=" * 60)
    print("SIMPLE VECTORBT TEST COMPLETE")
    print("=" * 60)
    print("VectorBT is properly installed and functioning correctly.")
    print("Ready for enhanced crypto strategy backtesting.")

if __name__ == "__main__":
    main()