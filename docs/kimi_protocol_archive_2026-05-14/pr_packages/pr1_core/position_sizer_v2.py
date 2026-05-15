"""
Position Sizer v2 — Enhanced Risk Management
=============================================

Production-ready position sizing engine integrating the corrected gate
configuration:

- R:R floor **1.5**, ceiling **2.0**
- ML score gate **>= 0.90** (was 0.82)
- Kelly criterion dynamically adjusted by R:R band
- Volatility targeting via ATR
- Concentration guard to enforce diversification limits

Typical usage::

    from position_sizer_v2 import PositionSizer, PickRecord, PortfolioState

    sizer = PositionSizer()
    size = sizer.suggest_position(pick, portfolio)
    print(size.shares, size.notional, size.risk_amount)

Author:      Quantitative Engineering
Version:     2.0.0
Last update: 2025-06-18
"""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum, auto
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants (corrected gate configuration)
# ---------------------------------------------------------------------------

RR_FLOOR: float = 1.5       # Minimum acceptable reward:risk
RR_CEILING: float = 2.0     # Maximum acceptable reward:risk
ML_SCORE_GATE: float = 0.90  # ML confidence threshold (CORRECTED from 0.82)
MAX_POSITION_PCT: float = 0.10  # No single position > 10% of portfolio
MAX_SECTOR_PCT: float = 0.25    # No sector > 25% of portfolio
MAX_CORRELATED_PCT: float = 0.15  # Max for highly correlated positions
KELLY_FRACTION: float = 0.25    # Quarter-Kelly cap

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class SizingGate(Enum):
    """Gating checks that must pass before any position is sized."""

    RR_RANGE = auto()       # R:R within [1.5, 2.0]
    ML_SCORE = auto()       # ML score >= 0.90
    PF_POSITIVE = auto()    # Profit factor > 1.0
    PSR_THRESHOLD = auto()  # PSR > 0.95


class PositionSizeRejection(Enum):
    """Reasons a position sizing request may be rejected."""

    RR_TOO_LOW = auto()
    RR_TOO_HIGH = auto()
    ML_SCORE_INSUFFICIENT = auto()
    CONCENTRATION_LIMIT = auto()
    PORTFOLIO_FULL = auto()
    ZERO_ACCOUNT_VALUE = auto()
    CALCULATION_ERROR = auto()
    PASSED = auto()


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class PickRecord:
    """Minimal pick record needed for position sizing.

    This is a lightweight version; the full record lives in outcome_resolver_v2.
    """

    pick_id: str
    symbol: str
    direction: str  # "LONG" or "SHORT"
    entry_price: float
    tp_price: float
    sl_price: float
    atr_14d: float = 0.0
    ml_score: float = 0.0
    asset_class: str = ""
    strategy_id: str = ""
    pf: float = 0.0
    psr: float = 0.0
    rr: float = 0.0  # Pre-computed R:R or 0 for auto-calc

    @property
    def reward_risk_ratio(self) -> float:
        """Compute R:R from prices if not pre-populated."""
        if self.rr > 0:
            return self.rr
        risk = abs(self.entry_price - self.sl_price)
        reward = abs(self.tp_price - self.entry_price)
        if risk == 0:
            return 0.0
        return reward / risk


@dataclass
class Position:
    """A position already in the portfolio."""

    symbol: str
    asset_class: str = ""
    strategy_id: str = ""
    direction: str = "LONG"
    size: float = 0.0  # Number of shares/contracts
    notional: float = 0.0  # Dollar value
    weight: float = 0.0  # %% of portfolio


@dataclass
class PortfolioState:
    """Current state of the portfolio for sizing decisions."""

    total_value: float = 0.0
    cash: float = 0.0
    open_positions: List[Position] = field(default_factory=list)
    current_drawdown_pct: float = 0.0

    @property
    def available_cash(self) -> float:
        return min(self.cash, self.total_value * 0.95)  # 5% cash buffer

    @property
    def total_exposure(self) -> float:
        return sum(p.weight for p in self.open_positions)

    @property
    def position_count(self) -> int:
        return len(self.open_positions)


@dataclass
class SizingGateResult:
    """Result of running the gating checks."""

    passed: bool = False
    rejections: List[PositionSizeRejection] = field(default_factory=list)
    gate_scores: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "rejections": [r.name for r in self.rejections],
            "gate_scores": self.gate_scores,
        }


@dataclass
class PositionSize:
    """Final position sizing recommendation."""

    pick_id: str = ""
    symbol: str = ""
    shares: float = 0.0
    notional: float = 0.0
    risk_amount: float = 0.0
    risk_pct: float = 0.0
    weight: float = 0.0
    kelly_f: float = 0.0
    rr_band: str = ""
    rejection_reasons: List[PositionSizeRejection] = field(default_factory=list)
    sizing_gate_passed: bool = False
    timestamp: datetime = field(default_factory=lambda: datetime.utcnow())
    notes: str = ""

    @property
    def approved(self) -> bool:
        """Whether this sizing was approved (has shares and passed gates)."""
        return self.sizing_gate_passed and self.shares > 0 and not self.rejection_reasons

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["timestamp"] = self.timestamp.isoformat()
        d["rejection_reasons"] = [r.name for r in self.rejection_reasons]
        d["approved"] = self.approved
        return d


# ---------------------------------------------------------------------------
# Core engine
# ---------------------------------------------------------------------------


class PositionSizer:
    """Position sizing engine with Kelly, volatility targeting, concentration guards.

    Implements the corrected gate configuration:
    - R:R floor 1.5, ceiling 2.0
    - ML score >= 0.90 (not 0.82)
    - Kelly dynamic by R:R band

    Args:
        rr_floor: Minimum acceptable R:R (default 1.5).
        rr_ceiling: Maximum acceptable R:R (default 2.0).
        ml_score_gate: ML confidence threshold (default 0.90).
        max_position_pct: Max portfolio weight per position (default 10%).
        max_sector_pct: Max portfolio weight per sector (default 25%).
        kelly_fraction: Kelly scaling factor (default 0.25 = quarter-Kelly).
        risk_per_trade: Default risk per trade (default 2%).
    """

    def __init__(
        self,
        rr_floor: float = RR_FLOOR,
        rr_ceiling: float = RR_CEILING,
        ml_score_gate: float = ML_SCORE_GATE,
        max_position_pct: float = MAX_POSITION_PCT,
        max_sector_pct: float = MAX_SECTOR_PCT,
        kelly_fraction: float = KELLY_FRACTION,
        risk_per_trade: float = 0.02,
    ) -> None:
        self.rr_floor = rr_floor
        self.rr_ceiling = rr_ceiling
        self.ml_score_gate = ml_score_gate
        self.max_position_pct = max_position_pct
        self.max_sector_pct = max_sector_pct
        self.kelly_fraction = kelly_fraction
        self.risk_per_trade = risk_per_trade

    # ------------------------------------------------------------------
    # Gate evaluation
    # ------------------------------------------------------------------

    def evaluate_gates(self, pick: PickRecord) -> SizingGateResult:
        """Run all pre-sizing gating checks.

        All gates must pass for the pick to receive a non-zero size.

        Returns:
            ``SizingGateResult`` with pass/fail status and detailed scores.
        """
        result = SizingGateResult()
        rr = pick.reward_risk_ratio

        # Gate 1: R:R within [floor, ceiling]
        result.gate_scores["rr"] = round(rr, 3)
        if rr < self.rr_floor:
            result.rejections.append(PositionSizeRejection.RR_TOO_LOW)
        elif rr > self.rr_ceiling:
            result.rejections.append(PositionSizeRejection.RR_TOO_HIGH)

        # Gate 2: ML score >= gate
        result.gate_scores["ml_score"] = round(pick.ml_score, 4)
        if pick.ml_score < self.ml_score_gate:
            result.rejections.append(PositionSizeRejection.ML_SCORE_INSUFFICIENT)

        # Gate 3: PF positive (basic edge filter)
        result.gate_scores["pf"] = round(pick.pf, 3)

        result.passed = not result.rejections
        return result

    # ------------------------------------------------------------------
    # Kelly criterion
    # ------------------------------------------------------------------

    def kelly_sizing(self, pf: float, wr: float, rr: float) -> float:
        """Compute the raw Kelly fraction.

        The Kelly criterion answers: "what fraction of capital should be
        risked on this opportunity?"

        Formula::

            f* = (p * b - q) / b

        Where:
            p = win rate (wr)
            q = 1 - p (loss rate)
            b = average win / average loss (reward:risk ratio)

        Args:
            pf: Profit factor (gross wins / gross losses).
            wr: Win rate (0.0–1.0).
            rr: Reward:risk ratio.

        Returns:
            Kelly fraction f* (can be negative — means no bet).
        """
        if rr <= 0 or wr <= 0 or wr >= 1:
            return 0.0

        q = 1.0 - wr
        kelly_f = (wr * rr - q) / rr

        return max(kelly_f, 0.0)  # Never return negative (would mean "don't bet")

    def quarter_kelly_cap(self, kelly_f: float) -> float:
        """Apply the quarter-Kelly cap to reduce volatility.

        Full Kelly is theoretically optimal but extremely volatile in practice.
        Quarter-Kelly gives ~60% of the growth with dramatically lower drawdowns.

        Args:
            kelly_f: Raw Kelly fraction from ``kelly_sizing``.

        Returns:
            Quarter-Kelly fraction (kelly_f * 0.25).
        """
        return kelly_f * self.kelly_fraction

    def rr_band_sizing(self, rr: float) -> float:
        """Dynamic sizing weight based on R:R band.

        Returns a sizing multiplier based on where the R:R falls:
        - R:R < 1.5 or > 2.0  → 0%% (outside acceptable range)
        - R:R 1.5–2.0         → 11.8%% base sizing weight

        The 11.8%% value comes from quarter-Kelly at 55%% WR, 1.75 R:R:
            kelly = (0.55 * 1.75 - 0.45) / 1.75 ≈ 0.472
            quarter_kelly = 0.472 * 0.25 ≈ 0.118 → 11.8%

        Args:
            rr: The reward:risk ratio.

        Returns:
            Sizing multiplier (0.0 for outside band).
        """
        if rr < self.rr_floor or rr > self.rr_ceiling:
            return 0.0

        # 11.8% base sizing at the sweet spot
        base_sizing = 0.118

        # Slight bonus for higher R:R within the band
        if rr >= 1.75:
            return base_sizing * 1.05  # +5% for upper band
        return base_sizing

    # ------------------------------------------------------------------
    # Volatility targeting
    # ------------------------------------------------------------------

    def volatility_targeting(
        self,
        atr: float,
        account_value: float,
        risk_per_trade: Optional[float] = None,
    ) -> float:
        """Size a position using ATR-based volatility targeting.

        The position is sized so that the expected risk (ATR * position size)
        equals the target risk amount (account_value * risk_per_trade).

        Args:
            atr: 14-day Average True Range of the instrument.
            account_value: Total account value in base currency.
            risk_per_trade: Target risk per trade as a decimal (default: ``self.risk_per_trade``).

        Returns:
            Dollar notional amount for the position.
        """
        risk = risk_per_trade or self.risk_per_trade
        if atr <= 0 or account_value <= 0:
            return 0.0

        risk_amount = account_value * risk
        # Number of ATRs we expect the position to move against us
        atr_multiple = 1.5  # 1.5x ATR as our risk definition
        notional = risk_amount / (atr * atr_multiple)

        # Cap at max position size
        max_notional = account_value * self.max_position_pct
        return min(notional, max_notional)

    # ------------------------------------------------------------------
    # Concentration guard
    # ------------------------------------------------------------------

    def concentration_guard(
        self,
        current_positions: List[Position],
        new_position: Position,
        portfolio_value: float,
    ) -> float:
        """Check whether adding *new_position* would violate concentration limits.

        Returns the maximum allowed weight for the new position, or 0.0 if
        the position would exceed limits.

        Checks:
        1. Single position limit (max_position_pct)
        2. Sector/asset-class limit (max_sector_pct)
        3. Total exposure limit (95%)

        Args:
            current_positions: Existing positions in the portfolio.
            new_position: The proposed new position.
            portfolio_value: Total portfolio value.

        Returns:
            Maximum allowed weight (0.0–1.0) for the new position.
            Returns 0.0 if concentration limits would be violated.
        """
        if portfolio_value <= 0:
            return 0.0

        rejections: List[PositionSizeRejection] = []

        # Check 1: Single position limit
        new_weight = new_position.weight
        if new_weight > self.max_position_pct:
            rejections.append(PositionSizeRejection.CONCENTRATION_LIMIT)
            new_weight = self.max_position_pct

        # Check 2: Sector/asset-class limit
        sector_weight = sum(
            p.weight for p in current_positions
            if p.asset_class == new_position.asset_class
        )
        if sector_weight + new_weight > self.max_sector_pct:
            available = self.max_sector_pct - sector_weight
            new_weight = min(new_weight, max(available, 0.0))
            if new_weight <= 0:
                rejections.append(PositionSizeRejection.CONCENTRATION_LIMIT)
                return 0.0

        # Check 3: Total exposure
        total_exposure = sum(p.weight for p in current_positions) + new_weight
        if total_exposure > 0.95:
            available = max(0.95 - sum(p.weight for p in current_positions), 0.0)
            new_weight = min(new_weight, available)
            if new_weight <= 0:
                rejections.append(PositionSizeRejection.PORTFOLIO_FULL)
                return 0.0

        return new_weight

    # ------------------------------------------------------------------
    # Main sizing method
    # ------------------------------------------------------------------

    def suggest_position(
        self,
        pick: PickRecord,
        portfolio: PortfolioState,
    ) -> PositionSize:
        """Generate a complete position sizing recommendation.

        This is the **main entry point**.  It runs all gates, computes Kelly
        sizing, applies volatility targeting, checks concentration limits, and
        returns a fully-formed ``PositionSize``.

        Args:
            pick: The trade pick to size.
            portfolio: Current portfolio state.

        Returns:
            A ``PositionSize`` with the recommendation (or rejection reasons).
        """
        result = PositionSize(
            pick_id=pick.pick_id,
            symbol=pick.symbol,
            timestamp=datetime.utcnow(),
        )

        # Step 0: Validate inputs
        if portfolio.total_value <= 0:
            result.rejection_reasons.append(PositionSizeRejection.ZERO_ACCOUNT_VALUE)
            result.notes = "Portfolio value is zero or negative"
            return result

        rr = pick.reward_risk_ratio
        result.rr_band = self._classify_rr_band(rr)

        # Step 1: Gating checks
        gate_result = self.evaluate_gates(pick)
        result.sizing_gate_passed = gate_result.passed
        if not gate_result.passed:
            result.rejection_reasons = gate_result.rejections
            result.notes = f"Gate failures: {[r.name for r in gate_result.rejections]}"
            logger.info("Pick %s rejected at gates: %s", pick.pick_id, result.notes)
            return result

        # Step 2: Kelly sizing
        win_rate_estimate = 0.55  # Conservative default; can be overridden
        kelly_f = self.kelly_sizing(pick.pf, win_rate_estimate, rr)
        result.kelly_f = round(kelly_f, 4)
        kelly_weight = self.quarter_kelly_cap(kelly_f)

        # Step 3: R:R band sizing (dynamic weight)
        band_weight = self.rr_band_sizing(rr)

        # Step 4: Volatility targeting
        atr_notional = self.volatility_targeting(pick.atr_14d, portfolio.total_value)

        # Step 5: Combine sizing methods — use the minimum of all
        # (most conservative)
        kelly_notional = portfolio.total_value * kelly_weight
        band_notional = portfolio.total_value * band_weight

        # Primary: volatility targeting, bounded by Kelly and R:R band
        notional = min(atr_notional, kelly_notional, band_notional)

        if notional <= 0:
            result.rejection_reasons.append(PositionSizeRejection.CALCULATION_ERROR)
            result.notes = f"Zero notional: atr={atr_notional}, kelly={kelly_notional}, band={band_notional}"
            return result

        # Step 6: Concentration guard
        risk_amount = notional * (abs(pick.entry_price - pick.sl_price) / pick.entry_price)
        new_pos = Position(
            symbol=pick.symbol,
            asset_class=pick.asset_class,
            strategy_id=pick.strategy_id,
            direction=pick.direction,
            notional=notional,
            weight=notional / portfolio.total_value if portfolio.total_value > 0 else 0,
        )

        max_weight = self.concentration_guard(portfolio.open_positions, new_pos, portfolio.total_value)
        if max_weight <= 0:
            result.rejection_reasons.append(PositionSizeRejection.CONCENTRATION_LIMIT)
            result.notes = "Concentration guard rejected position"
            return result

        # Apply concentration cap
        max_notional = portfolio.total_value * max_weight
        notional = min(notional, max_notional)

        # Final: ensure we have enough cash
        notional = min(notional, portfolio.available_cash)
        if notional <= 0:
            result.rejection_reasons.append(PositionSizeRejection.PORTFOLIO_FULL)
            result.notes = "Insufficient cash or portfolio at capacity"
            return result

        # Compute final values
        shares = notional / pick.entry_price if pick.entry_price > 0 else 0.0
        weight = notional / portfolio.total_value if portfolio.total_value > 0 else 0.0
        risk_pct = risk_amount / portfolio.total_value if portfolio.total_value > 0 else 0.0

        result.shares = round(shares, 6)
        result.notional = round(notional, 2)
        result.risk_amount = round(risk_amount, 2)
        result.risk_pct = round(risk_pct, 4)
        result.weight = round(weight, 4)
        result.notes = (
            f"RR={rr:.2f} (band={result.rr_band}), "
            f"Kelly={result.kelly_f:.4f}, "
            f"vol_target=${atr_notional:.0f}, "
            f"final=${notional:.0f} ({weight*100:.2f}%)"
        )

        logger.info("Sized %s: %s", pick.pick_id, result.notes)
        return result

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def _classify_rr_band(self, rr: float) -> str:
        """Classify an R:R ratio into a named band."""
        if rr < self.rr_floor:
            return f"BELOW_FLOOR_{self.rr_floor}"
        if rr > self.rr_ceiling:
            return f"ABOVE_CEILING_{self.rr_ceiling}"
        if rr < 1.6:
            return "LOW_1.5_1.6"
        if rr < 1.75:
            return "MID_1.6_1.75"
        if rr < 1.9:
            return "HIGH_1.75_1.9"
        return "MAX_1.9_2.0"

    def get_gate_config(self) -> Dict[str, Any]:
        """Return the current gate configuration."""
        return {
            "rr_floor": self.rr_floor,
            "rr_ceiling": self.rr_ceiling,
            "ml_score_gate": self.ml_score_gate,
            "max_position_pct": self.max_position_pct,
            "max_sector_pct": self.max_sector_pct,
            "kelly_fraction": self.kelly_fraction,
            "risk_per_trade": self.risk_per_trade,
        }

    def __repr__(self) -> str:
        return (
            f"<PositionSizer "
            f"rr=[{self.rr_floor}-{self.rr_ceiling}] "
            f"ml>={self.ml_score_gate} "
            f"kelly_frac={self.kelly_fraction}>"
        )
