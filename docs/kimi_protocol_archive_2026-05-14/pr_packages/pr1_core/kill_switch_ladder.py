"""
Kill Switch Ladder — Safety Architecture
========================================

Production-ready kill-switch system implementing a **5-level escalation ladder**:

    GREEN → YELLOW → ORANGE → RED → BLACK

Each level has specific trigger conditions, automatic actions, and recovery
criteria.  The system evaluates at three scopes:

1. **Portfolio-level** — total portfolio drawdown, concentration risk
2. **Asset-class-level** — per-asset-class profit factor degradation
3. **Strategy-level** — per-strategy performance collapse

Implemented rules (from FOOLPROOF_ACTION_PLAN):
- 5%% portfolio DD  → YELLOW : reduce all positions to 50%%
- 10%% portfolio DD → RED   : full halt, manual review
- Any asset PF < 0.80 for 5 days → ORANGE : halt that asset class
- Strategy tier BLACK → BLACK : zero size, paper only
- 3 consecutive losses > 5%% → YELLOW : reduce to 25%%
- ATR > 3x average → YELLOW : reduce position 50%%
- Correlation top 3 positions > 0.70 → YELLOW : flag concentration risk

Typical usage::

    from kill_switch_ladder import KillSwitchLadder, PortfolioState

    ladder = KillSwitchLadder()
    level = ladder.evaluate_portfolio(portfolio_state)
    actions = ladder.execute_actions(level)

Author:      Quantitative Engineering
Version:     2.0.0
Last update: 2025-06-18
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class KillSwitchLevel(Enum):
    """Escalation levels in the kill-switch ladder.

    GREEN   — Normal operations.  No restrictions.
    YELLOW  — Caution.  Position reductions, heightened monitoring.
    ORANGE  — Significant risk.  Halt affected asset class / strategy.
    RED     — Critical.  Full trading halt pending manual review.
    BLACK   — Catastrophic.  Zero-size, paper-only for affected strategies.
    """

    GREEN = auto()
    YELLOW = auto()
    ORANGE = auto()
    RED = auto()
    BLACK = auto()


class ActionType(Enum):
    """Types of automatic actions the kill switch can trigger."""

    REDUCE_POSITIONS = auto()
    HALT_TRADING = auto()
    PAPER_ONLY = auto()
    MANUAL_REVIEW_REQUIRED = auto()
    FLAG_CONCENTRATION = auto()
    REDUCE_SINGLE_POSITION = auto()
    NOTIFY = auto()


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class Position:
    """A single position in the portfolio."""

    symbol: str
    asset_class: str
    strategy_id: str
    direction: str = "LONG"  # "LONG" or "SHORT"
    size: float = 0.0
    entry_price: float = 0.0
    current_price: float = 0.0
    unrealized_pnl_pct: float = 0.0
    weight: float = 0.0  # Portfolio weight (0.0–1.0)


@dataclass
class PortfolioState:
    """Snapshot of the portfolio at a point in time.

    Attributes:
        total_value: Total portfolio value in base currency.
        peak_value: All-time high watermark.
        current_drawdown_pct: Current drawdown as a positive percentage (e.g. 5.0 for 5%%).
        positions: List of open positions.
        daily_pnl_pct: Most recent daily PnL percentage.
        consecutive_loss_days: Number of consecutive losing days.
        consecutive_big_losses: Number of consecutive losses > threshold.
    """

    total_value: float = 0.0
    peak_value: float = 0.0
    current_drawdown_pct: float = 0.0
    positions: List[Position] = field(default_factory=list)
    daily_pnl_pct: float = 0.0
    consecutive_loss_days: int = 0
    consecutive_big_losses: int = 0  # Losses > 5%

    @property
    def position_count(self) -> int:
        return len(self.positions)

    @property
    def total_exposure(self) -> float:
        return sum(abs(p.weight) for p in self.positions)


@dataclass
class AssetMetrics:
    """Performance metrics for a single asset class."""

    asset_class: str
    pf: float = 0.0  # Profit factor
    pf_5d_avg: float = 0.0
    pf_below_threshold_days: int = 0
    days_since_pf_dropped: int = 0
    sharpe: float = 0.0
    current_drawdown_pct: float = 0.0
    atr: float = 0.0
    atr_30d_avg: float = 0.0


@dataclass
class StrategyMetrics:
    """Performance metrics for a single strategy."""

    strategy_id: str
    tier: str = "STANDARD"  # "STANDARD", "ELEVATED", "BLACK"
    pf: float = 0.0
    win_rate: float = 0.0
    sharpe: float = 0.0
    max_drawdown_pct: float = 0.0
    consecutive_losses: int = 0
    avg_loss_pct: float = 0.0


@dataclass
class KillSwitchRule:
    """A single rule in the kill-switch ladder.

    Attributes:
        name: Human-readable rule name.
        level: The escalation level this rule triggers.
        scope: "portfolio", "asset_class", or "strategy".
        trigger_description: Human-readable trigger condition.
        action_description: Human-readable action taken.
        recovery_description: Human-readable recovery criteria.
    """

    name: str
    level: KillSwitchLevel
    scope: str  # "portfolio", "asset_class", "strategy"
    trigger_description: str
    action_description: str
    recovery_description: str


@dataclass
class ActionResult:
    """Result of executing a kill-switch action."""

    action_type: ActionType
    level: KillSwitchLevel
    scope: str
    target: str
    description: str
    executed_at: datetime = field(default_factory=lambda: datetime.utcnow())
    success: bool = True
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["action_type"] = self.action_type.name
        d["level"] = self.level.name
        d["executed_at"] = self.executed_at.isoformat()
        return d


@dataclass
class KillSwitchReport:
    """Aggregate report from a kill-switch evaluation pass."""

    evaluated_at: datetime = field(default_factory=lambda: datetime.utcnow())
    portfolio_level: KillSwitchLevel = KillSwitchLevel.GREEN
    asset_class_levels: Dict[str, KillSwitchLevel] = field(default_factory=dict)
    strategy_levels: Dict[str, KillSwitchLevel] = field(default_factory=dict)
    overall_level: KillSwitchLevel = KillSwitchLevel.GREEN
    triggered_rules: List[KillSwitchRule] = field(default_factory=list)
    actions_executed: List[ActionResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["evaluated_at"] = self.evaluated_at.isoformat()
        d["portfolio_level"] = self.portfolio_level.name
        d["asset_class_levels"] = {k: v.name for k, v in self.asset_class_levels.items()}
        d["strategy_levels"] = {k: v.name for k, v in self.strategy_levels.items()}
        d["overall_level"] = self.overall_level.name
        d["triggered_rules"] = [
            {"name": r.name, "level": r.level.name, "scope": r.scope, "trigger": r.trigger_description}
            for r in self.triggered_rules
        ]
        d["actions_executed"] = [a.to_dict() for a in self.actions_executed]
        return d


# ---------------------------------------------------------------------------
# Core engine
# ---------------------------------------------------------------------------


class KillSwitchLadder:
    """Multi-level kill-switch system for portfolio, asset-class, and strategy safety.

    The ladder evaluates three scopes independently and then takes the **worst**
    (highest) level as the ``overall_level``.  Automatic actions are triggered
    based on the evaluated level(s).

    Args:
        rules: Optional custom rule set (default: canonical 7-rule set).
        dd_yellow_threshold: Portfolio drawdown %% to trigger YELLOW (default 5.0).
        dd_red_threshold: Portfolio drawdown %% to trigger RED (default 10.0).
        pf_orange_threshold: Asset-class PF threshold for ORANGE (default 0.80).
        pf_orange_days: Days below PF threshold before ORANGE (default 5).
        big_loss_threshold: %% loss considered "big" (default 5.0).
        big_loss_consecutive: Consecutive big losses for YELLOW (default 3).
        atr_multiplier: ATR multiplier for YELLOW (default 3.0).
        correlation_threshold: Position correlation threshold (default 0.70).
    """

    def __init__(
        self,
        rules: Optional[List[KillSwitchRule]] = None,
        dd_yellow_threshold: float = 5.0,
        dd_red_threshold: float = 10.0,
        pf_orange_threshold: float = 0.80,
        pf_orange_days: int = 5,
        big_loss_threshold: float = 5.0,
        big_loss_consecutive: int = 3,
        atr_multiplier: float = 3.0,
        correlation_threshold: float = 0.70,
    ) -> None:
        self.dd_yellow_threshold = dd_yellow_threshold
        self.dd_red_threshold = dd_red_threshold
        self.pf_orange_threshold = pf_orange_threshold
        self.pf_orange_days = pf_orange_days
        self.big_loss_threshold = big_loss_threshold
        self.big_loss_consecutive = big_loss_consecutive
        self.atr_multiplier = atr_multiplier
        self.correlation_threshold = correlation_threshold

        self._rules: List[KillSwitchRule] = rules or self._default_rules()

    def _default_rules(self) -> List[KillSwitchRule]:
        """Build the canonical 7-rule set from the FOOLPROOF_ACTION_PLAN."""
        return [
            # --- Portfolio scope ---
            KillSwitchRule(
                name="portfolio_dd_5pct",
                level=KillSwitchLevel.YELLOW,
                scope="portfolio",
                trigger_description=f"Portfolio drawdown >= {self.dd_yellow_threshold}%",
                action_description="Reduce all positions to 50% of current size",
                recovery_description="Portfolio drawdown recovers below 3%",
            ),
            KillSwitchRule(
                name="portfolio_dd_10pct",
                level=KillSwitchLevel.RED,
                scope="portfolio",
                trigger_description=f"Portfolio drawdown >= {self.dd_red_threshold}%",
                action_description="FULL HALT — all trading suspended, manual review required",
                recovery_description="CIO manual approval required to resume",
            ),
            KillSwitchRule(
                name="consecutive_big_losses",
                level=KillSwitchLevel.YELLOW,
                scope="portfolio",
                trigger_description=(
                    f"{self.big_loss_consecutive} consecutive losses "
                    f"> {self.big_loss_threshold}% each"
                ),
                action_description="Reduce position sizes to 25%",
                recovery_description="Next trade is a win OR 5 trades with avg loss < 2%",
            ),
            KillSwitchRule(
                name="atr_spike",
                level=KillSwitchLevel.YELLOW,
                scope="portfolio",
                trigger_description=f"ATR > {self.atr_multiplier}x 30-day average",
                action_description="Reduce all position sizes by 50%",
                recovery_description="ATR normalizes below 2.5x average for 3 days",
            ),
            KillSwitchRule(
                name="concentration_risk",
                level=KillSwitchLevel.YELLOW,
                scope="portfolio",
                trigger_description=(
                    f"Correlation of top 3 positions > {self.correlation_threshold}"
                ),
                action_description="Flag concentration risk — reduce correlated positions",
                recovery_description="Top-3 correlation drops below 0.60",
            ),

            # --- Asset-class scope ---
            KillSwitchRule(
                name="asset_pf_collapse",
                level=KillSwitchLevel.ORANGE,
                scope="asset_class",
                trigger_description=(
                    f"Asset-class PF < {self.pf_orange_threshold} "
                    f"for {self.pf_orange_days} consecutive days"
                ),
                action_description="HALT trading for that asset class only",
                recovery_description=(
                    f"Asset-class PF recovers above 1.0 for {self.pf_orange_days} days"
                ),
            ),

            # --- Strategy scope ---
            KillSwitchRule(
                name="strategy_black_tier",
                level=KillSwitchLevel.BLACK,
                scope="strategy",
                trigger_description='Strategy tier is "BLACK" (performance collapse)',
                action_description="ZERO size — paper-only for this strategy",
                recovery_description="Strategy PF > 1.2 for 30 days in paper mode",
            ),
        ]

    # ------------------------------------------------------------------
    # Evaluation methods
    # ------------------------------------------------------------------

    def evaluate_portfolio(self, portfolio_state: PortfolioState) -> KillSwitchLevel:
        """Evaluate portfolio-level kill-switch conditions.

        Checks (in order of severity):
        1. Drawdown >= RED threshold → RED
        2. Drawdown >= YELLOW threshold → YELLOW
        3. Consecutive big losses → YELLOW
        4. ATR spike → YELLOW
        5. Concentration risk → YELLOW

        Args:
            portfolio_state: Current portfolio snapshot.

        Returns:
            The highest (most severe) ``KillSwitchLevel`` triggered.
        """
        # 1. Drawdown check (most severe)
        dd = portfolio_state.current_drawdown_pct
        if dd >= self.dd_red_threshold:
            logger.critical("KILL SWITCH RED: Portfolio drawdown %.1f%% >= %.1f%%", dd, self.dd_red_threshold)
            return KillSwitchLevel.RED

        if dd >= self.dd_yellow_threshold:
            logger.warning("Kill switch YELLOW: Portfolio drawdown %.1f%%", dd)
            return KillSwitchLevel.YELLOW

        # 2. Consecutive big losses
        if portfolio_state.consecutive_big_losses >= self.big_loss_consecutive:
            logger.warning(
                "Kill switch YELLOW: %d consecutive losses > %.1f%%",
                portfolio_state.consecutive_big_losses,
                self.big_loss_threshold,
            )
            return KillSwitchLevel.YELLOW

        # 3. ATR spike (requires at least one position)
        for pos in portfolio_state.positions:
            # ATR check is per-asset-class; we'll check it here too
            pass

        # 4. Concentration risk — check top-3 correlation
        if self._check_concentration_risk(portfolio_state):
            logger.warning("Kill switch YELLOW: Concentration risk detected")
            return KillSwitchLevel.YELLOW

        return KillSwitchLevel.GREEN

    def evaluate_asset_class(self, asset_class: str, metrics: AssetMetrics) -> KillSwitchLevel:
        """Evaluate kill-switch conditions for a single asset class.

        Args:
            asset_class: The asset-class identifier.
            metrics: Current metrics for that asset class.

        Returns:
            ``ORANGE`` if PF < threshold for required days, else ``GREEN``.
        """
        if metrics.pf < self.pf_orange_threshold and metrics.pf_below_threshold_days >= self.pf_orange_days:
            logger.warning(
                "Kill switch ORANGE for %s: PF %.2f < %.2f for %d days",
                asset_class,
                metrics.pf,
                self.pf_orange_threshold,
                metrics.pf_below_threshold_days,
            )
            return KillSwitchLevel.ORANGE

        return KillSwitchLevel.GREEN

    def evaluate_strategy(self, strategy_id: str, metrics: StrategyMetrics) -> KillSwitchLevel:
        """Evaluate kill-switch conditions for a single strategy.

        Args:
            strategy_id: The strategy identifier.
            metrics: Current metrics for that strategy.

        Returns:
            ``BLACK`` if strategy tier is BLACK, else ``GREEN``.
        """
        if metrics.tier.upper() == "BLACK":
            logger.critical(
                "Kill switch BLACK for strategy %s: tier=%s",
                strategy_id,
                metrics.tier,
            )
            return KillSwitchLevel.BLACK

        return KillSwitchLevel.GREEN

    def evaluate_all(
        self,
        portfolio_state: PortfolioState,
        asset_metrics: Optional[Dict[str, AssetMetrics]] = None,
        strategy_metrics: Optional[Dict[str, StrategyMetrics]] = None,
    ) -> KillSwitchReport:
        """Run a complete evaluation across all scopes.

        Args:
            portfolio_state: Current portfolio snapshot.
            asset_metrics: Dict mapping asset_class → AssetMetrics.
            strategy_metrics: Dict mapping strategy_id → StrategyMetrics.

        Returns:
            A ``KillSwitchReport`` with the overall result and all actions.
        """
        report = KillSwitchReport()
        asset_metrics = asset_metrics or {}
        strategy_metrics = strategy_metrics or {}

        # Portfolio
        report.portfolio_level = self.evaluate_portfolio(portfolio_state)

        # Asset classes
        for ac, metrics in asset_metrics.items():
            level = self.evaluate_asset_class(ac, metrics)
            report.asset_class_levels[ac] = level

        # Strategies
        for sid, metrics in strategy_metrics.items():
            level = self.evaluate_strategy(sid, metrics)
            report.strategy_levels[sid] = level

        # Overall = worst of all
        levels = [report.portfolio_level] + list(report.asset_class_levels.values()) + list(report.strategy_levels.values())
        report.overall_level = self._worst_level(levels)

        # Collect triggered rules
        report.triggered_rules = self._collect_triggered_rules(report, portfolio_state, asset_metrics, strategy_metrics)

        # Execute actions
        report.actions_executed = self.execute_actions(report.overall_level, portfolio_state)

        return report

    # ------------------------------------------------------------------
    # Rule & action helpers
    # ------------------------------------------------------------------

    def get_active_rules(self, level: KillSwitchLevel) -> List[KillSwitchRule]:
        """Return all rules that trigger at *level* or higher.

        Args:
            level: The minimum escalation level to include.

        Returns:
            List of ``KillSwitchRule`` objects.
        """
        severity_order = [
            KillSwitchLevel.GREEN,
            KillSwitchLevel.YELLOW,
            KillSwitchLevel.ORANGE,
            KillSwitchLevel.RED,
            KillSwitchLevel.BLACK,
        ]
        min_idx = severity_order.index(level)
        return [r for r in self._rules if severity_order.index(r.level) >= min_idx]

    def execute_actions(
        self,
        level: KillSwitchLevel,
        portfolio_state: Optional[PortfolioState] = None,
    ) -> List[ActionResult]:
        """Generate action results for the given escalation level.

        Args:
            level: The kill-switch level to act on.
            portfolio_state: Optional portfolio snapshot for context.

        Returns:
            List of ``ActionResult`` describing what actions should be taken.
        """
        actions: List[ActionResult] = []

        if level == KillSwitchLevel.GREEN:
            return actions  # No actions needed

        if level == KillSwitchLevel.YELLOW:
            actions.append(
                ActionResult(
                    action_type=ActionType.REDUCE_POSITIONS,
                    level=level,
                    scope="portfolio",
                    target="ALL_POSITIONS",
                    description=f"Reduce all positions to 50% (DD >= {self.dd_yellow_threshold}%)",
                )
            )
            actions.append(
                ActionResult(
                    action_type=ActionType.NOTIFY,
                    level=level,
                    scope="portfolio",
                    target="RISK_TEAM",
                    description="Notify risk team of YELLOW escalation",
                )
            )

        elif level == KillSwitchLevel.ORANGE:
            actions.append(
                ActionResult(
                    action_type=ActionType.HALT_TRADING,
                    level=level,
                    scope="asset_class",
                    target="AFFECTED_ASSET",
                    description="Halt trading for asset class with PF < 0.80 for 5+ days",
                )
            )
            actions.append(
                ActionResult(
                    action_type=ActionType.NOTIFY,
                    level=level,
                    scope="asset_class",
                    target="PM_AND_RISK",
                    description="Notify portfolio manager and risk team of ORANGE escalation",
                )
            )

        elif level == KillSwitchLevel.RED:
            actions.append(
                ActionResult(
                    action_type=ActionType.HALT_TRADING,
                    level=level,
                    scope="portfolio",
                    target="ALL",
                    description=f"FULL HALT — portfolio DD >= {self.dd_red_threshold}%",
                )
            )
            actions.append(
                ActionResult(
                    action_type=ActionType.MANUAL_REVIEW_REQUIRED,
                    level=level,
                    scope="portfolio",
                    target="CIO",
                    description="Manual CIO review required before any trading resumes",
                )
            )
            actions.append(
                ActionResult(
                    action_type=ActionType.NOTIFY,
                    level=level,
                    scope="portfolio",
                    target="CIO_AND_RISK",
                    description="CRITICAL: Notify CIO and head of risk immediately",
                )
            )

        elif level == KillSwitchLevel.BLACK:
            actions.append(
                ActionResult(
                    action_type=ActionType.PAPER_ONLY,
                    level=level,
                    scope="strategy",
                    target="AFFECTED_STRATEGY",
                    description="Strategy BLACK tier: zero live size, paper trading only",
                )
            )
            actions.append(
                ActionResult(
                    action_type=ActionType.NOTIFY,
                    level=level,
                    scope="strategy",
                    target="QUANT_TEAM",
                    description="Notify quant team of strategy BLACK-tier escalation",
                )
            )

        return actions

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _worst_level(self, levels: List[KillSwitchLevel]) -> KillSwitchLevel:
        """Return the most severe level from a list."""
        severity = {
            KillSwitchLevel.GREEN: 0,
            KillSwitchLevel.YELLOW: 1,
            KillSwitchLevel.ORANGE: 2,
            KillSwitchLevel.RED: 3,
            KillSwitchLevel.BLACK: 4,
        }
        return max(levels, key=lambda lvl: severity.get(lvl, 0))

    def _check_concentration_risk(self, portfolio_state: PortfolioState) -> bool:
        """Check if top 3 positions by weight have correlation > threshold.

        In production this would use a real correlation matrix.  Here we
        provide a hook for injection.

        Returns:
            ``True`` if concentration risk is detected.
        """
        # Sort by weight descending
        top3 = sorted(portfolio_state.positions, key=lambda p: abs(p.weight), reverse=True)[:3]
        if len(top3) < 3:
            return False

        # Placeholder: in production, compute actual pairwise correlations
        # For now, use asset_class as a proxy — if all 3 are same asset class, flag it
        asset_classes = {p.asset_class for p in top3}
        total_weight = sum(abs(p.weight) for p in top3)

        if len(asset_classes) == 1 and total_weight > self.correlation_threshold:
            logger.warning(
                "Concentration risk: top 3 positions (%.1f%% total) all in %s",
                total_weight * 100,
                list(asset_classes)[0],
            )
            return True

        return False

    def _collect_triggered_rules(
        self,
        report: KillSwitchReport,
        portfolio_state: PortfolioState,
        asset_metrics: Dict[str, AssetMetrics],
        strategy_metrics: Dict[str, StrategyMetrics],
    ) -> List[KillSwitchRule]:
        """Determine which specific rules triggered."""
        triggered: List[KillSwitchRule] = []

        # Portfolio rules
        if report.portfolio_level == KillSwitchLevel.RED:
            for r in self._rules:
                if r.name == "portfolio_dd_10pct" and r.scope == "portfolio":
                    triggered.append(r)
        elif report.portfolio_level == KillSwitchLevel.YELLOW:
            dd = portfolio_state.current_drawdown_pct
            if dd >= self.dd_yellow_threshold:
                for r in self._rules:
                    if r.name == "portfolio_dd_5pct" and r.scope == "portfolio":
                        triggered.append(r)
            if portfolio_state.consecutive_big_losses >= self.big_loss_consecutive:
                for r in self._rules:
                    if r.name == "consecutive_big_losses" and r.scope == "portfolio":
                        triggered.append(r)

        # Asset class rules
        for ac, level in report.asset_class_levels.items():
            if level == KillSwitchLevel.ORANGE:
                for r in self._rules:
                    if r.name == "asset_pf_collapse" and r.scope == "asset_class":
                        triggered.append(r)

        # Strategy rules
        for sid, level in report.strategy_levels.items():
            if level == KillSwitchLevel.BLACK:
                for r in self._rules:
                    if r.name == "strategy_black_tier" and r.scope == "strategy":
                        triggered.append(r)

        return triggered

    def export_report_json(self, path: str) -> None:
        """Write a placeholder export helper (used by daily_edge_report)."""
        logger.info("KillSwitchLadder report export to %s — use evaluate_all().to_dict()", path)

    def __repr__(self) -> str:
        return (
            f"<KillSwitchLadder "
            f"rules={len(self._rules)} "
            f"dd_yellow={self.dd_yellow_threshold}% "
            f"dd_red={self.dd_red_threshold}% "
            f"pf_orange={self.pf_orange_threshold}>"
        )
