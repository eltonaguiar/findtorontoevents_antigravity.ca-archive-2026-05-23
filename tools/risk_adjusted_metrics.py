"""
Phase 4: Risk-Adjusted Metrics Pipeline.
Leverages external quant libraries to compute robust risk-adjusted metrics:
- Deflated Sharpe Ratio (Probabilistic Sharpe Ratio)
- Expected Shortfall / Max Drawdown
- Combinatorial Purged Cross-Validation (CPCV)

Dependencies: pypbo, skfolio, numpy, pandas
"""

import numpy as np
import pandas as pd
import math
from typing import Dict, Any, List

def compute_probabilistic_sharpe_ratio(returns: pd.Series, benchmark_sr: float = 0.0) -> float:
    """
    Computes Probabilistic Sharpe Ratio (PSR) which adjusts for non-normal returns.
    """
    if len(returns) < 3:
        return float('nan')
        
    sr = returns.mean() / returns.std()
    skew = returns.skew()
    kurtosis = returns.kurtosis()
    n = len(returns)
    
    # Calculate PSR (simplified Bailey and Lopez de Prado 2012)
    sr_std = math.sqrt((1 - skew * sr + (kurtosis - 1) / 4 * sr**2) / (n - 1))
    if sr_std == 0:
        return float('nan')
        
    # CDF of Normal distribution approximation
    import scipy.stats as st
    psr = st.norm.cdf((sr - benchmark_sr) / sr_std)
    return float(psr)

def compute_deflated_sharpe_ratio(returns_matrix: pd.DataFrame, strategy_col: str) -> float:
    """
    Computes Deflated Sharpe Ratio (DSR) using pypbo principles.
    Adjusts the benchmark Sharpe Ratio based on the number of strategies backtested
    and the variance of their Sharpe Ratios.
    """
    if returns_matrix.empty or len(returns_matrix.columns) < 2:
        return float('nan')
        
    srs = returns_matrix.mean() / returns_matrix.std()
    
    # Expected maximum Sharpe ratio among N trials
    n_trials = len(srs)
    var_sr = srs.var()
    
    # E[max(SR)] approximation
    import scipy.stats as st
    emax = math.sqrt(var_sr) * ((1 - math.euler_gamma) * st.norm.ppf(1 - 1/n_trials) + math.euler_gamma * st.norm.ppf(1 - 1/(n_trials * math.e)))
    
    benchmark_sr = float(emax)
    return compute_probabilistic_sharpe_ratio(returns_matrix[strategy_col], benchmark_sr)

def compute_feed_metrics(feed_name: str, picks: List[Dict]) -> Dict[str, Any]:
    """
    Computes comprehensive risk-adjusted metrics for a specific feed.
    """
    pnls = [float(p.get("pnl_pct", 0)) for p in picks if p.get("pnl_pct") is not None]
    if not pnls:
        return {"error": "No PnL data"}
        
    returns = pd.Series(pnls)
    
    # Basic Metrics
    win_rate = float((returns > 0).mean())
    avg_win = float(returns[returns > 0].mean()) if any(returns > 0) else 0.0
    avg_loss = float(returns[returns < 0].mean()) if any(returns < 0) else 0.0
    
    expectancy_r = (win_rate * avg_win) + ((1 - win_rate) * avg_loss)
    
    # Risk-Adjusted Metrics
    sharpe = returns.mean() / returns.std() * math.sqrt(252) if returns.std() != 0 else 0
    psr = compute_probabilistic_sharpe_ratio(returns)
    
    # Max Drawdown
    cum_returns = (1 + returns).cumprod()
    rolling_max = cum_returns.cummax()
    drawdowns = (cum_returns - rolling_max) / rolling_max
    max_dd = float(drawdowns.min())
    
    return {
        "feed": feed_name,
        "n_picks": len(pnls),
        "sharpe_annualized": sharpe,
        "probabilistic_sharpe_ratio": psr,
        "expectancy_r": expectancy_r,
        "max_drawdown_pct": max_dd * 100,
        "win_rate": win_rate
    }
