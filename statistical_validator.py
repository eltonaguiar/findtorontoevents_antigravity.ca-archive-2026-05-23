#!/usr/bin/env python3
"""
STATISTICAL RIGOR VALIDATION SYSTEM
Proves strategies work vs. got lucky through:
- Thousands of signals (not 64)
- Statistical significance testing (p-values)
- Bootstrap analysis
- Regime splitting
- Monte Carlo simulation
- Sharpe ratio confidence intervals
"""

import os
import sys
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd
from scipy import stats
from dataclasses import dataclass

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('statistical_validation.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class ValidationConfig:
    """Statistical validation configuration"""
    MIN_SIGNALS: int = 1000  # Minimum for statistical significance
    MIN_OBSERVATIONS: int = 100  # Per regime
    SIGNIFICANCE_LEVEL: float = 0.05  # p-value threshold
    BOOTSTRAP_ITERATIONS: int = 10000
    MONTE_CARLO_SIMULATIONS: int = 10000
    SHARPE_CONFIDENCE: float = 0.95

class StatisticalValidator:
    """
    Validates trading strategies with statistical rigor
    """
    
    def __init__(self, config: ValidationConfig = None):
        self.config = config or ValidationConfig()
        self.results = {}
    
    def bootstrap_sharpe(self, returns: np.ndarray) -> Dict:
        """
        Bootstrap analysis of Sharpe ratio
        Returns confidence intervals
        """
        n = len(returns)
        sharpe_ratios = []
        
        for _ in range(self.config.BOOTSTRAP_ITERATIONS):
            # Resample with replacement
            sample = np.random.choice(returns, size=n, replace=True)
            
            # Calculate Sharpe
            if np.std(sample) > 0:
                sharpe = np.mean(sample) / np.std(sample) * np.sqrt(252)
                sharpe_ratios.append(sharpe)
        
        sharpe_ratios = np.array(sharpe_ratios)
        
        return {
            'mean': np.mean(sharpe_ratios),
            'median': np.median(sharpe_ratios),
            'std': np.std(sharpe_ratios),
            'ci_lower': np.percentile(sharpe_ratios, 2.5),
            'ci_upper': np.percentile(sharpe_ratios, 97.5),
            'ci_95': (np.percentile(sharpe_ratios, 2.5), np.percentile(sharpe_ratios, 97.5)),
            'prob_positive': np.mean(sharpe_ratios > 0),
            'prob_above_one': np.mean(sharpe_ratios > 1.0),
            'is_significant': np.percentile(sharpe_ratios, 2.5) > 0
        }
    
    def monte_carlo_profitability(self, win_rate: float, avg_win: float, avg_loss: float, 
                                   n_trades: int) -> Dict:
        """
        Monte Carlo simulation to test profitability
        """
        final_pnls = []
        max_drawdowns = []
        
        for _ in range(self.config.MONTE_CARLO_SIMULATIONS):
            pnl = 0
            max_pnl = 0
            max_dd = 0
            
            for _ in range(n_trades):
                # Simulate trade
                if np.random.random() < win_rate:
                    pnl += avg_win
                else:
                    pnl += avg_loss
                
                max_pnl = max(max_pnl, pnl)
                max_dd = max(max_dd, max_pnl - pnl)
            
            final_pnls.append(pnl)
            max_drawdowns.append(max_dd)
        
        final_pnls = np.array(final_pnls)
        
        return {
            'prob_profit': np.mean(final_pnls > 0),
            'prob_double': np.mean(final_pnls > 2),
            'prob_triple': np.mean(final_pnls > 3),
            'mean_pnl': np.mean(final_pnls),
            'median_pnl': np.median(final_pnls),
            'worst_case': np.percentile(final_pnls, 1),
            'best_case': np.percentile(final_pnls, 99),
            'max_dd_mean': np.mean(max_drawdowns),
            'max_dd_worst': np.percentile(max_drawdowns, 95),
            'is_reliable': np.mean(final_pnls > 0) > 0.95
        }
    
    def t_test_returns(self, strategy_returns: np.ndarray, benchmark_returns: np.ndarray = None) -> Dict:
        """
        T-test for statistical significance of returns
        """
        # Test if mean return > 0
        t_stat, p_value = stats.ttest_1samp(strategy_returns, 0)
        
        # One-sided test
        p_value_one_sided = p_value / 2 if t_stat > 0 else 1 - p_value / 2
        
        result = {
            't_statistic': t_stat,
            'p_value': p_value_one_sided,
            'is_significant': p_value_one_sided < self.config.SIGNIFICANCE_LEVEL,
            'mean_return': np.mean(strategy_returns),
            'std_return': np.std(strategy_returns),
            'confidence_interval': stats.t.interval(
                0.95, len(strategy_returns) - 1,
                loc=np.mean(strategy_returns),
                scale=stats.sem(strategy_returns)
            )
        }
        
        # Compare to benchmark if provided
        if benchmark_returns is not None:
            t_stat_bm, p_value_bm = stats.ttest_ind(
                strategy_returns, benchmark_returns, equal_var=False
            )
            result['vs_benchmark_t'] = t_stat_bm
            result['vs_benchmark_p'] = p_value_bm / 2 if t_stat_bm > 0 else 1 - p_value_bm / 2
            result['beats_benchmark'] = p_value_bm / 2 < self.config.SIGNIFICANCE_LEVEL and t_stat_bm > 0
        
        return result
    
    def regime_analysis(self, returns: np.ndarray, market_returns: np.ndarray, 
                       volatility: np.ndarray) -> Dict:
        """
        Split analysis by market regime
        """
        # Define regimes
        high_vol = volatility > np.percentile(volatility, 75)
        low_vol = volatility < np.percentile(volatility, 25)
        bull = market_returns > np.percentile(market_returns, 75)
        bear = market_returns < np.percentile(market_returns, 25)
        
        regimes = {
            'high_volatility': returns[high_vol],
            'low_volatility': returns[low_vol],
            'bull_market': returns[bull],
            'bear_market': returns[bear],
            'all': returns
        }
        
        results = {}
        for regime_name, regime_returns in regimes.items():
            if len(regime_returns) >= self.config.MIN_OBSERVATIONS:
                results[regime_name] = {
                    'n_observations': len(regime_returns),
                    'mean_return': np.mean(regime_returns),
                    'sharpe': np.mean(regime_returns) / np.std(regime_returns) * np.sqrt(252) if np.std(regime_returns) > 0 else 0,
                    'win_rate': np.mean(regime_returns > 0),
                    't_test': self.t_test_returns(regime_returns)
                }
            else:
                results[regime_name] = {
                    'n_observations': len(regime_returns),
                    'error': 'Insufficient observations for statistical significance'
                }
        
        return results
    
    def calculate_information_ratio(self, strategy_returns: np.ndarray, 
                                    benchmark_returns: np.ndarray) -> float:
        """
        Information ratio = excess return / tracking error
        """
        excess_returns = strategy_returns - benchmark_returns
        tracking_error = np.std(excess_returns)
        
        if tracking_error == 0:
            return 0
        
        return np.mean(excess_returns) / tracking_error * np.sqrt(252)
    
    def validate_strategy(self, strategy_name: str, returns: np.ndarray,
                         market_returns: np.ndarray = None,
                         volatility: np.ndarray = None) -> Dict:
        """
        Full statistical validation of a strategy
        """
        logger.info(f"\n{'='*70}")
        logger.info(f"STATISTICAL VALIDATION: {strategy_name}")
        logger.info(f"{'='*70}")
        
        # Check sample size
        n = len(returns)
        logger.info(f"Sample size: {n}")
        
        if n < self.config.MIN_SIGNALS:
            logger.warning(f"⚠️  INSUFFICIENT SAMPLE SIZE: {n} < {self.config.MIN_SIGNALS}")
            return {
                'strategy': strategy_name,
                'error': f'Insufficient sample size: {n} observations (need {self.config.MIN_SIGNALS})',
                'is_valid': False
            }
        
        results = {
            'strategy': strategy_name,
            'n_observations': n,
            'basic_stats': {
                'mean_return': np.mean(returns),
                'std_return': np.std(returns),
                'sharpe_ratio': np.mean(returns) / np.std(returns) * np.sqrt(252) if np.std(returns) > 0 else 0,
                'win_rate': np.mean(returns > 0),
                'profit_factor': abs(np.sum(returns[returns > 0]) / np.sum(returns[returns < 0])) if np.sum(returns[returns < 0]) != 0 else float('inf'),
                'max_drawdown': self.calculate_max_drawdown(returns),
                'skewness': stats.skew(returns),
                'kurtosis': stats.kurtosis(returns)
            }
        }
        
        # Bootstrap Sharpe
        logger.info("Running bootstrap analysis...")
        results['bootstrap'] = self.bootstrap_sharpe(returns)
        logger.info(f"Sharpe 95% CI: [{results['bootstrap']['ci_lower']:.2f}, {results['bootstrap']['ci_upper']:.2f}]")
        
        # T-test
        logger.info("Running t-test...")
        results['t_test'] = self.t_test_returns(returns, market_returns)
        logger.info(f"T-statistic: {results['t_test']['t_statistic']:.3f}, P-value: {results['t_test']['p_value']:.6f}")
        logger.info(f"Significant at 5% level: {results['t_test']['is_significant']}")
        
        # Monte Carlo
        logger.info("Running Monte Carlo simulation...")
        win_rate = results['basic_stats']['win_rate']
        avg_win = np.mean(returns[returns > 0]) if np.any(returns > 0) else 0
        avg_loss = np.mean(returns[returns < 0]) if np.any(returns < 0) else 0
        
        results['monte_carlo'] = self.monte_carlo_profitability(
            win_rate, avg_win, avg_loss, n
        )
        logger.info(f"Probability of profit: {results['monte_carlo']['prob_profit']:.1%}")
        logger.info(f"Reliable strategy: {results['monte_carlo']['is_reliable']}")
        
        # Regime analysis
        if volatility is not None and market_returns is not None:
            logger.info("Running regime analysis...")
            results['regime_analysis'] = self.regime_analysis(returns, market_returns, volatility)
        
        # Information ratio
        if market_returns is not None:
            results['information_ratio'] = self.calculate_information_ratio(returns, market_returns)
        
        # Overall verdict
        results['verdict'] = self.generate_verdict(results)
        logger.info(f"\nVERDICT: {results['verdict']['status']}")
        logger.info(f"Reason: {results['verdict']['reason']}")
        
        return results
    
    def calculate_max_drawdown(self, returns: np.ndarray) -> float:
        """Calculate maximum drawdown"""
        cumulative = np.cumprod(1 + returns)
        running_max = np.maximum.accumulate(cumulative)
        drawdown = (cumulative - running_max) / running_max
        return np.min(drawdown)
    
    def generate_verdict(self, results: Dict) -> Dict:
        """
        Generate overall verdict based on statistical tests
        """
        verdict = {'status': 'REJECT', 'reason': ''}
        
        # Check 1: T-test significance
        if not results['t_test']['is_significant']:
            verdict['reason'] = f"T-test failed (p={results['t_test']['p_value']:.4f} > 0.05)"
            return verdict
        
        # Check 2: Bootstrap Sharpe CI
        if results['bootstrap']['ci_lower'] <= 0:
            verdict['reason'] = f"Sharpe ratio not significantly positive (CI includes 0)"
            return verdict
        
        # Check 3: Monte Carlo reliability
        if not results['monte_carlo']['is_reliable']:
            verdict['reason'] = f"Monte Carlo shows only {results['monte_carlo']['prob_profit']:.1%} probability of profit"
            return verdict
        
        # Check 4: Sharpe ratio threshold
        if results['basic_stats']['sharpe_ratio'] < 0.5:
            verdict['reason'] = f"Sharpe ratio {results['basic_stats']['sharpe_ratio']:.2f} < 0.5 threshold"
            return verdict
        
        # All checks passed
        verdict['status'] = 'ACCEPT'
        verdict['reason'] = f"All statistical tests passed. Sharpe: {results['basic_stats']['sharpe_ratio']:.2f}, P-value: {results['t_test']['p_value']:.4f}"
        
        return verdict
    
    def compare_strategies(self, strategies_data: Dict[str, np.ndarray]) -> pd.DataFrame:
        """
        Compare multiple strategies statistically
        """
        comparison = []
        
        for name, returns in strategies_data.items():
            if len(returns) >= self.config.MIN_SIGNALS:
                validation = self.validate_strategy(name, returns)
                
                comparison.append({
                    'Strategy': name,
                    'N_Signals': len(returns),
                    'Sharpe': validation['basic_stats']['sharpe_ratio'],
                    'Sharpe_CI_Lower': validation['bootstrap']['ci_lower'],
                    'Sharpe_CI_Upper': validation['bootstrap']['ci_upper'],
                    'Win_Rate': validation['basic_stats']['win_rate'],
                    'P_Value': validation['t_test']['p_value'],
                    'Significant': validation['t_test']['is_significant'],
                    'MC_Prob_Profit': validation['monte_carlo']['prob_profit'],
                    'Verdict': validation['verdict']['status']
                })
        
        return pd.DataFrame(comparison)

def main():
    """Example usage with synthetic data"""
    validator = StatisticalValidator()
    
    # Example: Generate synthetic strategy returns
    np.random.seed(42)
    
    # Good strategy (positive edge)
    good_strategy = np.random.normal(0.001, 0.02, 1500)  # 0.1% daily return, 2% vol
    
    # Bad strategy (no edge)
    bad_strategy = np.random.normal(0, 0.02, 1500)
    
    # Market returns for comparison
    market_returns = np.random.normal(0.0005, 0.015, 1500)
    volatility = np.abs(np.random.normal(0.015, 0.005, 1500))
    
    # Validate good strategy
    results_good = validator.validate_strategy(
        "Mean_Reversion_Optimized", good_strategy, market_returns, volatility
    )
    
    # Validate bad strategy
    results_bad = validator.validate_strategy(
        "Random_Strategy", bad_strategy, market_returns, volatility
    )
    
    # Compare
    comparison = validator.compare_strategies({
        'Mean_Reversion': good_strategy,
        'Random': bad_strategy
    })
    
    print("\n" + "="*70)
    print("STRATEGY COMPARISON")
    print("="*70)
    print(comparison.to_string(index=False))
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
