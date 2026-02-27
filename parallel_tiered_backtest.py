"""
Parallel Tiered Backtest System
================================

Multiple workers can run this script simultaneously.
Each worker:
1. Checks for UNTTESTED strategies
2. Claims a strategy (file-based locking)
3. Runs Tier 1 + Tier 2 testing
4. Saves results
5. Releases the claim

Usage:
  python parallel_tiered_backtest.py --worker-id 1
  python parallel_tiered_backtest.py --worker-id 2
  python parallel_tiered_backtest.py --worker-id 3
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

# Strategy directories to scan
STRATEGY_DIRS = [
    ('baby_strategies', 'baby'),
    ('incubator/agents/codex_gpt5', 'codex'),
    ('incubator/agents/cursor_ai', 'cursor'),
    ('incubator/agents/claude_opus_batch', 'opus'),
    ('incubator/agents/team_alpha', 'alpha'),
    ('incubator/agents/web_ai', 'web'),
]

PAIRS = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT']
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

# Global paths
CLAIMS_DIR = 'tmp/parallel_claims'
RESULTS_DIR = 'battleground/data/parallel_results'
PROGRESS_FILE = 'tmp/parallel_progress.json'


def ensure_dirs():
    """Ensure required directories exist."""
    os.makedirs(CLAIMS_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)
    os.makedirs('tmp', exist_ok=True)


def load_strategy_from_file(filepath: str, name: str) -> Optional[Any]:
    """Load a strategy class from a Python file."""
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
    """Discover all strategies from all directories."""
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


def get_already_tested_strategies() -> set:
    """Get set of strategies that already have tiered results."""
    tested = set()
    
    # Check dashboard
    dashboard_path = 'battleground/data/baby_strats_dashboard.json'
    if os.path.exists(dashboard_path):
        try:
            with open(dashboard_path, 'r') as f:
                dashboard = json.load(f)
            for strat in dashboard.get('strategies', []):
                if 'tier_1_multi_pair' in strat:
                    tested.add(strat['name'])
        except:
            pass
    
    # Check parallel results
    if os.path.exists(RESULTS_DIR):
        for filename in os.listdir(RESULTS_DIR):
            if filename.endswith('.json'):
                strategy_name = filename[:-5]  # Remove .json
                tested.add(strategy_name)
    
    return tested


def claim_strategy(strategy_name: str, worker_id: str) -> bool:
    """Attempt to claim a strategy for testing. Returns True if successful."""
    claim_file = os.path.join(CLAIMS_DIR, f"{strategy_name}.claim")
    
    try:
        # Try to create claim file exclusively
        if os.path.exists(claim_file):
            # Check if claim is stale (older than 30 minutes)
            try:
                with open(claim_file, 'r') as f:
                    claim_data = json.load(f)
                claim_time = datetime.fromisoformat(claim_data.get('timestamp', '2000-01-01'))
                if (datetime.now() - claim_time).seconds > 1800:  # 30 min timeout
                    # Stale claim, take over
                    pass
                else:
                    return False  # Active claim
            except:
                return False
        
        # Create claim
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
    """Release the claim on a strategy."""
    claim_file = os.path.join(CLAIMS_DIR, f"{strategy_name}.claim")
    if os.path.exists(claim_file):
        try:
            with open(claim_file, 'r') as f:
                claim_data = json.load(f)
            if claim_data.get('worker_id') == worker_id:
                os.remove(claim_file)
        except:
            pass


class ParallelBacktester:
    """Backtester that works in parallel with other workers."""
    
    def __init__(self, db_path: str = 'crypto_data.db', worker_id: str = 'worker_1'):
        self.db_path = db_path
        self.worker_id = worker_id
        self._data_cache = {}
        self.results = {'tier_1': {}, 'tier_2': {}}
        
    def get_data(self, pair: str, timeframe: str) -> Optional[pd.DataFrame]:
        """Get data with caching."""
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
        """Run fast backtest."""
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
    
    def test_strategy(self, strategy_name: str, strategy_config: Dict) -> Dict:
        """Test a single strategy through Tier 1 and Tier 2."""
        strategy_class = strategy_config['class']
        source = strategy_config.get('source', 'unknown')
        
        print(f"[{self.worker_id}] Testing: {strategy_name}")
        
        # === TIER 1: Multi-Pair ===
        pair_results = {}
        best_result = None
        passed_any = False
        
        for pair in PAIRS:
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
                    passed_any = True
                    if best_result is None or best_dir['sharpe_ratio'] > best_result['sharpe_ratio']:
                        best_result = best_dir
                        best_result['pair'] = pair
        
        tier_1_data = {
            'pair_results': pair_results,
            'best_result': best_result,
            'passed': passed_any,
            'source': source
        }
        
        # === TIER 2: Multi-Timeframe (only if Tier 1 passed) ===
        tier_2_data = None
        if passed_any and best_result:
            best_pair = best_result.get('pair', 'BTC/USDT')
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
            'timestamp': datetime.now().isoformat(),
            'worker_id': self.worker_id
        }
    
    def save_result(self, strategy_name: str, result: Dict):
        """Save individual result."""
        result_path = os.path.join(RESULTS_DIR, f"{strategy_name}.json")
        with open(result_path, 'w') as f:
            json.dump(result, f, indent=2, default=str)
    
    def update_dashboard(self, strategy_name: str, result: Dict):
        """Update main dashboard with result."""
        dashboard_path = 'battleground/data/baby_strats_dashboard.json'
        
        try:
            with open(dashboard_path, 'r') as f:
                dashboard = json.load(f)
        except:
            dashboard = {'strategies': []}
        
        # Find existing entry
        existing = None
        for strat in dashboard.get('strategies', []):
            if strat.get('name') == strategy_name:
                existing = strat
                break
        
        if existing is None:
            existing = {'name': strategy_name}
            dashboard['strategies'].append(existing)
        
        # Update with results
        tier_1 = result.get('tier_1', {})
        tier_2 = result.get('tier_2', {})
        
        existing['tier_1_multi_pair'] = tier_1
        existing['strategy_source'] = tier_1.get('source', 'unknown')
        
        if tier_2:
            existing['tier_2_multi_timeframe'] = tier_2
            existing['validation_status'] = 'fully_validated' if tier_2.get('fully_robust') else 'multi_pair_validated'
        else:
            existing['validation_status'] = 'multi_pair_validated' if tier_1.get('passed') else 'failed_tier_1'
        
        with open(dashboard_path, 'w') as f:
            json.dump(dashboard, f, indent=2, default=str)


def get_next_untested_strategy(all_strategies: Dict, tested: set, worker_id: str) -> Optional[Tuple[str, Dict]]:
    """Find next untested strategy and claim it."""
    # Shuffle for better parallel distribution
    items = list(all_strategies.items())
    random.shuffle(items)
    
    for strategy_name, config in items:
        if strategy_name in tested:
            continue
        
        if claim_strategy(strategy_name, worker_id):
            return strategy_name, config
    
    return None


def main():
    parser = argparse.ArgumentParser(description='Parallel Tiered Backtest Worker')
    parser.add_argument('--worker-id', type=str, default='worker_1', help='Unique worker ID')
    parser.add_argument('--max-strategies', type=int, default=0, help='Max strategies to test (0=unlimited)')
    args = parser.parse_args()
    
    worker_id = args.worker_id
    
    print("="*70)
    print(f"PARALLEL TIERED BACKTEST - {worker_id}")
    print("="*70)
    
    ensure_dirs()
    
    # Discover all strategies
    print("\nDiscovering strategies...")
    all_strategies = discover_all_strategies()
    print(f"Total found: {len(all_strategies)}")
    
    # Get already tested
    tested = get_already_tested_strategies()
    print(f"Already tested: {len(tested)}")
    print(f"Remaining: {len(all_strategies) - len(tested)}")
    
    # Initialize backtester
    backtester = ParallelBacktester(worker_id=worker_id)
    
    tested_count = 0
    passed_count = 0
    
    while True:
        # Check if we've reached max
        if args.max_strategies > 0 and tested_count >= args.max_strategies:
            print(f"\n[{worker_id}] Reached max strategies ({args.max_strategies})")
            break
        
        # Get next untested strategy
        next_strategy = get_next_untested_strategy(all_strategies, tested, worker_id)
        
        if next_strategy is None:
            print(f"\n[{worker_id}] No more untested strategies available")
            break
        
        strategy_name, config = next_strategy
        
        try:
            # Test the strategy
            result = backtester.test_strategy(strategy_name, config)
            
            # Save result
            backtester.save_result(strategy_name, result)
            backtester.update_dashboard(strategy_name, result)
            
            # Update stats
            tested_count += 1
            if result['tier_1'].get('passed'):
                passed_count += 1
            
            # Print progress
            tier_1 = result['tier_1']
            status = "PASS" if tier_1.get('passed') else "FAIL"
            best = tier_1.get('best_result', {})
            if best:
                print(f"[{worker_id}] {status}: {strategy_name} | "
                      f"Sharpe: {best.get('sharpe_ratio', 0):.2f} | "
                      f"Pair: {best.get('pair', 'N/A')}")
            else:
                print(f"[{worker_id}] {status}: {strategy_name} | No valid signals")
            
            # Mark as tested
            tested.add(strategy_name)
            
        except Exception as e:
            print(f"[{worker_id}] ERROR testing {strategy_name}: {e}")
        finally:
            # Always release claim
            release_claim(strategy_name, worker_id)
        
        # Small delay to prevent hammering
        time.sleep(0.1)
    
    print("\n" + "="*70)
    print(f"[{worker_id}] COMPLETE")
    print(f"Tested: {tested_count} | Passed Tier 1: {passed_count}")
    print("="*70)


if __name__ == "__main__":
    main()
