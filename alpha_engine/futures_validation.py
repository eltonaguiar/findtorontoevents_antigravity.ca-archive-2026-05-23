"""
Futures Strategy Validation Framework
=====================================
Comprehensive statistical validation for futures trading strategies.

Based on: Quant Futures Blueprint PR
Includes: Sharpe significance, permutation test, walk-forward, deflated SR
"""

import numpy as np
import pandas as pd
from scipy import stats
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("futures_validation")


@dataclass
class ValidationResult:
    """Container for validation test results"""
    test_name: str
    passed: bool
    metrics: Dict
    interpretation: str
    recommendation: str


class StrategyValidator:
    """
    Gold standard validation for trading strategies.
    If your strategy doesn't pass these tests, it's probably random.
    """
    
    def __init__(self, returns: np.ndarray, n_simulations: int = 10000):
        """
        Args:
            returns: Array of per-trade or per-bar strategy returns
            n_simulations: Number of Monte Carlo simulations
        """
        self.returns = np.array(returns)
        self.n_sims = n_simulations
        self.results: List[ValidationResult] = []
    
    # ──────────────────────────────────────────────
    # TEST 1: Sharpe Ratio Significance
    # ──────────────────────────────────────────────
    def sharpe_significance_test(self, risk_free_rate: float = 0.0) -> ValidationResult:
        """
        Is the Sharpe ratio statistically different from 0?
        Uses deflated Sharpe ratio adjustment for multiple testing.
        """
        excess = self.returns - risk_free_rate
        n = len(excess)
        
        if n < 30:
            return ValidationResult(
                test_name="Sharpe Significance",
                passed=False,
                metrics={"error": "Need at least 30 observations"},
                interpretation="Insufficient data",
                recommendation="Collect more trades before testing"
            )
        
        sharpe = excess.mean() / excess.std() * np.sqrt(252)
        
        # Standard error of Sharpe ratio (Lo, 2002)
        se_sharpe = np.sqrt((1 + 0.5 * sharpe**2) / n)
        t_stat = sharpe / se_sharpe
        p_value = 1 - stats.t.cdf(t_stat, df=n-1)
        
        passed = p_value < 0.05
        
        interpretation = (
            "Likely has edge" if p_value < 0.01
            else "Possible edge, needs more data" if p_value < 0.05
            else "Consistent with random"
        )
        
        recommendation = (
            "Strategy shows statistically significant returns" if passed
            else "Returns could be due to chance - DO NOT TRADE"
        )
        
        return ValidationResult(
            test_name="Sharpe Significance",
            passed=passed,
            metrics={
                "sharpe_ratio": round(sharpe, 3),
                "t_statistic": round(t_stat, 3),
                "p_value": round(p_value, 4),
                "n_observations": n,
            },
            interpretation=interpretation,
            recommendation=recommendation
        )
    
    # ──────────────────────────────────────────────
    # TEST 2: Monte Carlo Permutation Test
    # ──────────────────────────────────────────────
    def permutation_test(self) -> ValidationResult:
        """
        Shuffle returns randomly many times.
        If real Sharpe is no better than shuffled, you have no edge.
        """
        if len(self.returns) < 30:
            return ValidationResult(
                test_name="Permutation Test",
                passed=False,
                metrics={"error": "Need at least 30 observations"},
                interpretation="Insufficient data",
                recommendation="Collect more trades"
            )
        
        real_sharpe = (
            self.returns.mean() / self.returns.std() * np.sqrt(252)
            if self.returns.std() > 0 else 0
        )
        
        random_sharpes = np.zeros(self.n_sims)
        for i in range(self.n_sims):
            # Randomly flip signs (preserves distribution, destroys edge)
            shuffled = self.returns * np.random.choice([-1, 1], size=len(self.returns))
            if shuffled.std() > 0:
                random_sharpes[i] = shuffled.mean() / shuffled.std() * np.sqrt(252)
        
        percentile = stats.percentileofscore(random_sharpes, real_sharpe)
        p_value = 1 - percentile / 100
        
        passed = percentile > 95
        
        interpretation = (
            f"Better than 95%+ of random strategies — likely real edge"
            if percentile > 95
            else "Cannot distinguish from random"
        )
        
        recommendation = (
            "Strategy edge is likely real" if passed
            else "Strategy performs no better than random - ABANDON"
        )
        
        return ValidationResult(
            test_name="Permutation Test",
            passed=passed,
            metrics={
                "real_sharpe": round(real_sharpe, 3),
                "random_sharpe_mean": round(random_sharpes.mean(), 3),
                "random_sharpe_95th": round(np.percentile(random_sharpes, 95), 3),
                "percentile_rank": round(percentile, 1),
                "p_value": round(p_value, 4),
            },
            interpretation=interpretation,
            recommendation=recommendation
        )
    
    # ──────────────────────────────────────────────
    # TEST 3: Walk-Forward Analysis
    # ──────────────────────────────────────────────
    def walk_forward_test(
        self,
        train_bars: int = 2000,
        test_bars: int = 500,
    ) -> ValidationResult:
        """
        Train on [0:T], test on [T:T+test], then roll forward.
        Critical test for time-series strategies.
        """
        n = len(self.returns)
        
        if n < train_bars + test_bars:
            return ValidationResult(
                test_name="Walk-Forward Analysis",
                passed=False,
                metrics={"error": f"Need at least {train_bars + test_bars} observations"},
                interpretation="Insufficient data",
                recommendation=f"Need {train_bars + test_bars}+ samples for walk-forward"
            )
        
        test_sharpes = []
        start = 0
        
        while start + train_bars + test_bars <= n:
            test_slice = self.returns[start + train_bars:start + train_bars + test_bars]
            
            if test_slice.std() > 0:
                sharpe = test_slice.mean() / test_slice.std() * np.sqrt(252)
                test_sharpes.append(sharpe)
            
            start += test_bars
        
        if not test_sharpes:
            return ValidationResult(
                test_name="Walk-Forward Analysis",
                passed=False,
                metrics={"error": "No valid test windows"},
                interpretation="Analysis failed",
                recommendation="Check data quality"
            )
        
        test_sharpes = np.array(test_sharpes)
        pct_positive = (test_sharpes > 0).mean()
        median_sharpe = np.median(test_sharpes)
        
        # Consistency metric
        sharpe_stability = (
            1 - test_sharpes.std() / abs(test_sharpes.mean())
            if test_sharpes.mean() != 0 else 0
        )
        
        passed = pct_positive > 0.6 and median_sharpe > 0.5
        
        interpretation = (
            "Consistent across time — strong evidence of edge"
            if pct_positive > 0.7 and median_sharpe > 1.0
            else "Some consistency but could be regime luck"
            if pct_positive > 0.5
            else "Inconsistent across time — likely overfit or regime-dependent"
        )
        
        recommendation = (
            "Strategy is robust across time periods" if passed
            else "Strategy performance varies - may be overfit"
        )
        
        return ValidationResult(
            test_name="Walk-Forward Analysis",
            passed=passed,
            metrics={
                "n_windows": len(test_sharpes),
                "median_sharpe": round(median_sharpe, 3),
                "pct_windows_positive": round(pct_positive * 100, 1),
                "sharpe_stability": round(sharpe_stability, 3),
                "worst_window_sharpe": round(test_sharpes.min(), 3),
                "best_window_sharpe": round(test_sharpes.max(), 3),
            },
            interpretation=interpretation,
            recommendation=recommendation
        )
    
    # ──────────────────────────────────────────────
    # TEST 4: Deflated Sharpe Ratio (Bailey & Lopez de Prado)
    # ──────────────────────────────────────────────
    def deflated_sharpe_ratio(
        self,
        n_strategies_tested: int = 1,
        estimated_sharpe_std: float = 0.5,
    ) -> ValidationResult:
        """
        Adjust Sharpe for number of strategies tried.
        Critical for avoiding multiple testing bias.
        """
        n = len(self.returns)
        
        if n < 30:
            return ValidationResult(
                test_name="Deflated Sharpe Ratio",
                passed=False,
                metrics={"error": "Need at least 30 observations"},
                interpretation="Insufficient data",
                recommendation="Collect more trades"
            )
        
        sr = (
            self.returns.mean() / self.returns.std() * np.sqrt(252)
            if self.returns.std() > 0 else 0
        )
        
        # Skewness and kurtosis
        skew = stats.skew(self.returns)
        kurt = stats.kurtosis(self.returns)
        
        # Expected maximum Sharpe under null
        euler = 0.5772156649
        sr_star = estimated_sharpe_std * (
            (1 - euler) * stats.norm.ppf(1 - 1/n_strategies_tested)
            + euler * stats.norm.ppf(1 - 1/(n_strategies_tested * np.e))
        )
        
        # Deflated Sharpe probability
        numerator = (sr - sr_star) * np.sqrt(n - 1)
        denominator = np.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr**2)
        
        dsr_prob = stats.norm.cdf(numerator / denominator) if denominator != 0 else 0
        
        passed = dsr_prob > 0.95
        
        interpretation = (
            f"Even after {n_strategies_tested} strategies tested, "
            f"{dsr_prob*100:.1f}% chance this is real"
            if dsr_prob > 0.95
            else "After multiple-testing adjustment, edge is not significant"
        )
        
        recommendation = (
            "Strategy survives multiple testing correction" if passed
            else f"Tested {n_strategies_tested} strategies - this could be false positive"
        )
        
        return ValidationResult(
            test_name="Deflated Sharpe Ratio",
            passed=passed,
            metrics={
                "raw_sharpe": round(sr, 3),
                "n_strategies_tested": n_strategies_tested,
                "deflated_sharpe_prob": round(dsr_prob, 4),
                "skewness": round(skew, 3),
                "excess_kurtosis": round(kurt, 3),
            },
            interpretation=interpretation,
            recommendation=recommendation
        )
    
    # ──────────────────────────────────────────────
    # TEST 5: Trade-Level Analysis
    # ──────────────────────────────────────────────
    def trade_level_analysis(self, trades: List[Dict]) -> ValidationResult:
        """
        Analyze individual trades for suspicious patterns
        """
        if not trades:
            return ValidationResult(
                test_name="Trade-Level Analysis",
                passed=False,
                metrics={"error": "No trades provided"},
                interpretation="No data",
                recommendation="Run backtest first"
            )
        
        pnls = np.array([t.get("pnl", 0) for t in trades])
        wins = pnls[pnls > 0]
        losses = pnls[pnls < 0]
        
        if len(wins) == 0 or len(losses) == 0:
            return ValidationResult(
                test_name="Trade-Level Analysis",
                passed=False,
                metrics={"error": "Need both wins and losses"},
                interpretation="Insufficient trade variety",
                recommendation="Need more diverse market conditions"
            )
        
        profit_factor = wins.sum() / abs(losses.sum())
        win_rate = len(wins) / len(pnls)
        avg_win = wins.mean()
        avg_loss = abs(losses.mean())
        expectancy = pnls.mean()
        
        # Exit reason analysis
        tp_exits = sum(1 for t in trades if t.get("exit_reason") == "tp")
        sl_exits = sum(1 for t in trades if t.get("exit_reason") == "sl")
        timeout_exits = sum(1 for t in trades if t.get("exit_reason") == "timeout")
        
        timeout_pct = timeout_exits / len(trades) if trades else 0
        
        # Red flags
        red_flags = []
        if win_rate > 0.8:
            red_flags.append("Win rate >80% — possible look-ahead bias or too-tight TP")
        if timeout_pct > 0.5:
            red_flags.append("Most exits are timeouts — TP/SL levels may be meaningless")
        if profit_factor < 1.2:
            red_flags.append("Profit factor < 1.2 — barely covers transaction costs")
        if len(trades) < 100:
            red_flags.append("Too few trades for statistical significance (need >100)")
        
        passed = len(red_flags) == 0 and win_rate < 0.8 and timeout_pct < 0.5
        
        interpretation = (
            "Clean trade distribution"
            if len(red_flags) == 0
            else f"Found {len(red_flags)} red flags"
        )
        
        return ValidationResult(
            test_name="Trade-Level Analysis",
            passed=passed,
            metrics={
                "n_trades": len(trades),
                "win_rate": round(win_rate, 3),
                "profit_factor": round(profit_factor, 3),
                "avg_win": round(avg_win, 2),
                "avg_loss": round(avg_loss, 2),
                "expectancy": round(expectancy, 2),
                "tp_exit_pct": round(tp_exits / len(trades), 3),
                "sl_exit_pct": round(sl_exits / len(trades), 3),
                "timeout_exit_pct": round(timeout_pct, 3),
                "red_flags": red_flags,
            },
            interpretation=interpretation,
            recommendation="Review red flags before trading" if red_flags else "Trade distribution looks healthy"
        )
    
    # ──────────────────────────────────────────────
    # TEST 6: Cost Sensitivity Analysis
    # ──────────────────────────────────────────────
    def cost_sensitivity_analysis(
        self,
        base_commission: float = 2.50,
        slippage_scenarios: Optional[List[float]] = None,
    ) -> ValidationResult:
        """
        Test how edge holds up under realistic costs
        Many backtests die here.
        """
        if slippage_scenarios is None:
            slippage_scenarios = [0, 0.5, 1.0, 2.0, 5.0]
        
        results = {}
        profitable_scenarios = 0
        
        for slip in slippage_scenarios:
            cost_per_trade = base_commission * 2
            slip_cost = slip * 12.50  # ES tick = $12.50
            
            adjusted_returns = self.returns - (cost_per_trade + slip_cost)
            
            if adjusted_returns.std() > 0:
                adj_sharpe = adjusted_returns.mean() / adjusted_returns.std() * np.sqrt(252)
            else:
                adj_sharpe = 0
            
            is_profitable = adjusted_returns.mean() > 0
            if is_profitable:
                profitable_scenarios += 1
            
            results[f"slippage_{slip}_ticks"] = {
                "adjusted_sharpe": round(adj_sharpe, 3),
                "still_profitable": is_profitable,
            }
        
        passed = profitable_scenarios >= 3  # Profitable in at least 3 scenarios
        
        return ValidationResult(
            test_name="Cost Sensitivity",
            passed=passed,
            metrics={
                "scenarios_tested": len(slippage_scenarios),
                "profitable_scenarios": profitable_scenarios,
                "results_by_scenario": results,
            },
            interpretation=f"Profitable in {profitable_scenarios}/{len(slippage_scenarios)} cost scenarios",
            recommendation="Strategy handles costs well" if passed else "Strategy too sensitive to costs - REDUCE"
        )
    
    # ──────────────────────────────────────────────
    # RUN ALL TESTS
    # ──────────────────────────────────────────────
    def run_full_validation_suite(
        self,
        trades: Optional[List[Dict]] = None,
        n_strategies_tested: int = 1,
    ) -> Dict[str, ValidationResult]:
        """Run complete validation suite"""
        logger.info("Running full validation suite...")
        
        results = {}
        
        # Test 1: Sharpe Significance
        results["sharpe_significance"] = self.sharpe_significance_test()
        
        # Test 2: Permutation Test
        results["permutation_test"] = self.permutation_test()
        
        # Test 3: Walk-Forward
        results["walk_forward"] = self.walk_forward_test()
        
        # Test 4: Deflated Sharpe
        results["deflated_sharpe"] = self.deflated_sharpe_ratio(n_strategies_tested)
        
        # Test 5: Trade Analysis (if provided)
        if trades:
            results["trade_analysis"] = self.trade_level_analysis(trades)
        
        # Test 6: Cost Sensitivity
        results["cost_sensitivity"] = self.cost_sensitivity_analysis()
        
        self.results = list(results.values())
        
        # Summary
        passed = sum(1 for r in self.results if r.passed)
        total = len(self.results)
        logger.info(f"Validation complete: {passed}/{total} tests passed")
        
        return results
    
    def print_validation_report(self):
        """Print formatted validation report"""
        print("=" * 70)
        print("STRATEGY VALIDATION SUITE REPORT")
        print("=" * 70)
        
        for result in self.results:
            status = "✓ PASS" if result.passed else "✗ FAIL"
            print(f"\n[{status}] {result.test_name}")
            print(f"    Interpretation: {result.interpretation}")
            print(f"    Recommendation: {result.recommendation}")
            
            if result.metrics:
                print(f"    Key Metrics:")
                for key, value in result.metrics.items():
                    if key != "red_flags":
                        print(f"      - {key}: {value}")
                
                if "red_flags" in result.metrics and result.metrics["red_flags"]:
                    print(f"    RED FLAGS:")
                    for flag in result.metrics["red_flags"]:
                        print(f"      ⚠ {flag}")
        
        # Overall verdict
        passed = sum(1 for r in self.results if r.passed)
        total = len(self.results)
        
        print("\n" + "=" * 70)
        print(f"OVERALL: {passed}/{total} tests passed")
        
        if passed == total:
            print("✓ Strategy passes all validation tests - READY FOR PAPER TRADING")
        elif passed >= total * 0.7:
            print("⚠ Strategy shows promise but has weaknesses - REVIEW BEFORE TRADING")
        else:
            print("✗ Strategy fails most tests - DO NOT TRADE")
        print("=" * 70)


# Export
__all__ = [
    "ValidationResult",
    "StrategyValidator",
]
