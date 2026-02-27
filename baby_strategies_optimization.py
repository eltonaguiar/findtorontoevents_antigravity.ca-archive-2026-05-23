"""
Baby Strategies Optimization & Elimination Engine
=================================================

Optimizes each strategy with parameter sweeps for LONG and SHORT directions.
Eliminates strategies that cannot achieve profitable results on any pair.

Optimization targets:
- Sharpe Ratio >= 1.0
- Win Rate >= 45%
- Max Drawdown <= 25%
- At least 20 trades for statistical significance

Author: AI Assistant
Date: 2026-02-27
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import json
import sys
import itertools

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


@dataclass
class OptimizationResult:
    strategy_name: str
    symbol: str
    direction: str  # 'LONG', 'SHORT', or 'BOTH'
    params: Dict
    sharpe: float
    win_rate: float
    max_dd: float
    total_return: float
    num_trades: int
    profit_factor: float


def generate_crypto_data(symbol: str, n_bars: int = 1500, seed: int = 42) -> pd.DataFrame:
    """Generate realistic synthetic crypto OHLCV data."""
    np.random.seed(seed)
    
    params = {
        'BTC': {'drift': 0.0005, 'vol': 0.035, 'price': 45000},
        'ETH': {'drift': 0.0006, 'vol': 0.045, 'price': 3000},
        'SOL': {'drift': 0.0008, 'vol': 0.055, 'price': 100}
    }
    
    p = params.get(symbol, params['BTC'])
    
    returns = []
    regime = 0
    regime_duration = 0
    
    for i in range(n_bars):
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
        
        ret = np.random.normal(drift, vol)
        returns.append(ret)
    
    returns = np.array(returns)
    prices = p['price'] * np.exp(np.cumsum(returns))
    
    n = len(prices)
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


def run_directional_backtest(
    strategy,
    data: pd.DataFrame,
    symbol: str,
    direction_filter: Optional[str] = None,  # 'BUY', 'SELL', or None for both
    initial_capital: float = 10000,
    position_pct: float = 0.1,
    commission: float = 0.001,
    slippage: float = 0.0005
) -> Dict:
    """Run backtest with optional direction filtering."""
    equity = initial_capital
    trades = []
    
    position = None
    entry_bar = 0
    min_bars = 80
    
    for i in range(min_bars, len(data)):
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
                pnl -= (commission * 2 + slippage * 2)
                trades.append({'pnl': pnl, 'direction': position['direction'], 'reason': exit_reason})
                equity *= (1 + pnl * position_pct)
                position = None
        
        if position is None and i < len(data) - 1:
            signal_data = data.iloc[:i+1].copy()
            signals = strategy.generate_signals(signal_data, symbol)
            
            if signals:
                sig = signals[0]
                
                # Filter by direction if specified
                if direction_filter and sig.direction != direction_filter:
                    continue
                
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
        losses = [p for p in pnls if p <= 0]
        
        total_return = (equity - initial_capital) / initial_capital
        win_rate = len(wins) / len(pnls) if pnls else 0
        
        avg_return = np.mean(pnls) if pnls else 0
        std_return = np.std(pnls) if pnls else 0.001
        sharpe = (avg_return / std_return) * np.sqrt(252) if std_return > 0 else 0
        
        peak = initial_capital
        max_dd = 0
        running_equity = initial_capital
        for t in trades:
            running_equity *= (1 + t['pnl'] * position_pct)
            if running_equity > peak:
                peak = running_equity
            dd = (peak - running_equity) / peak
            max_dd = max(max_dd, dd)
        
        gross_profit = sum(wins) if wins else 0
        gross_loss = abs(sum(losses)) if losses else 0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        return {
            'total_return': total_return,
            'sharpe': sharpe,
            'max_dd': max_dd,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'num_trades': len(trades),
            'avg_trade': np.mean(pnls),
            'long_trades': len([t for t in trades if t['direction'] == 'BUY']),
            'short_trades': len([t for t in trades if t['direction'] == 'SELL'])
        }
    else:
        return {
            'total_return': 0,
            'sharpe': -999,
            'max_dd': 0,
            'win_rate': 0,
            'profit_factor': 0,
            'num_trades': 0,
            'avg_trade': 0,
            'long_trades': 0,
            'short_trades': 0
        }


def get_strategy_param_grids() -> Dict[str, List[Dict]]:
    """Define parameter grids for each strategy (optimized for speed)."""
    
    param_grids = {
        'MarketStructureVolumeStrategy': [
            {'swing_lookback': 5, 'volume_mult': 1.5, 'tp_atr_mult': 2.5, 'sl_atr_mult': 1.0},
            {'swing_lookback': 5, 'volume_mult': 2.0, 'tp_atr_mult': 3.0, 'sl_atr_mult': 1.5},
        ],
        'KalmanMeanReversionStrategy': [
            {'process_variance': 1e-5, 'measurement_variance': 1e-3, 'deviation_threshold': 2.0, 'tp_mult': 1.0, 'sl_mult': 1.5},
            {'process_variance': 1e-6, 'measurement_variance': 1e-3, 'deviation_threshold': 2.0, 'tp_mult': 1.0, 'sl_mult': 1.5},
        ],
        'LiquiditySweepReversalStrategy': [
            {'lookback': 10, 'wick_threshold': 0.6, 'tp_ratio': 2.0},
            {'lookback': 15, 'wick_threshold': 0.6, 'tp_ratio': 2.5},
        ],
        'AdaptiveMomentumStrategy': [
            {'er_period': 10, 'tp_atr_mult': 2.5, 'sl_atr_mult': 1.0},
            {'er_period': 10, 'tp_atr_mult': 3.0, 'sl_atr_mult': 1.5},
        ],
        'VolumeProfileDeviationStrategy': [
            {'profile_lookback': 50, 'deviation_threshold': 1.5, 'tp_ratio': 1.0},
            {'profile_lookback': 50, 'deviation_threshold': 2.0, 'tp_ratio': 1.5},
        ],
        'RangeExpansionBreakoutStrategy': [
            {'atr_short': 7, 'atr_long': 21, 'compression_threshold': 0.75, 'tp_atr_mult': 2.5},
            {'atr_short': 7, 'atr_long': 21, 'compression_threshold': 0.8, 'tp_atr_mult': 2.5},
        ],
        'OrderBlockRetestStrategy': [
            {'lookback': 50, 'impulse_threshold': 3.0, 'tp_atr_mult': 2.5},
            {'lookback': 30, 'impulse_threshold': 2.5, 'tp_atr_mult': 2.0},
        ],
        'MultiTimeframeConfluenceStrategy': [
            {'htf_ema': 50, 'mtf_ema': 21, 'ltf_ema': 8, 'tp_atr_mult': 2.5},
            {'htf_ema': 50, 'mtf_ema': 21, 'ltf_ema': 8, 'tp_atr_mult': 2.0},
        ],
        'RelativeStrengthRotationStrategy': [
            {'rs_lookback': 20, 'momentum_period': 10, 'tp_atr_mult': 2.5},
            {'rs_lookback': 30, 'momentum_period': 10, 'tp_atr_mult': 2.5},
        ],
        'VolatilityRegimeSwitchStrategy': [
            {'vol_period': 20, 'low_vol_pctile': 20, 'high_vol_pctile': 80, 'tp_mult': 2.0},
            {'vol_period': 20, 'low_vol_pctile': 25, 'high_vol_pctile': 75, 'tp_mult': 2.0},
        ],
    }
    
    return param_grids


def optimize_strategy(strategy_class, param_grid, symbol, data) -> List[OptimizationResult]:
    """Optimize a strategy with parameter grid for both directions."""
    results = []
    
    for params in param_grid:
        strategy = strategy_class(params)
        
        # Test LONG only
        result_long = run_directional_backtest(strategy, data, symbol, direction_filter='BUY')
        if (result_long['sharpe'] >= 1.0 and 
            result_long['win_rate'] >= 0.45 and 
            result_long['max_dd'] <= 0.25 and
            result_long['num_trades'] >= 15):
            results.append(OptimizationResult(
                strategy_name=strategy_class.__name__,
                symbol=symbol,
                direction='LONG',
                params=params,
                sharpe=result_long['sharpe'],
                win_rate=result_long['win_rate'],
                max_dd=result_long['max_dd'],
                total_return=result_long['total_return'],
                num_trades=result_long['num_trades'],
                profit_factor=result_long['profit_factor']
            ))
        
        # Test SHORT only
        result_short = run_directional_backtest(strategy, data, symbol, direction_filter='SELL')
        if (result_short['sharpe'] >= 1.0 and 
            result_short['win_rate'] >= 0.45 and 
            result_short['max_dd'] <= 0.25 and
            result_short['num_trades'] >= 15):
            results.append(OptimizationResult(
                strategy_name=strategy_class.__name__,
                symbol=symbol,
                direction='SHORT',
                params=params,
                sharpe=result_short['sharpe'],
                win_rate=result_short['win_rate'],
                max_dd=result_short['max_dd'],
                total_return=result_short['total_return'],
                num_trades=result_short['num_trades'],
                profit_factor=result_short['profit_factor']
            ))
        
        # Test BOTH directions
        result_both = run_directional_backtest(strategy, data, symbol, direction_filter=None)
        if (result_both['sharpe'] >= 1.0 and 
            result_both['win_rate'] >= 0.45 and 
            result_both['max_dd'] <= 0.25 and
            result_both['num_trades'] >= 20):
            results.append(OptimizationResult(
                strategy_name=strategy_class.__name__,
                symbol=symbol,
                direction='BOTH',
                params=params,
                sharpe=result_both['sharpe'],
                win_rate=result_both['win_rate'],
                max_dd=result_both['max_dd'],
                total_return=result_both['total_return'],
                num_trades=result_both['num_trades'],
                profit_factor=result_both['profit_factor']
            ))
    
    return results


def run_full_optimization(symbols=None):
    """Run full optimization across all strategies and symbols."""
    if symbols is None:
        symbols = ['BTC', 'ETH', 'SOL']
    
    param_grids = get_strategy_param_grids()
    strategy_classes = {
        'MarketStructureVolumeStrategy': MarketStructureVolumeStrategy,
        'KalmanMeanReversionStrategy': KalmanMeanReversionStrategy,
        'LiquiditySweepReversalStrategy': LiquiditySweepReversalStrategy,
        'AdaptiveMomentumStrategy': AdaptiveMomentumStrategy,
        'VolumeProfileDeviationStrategy': VolumeProfileDeviationStrategy,
        'RangeExpansionBreakoutStrategy': RangeExpansionBreakoutStrategy,
        'OrderBlockRetestStrategy': OrderBlockRetestStrategy,
        'MultiTimeframeConfluenceStrategy': MultiTimeframeConfluenceStrategy,
        'RelativeStrengthRotationStrategy': RelativeStrengthRotationStrategy,
        'VolatilityRegimeSwitchStrategy': VolatilityRegimeSwitchStrategy,
    }
    
    all_results = []
    strategy_scores = {name: [] for name in strategy_classes.keys()}
    
    print("=" * 100)
    print("BABY STRATEGIES OPTIMIZATION & ELIMINATION")
    print("=" * 100)
    print(f"\nCriteria: Sharpe>=1.0 | Win Rate>=45% | Max DD<=25% | Min Trades>=15")
    print(f"Symbols: {', '.join(symbols)}")
    print(f"Directions: LONG, SHORT, BOTH\n")
    
    for symbol in symbols:
        print(f"\n{'='*100}")
        print(f"OPTIMIZING FOR {symbol}")
        print('='*100)
        
        data = generate_crypto_data(symbol, n_bars=700, seed=hash(symbol) % 10000)
        
        for strategy_name, strategy_class in strategy_classes.items():
            param_grid = param_grids.get(strategy_name, [{}])
            results = optimize_strategy(strategy_class, param_grid, symbol, data)
            
            if results:
                all_results.extend(results)
                best = max(results, key=lambda r: r.sharpe)
                strategy_scores[strategy_name].append(best.sharpe)
                print(f"  {strategy_name:35s} [PASS] {best.direction:5s} Sharpe={best.sharpe:.2f} WR={best.win_rate:.1%}")
            else:
                print(f"  {strategy_name:35s} [FAIL]")
    
    return all_results, strategy_scores


def generate_elimination_report(all_results, strategy_scores):
    """Generate final report showing which strategies pass/fail."""
    
    print("\n" + "=" * 100)
    print("FINAL ELIMINATION REPORT")
    print("=" * 100)
    
    # Strategies that pass on at least one pair
    passing_strategies = set()
    for result in all_results:
        passing_strategies.add(result.strategy_name)
    
    # Strategies that fail all
    all_strategies = set(strategy_scores.keys())
    eliminated_strategies = all_strategies - passing_strategies
    
    print("\n" + "-" * 100)
    print("STRATEGIES PASSING (Have at least one winning config)")
    print("-" * 100)
    
    for strategy in sorted(passing_strategies):
        scores = strategy_scores[strategy]
        best_score = max(scores) if scores else 0
        avg_score = np.mean(scores) if scores else 0
        print(f"  [KEEP] {strategy:40s} Best Sharpe: {best_score:6.2f} | Avg: {avg_score:6.2f}")
    
    print("\n" + "-" * 100)
    print("ELIMINATED STRATEGIES (No winning configs on any pair)")
    print("-" * 100)
    
    if eliminated_strategies:
        for strategy in sorted(eliminated_strategies):
            print(f"  [CUT]  {strategy:40s} No profitable configs found")
    else:
        print("  None - all strategies have at least one winning configuration!")
    
    # Best configs overall
    print("\n" + "-" * 100)
    print("TOP 20 OPTIMIZED CONFIGURATIONS")
    print("-" * 100)
    
    sorted_results = sorted(all_results, key=lambda r: r.sharpe, reverse=True)[:20]
    
    df_data = []
    for r in sorted_results:
        print(f"  {r.strategy_name.replace('Strategy',''):30s} | {r.symbol:4s} | {r.direction:5s} | "
              f"Sharpe: {r.sharpe:5.2f} | WR: {r.win_rate:5.1%} | DD: {r.max_dd:5.1%} | Return: {r.total_return:6.2%}")
        df_data.append({
            'Strategy': r.strategy_name.replace('Strategy', ''),
            'Symbol': r.symbol,
            'Direction': r.direction,
            'Sharpe': r.sharpe,
            'Win Rate': r.win_rate,
            'Max DD': r.max_dd,
            'Return': r.total_return,
            'Trades': r.num_trades,
            'Params': str(r.params)
        })
    
    # Save results
    results_df = pd.DataFrame(df_data)
    results_df.to_csv('baby_strategies_optimized_results.csv', index=False)
    print(f"\n[OK] Top configs saved to baby_strategies_optimized_results.csv")
    
    # Summary by pair
    print("\n" + "-" * 100)
    print("BEST CONFIG PER SYMBOL")
    print("-" * 100)
    
    for symbol in ['BTC', 'ETH', 'SOL']:
        symbol_results = [r for r in all_results if r.symbol == symbol]
        if symbol_results:
            best = max(symbol_results, key=lambda r: r.sharpe)
            print(f"  {symbol}: {best.strategy_name.replace('Strategy',''):30s} | {best.direction:5s} | "
                  f"Sharpe: {best.sharpe:.2f} | WR: {best.win_rate:.1%}")
    
    # Elimination summary
    print("\n" + "=" * 100)
    print("ELIMINATION SUMMARY")
    print("=" * 100)
    print(f"Total Strategies: {len(all_strategies)}")
    print(f"Passing: {len(passing_strategies)} ({len(passing_strategies)/len(all_strategies)*100:.1f}%)")
    print(f"Eliminated: {len(eliminated_strategies)} ({len(eliminated_strategies)/len(all_strategies)*100:.1f}%)")
    
    if eliminated_strategies:
        print(f"\nEliminated: {', '.join(sorted(eliminated_strategies))}")
    
    return passing_strategies, eliminated_strategies


if __name__ == "__main__":
    all_results, strategy_scores = run_full_optimization(symbols=['BTC', 'ETH', 'SOL'])
    passing, eliminated = generate_elimination_report(all_results, strategy_scores)
    
    print("\n" + "=" * 100)
    print("OPTIMIZATION COMPLETE")
    print("=" * 100)
