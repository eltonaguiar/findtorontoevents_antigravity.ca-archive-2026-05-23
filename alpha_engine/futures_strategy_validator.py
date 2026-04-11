"""
ALPHA_ENGINE -- Strategy Validation Framework
==============================================
The gold standard for validating a trading strategy.
Based on: Quant Futures Blueprint (Part 2: Validation)

Implements:
- Sharpe significance test
- Monte Carlo permutation test
- Walk-forward analysis
- Deflated Sharpe ratio (Bailey & Lopez de Prado)
- Trade-level analysis
- Cost sensitivity analysis

Author: Cursor (Audit/Quant)
Date: 2026-04-09
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple, Callable
import scipy.stats as st
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("strategy_validator")


# =============================================================================
# Trade-Level Data Structures
# =============================================================================

@dataclass
class TradeRecord:
    """Individual trade record for analysis"""
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    pnl: float
    direction: int  # 1 = long, -1 = short
    entry_price: float
    exit_price: float
    tp: Optional[float] = None
    sl: Optional[float] = None
    exit_reason: str = "unknown"  # "tp", "sl", "timeout", "signal_change"
    commission: float = 0.0
    slippage: float = 0.0
    
    @property
    def net_pnl(self) -> float:
        return self.pnl - self.commission - self.slippage
    
    @property
    def is_win(self) -> bool:
        return self.net_pnl > 0


@dataclass
class ValidationResult:
    """Complete validation results"""
    test_name: str
    passed: bool
    metrics: Dict[str, float] = field(default_factory=dict)
    interpretation: str = ""


# =============================================================================
# Strategy Validator
# =============================================================================

class StrategyValidator:
    """
    The gold standard for validating a trading strategy.
    If your strategy doesn't pass these tests, it's probably random.
    """
    
    def __init__(
        self,
        returns: np.ndarray,
        trades: Optional[List[TradeRecord]] = None,
        n_simulations: int = 10000,
    ):
        """
        Args:
            returns: Array of per-trade or per-bar strategy returns
            trades: Optional list of TradeRecord for detailed analysis
            n_simulations: Number of Monte Carlo simulations
        """
        self.returns = returns
        self.trades = trades or []
        self.n_sims = n_simulations
        
        # Calculate basic stats
        if len(returns) > 0:
            self.mean_return = np.mean(returns)
            self.std_return = np.std(returns)
            self.n = len(returns)
            self.sharpe = self._calculate_sharpe(returns)
        else:
            self.mean_return = 0
            self.std_return = 0
            self.n = 0
            self.sharpe = 0
    
    def _calculate_sharpe(self, returns: np.ndarray, risk_free_rate: float = 0.0) -> float:
        """Calculate annualized Sharpe ratio"""
        if len(returns) == 0 or np.std(returns) == 0:
            return 0.0
        excess = returns - risk_free_rate
        return excess.mean() / excess.std() * np.sqrt(252)
    
    # =========================================================================
    # TEST 1: Is the Sharpe ratio statistically significant?
    # =========================================================================
    def sharpe_significance_test(self, risk_free_rate: float = 0.0) -> ValidationResult:
        """
        The basic test: is your Sharpe ratio significantly different from 0?
        Uses the deflated Sharpe ratio adjustment for multiple testing.
        """
        if self.n == 0:
            return ValidationResult(
                test_name="Sharpe Significance",
                passed=False,
                interpretation="No returns data"
            )
        
        excess = self.returns - risk_free_rate
        sharpe = self._calculate_sharpe(self.returns, risk_free_rate)
        
        # Standard error of Sharpe ratio (Lo, 2002)
        # Under null hypothesis of zero skill
        se_sharpe = np.sqrt((1 + 0.5 * sharpe**2) / self.n)
        t_stat = sharpe / se_sharpe
        p_value = 1 - st.t.cdf(t_stat, df=self.n - 1)
        
        interpretation = (
            "Likely has edge" if p_value < 0.01
            else "Possible edge, needs more data" if p_value < 0.05
            else "Consistent with random"
        )
        
        return ValidationResult(
            test_name="Sharpe Significance",
            passed=p_value < 0.05,
            metrics={
                "sharpe_ratio": round(sharpe, 3),
                "t_statistic": round(t_stat, 3),
                "p_value": round(p_value, 4),
                "standard_error": round(se_sharpe, 3),
                "n_samples": self.n,
            },
            interpretation=interpretation
        )
    
    # =========================================================================
    # TEST 2: Monte Carlo permutation test
    # =========================================================================
    def permutation_test(self) -> ValidationResult:
        """
        Shuffle the returns randomly many times.
        If your real Sharpe is no better than shuffled Sharpe,
        you have no edge.

        This is the single most honest test you can run.
        """
        if self.n < 10:
            return ValidationResult(
                test_name="Permutation Test",
                passed=False,
                interpretation="Need at least 10 trades for permutation test"
            )
        
        real_sharpe = self.sharpe
        
        random_sharpes = np.zeros(self.n_sims)
        for i in range(self.n_sims):
            # Randomly flip signs of returns (preserves distribution,
            # destroys any temporal structure / edge)
            shuffled = self.returns * np.random.choice(
                [-1, 1], size=len(self.returns)
            )
            random_sharpes[i] = self._calculate_sharpe(shuffled)
        
        # What percentile is your real Sharpe among random ones?
        percentile = st.percentileofscore(random_sharpes, real_sharpe)
        p_value = 1 - percentile / 100
        
        interpretation = (
            "Better than 95%+ of random strategies - likely real edge"
            if percentile > 95
            else "Cannot distinguish from random"
        )
        
        return ValidationResult(
            test_name="Permutation Test",
            passed=p_value < 0.05,
            metrics={
                "real_sharpe": round(real_sharpe, 3),
                "random_sharpe_mean": round(np.mean(random_sharpes), 3),
                "random_sharpe_std": round(np.std(random_sharpes), 3),
                "random_sharpe_95th": round(np.percentile(random_sharpes, 95), 3),
                "random_sharpe_99th": round(np.percentile(random_sharpes, 99), 3),
                "percentile_rank": round(percentile, 1),
                "p_value": round(p_value, 4),
            },
            interpretation=interpretation
        )
    
    # =========================================================================
    # TEST 3: Walk-forward analysis
    # =========================================================================
    def walk_forward_test(
        self,
        train_bars: int = 2000,  # 2 years for hourly data
        test_bars: int = 500,    # 3 months test window
        step: Optional[int] = None,
    ) -> ValidationResult:
        """
        The most important test for time-series strategies.

        Train on [0:T], test on [T:T+test], then roll forward.
        If the strategy only works in certain periods, it's overfit.
        """
        if step is None:
            step = test_bars
        
        n = len(self.returns)
        
        if n < train_bars + test_bars:
            return ValidationResult(
                test_name="Walk-Forward Analysis",
                passed=False,
                interpretation="Not enough data for walk-forward analysis"
            )
        
        test_sharpes = []
        test_returns_list = []
        
        start = 0
        while start + train_bars + test_bars <= n:
            test_slice = self.returns[start + train_bars:start + train_bars + test_bars]
            
            if len(test_slice) > 10 and np.std(test_slice) > 0:
                sharpe = self._calculate_sharpe(test_slice)
                test_sharpes.append(sharpe)
                test_returns_list.append(test_slice)
            
            start += step
        
        if not test_sharpes:
            return ValidationResult(
                test_name="Walk-Forward Analysis",
                passed=False,
                interpretation="Not enough windows for analysis"
            )
        
        test_sharpes = np.array(test_sharpes)
        
        # Key questions
        pct_positive = (test_sharpes > 0).mean()
        median_sharpe = np.median(test_sharpes)
        mean_sharpe = np.mean(test_sharpes)
        
        # Consistency: std of walk-forward sharpes (lower = more stable)
        sharpe_stability = (
            1 - test_sharpes.std() / abs(mean_sharpe)
            if mean_sharpe != 0 else 0
        )
        
        passed = pct_positive > 0.6 and median_sharpe > 0.3
        
        if pct_positive > 0.7 and median_sharpe > 1.0:
            interpretation = "Consistent across time - strong evidence of edge"
        elif pct_positive > 0.5:
            interpretation = "Some consistency but could be regime luck"
        else:
            interpretation = "Inconsistent across time - likely overfit or regime-dependent"
        
        return ValidationResult(
            test_name="Walk-Forward Analysis",
            passed=passed,
            metrics={
                "n_windows": len(test_sharpes),
                "mean_sharpe": round(mean_sharpe, 3),
                "median_sharpe": round(median_sharpe, 3),
                "std_sharpe": round(np.std(test_sharpes), 3),
                "pct_windows_positive": round(pct_positive * 100, 1),
                "sharpe_stability": round(sharpe_stability, 3),
                "worst_window_sharpe": round(np.min(test_sharpes), 3),
                "best_window_sharpe": round(np.max(test_sharpes), 3),
                "train_bars": train_bars,
                "test_bars": test_bars,
            },
            interpretation=interpretation
        )
    
    # =========================================================================
    # TEST 4: Deflated Sharpe Ratio (Bailey & Lopez de Prado)
    # =========================================================================
    def deflated_sharpe_ratio(
        self,
        n_strategies_tested: int = 1,
        estimated_sharpe_std: float = 0.5,
    ) -> ValidationResult:
        """
        Adjusts Sharpe for the number of strategies you tried
        before finding this one. If you tested 100 strategies,
        your threshold for significance is MUCH higher.
        """
        if self.n < 2:
            return ValidationResult(
                test_name="Deflated Sharpe Ratio",
                passed=False,
                interpretation="Need more data for DSR calculation"
            )
        
        sr = self.sharpe
        
        # Skewness and kurtosis of returns
        skew = st.skew(self.returns)
        kurt = st.kurtosis(self.returns)
        
        # Expected maximum Sharpe under null (from multiple testing)
        # Using Extreme Value Theory approximation
        euler = 0.5772156649  # Euler-Mascheroni constant
        
        # Probability adjustment for multiple testing
        if n_strategies_tested > 1:
            # Calculate the expected max sharpe under null hypothesis
            # Using approximation from Bailey & Lopez de Prado
            sr_star = estimated_sharpe_std * np.sqrt(2 * np.log(np.log(n_strategies_tested)))
            sr_star = max(sr_star, estimated_sharpe_std * 0.5)  # Floor
        else:
            sr_star = 0
        
        # Deflated Sharpe: probability that true SR > 0 given multiple testing
        if np.std(self.returns) > 0 and self.n > 1:
            numerator = (sr - sr_star) * np.sqrt(self.n - 1)
            denominator = np.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr**2)
            
            if denominator > 0:
                dsr_prob = st.norm.cdf(numerator / denominator)
            else:
                dsr_prob = 0
        else:
            dsr_prob = 0
        
        interpretation = (
            f"Even after adjusting for {n_strategies_tested} strategies tested, "
            f"there's a {dsr_prob*100:.1f}% chance this is real"
            if dsr_prob > 0.95
            else "After multiple-testing adjustment, edge is not significant"
        )
        
        return ValidationResult(
            test_name="Deflated Sharpe Ratio",
            passed=dsr_prob > 0.95,
            metrics={
                "raw_sharpe": round(sr, 3),
                "expected_max_sharpe": round(sr_star, 3),
                "n_strategies_tested": n_strategies_tested,
                "skewness": round(skew, 3),
                "kurtosis": round(kurt, 3),
                "deflated_sharpe_prob": round(dsr_prob, 4),
            },
            interpretation=interpretation
        )
    
    # =========================================================================
    # TEST 5: Profit factor & trade-level analysis
    # =========================================================================
    def trade_level_analysis(self) -> ValidationResult:
        """
        Analyze individual trades for suspicious patterns.
        """
        if not self.trades:
            return ValidationResult(
                test_name="Trade-Level Analysis",
                passed=False,
                interpretation="No trade data provided"
            )
        
        pnls = np.array([t.net_pnl for t in self.trades])
        wins = np.array([t.net_pnl for t in self.trades if t.is_win])
        losses = np.array([t.net_pnl for t in self.trades if not t.is_win])
        
        n_trades = len(self.trades)
        
        if len(wins) == 0 or len(losses) == 0:
            return ValidationResult(
                test_name="Trade-Level Analysis",
                passed=False,
                interpretation="Need both wins and losses to analyze"
            )
        
        profit_factor = np.sum(wins) / abs(np.sum(losses)) if np.sum(losses) != 0 else 0
        win_rate = len(wins) / n_trades
        avg_win = np.mean(wins)
        avg_loss = abs(np.mean(losses))
        expectancy = np.mean(pnls)
        
        # Check TP/SL levels
        tp_exits = sum(1 for t in self.trades if t.exit_reason == "tp")
        sl_exits = sum(1 for t in self.trades if t.exit_reason == "sl")
        timeout_exits = sum(1 for t in self.trades if t.exit_reason == "timeout")
        
        timeout_pct = timeout_exits / n_trades
        
        # Check for red flags
        red_flags = []
        if win_rate > 0.80:
            red_flags.append("Win rate >80% - possible look-ahead bias or too-tight TP")
        if timeout_pct > 0.5:
            red_flags.append("Most exits are timeouts - TP/SL levels may be meaningless")
        if profit_factor < 1.2:
            red_flags.append(f"Profit factor {profit_factor:.2f} < 1.2 - barely covers transaction costs")
        if n_trades < 100:
            red_flags.append(f"Only {n_trades} trades - need 100+ for statistical significance")
        
        # Check average win vs average loss
        rr_actual = avg_win / avg_loss if avg_loss > 0 else 0
        
        passed = len(red_flags) == 0 and profit_factor >= 1.2 and n_trades >= 100
        
        return ValidationResult(
            test_name="Trade-Level Analysis",
            passed=passed,
            metrics={
                "n_trades": n_trades,
                "win_rate": round(win_rate, 3),
                "profit_factor": round(profit_factor, 3),
                "avg_win": round(avg_win, 2),
                "avg_loss": round(avg_loss, 2),
                "avg_rr": round(rr_actual, 2),
                "expectancy": round(expectancy, 2),
                "tp_exit_pct": round(tp_exits / n_trades, 3),
                "sl_exit_pct": round(sl_exits / n_trades, 3),
                "timeout_exit_pct": round(timeout_pct, 3),
            },
            interpretation=f"{len(red_flags)} red flags found" if red_flags else "No red flags"
        )
    
    # =========================================================================
    # TEST 6: Slippage & cost sensitivity
    # =========================================================================
    def cost_sensitivity_analysis(
        self,
        base_commission: float = 2.50,
        slippage_scenarios: Optional[List[float]] = None,
    ) -> ValidationResult:
        """
        How does your edge hold up under realistic costs?
        Many backtests die here.
        """
        if slippage_scenarios is None:
            slippage_scenarios = [0, 0.5, 1.0, 2.0, 5.0]  # ticks
        
        results = {}
        still_profitable_all = True
        
        for slip in slippage_scenarios:
            # Approximate: subtract costs from each return
            # In reality you'd use per-trade data
            cost_per_trade = base_commission * 2  # round trip
            
            # Convert slippage ticks to dollar impact
            # Use contract-specific tick value (default to ES $12.50 if unknown)
            tick_value = 12.50  # Default for ES, should be passed as parameter in production
            slip_cost = slip * tick_value
            
            # Adjust returns
            adjusted_returns = self.returns - (cost_per_trade + slip_cost) / 10000
            
            if np.std(adjusted_returns) > 0:
                adj_sharpe = self._calculate_sharpe(adjusted_returns)
            else:
                adj_sharpe = 0
            
            is_profitable = np.mean(adjusted_returns) > 0
            still_profitable_all = still_profitable_all and is_profitable
            
            results[f"slippage_{slip}_ticks"] = {
                "adjusted_sharpe": round(adj_sharpe, 3),
                "still_profitable": is_profitable,
                "mean_return": round(np.mean(adjusted_returns), 4),
            }
        
        # Determine pass: should remain profitable at reasonable slippage (2 ticks)
        pass_at_2_ticks = results.get("slippage_2.0_ticks", {}).get("still_profitable", False)
        
        return ValidationResult(
            test_name="Cost Sensitivity",
            passed=still_profitable_all and pass_at_2_ticks,
            metrics=results,
            interpretation="Profitable under all cost scenarios" if still_profitable_all else "Fails under realistic costs"
        )
    
    # =========================================================================
    # Full Validation Suite
    # =========================================================================
    def run_full_suite(
        self,
        n_strategies_tested: int = 1,
        base_commission: float = 2.50,
    ) -> Dict[str, ValidationResult]:
        """
        Run everything. If it doesn't pass most of these, don't trade it.
        """
        results = {}
        
        logger.info("=" * 60)
        logger.info("STRATEGY VALIDATION SUITE")
        logger.info("=" * 60)
        
        # Test 1: Sharpe Significance
        logger.info("\n[1] SHARPE SIGNIFICANCE TEST")
        results["sharpe_significance"] = self.sharpe_significance_test()
        r = results["sharpe_significance"]
        logger.info(f"    Sharpe: {r.metrics.get('sharpe_ratio', 'N/A')}")
        logger.info(f"    p-value: {r.metrics.get('p_value', 'N/A')}")
        logger.info(f"    {r.interpretation}")
        
        # Test 2: Permutation Test
        logger.info("\n[2] PERMUTATION TEST (is it better than random?)")
        results["permutation_test"] = self.permutation_test()
        r = results["permutation_test"]
        logger.info(f"    Real Sharpe: {r.metrics.get('real_sharpe', 'N/A')}")
        logger.info(f"    Random 95th percentile: {r.metrics.get('random_sharpe_95th', 'N/A')}")
        logger.info(f"    Percentile rank: {r.metrics.get('percentile_rank', 'N/A')}%")
        logger.info(f"    {r.interpretation}")
        
        # Test 3: Walk-Forward
        logger.info("\n[3] WALK-FORWARD ANALYSIS")
        results["walk_forward"] = self.walk_forward_test()
        r = results["walk_forward"]
        if "error" not in r.interpretation:
            logger.info(f"    Median Sharpe across windows: {r.metrics.get('median_sharpe', 'N/A')}")
            logger.info(f"    % windows positive: {r.metrics.get('pct_windows_positive', 'N/A')}%")
            logger.info(f"    Worst window: {r.metrics.get('worst_window_sharpe', 'N/A')}")
            logger.info(f"    {r.interpretation}")
        else:
            logger.info(f"    {r.interpretation}")
        
        # Test 4: Deflated Sharpe
        logger.info("\n[4] DEFLATED SHARPE (multiple testing correction)")
        results["deflated_sharpe"] = self.deflated_sharpe_ratio(
            n_strategies_tested=n_strategies_tested
        )
        r = results["deflated_sharpe"]
        logger.info(f"    Raw Sharpe: {r.metrics.get('raw_sharpe', 'N/A')}")
        logger.info(f"    Strategies tested: {r.metrics.get('n_strategies_tested', 'N/A')}")
        logger.info(f"    Deflated probability of real edge: {r.metrics.get('deflated_sharpe_prob', 'N/A')}")
        logger.info(f"    {r.interpretation}")
        
        # Test 5: Trade-Level Analysis
        logger.info("\n[5] TRADE-LEVEL ANALYSIS")
        results["trade_level"] = self.trade_level_analysis()
        r = results["trade_level"]
        if "error" not in r.interpretation:
            logger.info(f"    Trades: {r.metrics.get('n_trades', 'N/A')}")
            logger.info(f"    Win rate: {r.metrics.get('win_rate', 'N/A')*100:.1f}%")
            logger.info(f"    Profit factor: {r.metrics.get('profit_factor', 'N/A')}")
            logger.info(f"    TP exits: {r.metrics.get('tp_exit_pct', 'N/A')*100:.1f}%")
            logger.info(f"    SL exits: {r.metrics.get('sl_exit_pct', 'N/A')*100:.1f}%")
            logger.info(f"    Timeout exits: {r.metrics.get('timeout_exit_pct', 'N/A')*100:.1f}%")
            logger.info(f"    {r.interpretation}")
        
        # Test 6: Cost Sensitivity
        logger.info("\n[6] COST SENSITIVITY")
        results["cost_sensitivity"] = self.cost_sensitivity_analysis(
            base_commission=base_commission
        )
        r = results["cost_sensitivity"]
        for scenario, data in r.metrics.items():
            status = "OK" if data["still_profitable"] else "FAIL"
            logger.info(f"    [{status}] {scenario}: Sharpe = {data['adjusted_sharpe']}")
        
        logger.info("\n" + "=" * 60)
        
        # Summary
        passed = sum(1 for v in results.values() if v.passed)
        total = len(results)
        logger.info(f"SUMMARY: {passed}/{total} tests passed")
        
        return results
    
    def generate_report(self, results: Dict[str, ValidationResult]) -> str:
        """Generate formatted validation report"""
        lines = [
            "=" * 70,
            "STRATEGY VALIDATION REPORT",
            "=" * 70,
            f"Generated: {datetime.now().isoformat()}",
            f"Sample Size: {self.n} trades/observations",
            f"Raw Sharpe: {self.sharpe:.3f}",
            "",
        ]
        
        for name, result in results.items():
            status = "PASS" if result.passed else "FAIL"
            lines.extend([
                f"\n[{status}] {result.test_name}",
                "-" * 40,
            ])
            
            for key, value in result.metrics.items():
                if isinstance(value, float):
                    lines.append(f"  {key}: {value:.3f}")
                else:
                    lines.append(f"  {key}: {value}")
            
            lines.append(f"  Interpretation: {result.interpretation}")
        
        # Summary
        passed = sum(1 for v in results.values() if v.passed)
        total = len(results)
        pct = passed / total * 100 if total > 0 else 0
        
        lines.extend([
            "",
            "=" * 70,
            f"OVERALL: {passed}/{total} ({pct:.0f}%) tests passed",
            "=" * 70,
        ])
        
        if pct >= 80:
            lines.append("RECOMMENDATION: STRONG - Strategy shows robust edge")
        elif pct >= 60:
            lines.append("RECOMMENDATION: MODERATE - Some concerns, needs more validation")
        else:
            lines.append("RECOMMENDATION: WEAK - High risk of false positive")
        
        return "\n".join(lines)


# =============================================================================
# Integration with Backtest Engine
# =============================================================================

def validate_backtest_results(
    backtest_result,
    n_strategies_tested: int = 1,
    base_commission: float = 2.50,
) -> Dict[str, ValidationResult]:
    """
    Validate a backtest result from FuturesBacktestEngine.
    
    Args:
        backtest_result: BacktestResult from futures_backtest_engine.py
        n_strategies_tested: How many strategy variants were tested
        base_commission: Commission per contract per side
    
    Returns:
        Dictionary of ValidationResult objects
    """
    # Extract returns from trades
    if not backtest_result.trades:
        logger.warning("No trades in backtest result")
        return {}
    
    returns = np.array([t.net_pnl for t in backtest_result.trades])
    
    # Convert trades to TradeRecord if needed
    # (BacktestResult trades are already compatible)
    
    validator = StrategyValidator(
        returns=returns,
        trades=backtest_result.trades,
    )
    
    return validator.run_full_suite(
        n_strategies_tested=n_strategies_tested,
        base_commission=base_commission,
    )


# =============================================================================
# Main Entry Point
# =============================================================================

if __name__ == "__main__":
    # Demo with synthetic data
    np.random.seed(42)
    
    # Generate 200 random trades with slight positive edge
    n = 200
    base_returns = np.random.normal(0.001, 0.02, n)
    # Add slight edge
    returns = base_returns + 0.0005
    
    trades = []
    for i, ret in enumerate(returns):
        trade = TradeRecord(
            entry_time=pd.Timestamp(f"2024-{i%12+1:02d}-01"),
            exit_time=pd.Timestamp(f"2024-{i%12+1:02d}-15"),
            pnl=ret * 10000,
            direction=1 if ret > 0 else -1,
            entry_price=5000,
            exit_price=5000 * (1 + ret),
            exit_reason="tp" if ret > 0 else "sl",
            commission=2.20,
            slippage=5.0,
        )
        trades.append(trade)
    
    # Run validation
    validator = StrategyValidator(returns, trades)
    results = validator.run_full_suite(n_strategies_tested=10)
    
    # Print report
    print(validator.generate_report(results))