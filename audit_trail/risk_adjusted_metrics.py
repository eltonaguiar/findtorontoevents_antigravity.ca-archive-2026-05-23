"""
Risk-Adjusted Metrics Pipeline — Sharpe/Sortino/Calmar + Drawdown Attribution.

Addresses HEDGE_FUND_LEVEL_ROOT_CAUSE_ANALYSIS.md:
Phase 4 implementation — risk-adjusted performance metrics for all feeds.

Required metrics per feed (HC / Smart Picks / Verified Alpha / Active):
1. Sharpe (annualized)
2. Max drawdown (% equity) + duration
3. Net-of-cost PF with explicit fee/slippage assumption
4. Expectancy in R-multiples
5. Regime decomposition
6. 95% CI on PF via block-bootstrap

Usage:
    from audit_trail.risk_adjusted_metrics import compute_feed_metrics
    metrics = compute_feed_metrics(closed_picks, feed_label="Smart Picks")
"""

from __future__ import annotations
import logging
import math
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from collections import defaultdict

from audit_trail.transaction_cost_model import compute_net_pnl, get_cost_assumption
from audit_trail.statistical_rigor import (
    bootstrap_profit_factor_ci,
    bootstrap_win_rate_ci,
    bootstrap_sharpe_ci,
    _compute_wr,
    _compute_pf,
    _extract_pnls,
)

logger = logging.getLogger(__name__)

RISK_FREE_RATE_ANNUAL = 0.045  # ~4.5% as of 2026 (Fed funds proxy)
TRADING_DAYS_PER_YEAR = 252


@dataclass
class DrawdownState:
    """Tracks equity curve drawdown."""
    peak: float = 0.0
    current: float = 0.0
    max_drawdown_pct: float = 0.0
    max_drawdown_duration_bars: int = 0
    current_drawdown_start: int = 0
    in_drawdown: bool = False

    def update(self, equity: float, bar: int):
        if equity > self.peak:
            self.peak = equity
            if self.in_drawdown:
                self.in_drawdown = False
        else:
            if not self.in_drawdown:
                self.in_drawdown = True
                self.current_drawdown_start = bar
            dd = (self.peak - equity) / max(0.01, self.peak)
            if dd > self.max_drawdown_pct:
                self.max_drawdown_pct = dd
            duration = bar - self.current_drawdown_start
            if duration > self.max_drawdown_duration_bars:
                self.max_drawdown_duration_bars = duration


@dataclass
class FeedMetrics:
    """Comprehensive risk-adjusted metrics for a feed/cohort."""
    label: str
    n_trades: int = 0
    n_winners: int = 0
    n_losers: int = 0

    # Return metrics
    win_rate: float = 0.0
    avg_win_pct: float = 0.0
    avg_loss_pct: float = 0.0
    avg_pnl_pct: float = 0.0
    total_pnl_pct: float = 0.0
    expectancy_pct: float = 0.0  # E[X] = WR * avg_win - (1-WR) * avg_loss

    # Risk-adjusted (annualized)
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0

    # Drawdown
    max_drawdown_pct: float = 0.0
    max_drawdown_duration: int = 0

    # Profit factor
    profit_factor: float = 0.0
    gross_profit: float = 0.0
    gross_loss: float = 0.0

    # Confidence intervals
    pf_ci_lower: float = 0.0
    pf_ci_upper: float = 0.0
    wr_ci_lower: float = 0.0
    wr_ci_upper: float = 0.0
    sharpe_ci_lower: float = 0.0
    sharpe_ci_upper: float = 0.0

    # Net of costs
    net_profit_factor: float = 0.0
    avg_cost_per_trade_pct: float = 0.0

    # Per-asset breakdown
    by_asset_class: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    # Per-strategy breakdown
    by_strategy: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "n_trades": self.n_trades,
            "win_rate": round(self.win_rate, 4),
            "avg_win_pct": round(self.avg_win_pct, 4),
            "avg_loss_pct": round(self.avg_loss_pct, 4),
            "avg_pnl_pct": round(self.avg_pnl_pct, 4),
            "total_pnl_pct": round(self.total_pnl_pct, 4),
            "expectancy_pct": round(self.expectancy_pct, 4),
            "sharpe_ratio": round(self.sharpe_ratio, 4),
            "sortino_ratio": round(self.sortino_ratio, 4),
            "calmar_ratio": round(self.calmar_ratio, 4),
            "max_drawdown_pct": round(self.max_drawdown_pct, 4),
            "max_drawdown_duration": self.max_drawdown_duration,
            "profit_factor": round(self.profit_factor, 4),
            "gross_profit": round(self.gross_profit, 4),
            "gross_loss": round(self.gross_loss, 4),
            "pf_ci": f"[{self.pf_ci_lower:.2f}, {self.pf_ci_upper:.2f}]",
            "wr_ci": f"[{self.wr_ci_lower:.2f}, {self.wr_ci_upper:.2f}]",
            "sharpe_ci": f"[{self.sharpe_ci_lower:.2f}, {self.sharpe_ci_upper:.2f}]",
            "net_profit_factor": round(self.net_profit_factor, 4),
            "avg_cost_per_trade_pct": round(self.avg_cost_per_trade_pct, 4),
            "by_asset_class": self.by_asset_class,
            "by_strategy": self.by_strategy,
        }


def _compute_sortino(pnls: List[float], risk_free_daily: float = 0.0) -> float:
    """Annualized Sortino ratio (penalizes only downside deviation)."""
    if len(pnls) < 5:
        return 0.0
    mean = sum(pnls) / len(pnls) - risk_free_daily
    downside = [min(0, p - risk_free_daily) ** 2 for p in pnls]
    downside_dev = math.sqrt(sum(downside) / len(downside)) if downside else 0.0001
    daily_sortino = mean / downside_dev if downside_dev > 0 else 0.0
    return daily_sortino * math.sqrt(TRADING_DAYS_PER_YEAR)


def _compute_max_drawdown(pnls: List[float]) -> tuple:
    """Compute max drawdown from a PnL series.

    Returns (max_dd_pct, max_dd_duration_bars).
    """
    if not pnls:
        return 0.0, 0

    equity = 100.0  # Start at 100
    peak = equity
    max_dd = 0.0
    dd_start = 0
    max_dd_duration = 0
    current_dd_start = 0

    for i, pnl in enumerate(pnls):
        equity *= (1 + pnl / 100.0)
        if equity > peak:
            peak = equity
            current_dd_start = i + 1
        dd = (peak - equity) / peak
        if dd > max_dd:
            max_dd = dd
            max_dd_duration = i + 1 - current_dd_start

    return max_dd, max_dd_duration


def compute_feed_metrics(
    picks: List[Dict[str, Any]],
    feed_label: str = "Unknown",
    include_costs: bool = True,
    include_cis: bool = True,
    include_breakdown: bool = True,
) -> FeedMetrics:
    """Compute comprehensive risk-adjusted metrics for a feed/cohort.

    Args:
        picks: List of pick dicts with pnl_pct, asset_class, strategy, etc.
        feed_label: Name of this feed (e.g., "Smart Picks", "High Conviction")
        include_costs: Whether to compute net-of-cost metrics
        include_cis: Whether to compute bootstrap CIs (slower)
        include_breakdown: Whether to compute per-asset/per-strategy breakdowns

    Returns:
        FeedMetrics with all computed fields.
    """
    m = FeedMetrics(label=feed_label)
    pnls = _extract_pnls(picks)
    m.n_trades = len(pnls)

    if m.n_trades == 0:
        return m

    # Basic metrics
    m.n_winners = sum(1 for p in pnls if p > 0)
    m.n_losers = sum(1 for p in pnls if p < 0)
    m.win_rate = m.n_winners / m.n_trades

    winners = [p for p in pnls if p > 0]
    losers = [abs(p) for p in pnls if p < 0]

    m.avg_win_pct = sum(winners) / max(1, len(winners))
    m.avg_loss_pct = sum(losers) / max(1, len(losers))
    m.avg_pnl_pct = sum(pnls) / m.n_trades
    m.total_pnl_pct = sum(pnls)

    m.gross_profit = sum(winners)
    m.gross_loss = sum(losers)
    m.profit_factor = min(5.0, m.gross_profit / max(0.01, m.gross_loss))

    # Expectancy: E[X] = WR * avg_win - (1-WR) * avg_loss
    m.expectancy_pct = (m.win_rate * m.avg_win_pct) - ((1 - m.win_rate) * m.avg_loss_pct)

    # Sharpe (annualized)
    m.sharpe_ratio = bootstrap_sharpe_ci(pnls).point_estimate if m.n_trades >= 10 else 0.0

    # Sortino
    m.sortino_ratio = _compute_sortino(pnls)

    # Max drawdown + Calmar
    m.max_drawdown_pct, m.max_drawdown_duration = _compute_max_drawdown(pnls)
    # Calmar = annualized return / max drawdown
    annualized_return = m.avg_pnl_pct * TRADING_DAYS_PER_YEAR / 100.0
    m.calmar_ratio = annualized_return / max(0.001, m.max_drawdown_pct)

    # Transaction costs
    if include_costs:
        cost_sum = 0.0
        for pick in picks:
            if not isinstance(pick, dict):
                continue
            ac = str(pick.get("asset_class") or pick.get("category") or "CRYPTO")
            sym = str(pick.get("symbol") or "")
            costs = get_cost_assumption(ac, sym)
            cost_sum += costs.total_cost_pct
        m.avg_cost_per_trade_pct = cost_sum / max(1, len(picks))

        # Net PF
        net_pnls = []
        for pick in picks:
            if not isinstance(pick, dict):
                continue
            pnl = 0.0
            for k in ("pnl_pct", "net_pnl_pct"):
                v = pick.get(k)
                if v is not None:
                    try:
                        pnl = float(v)
                        break
                    except (TypeError, ValueError):
                        continue
            ac = str(pick.get("asset_class") or pick.get("category") or "CRYPTO")
            sym = str(pick.get("symbol") or "")
            net_pnls.append(compute_net_pnl(pnl, ac, sym))

        net_gross_win = sum(p for p in net_pnls if p > 0)
        net_gross_loss = sum(abs(p) for p in net_pnls if p < 0)
        m.net_profit_factor = min(5.0, net_gross_win / max(0.01, net_gross_loss))

    # Confidence intervals
    if include_cis and m.n_trades >= 10:
        pf_ci = bootstrap_profit_factor_ci(pnls)
        wr_ci = bootstrap_win_rate_ci(pnls)
        sharpe_ci = bootstrap_sharpe_ci(pnls)
        m.pf_ci_lower = pf_ci.ci_lower
        m.pf_ci_upper = pf_ci.ci_upper
        m.wr_ci_lower = wr_ci.ci_lower
        m.wr_ci_upper = wr_ci.ci_upper
        m.sharpe_ci_lower = sharpe_ci.ci_lower
        m.sharpe_ci_upper = sharpe_ci.ci_upper

    # Breakdowns
    if include_breakdown:
        # By asset class
        by_ac: Dict[str, List[Dict]] = defaultdict(list)
        by_strat: Dict[str, List[Dict]] = defaultdict(list)
        for pick in picks:
            if not isinstance(pick, dict):
                continue
            ac = str(pick.get("asset_class") or pick.get("category") or "UNKNOWN").upper()
            strat = str(pick.get("strategy") or "unknown")
            by_ac[ac].append(pick)
            by_strat[strat].append(pick)

        for ac, ac_picks in by_ac.items():
            ac_pnls = _extract_pnls(ac_picks)
            if ac_pnls:
                m.by_asset_class[ac] = {
                    "n": len(ac_pnls),
                    "wr": round(_compute_wr(ac_pnls), 4),
                    "pf": round(_compute_pf(ac_pnls), 4),
                    "avg_pnl": round(sum(ac_pnls) / len(ac_pnls), 4),
                }

        for strat, strat_picks in by_strat.items():
            strat_pnls = _extract_pnls(strat_picks)
            if len(strat_pnls) >= 5:
                m.by_strategy[strat] = {
                    "n": len(strat_pnls),
                    "wr": round(_compute_wr(strat_pnls), 4),
                    "pf": round(_compute_pf(strat_pnls), 4),
                    "avg_pnl": round(sum(strat_pnls) / len(strat_pnls), 4),
                }

    return m
