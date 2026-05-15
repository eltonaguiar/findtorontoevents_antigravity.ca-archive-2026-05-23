"""
Real-Money State Machine — Asset Class Progression Controller
=============================================================

Production-ready state machine governing the lifecycle of each asset class
from BLOCKED through REHAB → OOS_READY → SHADOW → LIVE_ELIGIBLE → LIVE.

Every state transition is protected by GUARD CONDITIONS that must be met
before the transition is allowed.  The machine is designed to run both
manually (CIO approval for LIVE) and automatically (auto_evaluate).

Typical usage::

    from real_money_state_machine import RealMoneyStateMachine, AssetClassState

    rmsm = RealMoneyStateMachine()
    rmsm.register_asset_class("US_TECH")
    result = rmsm.transition("US_TECH", AssetClassState.REHAB)
    print(result.success, result.message)

Author:      Quantitative Engineering
Version:     2.1.0
Last update: 2025-06-18
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Dict, List, Optional, Callable, Any, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class AssetClassState(Enum):
    """Canonical states in the real-money progression pipeline.

n    Each state represents a discrete level of readiness for live capital
    deployment.  Transitions are *uni-directional*; degradation (e.g.
    LIVE → BLOCKED) requires a manual override, not an automatic guard.
    """

    BLOCKED = auto()       # No trading allowed; PF too low / insufficient data
    REHAB = auto()         # Paper trading only; rebuilding edge
    OOS_READY = auto()     # Passed OOS backtest; awaiting safety gate validation
    SHADOW = auto()        # Shadow live trades (tiny size) for real-world validation
    LIVE_ELIGIBLE = auto() # Met all quantitative criteria; awaiting CIO approval
    LIVE = auto()          # Full live capital deployment approved


class TransitionStatus(Enum):
    """Result classification for a single transition attempt."""

    SUCCESS = auto()
    GUARD_VIOLATION = auto()
    ALREADY_IN_STATE = auto()
    INVALID_TARGET = auto()
    MANUAL_APPROVAL_REQUIRED = auto()
    ERROR = auto()


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class GuardCondition:
    """A single predicate that must evaluate to *True* for a transition to proceed.

    Attributes:
        name: Human-readable identifier (e.g. ``"pf_above_1.0"``).
        predicate: Callable that receives the current ``AssetClassRecord`` and
            returns ``True`` when the condition is satisfied.
        description: Long-form explanation shown in rejection messages.
    """

    name: str
    predicate: Callable[["AssetClassRecord"], bool]
    description: str

    def evaluate(self, record: "AssetClassRecord") -> bool:
        """Evaluate the guard predicate against *record*.

        Args:
            record: The asset-class record carrying current metrics.

        Returns:
            ``True`` iff the guard is satisfied.
        """
        try:
            return self.predicate(record)
        except Exception as exc:
            logger.error("Guard %s raised %s", self.name, exc)
            return False


@dataclass
class StateTransition:
    """Defines a permissible edge from ``from_state`` → ``to_state``.

    The transition is only allowed when *all* ``guard_conditions`` evaluate
    to ``True``.  The optional ``requires_manual_approval`` flag forces a
    human gate even when quantitative criteria are met.
    """

    from_state: AssetClassState
    to_state: AssetClassState
    guard_conditions: List[GuardCondition] = field(default_factory=list)
    requires_manual_approval: bool = False
    description: str = ""

    def evaluate_guards(self, record: "AssetClassRecord") -> Tuple[bool, List[str]]:
        """Check every guard condition.

        Returns:
            A 2-tuple: ``(all_passed, list_of_failure_messages)``.
        """
        failures: List[str] = []
        for guard in self.guard_conditions:
            if not guard.evaluate(record):
                failures.append(f"[{guard.name}] {guard.description}")
        return (not failures), failures


@dataclass
class TransitionResult:
    """The outcome of a single transition attempt.

    Attributes:
        asset_class: The asset class that was transitioned (or not).
        from_state: State before the attempt.
        to_state: Requested target state.
        status: Classification of the result.
        message: Human-readable explanation.
        timestamp: When the result was produced (UTC).
        details: Arbitrary extra context (guard failures, approvals, etc.).
    """

    asset_class: str
    from_state: AssetClassState
    to_state: AssetClassState
    status: TransitionStatus
    message: str
    timestamp: datetime = field(default_factory=lambda: datetime.utcnow())
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Serialise to a plain dictionary (JSON-safe)."""
        d = asdict(self)
        d["from_state"] = self.from_state.name
        d["to_state"] = self.to_state.name
        d["status"] = self.status.name
        d["timestamp"] = self.timestamp.isoformat()
        return d


@dataclass
class AssetClassRecord:
    """Mutable record tracking the progression of a single asset class.

    Attributes:
        name: Unique identifier, e.g. ``"US_TECH"`` or ``"FX_G10"``.
        current_state: Present state in the machine.
        state_history: Chronological list of ``(state, entered_at)`` tuples.
        metrics: Free-form dictionary updated by external data pipelines.
            Expected keys (not exhaustive):
                - ``pf`` (float) — Profit factor
                - ``psr`` (float) — Probabilistic Sharpe ratio
                - ``resolved_picks`` (int) — Count of resolved picks
                - ``paper_pf`` (float) — Paper-trading profit factor
                - ``paper_sharpe`` (float) — Paper-trading Sharpe
                - ``shadow_sharpe`` (float) — Shadow-live Sharpe
                - ``backtest_sharpe`` (float) — OOS backtest Sharpe
                - ``safety_gates_tested`` (bool) — All safety mechanisms exercised
                - ``cio_approved`` (bool) — Manual CIO sign-off for LIVE
                - ``capital_allocated`` (bool) — Capital formally allocated
                - ``days_in_state`` (int) — Calendar days in current state
        manual_approvals: Dict mapping state names to approval timestamps.
    """

    name: str
    current_state: AssetClassState = AssetClassState.BLOCKED
    state_history: List[Tuple[AssetClassState, datetime]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    manual_approvals: Dict[str, datetime] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.state_history:
            self.state_history = [(AssetClassState.BLOCKED, datetime.utcnow())]

    @property
    def days_in_current_state(self) -> int:
        """Number of whole calendar days since entering the current state."""
        if not self.state_history:
            return 0
        last_entry = self.state_history[-1][1]
        return (datetime.utcnow() - last_entry).days

    def record_state_entry(self, state: AssetClassState) -> None:
        """Append a new state entry with the current UTC timestamp."""
        self.current_state = state
        self.state_history.append((state, datetime.utcnow()))


# ---------------------------------------------------------------------------
# Core engine
# ---------------------------------------------------------------------------


class RealMoneyStateMachine:
    """Central controller for asset-class progression through the real-money pipeline.

    The machine is initialised with the canonical transition graph and guard
    conditions described in the FOOLPROOF_ACTION_PLAN.  Users register asset
    classes and then either drive transitions manually (``transition()``) or
    let the machine evaluate all guards automatically (``auto_evaluate()``).

    Thread-safety: **NOT** thread-safe.  Wrap external calls in a lock if
    used in a multi-threaded context.

    Args:
        transitions: Optional override of the default transition graph.
    """

    # ------------------------------------------------------------------
    # Built-in guard predicates — staticmethods so they can be used
    # without binding.
    # ------------------------------------------------------------------

    @staticmethod
    def _pf_above_1_0(record: AssetClassRecord) -> bool:
        return record.metrics.get("pf", 0.0) > 1.0

    @staticmethod
    def _min_resolved_picks(record: AssetClassRecord, minimum: int = 20) -> bool:
        return record.metrics.get("resolved_picks", 0) >= minimum

    @staticmethod
    def _days_in_state_at_least(record: AssetClassRecord, days: int) -> bool:
        return record.days_in_current_state >= days

    @staticmethod
    def _paper_pf_above(record: AssetClassRecord, threshold: float = 1.2) -> bool:
        return record.metrics.get("paper_pf", 0.0) > threshold

    @staticmethod
    def _psr_above(record: AssetClassRecord, threshold: float = 0.95) -> bool:
        return record.metrics.get("psr", 0.0) > threshold

    @staticmethod
    def _net_pf_above(record: AssetClassRecord, threshold: float = 1.2) -> bool:
        return record.metrics.get("net_pf", 0.0) > threshold

    @staticmethod
    def _safety_gates_tested(record: AssetClassRecord) -> bool:
        return bool(record.metrics.get("safety_gates_tested", False))

    @staticmethod
    def _shadow_sharpe_ratio_ok(record: AssetClassRecord) -> bool:
        """shadow_sharpe > 0.7 * backtest_sharpe"""
        shadow = record.metrics.get("shadow_sharpe", 0.0)
        backtest = record.metrics.get("backtest_sharpe", 0.0)
        if backtest <= 0:
            return False
        return shadow > 0.7 * backtest

    @staticmethod
    def _cio_approved(record: AssetClassRecord) -> bool:
        return bool(record.metrics.get("cio_approved", False))

    @staticmethod
    def _capital_allocated(record: AssetClassRecord) -> bool:
        return bool(record.metrics.get("capital_allocated", False))

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def __init__(self, transitions: Optional[List[StateTransition]] = None) -> None:
        self._registry: Dict[str, AssetClassRecord] = {}
        self._transitions: List[StateTransition] = transitions or self._default_transitions()

    def _default_transitions(self) -> List[StateTransition]:
        """Build the canonical transition graph with quantitative guards."""
        return [
            # 1) BLOCKED → REHAB
            StateTransition(
                from_state=AssetClassState.BLOCKED,
                to_state=AssetClassState.REHAB,
                guard_conditions=[
                    GuardCondition(
                        name="pf_above_1.0",
                        predicate=self._pf_above_1_0,
                        description="Profit factor must be > 1.0 (no-edge filter)",
                    ),
                    GuardCondition(
                        name="min_20_picks",
                        predicate=lambda r: self._min_resolved_picks(r, 20),
                        description="At least 20 resolved picks required for statistical significance",
                    ),
                    GuardCondition(
                        name="min_14_days_blocked",
                        predicate=lambda r: self._days_in_state_at_least(r, 14),
                        description="Must remain BLOCKED for minimum 14 days to prevent churn",
                    ),
                ],
                description=(
                    "Asset class demonstrates basic edge (PF>1.0) with sufficient "
                    "sample size.  Graduate to paper-trading rehabilitation."
                ),
            ),

            # 2) REHAB → OOS_READY
            StateTransition(
                from_state=AssetClassState.REHAB,
                to_state=AssetClassState.OOS_READY,
                guard_conditions=[
                    GuardCondition(
                        name="paper_pf_above_1.2",
                        predicate=lambda r: self._paper_pf_above(r, 1.2),
                        description="Paper-trade profit factor must exceed 1.2",
                    ),
                    GuardCondition(
                        name="min_30_days_rehab",
                        predicate=lambda r: self._days_in_state_at_least(r, 30),
                        description="Minimum 30-day paper-trading observation window",
                    ),
                    GuardCondition(
                        name="psr_above_0.95",
                        predicate=lambda r: self._psr_above(r, 0.95),
                        description="Probabilistic Sharpe ratio must exceed 0.95 (high confidence)",
                    ),
                ],
                description=(
                    "Paper-trading phase complete.  Strategy shows consistent edge "
                    "with high statistical confidence.  Ready for OOS validation."
                ),
            ),

            # 3) OOS_READY → SHADOW
            StateTransition(
                from_state=AssetClassState.OOS_READY,
                to_state=AssetClassState.SHADOW,
                guard_conditions=[
                    GuardCondition(
                        name="net_pf_above_1.2",
                        predicate=lambda r: self._net_pf_above(r, 1.2),
                        description="Net-of-cost profit factor must exceed 1.2 (friction-adjusted)",
                    ),
                    GuardCondition(
                        name="safety_gates_tested",
                        predicate=self._safety_gates_tested,
                        description="All kill-switch and circuit-breaker gates must be exercised",
                    ),
                ],
                description=(
                    "OOS backtest passes net-of-costs.  Safety architecture validated.  "
                    "Begin shadow-live trading at minimal size."
                ),
            ),

            # 4) SHADOW → LIVE_ELIGIBLE
            StateTransition(
                from_state=AssetClassState.SHADOW,
                to_state=AssetClassState.LIVE_ELIGIBLE,
                guard_conditions=[
                    GuardCondition(
                        name="min_30_days_shadow",
                        predicate=lambda r: self._days_in_state_at_least(r, 30),
                        description="Minimum 30-day shadow-live observation period",
                    ),
                    GuardCondition(
                        name="shadow_sharpe_ratio_ok",
                        predicate=self._shadow_sharpe_ratio_ok,
                        description=(
                            "Live Sharpe must exceed 70% of backtest Sharpe — "
                            "prevents degradation in real-market conditions"
                        ),
                    ),
                ],
                description=(
                    "Shadow-live performance confirms backtest edge transfers to real "
                    "execution.  Awaiting manual CIO approval for capital deployment."
                ),
            ),

            # 5) LIVE_ELIGIBLE → LIVE  (manual gate)
            StateTransition(
                from_state=AssetClassState.LIVE_ELIGIBLE,
                to_state=AssetClassState.LIVE,
                guard_conditions=[
                    GuardCondition(
                        name="cio_approved",
                        predicate=self._cio_approved,
                        description="Chief Investment Officer must formally approve live trading",
                    ),
                    GuardCondition(
                        name="capital_allocated",
                        predicate=self._capital_allocated,
                        description="Risk capital must be formally allocated to this asset class",
                    ),
                ],
                requires_manual_approval=True,
                description=(
                    "All quantitative criteria satisfied.  Final human gate before "
                    "live capital deployment."
                ),
            ),
        ]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register_asset_class(self, name: str, initial_metrics: Optional[Dict[str, Any]] = None) -> AssetClassRecord:
        """Add a new asset class to the machine in the ``BLOCKED`` state.

        Args:
            name: Unique asset-class identifier.
            initial_metrics: Optional seed metrics.

        Returns:
            The newly created ``AssetClassRecord``.

        Raises:
            ValueError: If *name* is already registered.
        """
        if name in self._registry:
            raise ValueError(f"Asset class '{name}' is already registered.")
        record = AssetClassRecord(name=name, metrics=initial_metrics or {})
        self._registry[name] = record
        logger.info("Registered asset class %s in state %s", name, record.current_state.name)
        return record

    def get_record(self, asset_class: str) -> Optional[AssetClassRecord]:
        """Retrieve the ``AssetClassRecord`` for *asset_class*, or ``None``."""
        return self._registry.get(asset_class)

    def update_metrics(self, asset_class: str, metrics: Dict[str, Any]) -> None:
        """Merge new metrics into an existing asset-class record.

        Args:
            asset_class: Target asset class.
            metrics: Dictionary merged into the existing metrics dict.

        Raises:
            KeyError: If *asset_class* is not registered.
        """
        record = self._registry[asset_class]
        record.metrics.update(metrics)
        logger.debug("Updated metrics for %s: %s", asset_class, metrics)

    def transition(self, asset_class: str, target_state: AssetClassState) -> TransitionResult:
        """Attempt to move *asset_class* to *target_state*.

        The method:
        1. Verifies the asset class is registered.
        2. Finds a registered transition matching current → target state.
        3. Evaluates all guard conditions.
        4. If guards pass and no manual approval is required, executes the transition.

        Args:
            asset_class: Registered asset-class name.
            target_state: Desired destination state.

        Returns:
            A ``TransitionResult`` describing the outcome.
        """
        record = self._registry.get(asset_class)
        if record is None:
            return TransitionResult(
                asset_class=asset_class,
                from_state=AssetClassState.BLOCKED,
                to_state=target_state,
                status=TransitionStatus.ERROR,
                message=f"Asset class '{asset_class}' is not registered.",
            )

        from_state = record.current_state

        # Already there?
        if from_state == target_state:
            return TransitionResult(
                asset_class=asset_class,
                from_state=from_state,
                to_state=target_state,
                status=TransitionStatus.ALREADY_IN_STATE,
                message=f"Asset class '{asset_class}' is already in {target_state.name}.",
            )

        # Find matching transition definition
        trans_def = None
        for t in self._transitions:
            if t.from_state == from_state and t.to_state == target_state:
                trans_def = t
                break

        if trans_def is None:
            return TransitionResult(
                asset_class=asset_class,
                from_state=from_state,
                to_state=target_state,
                status=TransitionStatus.INVALID_TARGET,
                message=f"No transition defined from {from_state.name} to {target_state.name}.",
                details={"valid_targets": [t.to_state.name for t in self._transitions if t.from_state == from_state]},
            )

        # Evaluate guards
        passed, failures = trans_def.evaluate_guards(record)
        if not passed:
            return TransitionResult(
                asset_class=asset_class,
                from_state=from_state,
                to_state=target_state,
                status=TransitionStatus.GUARD_VIOLATION,
                message=f"Guard conditions failed for {from_state.name} → {target_state.name}.",
                details={"failures": failures},
            )

        # Manual approval gate?
        if trans_def.requires_manual_approval:
            if target_state.name not in record.manual_approvals:
                return TransitionResult(
                    asset_class=asset_class,
                    from_state=from_state,
                    to_state=target_state,
                    status=TransitionStatus.MANUAL_APPROVAL_REQUIRED,
                    message=(
                        f"Transition {from_state.name} → {target_state.name} requires "
                        f"manual approval.  Use approve_manual_gate() to record sign-off."
                    ),
                )

        # Execute transition
        record.record_state_entry(target_state)
        logger.info(
            "Transitioned %s: %s → %s", asset_class, from_state.name, target_state.name
        )
        return TransitionResult(
            asset_class=asset_class,
            from_state=from_state,
            to_state=target_state,
            status=TransitionStatus.SUCCESS,
            message=f"Successfully transitioned {asset_class} to {target_state.name}.",
            details={"transition_description": trans_def.description},
        )

    def approve_manual_gate(self, asset_class: str, state: AssetClassState, approver: str = "CIO") -> None:
        """Record manual approval for a gate that requires it.

        Args:
            asset_class: Target asset class.
            state: The state being approved for entry.
            approver: Identifier of the approving party.

        Raises:
            KeyError: If *asset_class* is not registered.
        """
        record = self._registry[asset_class]
        record.manual_approvals[state.name] = datetime.utcnow()
        logger.info("Manual approval recorded for %s → %s by %s", asset_class, state.name, approver)

    def get_eligible_transitions(self, asset_class: str) -> List[StateTransition]:
        """Return all transitions whose guard conditions currently pass.

        This is useful for UI dashboards that want to show "available actions"
        for each asset class.

        Args:
            asset_class: Registered asset-class name.

        Returns:
            List of ``StateTransition`` objects whose guards evaluate to ``True``.

        Raises:
            KeyError: If *asset_class* is not registered.
        """
        record = self._registry[asset_class]
        eligible: List[StateTransition] = []
        for t in self._transitions:
            if t.from_state != record.current_state:
                continue
            passed, _ = t.evaluate_guards(record)
            if passed:
                eligible.append(t)
        return eligible

    def get_status_report(self) -> Dict[str, Any]:
        """Generate a snapshot of every registered asset class.

        Returns:
            Dictionary keyed by asset-class name with sub-dicts containing
            ``current_state``, ``days_in_state``, ``metrics``, and
            ``eligible_transition_count``.
        """
        report: Dict[str, Any] = {}
        for name, record in self._registry.items():
            eligible = self.get_eligible_transitions(name)
            report[name] = {
                "current_state": record.current_state.name,
                "days_in_current_state": record.days_in_current_state,
                "metrics": record.metrics,
                "state_history": [
                    {"state": s.name, "entered_at": t.isoformat()} for s, t in record.state_history
                ],
                "eligible_transition_count": len(eligible),
                "eligible_targets": [t.to_state.name for t in eligible],
            }
        return report

    def auto_evaluate(self) -> List[TransitionResult]:
        """Evaluate every asset class for automatic promotion.

        For each asset class, check every outgoing transition from its current
        state.  If guards pass (and no manual approval is required), execute
        the transition automatically.

        Returns:
            A list of ``TransitionResult`` objects — one per evaluated
            transition attempt.  Filter by ``result.status`` to find successes.
        """
        results: List[TransitionResult] = []
        for name in self._registry:
            record = self._registry[name]
            for t in self._transitions:
                if t.from_state != record.current_state:
                    continue
                # Skip manual-approval transitions in auto-evaluate
                if t.requires_manual_approval:
                    continue
                result = self.transition(name, t.to_state)
                results.append(result)
                # If we successfully transitioned, stop evaluating further
                # transitions for this asset class in this pass
                if result.status == TransitionStatus.SUCCESS:
                    break
        return results

    def export_report_json(self, path: str) -> None:
        """Write the current status report to a JSON file.

        Args:
            path: Destination file path.
        """
        report = self.get_status_report()
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, default=str)
        logger.info("Status report exported to %s", path)

    def __repr__(self) -> str:
        return (
            f"<RealMoneyStateMachine "
            f"assets={len(self._registry)} "
            f"transitions={len(self._transitions)}>"
        )
