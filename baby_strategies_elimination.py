"""
Baby Strategies Elimination - Fast Run
======================================
Tests each strategy in LONG, SHORT, BOTH modes on BTC/ETH/SOL.
Eliminates strategies with no winning configs.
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
              'SOL': {'drift': 0.0008, 'vol': 0.055, 'price': 100}}[symbol]
    returns = [np.random.normal(params['drift'], params['vol']) for _ in range(n)]
    prices = params['price'] * np.exp(np.cumsum(returns))
    dr = np.abs(np.array(returns)) + np.random.exponential(params['vol'] * 0.4, n)
    df = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, params['vol'] * 0.2, n)),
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
                exit_now = price >= position['tp'] or price <= position['sl'] or bars_held >= 12
            else:
                pnl = (position['entry'] - price) / position['entry']
                exit_now = price <= position['tp'] or price >= position['sl'] or bars_held >= 12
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
    return r['sharpe'] >= 1.0 and r['wr'] >= 0.45 and r['dd'] <= 0.25 and r['n'] >= 12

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

strategies = [
    ('MarketStructureVolume', MSV, {}),
    ('KalmanMeanReversion', KMR, {}),
    ('LiquiditySweepReversal', LSR, {}),
    ('AdaptiveMomentum', AM, {}),
    ('VolumeProfileDeviation', VPD, {}),
    ('RangeExpansionBreakout', REB, {}),
    ('OrderBlockRetest', OBR, {}),
    ('MultiTimeframeConfluence', MTC, {}),
    ('RelativeStrengthRotation', RSR, {}),
    ('VolatilityRegimeSwitch', VRS, {}),
]

print("=" * 85)
print("BABY STRATEGIES ELIMINATION TEST")
print("=" * 85)
print("Criteria: Sharpe>=1.0 | WR>=45% | DD<=25% | N>=12\n")

all_results = []
passing_strategies = set()

for symbol in ['BTC', 'ETH', 'SOL']:
    print(f"--- {symbol} ---")
    data = generate_data(symbol, n=400, seed=hash(symbol) % 10000)
    
    for name, cls, params in strategies:
        s = cls(params)
        best = None
        
        # Test LONG
        r = run_bt(s, data, symbol, 'BUY')
        if passes(r) and (best is None or r['sharpe'] > best['sharpe']):
            best = {**r, 'direction': 'LONG'}
        
        # Test SHORT
        r = run_bt(s, data, symbol, 'SELL')
        if passes(r) and (best is None or r['sharpe'] > best['sharpe']):
            best = {**r, 'direction': 'SHORT'}
        
        # Test BOTH
        r = run_bt(s, data, symbol, None)
        if passes(r) and r['n'] >= 15 and (best is None or r['sharpe'] > best['sharpe']):
            best = {**r, 'direction': 'BOTH'}
        
        if best:
            passing_strategies.add(name)
            print(f"  {name:30s} [{best['direction']:5s}] S={best['sharpe']:5.2f} WR={best['wr']:5.1%} DD={best['dd']:4.1%} R={best['ret']:6.2%}")
            all_results.append({'Strategy': name, 'Symbol': symbol, 'Direction': best['direction'],
                               'Sharpe': best['sharpe'], 'WinRate': best['wr'], 'MaxDD': best['dd'], 'Return': best['ret'], 'Trades': best['n']})
        else:
            print(f"  {name:30s} [FAIL]")

eliminated = set([s[0] for s in strategies]) - passing_strategies

print("\n" + "=" * 85)
print("RESULTS")
print("=" * 85)
print(f"\n[KEEP] {len(passing_strategies)} strategies:")
for s in sorted(passing_strategies): print(f"       + {s}")

print(f"\n[ELIMINATE] {len(eliminated)} strategies:")
if eliminated:
    for s in sorted(eliminated): print(f"       - {s}")
else:
    print("       None")

if all_results:
    print("\n" + "-" * 85)
    print("TOP 10 PERFORMERS")
    print("-" * 85)
    for r in sorted(all_results, key=lambda x: x['Sharpe'], reverse=True)[:10]:
        print(f"  {r['Strategy']:30s} {r['Symbol']:4s} {r['Direction']:5s} | S={r['Sharpe']:5.2f} WR={r['WinRate']:5.1%}")
    
    pd.DataFrame(all_results).to_csv('baby_strategies_elimination_results.csv', index=False)
    print("\nSaved to baby_strategies_elimination_results.csv")

print("\n" + "=" * 85)
