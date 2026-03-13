"""
Test script: Run new TradingView strategies (alpha_trend, wavetrend, williams_vix_fix, tsi)
against cached OHLCV data from genome/data/ohlcv_cache/ to see what signals they generate.

Usage: cd alpha_engine && python ../tmp/test_new_strategies.py
"""

import sys, os
import numpy as np
import pandas as pd

# Add alpha_engine to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'alpha_engine'))

from tradingview_strategies import alpha_trend, wavetrend_oscillator, williams_vix_fix, true_strength_index

CACHE_DIR = os.path.join(os.path.dirname(__file__), '..', 'genome', 'data', 'ohlcv_cache')

# Map cache filenames (BTCUSDT) to strategy symbols (BTC-USD)
SYMBOL_MAP = {
    'BTCUSDT': 'BTC-USD',
    'ETHUSDT': 'ETH-USD',
    'SOLUSDT': 'SOL-USD',
    'BNBUSDT': 'BNB-USD',
    'XRPUSDT': 'XRP-USD',
    'ADAUSDT': 'ADA-USD',
    'AVAXUSDT': 'AVAX-USD',
    'DOGEUSDT': 'DOGE-USD',
    'DOTUSDT': 'DOT-USD',
    'LINKUSDT': 'LINK-USD',
    'ATOMUSDT': 'ATOM-USD',
    'NEARUSDT': 'NEAR-USD',
    'SUIUSDT': 'SUI-USD',
    'APTUSDT': 'APT-USD',
    'ARBUSDT': 'ARB-USD',
    'INJUSDT': 'INJ-USD',
    'OPUSDT': 'OP-USD',
    'RUNEUSDT': 'RUNE-USD',
    'UNIUSDT': 'UNI-USD',
    'AAVEUSDT': 'AAVE-USD',
    'FETUSDT': 'FET-USD',
    'RENDERUSDT': 'RENDER-USD',
    'PEPEUSDT': 'PEPE-USD',
    'BONKUSDT': 'BONK-USD',
    'WIFUSDT': 'WIF-USD',
    'FILUSDT': 'FIL-USD',
    'STXUSDT': 'STX-USD',
    'TAOUSDT': 'TAO-USD',
    'TIAUSDT': 'TIA-USD',
    'SEIUSDT': 'SEI-USD',
    'ONDOUSDT': 'ONDO-USD',
    'ENAUSDT': 'ENA-USD',
    'JUPUSDT': 'JUP-USD',
}


def load_cache_data() -> dict[str, pd.DataFrame]:
    """Load all NPZ cache files into a dict keyed by strategy symbol."""
    data = {}
    for fname in os.listdir(CACHE_DIR):
        if not fname.endswith('.npz'):
            continue
        binance_sym = fname.replace('_4h_750.npz', '')
        strategy_sym = SYMBOL_MAP.get(binance_sym)
        if not strategy_sym:
            continue

        npz = np.load(os.path.join(CACHE_DIR, fname))
        df = pd.DataFrame({
            'Open': npz['open'],
            'High': npz['high'],
            'Low': npz['low'],
            'Close': npz['close'],
            'Volume': npz['volume'],
        })
        data[strategy_sym] = df
    return data


def main():
    print("Loading cached OHLCV data from genome/data/ohlcv_cache/ ...")
    data = load_cache_data()
    print(f"Loaded {len(data)} symbols: {', '.join(sorted(data.keys()))}")
    for sym, df in data.items():
        print(f"  {sym}: {len(df)} bars, price range ${df['Close'].min():.2f} - ${df['Close'].max():.2f}")
    print()

    strategies = {
        'alpha_trend': alpha_trend,
        'wavetrend_oscillator': wavetrend_oscillator,
        'williams_vix_fix': williams_vix_fix,
        'true_strength_index': true_strength_index,
    }

    total_signals = 0
    for name, func in strategies.items():
        print(f"--- {name} ---")
        try:
            signals = func(data)
            total_signals += len(signals)
            if signals:
                for sig in signals:
                    print(f"  {sig['signal_type']} {sig['symbol']} @ ${sig['entry_price']}"
                          f"  TP=${sig['take_profit']}  SL=${sig['stop_loss']}"
                          f"  conf={sig['confidence']}  RR={sig['risk_reward']}")
                    print(f"    Reason: {sig['reason']}")
            else:
                print("  No signals generated")
        except Exception as e:
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()
        print()

    print(f"=== TOTAL: {total_signals} signals from {len(strategies)} strategies ===")


if __name__ == '__main__':
    main()
