"""
Performance metrics for ML Battleground.
Sharpe, Sortino, Calmar, DSR, Monte Carlo, equity curve.
"""
import numpy as np
from scipy import stats
from typing import Optional


def sharpe_ratio(returns: list[float], risk_free: float = 0.0, annualize: float = 252.0) -> float:
    """Annualized Sharpe ratio."""
    if not returns or len(returns) < 2:
        return 0.0
    arr = np.array(returns)
    excess = arr - risk_free / annualize
    if np.std(excess) == 0:
        return 0.0
    return float(np.mean(excess) / np.std(excess) * np.sqrt(annualize))


def sortino_ratio(returns: list[float], risk_free: float = 0.0, annualize: float = 252.0) -> float:
    """Annualized Sortino ratio (downside deviation only)."""
    if not returns or len(returns) < 2:
        return 0.0
    arr = np.array(returns)
    excess = arr - risk_free / annualize
    downside = excess[excess < 0]
    if len(downside) == 0:
        return 10.0  # cap
    downside_std = np.std(downside)
    if downside_std == 0:
        return 10.0
    return float(np.mean(excess) / downside_std * np.sqrt(annualize))


def calmar_ratio(total_return: float, max_drawdown: float, years: float = 1.0) -> float:
    """Calmar ratio: annualized return / max drawdown."""
    if max_drawdown <= 0 or years <= 0:
        return 0.0
    annual_return = total_return / years
    return float(annual_return / max_drawdown)


def max_drawdown(equity_curve: list[float]) -> tuple[float, int]:
    """Returns (max_dd_fraction, duration_in_periods)."""
    if not equity_curve or len(equity_curve) < 2:
        return 0.0, 0
    arr = np.array(equity_curve)
    peak = np.maximum.accumulate(arr)
    dd = (peak - arr) / np.where(peak > 0, peak, 1)
    max_dd = float(np.max(dd))
    # Duration: longest streak below peak
    below_peak = dd > 0
    max_dur = 0
    cur_dur = 0
    for b in below_peak:
        if b:
            cur_dur += 1
            max_dur = max(max_dur, cur_dur)
        else:
            cur_dur = 0
    return max_dd, max_dur


def profit_factor(wins: list[float], losses: list[float]) -> float:
    """Sum of wins / abs(sum of losses)."""
    total_wins = sum(wins) if wins else 0
    total_losses = abs(sum(losses)) if losses else 0
    if total_losses == 0:
        return 10.0 if total_wins > 0 else 0.0
    return float(total_wins / total_losses)


def deflated_sharpe_ratio(
    observed_sharpe: float,
    n_trials: int,
    n_observations: int,
    skewness: float = 0.0,
    kurtosis: float = 3.0,
) -> float:
    """Bailey & Lopez de Prado (2014). Returns probability true Sharpe > 0."""
    if n_trials <= 1 or n_observations <= 1:
        return 0.5
    e_max_sharpe = np.sqrt(2 * np.log(n_trials)) * (1 - np.euler_gamma / (2 * np.log(n_trials)))
    se = np.sqrt((1 - skewness * observed_sharpe + (kurtosis - 1) / 4 * observed_sharpe ** 2) / (n_observations - 1))
    if se <= 0:
        return 0.5
    z = (observed_sharpe - e_max_sharpe) / se
    return float(stats.norm.cdf(z))


def monte_carlo_test(
    trade_pnls: list[float],
    n_permutations: int = 1000,
    metric: str = "sharpe",
) -> tuple[float, float]:
    """
    Permutation test. Returns (p_value, observed_metric).
    Shuffles trade order to test if sequence matters.
    """
    if not trade_pnls or len(trade_pnls) < 5:
        return 1.0, 0.0

    arr = np.array(trade_pnls)
    observed = sharpe_ratio(list(arr)) if metric == "sharpe" else float(np.mean(arr))

    count_better = 0
    rng = np.random.default_rng(42)
    for _ in range(n_permutations):
        shuffled = rng.permutation(arr)
        shuffled_metric = sharpe_ratio(list(shuffled)) if metric == "sharpe" else float(np.mean(shuffled))
        if shuffled_metric >= observed:
            count_better += 1

    p_value = (count_better + 1) / (n_permutations + 1)
    return float(p_value), float(observed)


def compute_stats(closed_picks: list[dict]) -> dict:
    """Compute comprehensive stats from closed picks."""
    if not closed_picks:
        return {"trades": 0, "win_rate": 0, "sharpe": 0, "max_dd": 0, "pf": 0}

    pnls = [p.get("net_pnl_pct", p.get("pnl_pct", 0)) for p in closed_picks]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]

    equity = [10000.0]
    for pnl in pnls:
        equity.append(equity[-1] * (1 + pnl / 100))

    dd, dd_dur = max_drawdown(equity)

    return {
        "trades": len(closed_picks),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": len(wins) / len(closed_picks) if closed_picks else 0,
        "avg_win_pct": float(np.mean(wins)) if wins else 0,
        "avg_loss_pct": float(np.mean(losses)) if losses else 0,
        "total_pnl_pct": sum(pnls),
        "sharpe": sharpe_ratio(pnls),
        "sortino": sortino_ratio(pnls),
        "max_dd": dd,
        "max_dd_duration": dd_dur,
        "profit_factor": profit_factor(wins, losses),
        "expectancy": float(np.mean(pnls)) if pnls else 0,
        "equity_curve": equity,
    }
