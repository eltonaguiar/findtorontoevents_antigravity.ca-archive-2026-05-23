"""
Quick Directional Test - Minimal Version
"""

import numpy as np
import pandas as pd
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "baby_strategies"))

def generate_data(symbol, n=400, seed=42):
    np.random.seed(seed)
    params = {'BTC': {'drift': 0.0005, 'vol': 0.035, 'price': 45000},
              'ETH': {'drift': 0.0006, 'vol': 0.045, 'price': 3000},
              'SOL': {'drift': 0.0008, 'vol': 0.055, 'price': 100}}
    p = params.get(symbol, params['BTC'])
    returns = [np.random.normal(p['drift'], p['vol']) for _ in range(n)]
    prices = p['price'] * np.exp(np.cumsum(returns))
    dr = np.abs(np.array(returns)) + np.random.exponential(p['vol'] * 0.4, n)
    df = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, p['vol'] * 0.2, n)),
        'high': prices * (1 + dr * np.random.uniform(0.4, 0.8, n)),
        'low': prices * (1 - dr * np.random.uniform(0.4, 0.8, n)),
        'close': prices,
        'volume': np.random.lognormal(20, 0.8, n)
    })
    df['high'] = df[['high', 'open', 'close']].max(axis=1) * 1.001
    df['low'] = df[['low', 'open', 'close']].min(axis=1) * 0.999
    return df

def run_bt(strategy, data, symbol, direction_filter=None):
    equity, trades, position, entry_bar = 10000, [], None, 0
    for i in range(90, len(data)):
        if position:
            bars_held, price = i - entry_bar, data['close'].iloc[i]
            if position['direction'] == 'BUY':
                pnl = (price - position['entry']) / position['entry']
                exit_now = price >= position['tp'] or price <= position['sl'] or bars_held >= 15
            else:
                pnl = (position['entry'] - price) / position['entry']
                exit_now = price <= position['tp'] or price >= position['sl'] or bars_held >= 15
            if exit_now:
                trades.append({'pnl': pnl - 0.003, 'dir': position['direction']})
                equity *= (1 + (pnl - 0.003) * 0.1)
                position = None
        if not position and i < len(data) - 1:
            sigs = strategy.generate_signals(data.iloc[:i+1].copy(), symbol)
            if sigs and (direction_filter is None or sigs[0].direction == direction_filter):
                position = {'direction': sigs[0].direction, 'entry': sigs[0].entry_price, 
                           'tp': sigs[0].take_profit, 'sl': sigs[0].stop_loss}
                entry_bar = i
    if not trades:
        return {'sharpe': -999, 'wr': 0, 'dd': 1, 'ret': -1, 'n': 0}
    pnls = [t['pnl'] for t in trades]
    wins = [p for p in pnls if p > 0]
    peak, max_dd, running = 10000, 0, 10000
    for t in trades:
        running *= (1 + t['pnl'] * 0.1)
        if running > peak: peak = running
        max_dd = max(max_dd, (peak - running) / peak)
    avg, std = np.mean(pnls), np.std(pnls) or 0.001
    return {'sharpe': (avg/std)*np.sqrt(252), 'wr': len(wins)/len(pnls), 'dd': max_dd,
            'ret': (equity-10000)/10000, 'n': len(trades)}

def passes(r):
    return r['sharpe'] >= 1.0 and r['wr'] >= 0.45 and r['dd'] <= 0.25 and r['n'] >= 15

# Import strategies
from market_structure_volume import MarketStructureVolumeStrategy as MSV
from kalman_mean_reversion import KalmanMeanReversionStrategy as KMR
from liquidity_sweep_reversal import LiquiditySweepReversalStrategy as LSR
from adaptive_momentum import AdaptiveMomentumStrategy as AM
from volume_profile_deviation import VolumeProfileDeviationStrategy as VPD
from range_expansion_breakout import RangeExpansionBreakoutStrategy as REB
from order_block_retest import OrderBlockRetestStrategy as OBR
from multi_timeframe_confluence import MultiTimeframeConfluenceStrategy as MTC
from relative_strength_rotation import RelativeStrengthRotationStrategy as RSR
from volatility_regime_switch import VolatilityRegimeSwitchStrategy as VRS

strategies = {
    'MarketStructureVolume': (MSV, [{'swing_lookback': 5, 'volume_mult': 1.5, 'tp_atr_mult': 2.5, 'sl_atr_mult': 1.0}]),
    'KalmanMeanReversion': (KMR, [{'process_variance': 1e-5, 'measurement_variance': 1e-3, 'deviation_threshold': 2.0, 'tp_mult': 1.0, 'sl_mult': 1.5}]),
    'LiquiditySweepReversal': (LSR, [{'lookback': 10, 'wick_threshold': 0.6, 'tp_ratio': 2.0}]),
    'AdaptiveMomentum': (AM, [{'er_period': 10, 'tp_atr_mult': 2.5, 'sl_atr_mult': 1.0}]),
    'VolumeProfileDeviation': (VPD, [{'profile_lookback': 50, 'deviation_threshold': 1.5, 'tp_ratio': 1.0}]),
    'RangeExpansionBreakout': (REB, [{'atr_short': 7, 'atr_long': 21, 'compression_threshold': 0.75, 'tp_atr_mult': 2.5}]),
    'OrderBlockRetest': (OBR, [{'lookback': 50, 'impulse_threshold': 3.0, 'tp_atr_mult': 2.5}]),
    'MultiTimeframeConfluence': (MTC, [{'htf_ema': 50, 'mtf_ema': 21, 'ltf_ema': 8, 'tp_atr_mult': 2.5}]),
    'RelativeStrengthRotation': (RSR, [{'rs_lookback': 20, 'momentum_period': 10, 'tp_atr_mult': 2.5}]),
    'VolatilityRegimeSwitch': (VRS, [{'vol_period': 20, 'low_vol_pctile': 20, 'high_vol_pctile': 80, 'tp_mult': 2.0}]),
}

print("=" * 90)
print("QUICK DIRECTIONAL TEST - ELIMINATION ROUND")
print("=" * 90)
print("Criteria: Sharpe>=1.0 | WR>=45% | DD<=25% | N>=15")
print()

all_results = []
passing = set()

for symbol in ['BTC', 'ETH', 'SOL']:
    print(f"\n--- {symbol} ---")
    data = generate_data(symbol, n=400, seed=hash(symbol) % 10000)
    
    for name, (cls, params_list) in strategies.items():
        best = None
        for params in params_list:
            s = cls(params)
            for direction in ['BUY', 'SELL']:
                r = run_bt(s, data, symbol, direction)
                if passes(r) and (best is None or r['sharpe'] > best['sharpe']):
                    best = {**r, 'direction': 'LONG' if direction == 'BUY' else 'SHORT', 'params': params}
            # Test both
            r = run_bt(s, data, symbol, None)
            if passes(r) and r['n'] >= 20 and (best is None or r['sharpe'] > best['sharpe']):
                best = {**r, 'direction': 'BOTH', 'params': params}
        
        if best:
            passing.add(name)
            print(f"  {name:30s} [{best['direction']:5s}] S={best['sharpe']:5.2f} WR={best['wr']:5.1%} DD={best['dd']:5.1%} R={best['ret']:6.2%}")
            all_results.append({'Strategy': name, 'Symbol': symbol, 'Direction': best['direction'], 
                               'Sharpe': best['sharpe'], 'WinRate': best['wr'], 'MaxDD': best['dd'], 'Return': best['ret']})
        else:
            print(f"  {name:30s} [FAIL]")

eliminated = set(strategies.keys()) - passing

print("\n" + "=" * 90)
print("ELIMINATION RESULTS")
print("=" * 90)
print(f"\n[KEEP] ({len(passing)} strategies):")
for s in sorted(passing): print(f"       + {s}")

print(f"\n[CUT] ({len(eliminated)} strategies):")
if eliminated:
    for s in sorted(eliminated): print(f"       - {s}")
else:
    print("       None - all pass!")

print("\n" + "-" * 90)
print("TOP 10 CONFIGURATIONS")
print("-" * 90)
for r in sorted(all_results, key=lambda x: x['Sharpe'], reverse=True)[:10]:
    print(f"  {r['Strategy']:30s} {r['Symbol']:4s} {r['Direction']:5s} | S={r['Sharpe']:5.2f} WR={r['WinRate']:5.1%} DD={r['MaxDD']:5.1%}")

pd.DataFrame(all_results).to_csv('baby_strategies_quick_results.csv', index=False)
print("\n[OK] Saved to baby_strategies_quick_results.csv")
