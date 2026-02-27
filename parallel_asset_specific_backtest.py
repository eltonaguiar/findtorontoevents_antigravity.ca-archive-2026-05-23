"""
Parallel Asset-Specific Backtest System
========================================

Tests strategies on ALL available pairs to find asset-specific opportunities.

Asset-Specific Strategy Classification:
- BROAD: Passes on BTC/ETH/SOL (Tier 1 standard)
- ASSET_SPECIFIC: Passes on 1+ pairs but NOT BTC/ETH/SOL
- SPECIALIZED: Passes only on specific asset class (e.g., only memes, only DeFi)
- FAILED: Doesn't pass on any pair

Usage:
  python parallel_asset_specific_backtest.py --worker-id 1
"""

import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
import json
import os
import sys
import importlib.util
import inspect
import time
import random
import argparse

# Strategy directories
STRATEGY_DIRS = [
    ('baby_strategies', 'baby'),
    ('incubator/agents/codex_gpt5', 'codex'),
    ('incubator/agents/cursor_ai', 'cursor'),
    ('incubator/agents/claude_opus_batch', 'opus'),
    ('incubator/agents/team_alpha', 'alpha'),
    ('incubator/agents/web_ai', 'web'),
]

# ALL pairs from database
ALL_PAIRS = [
    'BTC/USDT', 'ETH/USDT', 'SOL/USDT',  # Tier 1 pairs
    'ALGO/USDT', 'APE/USDT', 'ARB/USDT', 'DOGE/USDT', 'DOT/USDT',
    'DYDX/USDT', 'FET/USDT', 'INJ/USDT', 'SHIB/USDT', 'TRX/USDT', 'XRP/USDT'
]

# Asset categories
ASSET_CATEGORIES = {
    'majors': ['BTC/USDT', 'ETH/USDT'],
    'alts': ['SOL/USDT', 'DOT/USDT', 'LINK/USDT'],
    'memes': ['DOGE/USDT', 'SHIB/USDT'],
    'defi': ['AAVE/USDT', 'DYDX/USDT', 'ARB/USDT', 'APE/USDT'],
    'ai': ['FET/USDT', 'INJ/USDT'],
    'layer1': ['SOL/USDT', 'ALGO/USDT', 'TRX/USDT'],
}

TIER_1_PAIRS = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT']
TIER_1_TIMEFRAME = '1h'
TIER_2_TIMEFRAMES = ['1h', '4h', '1d']

PASS_CRITERIA = {
    'min_sharpe': 1.0,
    'min_win_rate': 45.0,
    'max_drawdown': 25.0,
    'min_trades': 12
}

TIMEFRAME_CONFIGS = {
    '1h': {'rule': '1h', 'description': '1 Hour'},
    '4h': {'rule': '4h', 'description': '4 Hour'},
    '1d': {'rule': '1D', 'description': 'Daily'},
}

CLAIMS_DIR = 'tmp/parallel_claims'
RESULTS_DIR = 'battleground/data/parallel_results'


def ensure_dirs():
    os.makedirs(CLAIMS_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)


def load_strategy_from_file(filepath: str, name: str) -> Optional[Any]:
    try:
        spec = importlib.util.spec_from_file_location(name, filepath)
        if not spec or not spec.loader:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        for obj_name, obj in inspect.getmembers(module):
            if (inspect.isclass(obj) and 
                hasattr(obj, 'generate_signals') and
                obj_name not in ['Signal', 'Dict', 'List', 'Optional']):
                return obj
        return None
    except:
        return None


def discover_all_strategies() -> Dict[str, Dict]:
    all_strategies = {}
    
    for directory, source in STRATEGY_DIRS:
        if not os.path.exists(directory):
            continue
            
        for filename in os.listdir(directory):
            if not filename.endswith('.py') or filename.startswith('_'):
                continue
            
            if filename in ['real_data_backtest.py', 'universal_market_reversal.py', 
                           'quantum_fusion_strategy.py', 'codex_agent.py']:
                continue
                
            strategy_name = filename[:-3]
            filepath = os.path.join(directory, filename)
            
            strategy_class = load_strategy_from_file(filepath, strategy_name)
            if strategy_class:
                all_strategies[strategy_name] = {
                    'class': strategy_class,
                    'filepath': filepath,
                    'source': source,
                    'directory': directory
                }
    
    return all_strategies


def get_strategies_needing_full_test() -> Tuple[set, set]:
    """
    Returns:
        untested: Set of strategies with NO tier data
        failed_tier1: Set of strategies that failed Tier 1 (need asset-specific check)
    """
    untested = set()
    failed_tier1 = set()
    
    dashboard_path = 'battleground/data/baby_strats_dashboard.json'
    if os.path.exists(dashboard_path):
        try:
            with open(dashboard_path, 'r') as f:
                dashboard = json.load(f)
            
            for strat in dashboard.get('strategies', []):
                name = strat.get('name', '')
                tier1 = strat.get('tier_1_multi_pair', {})
                
                if not tier1:
                    untested.add(name)
                elif not tier1.get('passed', False):
                    failed_tier1.add(name)
        except:
            pass
    
    return untested, failed_tier1


def claim_strategy(strategy_name: str, worker_id: str) -> bool:
    claim_file = os.path.join(CLAIMS_DIR, f"{strategy_name}.claim")
    
    try:
        if os.path.exists(claim_file):
            try:
                with open(claim_file, 'r') as f:
                    claim_data = json.load(f)
                claim_time = datetime.fromisoformat(claim_data.get('timestamp', '2000-01-01'))
                if (datetime.now() - claim_time).seconds > 1800:
                    pass  # Stale claim
                else:
                    return False
            except:
                return False
        
        with open(claim_file, 'w') as f:
            json.dump({
                'worker_id': worker_id,
                'timestamp': datetime.now().isoformat(),
                'strategy': strategy_name
            }, f)
        
        return True
    except:
        return False


def release_claim(strategy_name: str, worker_id: str):
    claim_file = os.path.join(CLAIMS_DIR, f"{strategy_name}.claim")
    if os.path.exists(claim_file):
        try:
            with open(claim_file, 'r') as f:
                claim_data = json.load(f)
            if claim_data.get('worker_id') == worker_id:
                os.remove(claim_file)
        except:
            pass


class AssetSpecificBacktester:
    def __init__(self, db_path: str = 'crypto_data.db', worker_id: str = 'worker_1'):
        self.db_path = db_path
        self.worker_id = worker_id
        self._data_cache = {}
        
    def get_data(self, pair: str, timeframe: str) -> Optional[pd.DataFrame]:
        cache_key = f"{pair}_{timeframe}"
        if cache_key in self._data_cache:
            return self._data_cache[cache_key]
        
        try:
            conn = sqlite3.connect(self.db_path)
            query = f"SELECT timestamp, open, high, low, close, volume FROM klines WHERE pair = '{pair}' ORDER BY timestamp ASC"
            df = pd.read_sql_query(query, conn)
            conn.close()
            
            if df.empty:
                return None
                
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df.set_index('timestamp', inplace=True)
            
            if timeframe != '1h':
                config = TIMEFRAME_CONFIGS.get(timeframe, TIMEFRAME_CONFIGS['1h'])
                df = df.resample(config['rule']).agg({
                    'open': 'first', 'high': 'max', 'low': 'min', 
                    'close': 'last', 'volume': 'sum'
                }).dropna()
            
            self._data_cache[cache_key] = df
            return df
        except:
            return None
    
    def run_backtest(
        self, 
        strategy_class,
        data: pd.DataFrame,
        pair: str,
        direction_param: str = 'BOTH',
        max_signals: int = 30
    ) -> Dict:
        try:
            trades = []
            step = max(25, len(data) // max_signals)
            test_points = list(range(100, len(data) - 20, step))[:max_signals]
            
            for i in test_points:
                hist_data = data.iloc[:i]
                future_window = data.iloc[i:min(i+20, len(data))]
                
                try:
                    strategy = strategy_class({'direction': direction_param})
                    signals = strategy.generate_signals(hist_data, pair.replace('/', ''))
                    
                    if not signals:
                        continue
                    
                    signal = signals[-1] if isinstance(signals, list) else signals
                    direction = getattr(signal, 'direction', 'NEUTRAL')
                    
                    if direction not in ['BUY', 'SELL']:
                        continue
                    
                    entry_price = getattr(signal, 'entry_price', hist_data['close'].iloc[-1])
                    take_profit = getattr(signal, 'take_profit', None)
                    stop_loss = getattr(signal, 'stop_loss', None)
                    
                    exit_price = None
                    for _, future_bar in future_window.iloc[1:].iterrows():
                        if direction == 'BUY':
                            if take_profit and future_bar['high'] >= take_profit:
                                exit_price = take_profit
                                break
                            elif stop_loss and future_bar['low'] <= stop_loss:
                                exit_price = stop_loss
                                break
                        else:
                            if take_profit and future_bar['low'] <= take_profit:
                                exit_price = take_profit
                                break
                            elif stop_loss and future_bar['high'] >= stop_loss:
                                exit_price = stop_loss
                                break
                    
                    if exit_price is None:
                        exit_price = future_window.iloc[-1]['close']
                    
                    if entry_price == 0:
                        continue
                    pnl = (exit_price - entry_price) / entry_price
                    if direction == 'SELL':
                        pnl = -pnl
                    
                    trades.append(pnl)
                except:
                    continue
            
            if len(trades) < 5:
                return self._empty_result(f"Only {len(trades)} trades")
            
            returns = np.array(trades)
            wins = np.sum(returns > 0)
            total = len(returns)
            win_rate = wins / total * 100
            total_return = np.sum(returns) * 100
            
            if np.std(returns) > 0:
                sharpe = np.mean(returns) / np.std(returns) * np.sqrt(52)
            else:
                sharpe = 0
            
            cumulative = np.cumsum(returns)
            running_max = np.maximum.accumulate(cumulative)
            drawdowns = cumulative - running_max
            max_dd = abs(np.min(drawdowns)) * 100 if len(drawdowns) > 0 else 0
            
            return {
                'trades': int(total),
                'wins': int(wins),
                'losses': int(total - wins),
                'win_rate': round(win_rate, 2),
                'total_return': round(total_return, 2),
                'sharpe_ratio': round(sharpe, 2),
                'max_drawdown': round(max_dd, 2),
                'direction': direction_param
            }
        except Exception as e:
            return self._empty_result(str(e))
    
    def _empty_result(self, error: str = "No signals") -> Dict:
        return {
            'trades': 0, 'wins': 0, 'losses': 0, 'win_rate': 0,
            'total_return': 0, 'sharpe_ratio': 0, 'max_drawdown': 0,
            'direction': 'NONE', 'error': error
        }
    
    def check_pass(self, result: Dict) -> Tuple[bool, List[str]]:
        reasons = []
        if result['trades'] < PASS_CRITERIA['min_trades']:
            reasons.append(f"Trades: {result['trades']}/{PASS_CRITERIA['min_trades']}")
        if result['sharpe_ratio'] < PASS_CRITERIA['min_sharpe']:
            reasons.append(f"Sharpe: {result['sharpe_ratio']:.2f}/{PASS_CRITERIA['min_sharpe']}")
        if result['win_rate'] < PASS_CRITERIA['min_win_rate']:
            reasons.append(f"WR: {result['win_rate']:.0f}%/{PASS_CRITERIA['min_win_rate']}%")
        if result['max_drawdown'] > PASS_CRITERIA['max_drawdown']:
            reasons.append(f"DD: {result['max_drawdown']:.1f}%/{PASS_CRITERIA['max_drawdown']}%")
        return len(reasons) == 0, reasons
    
    def classify_strategy(self, pair_results: Dict) -> str:
        """Classify strategy based on which pairs it passes on."""
        passed_pairs = []
        for pair, result in pair_results.items():
            if isinstance(result, dict) and result.get('passed'):
                passed_pairs.append(pair)
        
        if not passed_pairs:
            return 'FAILED'
        
        # Check if passes on Tier 1 pairs
        tier1_passed = any(p in passed_pairs for p in TIER_1_PAIRS)
        if tier1_passed:
            return 'BROAD'
        
        # Check categories
        categories = []
        for cat_name, cat_pairs in ASSET_CATEGORIES.items():
            if any(p in passed_pairs for p in cat_pairs):
                categories.append(cat_name)
        
        if categories:
            return f'SPECIALIZED_{"_".join(categories[:2])}'
        
        return 'ASSET_SPECIFIC'
    
    def test_strategy_full(self, strategy_name: str, strategy_config: Dict) -> Dict:
        """Test strategy on ALL pairs (14 total)."""
        strategy_class = strategy_config['class']
        source = strategy_config.get('source', 'unknown')
        
        print(f"[{self.worker_id}] Full testing: {strategy_name}")
        
        # Test on ALL 14 pairs
        pair_results = {}
        best_result = None
        passed_pairs = []
        
        for pair in ALL_PAIRS:
            data = self.get_data(pair, TIER_1_TIMEFRAME)
            if data is None:
                pair_results[pair] = {'error': 'No data'}
                continue
            
            directions = ['LONG', 'SHORT', 'BOTH']
            best_dir = None
            
            for direction in directions:
                result = self.run_backtest(strategy_class, data, pair, direction)
                if result['trades'] > 0:
                    passed, reasons = self.check_pass(result)
                    result['passed'] = passed
                    result['fail_reasons'] = reasons
                    
                    if best_dir is None or result['sharpe_ratio'] > best_dir['sharpe_ratio']:
                        best_dir = result
            
            if best_dir and best_dir['trades'] > 0:
                pair_results[pair] = best_dir
                if best_dir.get('passed'):
                    passed_pairs.append(pair)
                    if best_result is None or best_dir['sharpe_ratio'] > best_result['sharpe_ratio']:
                        best_result = best_dir
                        best_result['pair'] = pair
        
        # Classify strategy
        classification = self.classify_strategy(pair_results)
        
        # Tier 1 check (BTC/ETH/SOL)
        tier1_passed = any(p in passed_pairs for p in TIER_1_PAIRS)
        
        tier_1_data = {
            'pair_results': pair_results,
            'best_result': best_result,
            'passed': tier1_passed,
            'source': source,
            'classification': classification,
            'passed_pairs': passed_pairs,
            'total_pairs_tested': len(ALL_PAIRS),
            'pairs_passed': len(passed_pairs)
        }
        
        # Tier 2 (only if passed on at least one pair)
        tier_2_data = None
        if passed_pairs and best_result:
            best_pair = best_result.get('pair', passed_pairs[0])
            best_direction = best_result.get('direction', 'LONG')
            
            tf_results = {}
            passed_count = 0
            
            for tf in TIER_2_TIMEFRAMES:
                data = self.get_data(best_pair, tf)
                if data is None:
                    tf_results[tf] = {'error': 'No data'}
                    continue
                
                result = self.run_backtest(strategy_class, data, best_pair, best_direction)
                if result['trades'] > 0:
                    passed, _ = self.check_pass(result)
                    result['passed'] = passed
                    if passed:
                        passed_count += 1
                tf_results[tf] = result
            
            tier_2_data = {
                'timeframe_results': tf_results,
                'best_pair': best_pair,
                'timeframes_passed': passed_count,
                'total_timeframes': len(TIER_2_TIMEFRAMES),
                'fully_robust': passed_count == len(TIER_2_TIMEFRAMES),
                'source': source
            }
        
        return {
            'strategy_name': strategy_name,
            'tier_1': tier_1_data,
            'tier_2': tier_2_data,
            'classification': classification,
            'timestamp': datetime.now().isoformat(),
            'worker_id': self.worker_id
        }
    
    def save_result(self, strategy_name: str, result: Dict):
        result_path = os.path.join(RESULTS_DIR, f"{strategy_name}_full.json")
        with open(result_path, 'w') as f:
            json.dump(result, f, indent=2, default=str)
    
    def update_dashboard(self, strategy_name: str, result: Dict):
        dashboard_path = 'battleground/data/baby_strats_dashboard.json'
        
        try:
            with open(dashboard_path, 'r') as f:
                dashboard = json.load(f)
        except:
            dashboard = {'strategies': []}
        
        existing = None
        for strat in dashboard.get('strategies', []):
            if strat.get('name') == strategy_name:
                existing = strat
                break
        
        if existing is None:
            existing = {'name': strategy_name}
            dashboard['strategies'].append(existing)
        
        tier_1 = result.get('tier_1', {})
        tier_2 = result.get('tier_2', {})
        classification = result.get('classification', 'UNKNOWN')
        
        existing['tier_1_multi_pair'] = tier_1
        existing['strategy_source'] = tier_1.get('source', 'unknown')
        existing['asset_classification'] = classification
        existing['passed_pairs_all'] = tier_1.get('passed_pairs', [])
        
        if tier_2:
            existing['tier_2_multi_timeframe'] = tier_2
        
        # Determine status
        if classification == 'BROAD':
            existing['validation_status'] = 'fully_validated' if tier_2 and tier_2.get('fully_robust') else 'multi_pair_validated'
        elif classification == 'FAILED':
            existing['validation_status'] = 'failed_all_pairs'
        else:
            existing['validation_status'] = f'asset_specific_{classification}'
        
        with open(dashboard_path, 'w') as f:
            json.dump(dashboard, f, indent=2, default=str)


def get_next_strategy(all_strategies: Dict, untested: set, failed_tier1: set, worker_id: str) -> Optional[Tuple[str, Dict]]:
    """Get next strategy to test (untested first, then failed Tier 1)."""
    # Priority 1: Untested strategies
    for strategy_name in sorted(untested):
        if strategy_name in all_strategies and claim_strategy(strategy_name, worker_id):
            return strategy_name, all_strategies[strategy_name]
    
    # Priority 2: Failed Tier 1 (need full asset-specific testing)
    for strategy_name in sorted(failed_tier1):
        if strategy_name in all_strategies and claim_strategy(strategy_name, worker_id):
            return strategy_name, all_strategies[strategy_name]
    
    return None


def main():
    parser = argparse.ArgumentParser(description='Parallel Asset-Specific Backtest Worker')
    parser.add_argument('--worker-id', type=str, default='worker_1', help='Unique worker ID')
    parser.add_argument('--max-strategies', type=int, default=0, help='Max strategies to test')
    args = parser.parse_args()
    
    worker_id = args.worker_id
    
    print("="*70)
    print(f"PARALLEL ASSET-SPECIFIC BACKTEST - {worker_id}")
    print("="*70)
    print("Testing on ALL 14 pairs to find asset-specific strategies")
    print("="*70)
    
    ensure_dirs()
    
    # Discover strategies
    print("\nDiscovering strategies...")
    all_strategies = discover_all_strategies()
    print(f"Total found: {len(all_strategies)}")
    
    # Get strategies needing testing
    untested, failed_tier1 = get_strategies_needing_full_test()
    print(f"Untested: {len(untested)}")
    print(f"Failed Tier 1 (need asset-specific check): {len(failed_tier1)}")
    
    backtester = AssetSpecificBacktester(worker_id=worker_id)
    
    tested_count = 0
    found_asset_specific = 0
    
    while True:
        if args.max_strategies > 0 and tested_count >= args.max_strategies:
            print(f"\n[{worker_id}] Reached max strategies")
            break
        
        next_strategy = get_next_strategy(all_strategies, untested, failed_tier1, worker_id)
        
        if next_strategy is None:
            print(f"\n[{worker_id}] No more strategies to test")
            break
        
        strategy_name, config = next_strategy
        
        try:
            result = backtester.test_strategy_full(strategy_name, config)
            backtester.save_result(strategy_name, result)
            backtester.update_dashboard(strategy_name, result)
            
            tested_count += 1
            classification = result['classification']
            tier1 = result['tier_1']
            
            if classification != 'FAILED':
                found_asset_specific += 1
            
            # Print summary
            best = tier1.get('best_result', {})
            pairs_passed = tier1.get('pairs_passed', 0)
            
            if best:
                print(f"[{worker_id}] {classification:20s} | {strategy_name:40s} | "
                      f"Pairs: {pairs_passed}/14 | Best: {best.get('pair', 'N/A')} "
                      f"(Sharpe: {best.get('sharpe_ratio', 0):.2f})")
            else:
                print(f"[{worker_id}] {classification:20s} | {strategy_name:40s} | "
                      f"No valid signals on any pair")
            
            # Remove from sets
            untested.discard(strategy_name)
            failed_tier1.discard(strategy_name)
            
        except Exception as e:
            print(f"[{worker_id}] ERROR testing {strategy_name}: {e}")
        finally:
            release_claim(strategy_name, worker_id)
        
        time.sleep(0.1)
    
    print("\n" + "="*70)
    print(f"[{worker_id}] COMPLETE")
    print(f"Tested: {tested_count} | Asset-Specific Found: {found_asset_specific}")
    print("="*70)


if __name__ == "__main__":
    main()
