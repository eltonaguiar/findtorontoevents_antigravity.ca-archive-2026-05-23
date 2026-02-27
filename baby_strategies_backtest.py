#!/usr/bin/env python3
"""
Baby Strategies Backtest Suite
===============================
Comprehensive backtesting of all 10 baby strategies against multiple crypto pairs.

Tests: BTCUSD, ETHUSD, SOLUSD
Timeframe: 1h
Period: 1 year
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict
import json
import argparse
from pathlib import Path
import warnings
import sys
import os
warnings.filterwarnings('ignore')

# Add baby_strategies to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'baby_strategies'))

# Import all strategies
from rsi_volume_mean_reversion import RSIVolumeMeanReversionStrategy
# from macd_trend_momentum import MACDTrendMomentumStrategy
# from bb_squeeze_breakout import BBSqueezeBreakoutStrategy
# from vwap_deviation_rsi import VWAPDeviationRSIStrategy
# from supertrend_atr import SuperTrendATRStrategy
# from stochastic_mean_reversion import StochasticMeanReversionStrategy
# from ichimoku_cloud_breakout import IchimokuCloudBreakoutStrategy
# from williams_r_volume import WilliamsRVolumeStrategy
# from cci_divergence import CCIDivergenceStrategy
# from adx_trend_rsi import ADXTrendStrengthRSIStrategy

@dataclass
class BacktestResult:
    strategy_name: str
    symbol: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    expectancy: float
    avg_trade_duration: float
    best_trade: float
    worst_trade: float

class BabyStrategiesBacktester:
    """Backtesting engine for baby strategies"""

    def __init__(self):
        self.strategies = {
            'RSI_Volume_Mean_Reversion': RSIVolumeMeanReversionStrategy(),
            # 'MACD_Trend_Momentum': MACDTrendMomentumStrategy(),
            # 'BB_Squeeze_Breakout': BBSqueezeBreakoutStrategy(),
            # 'VWAP_Deviation_RSI': VWAPDeviationRSIStrategy(),
            # 'SuperTrend_ATR': SuperTrendATRStrategy(),
            # 'Stochastic_Mean_Reversion': StochasticMeanReversionStrategy(),
            # 'Ichimoku_Cloud_Breakout': IchimokuCloudBreakoutStrategy(),
            # 'Williams_R_Volume': WilliamsRVolumeStrategy(),
            # 'CCI_Divergence': CCIDivergenceStrategy(),
            # 'ADX_Trend_RSI': ADXTrendStrengthRSIStrategy()
        }

    def fetch_crypto_data(self, symbol: str, days: int = 365) -> pd.DataFrame:
        """Fetch historical crypto data from yfinance"""
        # Convert to yfinance format
        yf_symbol = symbol.replace('USD', '-USD')

        ticker = yf.Ticker(yf_symbol)
        df = ticker.history(period=f"{days}d", interval="1h")

        if df.empty:
            raise ValueError(f"No data found for {symbol}")

        df.columns = [c.lower().replace(' ', '_') for c in df.columns]
        df = df[['open', 'high', 'low', 'close', 'volume']]
        df = df.dropna()

        return df

    def run_backtest(self, strategy_name: str, data: pd.DataFrame, symbol: str) -> BacktestResult:
        """Run backtest for a single strategy"""
        strategy = self.strategies[strategy_name]

        capital = 10000.0
        position = None
        trades = []
        equity_curve = [capital]
        entry_time = None

        # Skip initial data for indicator warmup
        min_bars = 100

        for i in range(min_bars, len(data)):
            current_bar = data.iloc[i]
            current_time = data.index[i]

            # Check for exit if in position
            if position:
                exit_triggered = False
                pnl = 0

                if position['direction'] == 'BUY':
                    if current_bar['close'] >= position['take_profit']:
                        pnl = (position['take_profit'] - position['entry_price']) / position['entry_price']
                        exit_reason = 'TP'
                        exit_triggered = True
                    elif current_bar['close'] <= position['stop_loss']:
                        pnl = (position['stop_loss'] - position['entry_price']) / position['entry_price']
                        exit_reason = 'SL'
                        exit_triggered = True
                else:  # SELL
                    if current_bar['close'] <= position['take_profit']:
                        pnl = (position['entry_price'] - position['take_profit']) / position['entry_price']
                        exit_reason = 'TP'
                        exit_triggered = True
                    elif current_bar['close'] >= position['stop_loss']:
                        pnl = (position['entry_price'] - position['stop_loss']) / position['entry_price']
                        exit_reason = 'SL'
                        exit_triggered = True

                if exit_triggered:
                    capital *= (1 + pnl)
                    duration = (current_time - entry_time).total_seconds() / 3600  # hours
                    trades.append({
                        'pnl': pnl,
                        'win': pnl > 0,
                        'duration': duration,
                        'exit_reason': exit_reason
                    })
                    position = None

            # Check for entry if not in position
            if not position:
                window = data.iloc[:i+1]
                signals = strategy.generate_signals(window, symbol=symbol)

                for sig in signals:
                    position = {
                        'direction': sig.direction,
                        'entry_price': sig.entry_price,
                        'take_profit': sig.take_profit,
                        'stop_loss': sig.stop_loss,
                        'entry_time': current_time
                    }
                    entry_time = current_time
                    break  # Only take first signal

            equity_curve.append(capital)

        # Calculate metrics
        if len(trades) == 0:
            return BacktestResult(
                strategy_name=strategy_name,
                symbol=symbol,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                win_rate=0.0,
                total_return=0.0,
                sharpe_ratio=0.0,
                max_drawdown=0.0,
                expectancy=0.0,
                avg_trade_duration=0.0,
                best_trade=0.0,
                worst_trade=0.0
            )

        wins = [t for t in trades if t['win']]
        losses = [t for t in trades if not t['win']]

        win_rate = len(wins) / len(trades) * 100
        total_return = (capital - 10000) / 10000 * 100

        # Sharpe ratio
        returns = np.diff(equity_curve) / np.array(equity_curve[:-1])
        if np.std(returns) > 0:
            sharpe = (np.mean(returns) / np.std(returns)) * np.sqrt(8760)  # hourly to annual
        else:
            sharpe = 0.0

        # Max drawdown
        cumulative = np.cumsum(returns)
        running_max = np.maximum.accumulate(cumulative)
        drawdown = cumulative - running_max
        max_dd = np.min(drawdown) * 100 if len(drawdown) > 0 else 0.0

        # Expectancy
        avg_win = np.mean([t['pnl'] for t in wins]) if wins else 0
        avg_loss = np.mean([t['pnl'] for t in losses]) if losses else 0
        win_prob = len(wins) / len(trades)
        loss_prob = len(losses) / len(trades)
        expectancy = (win_prob * avg_win) + (loss_prob * avg_loss)

        # Trade metrics
        durations = [t['duration'] for t in trades]
        avg_duration = np.mean(durations) if durations else 0
        pnls = [t['pnl'] for t in trades]
        best_trade = max(pnls) if pnls else 0
        worst_trade = min(pnls) if pnls else 0

        return BacktestResult(
            strategy_name=strategy_name,
            symbol=symbol,
            total_trades=len(trades),
            winning_trades=len(wins),
            losing_trades=len(losses),
            win_rate=round(win_rate, 2),
            total_return=round(total_return, 2),
            sharpe_ratio=round(sharpe, 2),
            max_drawdown=round(max_dd, 2),
            expectancy=round(expectancy, 4),
            avg_trade_duration=round(avg_duration, 1),
            best_trade=round(best_trade, 4),
            worst_trade=round(worst_trade, 4)
        )

    def run_all_backtests(self, symbols: List[str] = None) -> Dict[str, List[BacktestResult]]:
        """Run backtests for all strategies on all symbols"""
        if symbols is None:
            symbols = ['BTCUSD', 'ETHUSD', 'SOLUSD']

        results = {}

        for symbol in symbols:
            print(f"\n📊 Backtesting {symbol}...")
            try:
                data = self.fetch_crypto_data(symbol, days=365)
                print(f"   📈 Loaded {len(data)} hours of data")

                symbol_results = []
                for strategy_name in self.strategies.keys():
                    print(f"   🤖 Testing {strategy_name}...")
                    result = self.run_backtest(strategy_name, data, symbol)
                    symbol_results.append(result)
                    print(f"      ✅ {result.total_trades} trades, WR: {result.win_rate}%, Sharpe: {result.sharpe_ratio}")

                results[symbol] = symbol_results

            except Exception as e:
                print(f"   ❌ Error testing {symbol}: {e}")
                continue

        return results

    def print_summary(self, results: Dict[str, List[BacktestResult]]):
        """Print comprehensive backtest summary"""
        print("\n" + "="*80)
        print("🎯 BABY STRATEGIES BACKTEST RESULTS")
        print("="*80)

        # Overall summary
        all_results = []
        for symbol_results in results.values():
            all_results.extend(symbol_results)

        if not all_results:
            print("❌ No results to display")
            return

        # Filter strategies that meet criteria
        good_strategies = [r for r in all_results if r.sharpe_ratio >= 1.0 and r.win_rate >= 45 and r.max_drawdown <= 20]

        print(f"\n📈 Total Strategy-Symbol Combinations Tested: {len(all_results)}")
        print(f"✅ Strategies Meeting Criteria (Sharpe ≥1.0, WR ≥45%, DD ≤20%): {len(good_strategies)}")

        if good_strategies:
            print("\n🏆 TOP PERFORMING STRATEGIES:")
            # Sort by Sharpe ratio
            sorted_strategies = sorted(good_strategies, key=lambda x: x.sharpe_ratio, reverse=True)

            for i, result in enumerate(sorted_strategies[:10], 1):
                print(f"{i}. {result.strategy_name} ({result.symbol})")
                print(f"   Sharpe: {result.sharpe_ratio:.2f}, Win Rate: {result.win_rate:.1f}%")
                print(f"   Total Return: {result.total_return:.1f}%, Max DD: {result.max_drawdown:.1f}%")
                print(f"   Trades: {result.total_trades}, Expectancy: {result.expectancy:.4f}")
                print(f"   Best/Worst Trade: {result.best_trade:.2f}/{result.worst_trade:.2f}")
                print()

        # Per-symbol summary
        for symbol, symbol_results in results.items():
            print(f"\n💰 {symbol} SUMMARY:")
            symbol_good = [r for r in symbol_results if r.sharpe_ratio >= 1.0 and r.win_rate >= 45 and r.max_drawdown <= 20]

            if symbol_good:
                best = max(symbol_good, key=lambda x: x.sharpe_ratio)
                print(f"   🏅 Best: {best.strategy_name} (Sharpe: {best.sharpe_ratio}, WR: {best.win_rate}%)")
                print(f"   📊 Good Strategies: {len(symbol_good)}/{len(symbol_results)}")
            else:
                print("   ❌ No strategies met criteria")

    def save_results(self, results: Dict[str, List[BacktestResult]], filename: str = "baby_strategies_results.json"):
        """Save results to JSON file"""
        # Convert dataclass to dict
        serializable_results = {}
        for symbol, symbol_results in results.items():
            serializable_results[symbol] = [asdict(result) for result in symbol_results]

        with open(filename, 'w') as f:
            json.dump(serializable_results, f, indent=2, default=str)

        print(f"\n💾 Results saved to {filename}")


def main():
    parser = argparse.ArgumentParser(description='Baby Strategies Backtest Suite')
    parser.add_argument('--symbols', nargs='+', default=['BTCUSD', 'ETHUSD', 'SOLUSD'],
                       help='Crypto symbols to test (default: BTCUSD ETHUSD SOLUSD)')
    parser.add_argument('--output', default='baby_strategies_results.json',
                       help='Output JSON file')

    args = parser.parse_args()

    print("🚀 Starting Baby Strategies Backtest Suite")
    print(f"📅 Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"💱 Symbols: {', '.join(args.symbols)}")

    backtester = BabyStrategiesBacktester()
    results = backtester.run_all_backtests(args.symbols)

    backtester.print_summary(results)
    backtester.save_results(results, args.output)

    print("\n✨ Backtesting complete!")


if __name__ == "__main__":
    main()