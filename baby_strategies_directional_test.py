"""
Baby Strategies Directional Test - Fast Version
===============================================

Quickly tests each strategy in LONG-only and SHORT-only modes
with optimized parameters to find winning combinations.

Criteria for "Pass":
- Sharpe >= 1.0
- Win Rate >= 45%
- Max Drawdown <= 25%
- At least 15 trades
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "baby_strategies"))

from market_structure_volume import MarketStructureVolumeStrategy
from kalman_mean_reversion import KalmanMeanReversionStrategy
from liquidity_sweep_reversal import LiquiditySweepReversalStrategy
from adaptive_momentum import AdaptiveMomentumStrategy
from volume_profile_deviation import VolumeProfileDeviationStrategy
from range_expansion_breakout import RangeExpansionBreakoutStrategy
from order_block_retest import OrderBlockRetestStrategy
from multi_timeframe_confluence import MultiTimeframeConfluenceStrategy
from relative_strength_rotation import RelativeStrengthRotationStrategy
from volatility_regime_switch import VolatilityRegimeSwitchStrategy


def generate_data(symbol: str, n: int = 500, seed: int = 42) -> pd.DataFrame:
    """Generate synthetic OHLCV data."""
    np.random.seed(seed)
    
    params = {
        'BTC': {'drift': 0.0005, 'vol': 0.035, 'price': 45000},
        'ETH': {'drift': 0.0006, 'vol': 0.045, 'price': 3000},
        'SOL': {'drift': 0.0008, 'vol': 0.055, 'price': 100}
    }
    
    p = params.get(symbol, params['BTC'])
    returns = []
    regime_duration = 0
    
    for i in range(n):
        if regime_duration <= 0:
            regime = np.random.choice([0, 1, 2, 3], p=[0.5, 0.2, 0.2, 0.1])
            regime_duration = np.random.randint(20, 60)
        regime_duration -= 1
        
        if regime == 0:
            drift, vol = p['drift'], p['vol']
        elif regime == 1:
            drift, vol = p['drift'] * 3, p['vol'] * 0.8
        elif regime == 2:
            drift, vol = -p['drift'] * 2, p['vol'] * 1.2
        else:
            drift, vol = 0, p['vol'] * 1.8
        
        returns.append(np.random.normal(drift, vol))
    
    returns = np.array(returns)
    prices = p['price'] * np.exp(np.cumsum(returns))
    
    daily_range = np.abs(returns) + np.random.exponential(p['vol'] * 0.4, n)
    
    df = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, p['vol'] * 0.2, n)),
        'high': prices * (1 + daily_range * np.random.uniform(0.4, 0.8, n)),
        'low': prices * (1 - daily_range * np.random.uniform(0.4, 0.8, n)),
        'close': prices,
        'volume': np.random.lognormal(20, 0.8, n)
    })
    
    df['high'] = df[['high', 'open', 'close']].max(axis=1) * 1.001
    df['low'] = df[['low', 'open', 'close']].min(axis=1) * 0.999
    
    return df


def run_backtest(strategy, data, symbol, direction_filter=None):
    """Run backtest with optional direction filter."""
    equity = 10000
    trades = []
    position = None
    entry_bar = 0
    
    for i in range(90, len(data)):
        current_bar = data.iloc[i]
        
        if position is not None:
            bars_held = i - entry_bar
            current_price = current_bar['close']
            
            if position['direction'] == 'BUY':
                pnl = (current_price - position['entry_price']) / position['entry_price']
                if current_price >= position['tp_price']:
                    exit_reason = 'TP'
                elif current_price <= position['sl_price']:
                    exit_reason = 'SL'
                elif bars_held >= 15:
                    exit_reason = 'TIME'
                else:
                    exit_reason = None
            else:
                pnl = (position['entry_price'] - current_price) / position['entry_price']
                if current_price <= position['tp_price']:
                    exit_reason = 'TP'
                elif current_price >= position['sl_price']:
                    exit_reason = 'SL'
                elif bars_held >= 15:
                    exit_reason = 'TIME'
                else:
                    exit_reason = None
            
            if exit_reason:
                pnl -= 0.003  # commission + slippage
                trades.append({'pnl': pnl, 'direction': position['direction']})
                equity *= (1 + pnl * 0.1)
                position = None
        
        if position is None and i < len(data) - 1:
            signals = strategy.generate_signals(data.iloc[:i+1].copy(), symbol)
            if signals:
                sig = signals[0]
                if direction_filter is None or sig.direction == direction_filter:
                    position = {
                        'direction': sig.direction,
                        'entry_price': sig.entry_price,
                        'tp_price': sig.take_profit,
                        'sl_price': sig.stop_loss
                    }
                    entry_bar = i
    
    if trades:
        pnls = [t['pnl'] for t in trades]
        wins = [p for p in pnls if p > 0]
        
        total_return = (equity - 10000) / 10000
        win_rate = len(wins) / len(pnls) if pnls else 0
        avg_return = np.mean(pnls) if pnls else 0
        std_return = np.std(pnls) if pnls else 0.001
        sharpe = (avg_return / std_return) * np.sqrt(252) if std_return > 0 else 0
        
        peak = 10000
        max_dd = 0
        running = 10000
        for t in trades:
            running *= (1 + t['pnl'] * 0.1)
            if running > peak:
                peak = running
            max_dd = max(max_dd, (peak - running) / peak)
        
        gross_profit = sum(wins) if wins else 0
        gross_loss = abs(sum([p for p in pnls if p <= 0]))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        return {
            'total_return': total_return,
            'sharpe': sharpe,
            'max_dd': max_dd,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'num_trades': len(trades),
            'long_trades': len([t for t in trades if t['direction'] == 'BUY']),
            'short_trades': len([t for t in trades if t['direction'] == 'SELL'])
        }
    return {'total_return': 0, 'sharpe': -999, 'max_dd': 0, 'win_rate': 0, 
            'profit_factor': 0, 'num_trades': 0, 'long_trades': 0, 'short_trades': 0}


def passes_criteria(r):
    """Check if results pass criteria."""
    return (r['sharpe'] >= 1.0 and r['win_rate'] >= 0.45 and 
            r['max_dd'] <= 0.25 and r['num_trades'] >= 15)


def test_strategy(name, strategy_class, param_sets, symbol, data):
    """Test a strategy with multiple param sets, return best result."""
    best_long = None
    best_short = None
    best_both = None
    
    for params in param_sets:
        strategy = strategy_class(params)
        
        # Test LONG only
        r_long = run_backtest(strategy, data, symbol, 'BUY')
        if passes_criteria(r_long):
            if best_long is None or r_long['sharpe'] > best_long['sharpe']:
                best_long = {**r_long, 'params': params, 'direction': 'LONG'}
        
        # Test SHORT only
        r_short = run_backtest(strategy, data, symbol, 'SELL')
        if passes_criteria(r_short):
            if best_short is None or r_short['sharpe'] > best_short['sharpe']:
                best_short = {**r_short, 'params': params, 'direction': 'SHORT'}
        
        # Test BOTH
        r_both = run_backtest(strategy, data, symbol, None)
        if passes_criteria(r_both) and r_both['num_trades'] >= 20:
            if best_both is None or r_both['sharpe'] > best_both['sharpe']:
                best_both = {**r_both, 'params': params, 'direction': 'BOTH'}
    
    return best_long, best_short, best_both


def main():
    symbols = ['BTC', 'ETH', 'SOL']
    
    # Define strategies and their param sets
    strategies = {
        'MarketStructureVolume': (MarketStructureVolumeStrategy, [
            {'swing_lookback': 5, 'volume_mult': 1.5, 'tp_atr_mult': 2.5, 'sl_atr_mult': 1.0},
            {'swing_lookback': 5, 'volume_mult': 2.0, 'tp_atr_mult': 3.0, 'sl_atr_mult': 1.5},
        ]),
        'KalmanMeanReversion': (KalmanMeanReversionStrategy, [
            {'process_variance': 1e-5, 'measurement_variance': 1e-3, 'deviation_threshold': 2.0, 'tp_mult': 1.0, 'sl_mult': 1.5},
            {'process_variance': 1e-6, 'measurement_variance': 1e-3, 'deviation_threshold': 1.5, 'tp_mult': 0.8, 'sl_mult': 1.2},
        ]),
        'LiquiditySweepReversal': (LiquiditySweepReversalStrategy, [
            {'lookback': 10, 'wick_threshold': 0.6, 'tp_ratio': 2.0},
            {'lookback': 15, 'wick_threshold': 0.7, 'tp_ratio': 2.5},
        ]),
        'AdaptiveMomentum': (AdaptiveMomentumStrategy, [
            {'er_period': 10, 'tp_atr_mult': 2.5, 'sl_atr_mult': 1.0},
            {'er_period': 10, 'tp_atr_mult': 3.0, 'sl_atr_mult': 1.5},
        ]),
        'VolumeProfileDeviation': (VolumeProfileDeviationStrategy, [
            {'profile_lookback': 50, 'deviation_threshold': 1.5, 'tp_ratio': 1.0},
            {'profile_lookback': 50, 'deviation_threshold': 2.0, 'tp_ratio': 1.5},
        ]),
        'RangeExpansionBreakout': (RangeExpansionBreakoutStrategy, [
            {'atr_short': 7, 'atr_long': 21, 'compression_threshold': 0.75, 'tp_atr_mult': 2.5},
            {'atr_short': 7, 'atr_long': 21, 'compression_threshold': 0.8, 'tp_atr_mult': 3.0},
        ]),
        'OrderBlockRetest': (OrderBlockRetestStrategy, [
            {'lookback': 50, 'impulse_threshold': 3.0, 'tp_atr_mult': 2.5},
            {'lookback': 100, 'impulse_threshold': 2.5, 'tp_atr_mult': 2.0},
        ]),
        'MultiTimeframeConfluence': (MultiTimeframeConfluenceStrategy, [
            {'htf_ema': 50, 'mtf_ema': 21, 'ltf_ema': 8, 'tp_atr_mult': 2.5},
            {'htf_ema': 50, 'mtf_ema': 13, 'ltf_ema': 5, 'tp_atr_mult': 2.0},
        ]),
        'RelativeStrengthRotation': (RelativeStrengthRotationStrategy, [
            {'rs_lookback': 20, 'momentum_period': 10, 'tp_atr_mult': 2.5},
            {'rs_lookback': 30, 'momentum_period': 15, 'tp_atr_mult': 2.0},
        ]),
        'VolatilityRegimeSwitch': (VolatilityRegimeSwitchStrategy, [
            {'vol_period': 20, 'low_vol_pctile': 20, 'high_vol_pctile': 80, 'tp_mult': 2.0},
            {'vol_period': 14, 'low_vol_pctile': 25, 'high_vol_pctile': 75, 'tp_mult': 2.5},
        ]),
    }
    
    print("=" * 100)
    print("BABY STRATEGIES DIRECTIONAL OPTIMIZATION & ELIMINATION")
    print("=" * 100)
    print("\nCriteria: Sharpe>=1.0 | Win Rate>=45% | Max DD<=25% | Min Trades>=15")
    print("Testing: LONG-only, SHORT-only, BOTH directions\n")
    
    all_results = []
    passing_strategies = set()
    
    for symbol in symbols:
        print(f"\n{'='*100}")
        print(f"TESTING {symbol}")
        print('='*100)
        
        data = generate_data(symbol, n=500, seed=hash(symbol) % 10000)
        
        for name, (cls, params) in strategies.items():
            best_long, best_short, best_both = test_strategy(name, cls, params, symbol, data)
            
            results_for_symbol = []
            if best_long:
                results_for_symbol.append(('LONG', best_long))
            if best_short:
                results_for_symbol.append(('SHORT', best_short))
            if best_both:
                results_for_symbol.append(('BOTH', best_both))
            
            if results_for_symbol:
                passing_strategies.add(name)
                best = max(results_for_symbol, key=lambda x: x[1]['sharpe'])
                direction, r = best
                print(f"  {name:30s} [{direction:5s}] Sharpe={r['sharpe']:5.2f} WR={r['win_rate']:5.1%} DD={r['max_dd']:5.1%} Return={r['total_return']:6.2%} Trades={r['num_trades']}")
                all_results.append({
                    'Strategy': name,
                    'Symbol': symbol,
                    'Direction': direction,
                    'Sharpe': r['sharpe'],
                    'WinRate': r['win_rate'],
                    'MaxDD': r['max_dd'],
                    'Return': r['total_return'],
                    'Trades': r['num_trades'],
                    'Params': str(r['params'])
                })
            else:
                print(f"  {name:30s} [FAIL] No passing configs")
    
    # Final Report
    print("\n" + "=" * 100)
    print("ELIMINATION REPORT")
    print("=" * 100)
    
    eliminated = set(strategies.keys()) - passing_strategies
    
    print(f"\n[KEEP] Strategies passing on at least one pair ({len(passing_strategies)}):")
    for s in sorted(passing_strategies):
        print(f"       - {s}")
    
    print(f"\n[ELIMINATE] Strategies failing all pairs ({len(eliminated)}):")
    if eliminated:
        for s in sorted(eliminated):
            print(f"       - {s}")
    else:
        print("       None - all strategies pass!")
    
    # Top performers
    print("\n" + "-" * 100)
    print("TOP 15 CONFIGURATIONS (All Pairs)")
    print("-" * 100)
    
    sorted_results = sorted(all_results, key=lambda x: x['Sharpe'], reverse=True)[:15]
    for r in sorted_results:
        print(f"  {r['Strategy']:30s} {r['Symbol']:4s} {r['Direction']:5s} | "
              f"Sharpe={r['Sharpe']:5.2f} WR={r['WinRate']:5.1%} DD={r['MaxDD']:5.1%} Return={r['Return']:6.2%}")
    
    # Save results
    df = pd.DataFrame(all_results)
    df.to_csv('baby_strategies_directional_results.csv', index=False)
    print(f"\n[OK] Results saved to baby_strategies_directional_results.csv")
    
    # Best per symbol
    print("\n" + "-" * 100)
    print("BEST CONFIGURATION PER SYMBOL")
    print("-" * 100)
    for symbol in symbols:
        symbol_results = [r for r in all_results if r['Symbol'] == symbol]
        if symbol_results:
            best = max(symbol_results, key=lambda x: x['Sharpe'])
            print(f"  {symbol}: {best['Strategy']} ({best['Direction']}) - Sharpe {best['Sharpe']:.2f}")
        else:
            print(f"  {symbol}: No passing strategies")
    
    print("\n" + "=" * 100)
    print(f"SUMMARY: {len(passing_strategies)}/10 strategies pass | {len(eliminated)} eliminated")
    print("=" * 100)
    
    return passing_strategies, eliminated


if __name__ == "__main__":
    main()
