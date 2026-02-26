"""DSR Hard Gate -- blocks model deployment unless statistically validated.
Based on Bailey & Lopez de Prado (2014) "The Deflated Sharpe Ratio"

Usage:
    from cross_aggregation.dsr_gate import validate_model_for_deployment

    result = validate_model_for_deployment(test_returns, n_trials=10)
    if not result["passed"]:
        log.warning(f"DSR gate FAILED: {result['reason']}")

Currently a SOFT gate (warns but does not block deployment).
# TODO: make hard gate after validation period
"""

import logging

log = logging.getLogger(__name__)

try:
    import numpy as np
    from scipy import stats
    _SCIPY_AVAILABLE = True
except ImportError:
    _SCIPY_AVAILABLE = False
    log.warning("scipy not available -- DSR gate disabled (pip install scipy)")


def deflated_sharpe_ratio(observed_sr: float, sr_std: float, n_trials: int,
                           n_observations: int, skew: float = 0.0,
                           kurtosis: float = 3.0) -> float:
    """Calculate the Deflated Sharpe Ratio.

    Tests whether the observed Sharpe Ratio is statistically significant
    after correcting for multiple testing (data snooping).

    Args:
        observed_sr: Observed Sharpe Ratio of the strategy
        sr_std: Standard deviation of Sharpe Ratio estimates
        n_trials: Number of strategies/models tested (multiple testing correction)
        n_observations: Number of return observations
        skew: Skewness of returns
        kurtosis: Kurtosis of returns (3.0 = normal)

    Returns:
        p-value (0-1). Strategy passes if p > 0.95.
    """
    if not _SCIPY_AVAILABLE:
        return 0.0

    if n_trials < 1 or n_observations < 2 or sr_std <= 0:
        return 0.0

    # Expected max SR under null (Euler-Mascheroni approximation)
    euler_mascheroni = 0.5772156649
    e_max_sr = sr_std * (
        (1 - euler_mascheroni) * stats.norm.ppf(1 - 1 / n_trials) +
        euler_mascheroni * stats.norm.ppf(1 - 1 / (n_trials * np.e))
    )

    # PSR test statistic
    sr_diff = observed_sr - e_max_sr
    denominator = np.sqrt(
        (1 - skew * observed_sr + (kurtosis - 1) / 4 * observed_sr ** 2) / n_observations
    )

    if denominator == 0:
        return 0.0

    test_stat = sr_diff / denominator
    return float(stats.norm.cdf(test_stat))


def probabilistic_sharpe_ratio(observed_sr: float, benchmark_sr: float,
                                n_observations: int, skew: float = 0.0,
                                kurtosis: float = 3.0) -> float:
    """Probabilistic Sharpe Ratio -- is SR > benchmark with p>0.95?

    Args:
        observed_sr: Observed annualized Sharpe Ratio
        benchmark_sr: Benchmark SR to beat (0 = better than random)
        n_observations: Number of return observations
        skew: Skewness of returns
        kurtosis: Kurtosis of returns (3.0 = normal)

    Returns:
        p-value (0-1). Strategy passes if p > 0.95.
    """
    if not _SCIPY_AVAILABLE:
        return 0.0

    if n_observations < 2:
        return 0.0

    sr_diff = observed_sr - benchmark_sr
    denominator = np.sqrt(
        (1 - skew * observed_sr + (kurtosis - 1) / 4 * observed_sr ** 2) / n_observations
    )
    if denominator == 0:
        return 0.0
    return float(stats.norm.cdf(sr_diff / denominator))


def validate_model_for_deployment(returns, n_trials: int = 10,
                                   min_dsr: float = 0.95, min_psr: float = 0.95,
                                   benchmark_sr: float = 0.0) -> dict:
    """
    Hard gate: validate whether a model's returns pass DSR + PSR tests.

    This is the single entry point for all training pipelines to call after
    computing test-set returns.

    Args:
        returns: Array-like of strategy returns (daily or per-trade)
        n_trials: Number of models/strategies tested (for multiple testing correction)
        min_dsr: Minimum DSR p-value to pass (default 0.95)
        min_psr: Minimum PSR p-value to pass (default 0.95)
        benchmark_sr: SR to beat (default 0 = better than random)

    Returns:
        dict with: passed (bool), dsr_pvalue, psr_pvalue, sharpe, reason
    """
    if not _SCIPY_AVAILABLE:
        return {
            "passed": False,
            "dsr_pvalue": 0.0,
            "psr_pvalue": 0.0,
            "sharpe": 0.0,
            "reason": "scipy not installed -- DSR gate cannot run"
        }

    returns = np.asarray(returns, dtype=float)

    if len(returns) < 30:
        return {
            "passed": False,
            "dsr_pvalue": 0.0,
            "psr_pvalue": 0.0,
            "sharpe": 0.0,
            "reason": f"Insufficient data: {len(returns)} observations (need >=30)"
        }

    mean_r = np.mean(returns)
    std_r = np.std(returns, ddof=1)
    if std_r == 0:
        return {
            "passed": False,
            "dsr_pvalue": 0.0,
            "psr_pvalue": 0.0,
            "sharpe": 0.0,
            "reason": "Zero variance in returns"
        }

    sharpe = mean_r / std_r * np.sqrt(252)  # Annualized
    skew = float(stats.skew(returns))
    kurt = float(stats.kurtosis(returns, fisher=False))  # Excess=False -> raw kurtosis

    sr_std = std_r / np.sqrt(len(returns))

    dsr_p = deflated_sharpe_ratio(sharpe, sr_std, n_trials, len(returns), skew, kurt)
    psr_p = probabilistic_sharpe_ratio(sharpe, benchmark_sr, len(returns), skew, kurt)

    passed = dsr_p >= min_dsr and psr_p >= min_psr

    reason = "PASSED" if passed else (
        f"FAILED: DSR={dsr_p:.3f} (need >={min_dsr}), PSR={psr_p:.3f} (need >={min_psr})"
    )

    return {
        "passed": passed,
        "dsr_pvalue": round(dsr_p, 4),
        "psr_pvalue": round(psr_p, 4),
        "sharpe": round(sharpe, 4),
        "skew": round(skew, 4),
        "kurtosis": round(kurt, 4),
        "n_observations": len(returns),
        "reason": reason,
    }
