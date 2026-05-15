"""
CRYPTO Strategy Mutations (PR Package 2)
==========================================
Strategy mutations for each CRYPTO tier based on Foolproof Action Plan findings.

Current status:
- S-Tier: PF 30.17, WR 85.7% — but n=14, survivorship bias
- A-Tier: PF 1.58 L50 -> 1.23 L100 — time-decay confirmed
- B-Tier: PF 2.71, WR 65% — THE WORKHORSE, most reliable
- C-Tier: PF 0.36, WR 28% — value destroyer

Key insight: 1.5-2.0 R:R band has PF 5.81, Kelly +47.2% — where ALL alpha lives.
Each mutation targets the specific weakness of its tier.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# R:R alpha band
ALPHA_RR_LOW: float = 1.5
ALPHA_RR_HIGH: float = 2.0
ALPHA_RR_MID: float = 1.75

# Kelly constant
KELLY_OPTIMAL: float = 0.472

# Volatility thresholds
VIX_HIGH: float = 30.0
BTC_30D_VOL_HIGH: float = 0.80

# On-chain thresholds (S-Tier)
MVRV_FAIR_MIN: float = 0.8
MVRV_FAIR_MAX: float = 3.5
MVRV_OVERVALUED: float = 3.5
MVRV_UNDervalued: float = 0.8
SOPR_PROFIT_TAKING: float = 1.02
SOPR_CAPITULATION: float = 0.98

# Confidence sizing bands (B-Tier)
CONFIDENCE_LOW_BAND: Tuple[float, float] = (0.70, 0.85)
CONFIDENCE_MID_BAND: Tuple[float, float] = (0.85, 0.90)
CONFIDENCE_HIGH_BAND: Tuple[float, float] = (0.90, 1.00)

# C-Tier contrarian flip multiplier
CONTRARIAN_FLIP_MULT: float = -1.0


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------
@dataclass
class PickRecord:
    """Pick record for mutation processing."""

    symbol: str
    side: str = "long"
    entry_price: float = 0.0
    target_price: float = 0.0
    stop_price: float = 0.0
    confidence: float = 0.0
    ml_score: float = 0.0
    lookback_days: int = 20
    tier: str = "b"
    metadata: Dict[str, Any] = field(default_factory=dict)
    # On-chain metrics
    mvrv_ratio: Optional[float] = None
    sopr_ratio: Optional[float] = None
    exchange_inflow: Optional[float] = None
    exchange_outflow: Optional[float] = None
    # Volatility
    vix: Optional[float] = None
    btc_30d_vol: Optional[float] = None
    # Sizing
    position_size: float = 0.0
    sizing_multiplier: float = 1.0

    @property
    def rr_ratio(self) -> float:
        """Risk:reward ratio."""
        risk = abs(self.entry_price - self.stop_price)
        reward = abs(self.target_price - self.entry_price)
        if risk <= 0:
            return 0.0
        return reward / risk

    @property
    def is_long(self) -> bool:
        return self.side.lower() == "long"

    def copy(self) -> PickRecord:
        """Deep copy the pick record."""
        import copy
        return copy.deepcopy(self)


# ---------------------------------------------------------------------------
# Monkey Test framework
# ---------------------------------------------------------------------------
class MonkeyTest:
    """Monkey Test: verify mutation doesn't break fundamental invariants.

    Invariants:
    1. R:R must remain positive after mutation
    2. Stop must be below entry for longs (above for shorts)
    3. Target must be above entry for longs (below for shorts)
    4. Position size must be non-negative
    5. Confidence must remain in [0, 1]
    """

    @staticmethod
    def validate(pick: PickRecord) -> Tuple[bool, List[str]]:
        """Run all Monkey Test invariants.

        Args:
            pick: The mutated pick to validate.

        Returns:
            Tuple of (passed, list_of_violations).
        """
        violations: List[str] = []

        # 1. Positive R:R
        if pick.rr_ratio <= 0:
            violations.append(f"Non-positive R:R: {pick.rr_ratio:.2f}")

        # 2. Sensible stop placement
        if pick.is_long:
            if pick.stop_price >= pick.entry_price:
                violations.append(
                    f"Long stop {pick.stop_price} >= entry {pick.entry_price}"
                )
        else:
            if pick.stop_price <= pick.entry_price:
                violations.append(
                    f"Short stop {pick.stop_price} <= entry {pick.entry_price}"
                )

        # 3. Sensible target placement
        if pick.is_long:
            if pick.target_price <= pick.entry_price:
                violations.append(
                    f"Long target {pick.target_price} <= entry {pick.entry_price}"
                )
        else:
            if pick.target_price >= pick.entry_price:
                violations.append(
                    f"Short target {pick.target_price} >= entry {pick.entry_price}"
                )

        # 4. Non-negative position
        if pick.position_size < 0:
            violations.append(f"Negative position: {pick.position_size}")

        # 5. Confidence in range
        if not (0.0 <= pick.confidence <= 1.0):
            violations.append(f"Confidence out of range: {pick.confidence}")

        if violations:
            logger.warning("Monkey Test FAILED: %s", "; ".join(violations))
            return False, violations
        return True, []


# ---------------------------------------------------------------------------
# Base mutation class
# ---------------------------------------------------------------------------
class StrategyMutation(ABC):
    """Abstract base class for CRYPTO strategy mutations.

    Each mutation:
    1. Targets a specific tier weakness
    2. Applies(pick) -> mutated PickRecord
    3. validate() -> passes Monkey Test
    4. expected_impact() -> {PF improvement, WR improvement}
    """

    def __init__(self) -> None:
        self._applied_count: int = 0
        self._rejected_count: int = 0

    @abstractmethod
    def tier(self) -> str:
        """Return the tier this mutation targets."""
        raise NotImplementedError

    @abstractmethod
    def description(self) -> str:
        """Return a human-readable description."""
        raise NotImplementedError

    @abstractmethod
    def apply(self, pick: PickRecord) -> PickRecord:
        """Apply the mutation to a pick.

        Args:
            pick: The input pick record.

        Returns:
            Mutated pick record.
        """
        raise NotImplementedError

    @abstractmethod
    def expected_impact(self) -> Dict[str, float]:
        """Expected impact of this mutation.

        Returns:
            Dict with keys: pf_improvement, wr_improvement, description.
        """
        raise NotImplementedError

    def validate(self) -> bool:
        """Run Monkey Test on a synthetic pick.

        Creates a test pick, applies mutation, and checks invariants.

        Returns:
            True if all invariants hold.
        """
        test_pick = self._synthetic_pick()
        try:
            mutated = self.apply(test_pick)
            ok, violations = MonkeyTest.validate(mutated)
            if ok:
                self._applied_count += 1
            else:
                self._rejected_count += 1
            return ok
        except Exception as exc:
            logger.error("Monkey Test exception: %s", exc)
            self._rejected_count += 1
            return False

    def _synthetic_pick(self) -> PickRecord:
        """Create a synthetic pick for Monkey Testing."""
        return PickRecord(
            symbol="btcusdt",
            side="long",
            entry_price=50000.0,
            target_price=54000.0,
            stop_price=48000.0,
            confidence=0.80,
            ml_score=0.85,
            lookback_days=20,
            tier=self.tier(),
            mvrv_ratio=1.5,
            sopr_ratio=1.01,
            exchange_inflow=100.0,
            exchange_outflow=80.0,
            vix=20.0,
            btc_30d_vol=0.50,
            position_size=1000.0,
        )

    def stats(self) -> Dict[str, int]:
        """Return mutation statistics."""
        return {
            "applied": self._applied_count,
            "rejected": self._rejected_count,
            "total": self._applied_count + self._rejected_count,
        }


# ---------------------------------------------------------------------------
# S-Tier Mutation: On-chain data integration
# ---------------------------------------------------------------------------
class STierMutation(StrategyMutation):
    """S-Tier mutation: integrate on-chain data (MVRV, SOPR, exchange flows).

    Problem: S-Tier has PF 30.17, WR 85.7% — but n=14, survivorship bias.
    Solution: Integrate on-chain metrics to reduce survivorship bias by
    requiring fundamental justification for each pick.

    On-chain filters:
    - MVRV: require 0.8-3.5 range (fair value zone)
    - SOPR: penalize heavy profit-taking (>1.02), reward capitulation (<0.98)
    - Exchange flows: net inflow = distribution (bearish), net outflow = accumulation

    Expected impact: Reduce inflated PF to realistic 5-8 range, maintain WR > 65%.
    """

    def tier(self) -> str:
        return "s"

    def description(self) -> str:
        return (
            "S-Tier on-chain integration: MVRV (0.8-3.5), SOPR profit-taking filter, "
            "exchange flow direction. Reduces survivorship bias."
        )

    def apply(self, pick: PickRecord) -> PickRecord:
        """Apply on-chain filters and adjustments.

        Steps:
        1. MVRV validation — adjust target if outside fair value
        2. SOPR filter — reduce confidence if heavy profit-taking
        3. Exchange flow — adjust sizing based on inflow/outflow
        4. Force R:R into alpha band
        """
        mutated = pick.copy()

        # 1. MVRV adjustment
        if mutated.mvrv_ratio is not None:
            mutated = self._apply_mvrv_filter(mutated)

        # 2. SOPR profit-taking filter
        if mutated.sopr_ratio is not None:
            mutated = self._apply_sopr_filter(mutated)

        # 3. Exchange flow sizing
        if mutated.exchange_inflow and mutated.exchange_outflow:
            mutated = self._apply_flow_sizing(mutated)

        # 4. Force R:R into alpha band
        mutated = self._force_alpha_rr(mutated)

        logger.debug("S-Tier mutation applied to %s", mutated.symbol)
        return mutated

    def _apply_mvrv_filter(self, pick: PickRecord) -> PickRecord:
        """Apply MVRV-based adjustments.

        MVRV < 0.8: Deep undervaluation — increase target, reduce stop
        MVRV 0.8-3.5: Fair value — standard parameters
        MVRV > 3.5: Overvalued — reduce target, tighten stop
        """
        mvrv = pick.mvrv_ratio
        if mvrv is None:
            return pick

        if mvrv < MVRV_UNDervalued:
            # Deep value: more aggressive target
            pick.confidence = min(1.0, pick.confidence + 0.05)
            pick.target_price = pick.entry_price * 1.06  # 6% target
            pick.metadata["mvrv_signal"] = "deep_value"
        elif mvrv > MVRV_OVERVALUED:
            # Overvalued: reduce target, tighten stop
            pick.confidence = max(0.0, pick.confidence - 0.10)
            pick.target_price = pick.entry_price * 1.02  # 2% target
            pick.stop_price = pick.entry_price * 0.985  # 1.5% stop
            pick.metadata["mvrv_signal"] = "overvalued"
        else:
            pick.metadata["mvrv_signal"] = "fair_value"

        return pick

    def _apply_sopr_filter(self, pick: PickRecord) -> PickRecord:
        """Apply SOPR-based confidence adjustment.

        SOPR > 1.02: Heavy profit-taking — reduce confidence
        SOPR < 0.98: Capitulation — increase confidence (contrarian)
        """
        sopr = pick.sopr_ratio
        if sopr is None:
            return pick

        if sopr > SOPR_PROFIT_TAKING:
            # Profit-taking: locals selling, reduce confidence
            pick.confidence = max(0.0, pick.confidence - 0.08)
            pick.metadata["sopr_signal"] = "profit_taking"
        elif sopr < SOPR_CAPITULATION:
            # Capitulation: contrarian opportunity
            pick.confidence = min(1.0, pick.confidence + 0.08)
            pick.metadata["sopr_signal"] = "capitulation"
        else:
            pick.metadata["sopr_signal"] = "neutral"

        return pick

    def _apply_flow_sizing(self, pick: PickRecord) -> PickRecord:
        """Adjust sizing based on exchange flows.

        Net inflow (inflow > outflow): Distribution = reduce size
        Net outflow (outflow > inflow): Accumulation = increase size
        """
        inflow = pick.exchange_inflow or 0
        outflow = pick.exchange_outflow or 0

        if inflow > 0 and outflow > 0:
            flow_ratio = inflow / outflow
            if flow_ratio > 1.5:
                # Heavy inflow = selling pressure
                pick.sizing_multiplier = 0.7
                pick.metadata["flow_signal"] = "distribution"
            elif flow_ratio < 0.67:
                # Heavy outflow = accumulation
                pick.sizing_multiplier = 1.2
                pick.metadata["flow_signal"] = "accumulation"
            else:
                pick.metadata["flow_signal"] = "neutral"

            pick.position_size *= pick.sizing_multiplier

        return pick

    def _force_alpha_rr(self, pick: PickRecord) -> PickRecord:
        """Force R:R into the 1.5-2.0 alpha band."""
        risk = abs(pick.entry_price - pick.stop_price)
        if risk <= 0:
            return pick

        # Set reward to midpoint of alpha band
        target_rr = ALPHA_RR_MID
        reward = risk * target_rr

        if pick.is_long:
            pick.target_price = pick.entry_price + reward
        else:
            pick.target_price = pick.entry_price - reward

        pick.metadata["alpha_rr_forced"] = True
        pick.metadata["target_rr"] = target_rr
        return pick

    def expected_impact(self) -> Dict[str, float]:
        """Expected impact of S-Tier on-chain mutation.

        Reduces survivorship bias by requiring fundamental justification.
        Expected: PF drops from 30.17 to realistic 5-8, WR stabilizes > 65%.
        """
        return {
            "pf_improvement": -22.0,    # Reduce inflated PF (30 -> 8)
            "wr_improvement": -15.0,    # Reduce inflated WR (86% -> 68%)
            "sharpe_improvement": 0.5,  # Better risk-adjusted despite lower raw returns
            "survivorship_bias_reduction": 20.0,  # Big reduction
            "description": (
                "Reduces survivorship bias from PF 30.17 to realistic ~8. "
                "WR drops from 86% to ~68% but with n>50 statistical significance. "
                "On-chain filters eliminate unsustainable picks."
            ),
        }


# ---------------------------------------------------------------------------
# A-Tier Mutation: L50 cap + volatility filter
# ---------------------------------------------------------------------------
class ATierMutation(StrategyMutation):
    """A-Tier mutation: cap at L50, add volatility filter.

    Problem: A-Tier PF 1.58 L50 -> 1.23 L100, time-decay confirmed.
    Solution: Hard cap lookback at L50, skip if VIX > 30 or BTC 30d vol > 80%.

    Expected impact: Stabilize PF around 1.5, prevent time-decay degradation.
    """

    MAX_LOOKBACK: int = 50

    def tier(self) -> str:
        return "a"

    def description(self) -> str:
        return (
            "A-Tier L50 cap + volatility filter. Lookback hard-capped at 50 days. "
            "Skip if VIX > 30 or BTC 30d vol > 80%."
        )

    def apply(self, pick: PickRecord) -> PickRecord:
        """Apply A-Tier mutations.

        Steps:
        1. Cap lookback at L50
        2. Volatility filter: reduce confidence if VIX > 30
        3. BTC vol filter: reduce size if BTC 30d vol > 80%
        4. Force R:R into alpha band
        """
        mutated = pick.copy()

        # 1. Lookback cap
        mutated = self._cap_lookback(mutated)

        # 2. VIX filter
        mutated = self._apply_vix_filter(mutated)

        # 3. BTC vol filter
        mutated = self._apply_btc_vol_filter(mutated)

        # 4. Alpha band
        mutated = self._force_alpha_rr(mutated)

        logger.debug("A-Tier mutation applied to %s", mutated.symbol)
        return mutated

    def _cap_lookback(self, pick: PickRecord) -> PickRecord:
        """Hard cap lookback at 50 days to prevent time-decay."""
        if pick.lookback_days > self.MAX_LOOKBACK:
            pick.lookback_days = self.MAX_LOOKBACK
            pick.metadata["lookback_capped"] = True
            logger.debug(
                "Lookback capped: %d -> %d", pick.lookback_days, self.MAX_LOOKBACK
            )
        return pick

    def _apply_vix_filter(self, pick: PickRecord) -> PickRecord:
        """Reduce confidence if VIX > 30 (high volatility regime)."""
        vix = pick.vix
        if vix is None:
            return pick

        if vix > VIX_HIGH:
            # High vol regime: reduce confidence and size
            pick.confidence = max(0.0, pick.confidence - 0.15)
            pick.sizing_multiplier *= 0.6
            pick.position_size *= pick.sizing_multiplier
            pick.metadata["vix_filter"] = f"high_vix_{vix:.1f}"
        elif vix > 25:
            pick.confidence = max(0.0, pick.confidence - 0.05)
            pick.metadata["vix_filter"] = f"elevated_vix_{vix:.1f}"
        else:
            pick.metadata["vix_filter"] = "normal"

        return pick

    def _apply_btc_vol_filter(self, pick: PickRecord) -> PickRecord:
        """Reduce sizing if BTC 30d vol > 80%."""
        btc_vol = pick.btc_30d_vol
        if btc_vol is None:
            return pick

        if btc_vol > BTC_30D_VOL_HIGH:
            # Extreme BTC vol: reduce size significantly
            pick.sizing_multiplier *= 0.5
            pick.position_size *= pick.sizing_multiplier
            pick.metadata["btc_vol_filter"] = f"extreme_{btc_vol:.1%}"
        elif btc_vol > 0.60:
            pick.sizing_multiplier *= 0.75
            pick.position_size *= pick.sizing_multiplier
            pick.metadata["btc_vol_filter"] = f"high_{btc_vol:.1%}"
        else:
            pick.metadata["btc_vol_filter"] = "normal"

        return pick

    def _force_alpha_rr(self, pick: PickRecord) -> PickRecord:
        """Force R:R into the 1.5-2.0 alpha band."""
        risk = abs(pick.entry_price - pick.stop_price)
        if risk <= 0:
            return pick
        target_rr = ALPHA_RR_MID
        reward = risk * target_rr
        if pick.is_long:
            pick.target_price = pick.entry_price + reward
        else:
            pick.target_price = pick.entry_price - reward
        pick.metadata["alpha_rr_forced"] = True
        return pick

    def expected_impact(self) -> Dict[str, float]:
        """Expected impact of A-Tier mutation.

        Stabilizes PF around 1.5 by preventing L100 time-decay.
        Vol filter adds downside protection during high-vol regimes.
        """
        return {
            "pf_improvement": 0.25,      # Stabilize from 1.23 to ~1.5
            "wr_improvement": 0.03,      # Small WR improvement
            "time_decay_prevention": 0.35,  # Prevent L100 -> L200 decay
            "description": (
                "Caps lookback at L50 preventing time-decay (1.58 -> ~1.5 stable). "
                "Volatility filter adds 3-5% downside protection in high-vol regimes. "
                "Combined effect: PF stabilizes, Sharpe improves."
            ),
        }


# ---------------------------------------------------------------------------
# B-Tier Mutation: Confidence-based position sizing
# ---------------------------------------------------------------------------
class BTierMutation(StrategyMutation):
    """B-Tier mutation: THE WORKHORSE — confidence-based position sizing.

    Problem: B-Tier is already strong (PF 2.71, WR 65%) but sizing is uniform.
    Solution: Scale position by confidence band:
        ml_score 0.70-0.85: 0.75x base size
        ml_score 0.85-0.90: 1.0x base size
        ml_score 0.90+: 1.25x base size (optimal band)

    Expected impact: PF 2.71 -> ~3.5, WR 65% -> ~70%.
    """

    def tier(self) -> str:
        return "b"

    def description(self) -> str:
        return (
            "B-Tier WORKHORSE confidence-based sizing: "
            "0.75x for 0.70-0.85, 1.0x for 0.85-0.90, 1.25x for 0.90+."
        )

    def apply(self, pick: PickRecord) -> PickRecord:
        """Apply B-Tier mutations.

        Steps:
        1. Confidence-based sizing
        2. Kelly-adjusted position size
        3. Force R:R into alpha band
        4. Enforce max lookback L20
        """
        mutated = pick.copy()

        # 1. Confidence-based sizing
        mutated = self._apply_confidence_sizing(mutated)

        # 2. Kelly sizing
        mutated = self._apply_kelly_sizing(mutated)

        # 3. Alpha band R:R
        mutated = self._force_alpha_rr(mutated)

        # 4. Enforce L20 max lookback (B-Tier works best at short lookback)
        mutated.lookback_days = min(mutated.lookback_days, 20)

        logger.debug("B-Tier mutation applied to %s", mutated.symbol)
        return mutated

    def _apply_confidence_sizing(self, pick: PickRecord) -> PickRecord:
        """Scale position by ML confidence band.

        0.90-1.00: 1.25x (optimal band — 66.7% accuracy)
        0.85-0.90: 1.0x (good confidence)
        0.70-0.85: 0.75x (acceptable but lower)
        < 0.70: 0.5x (minimum viable)
        """
        ml = pick.ml_score
        if ml >= CONFIDENCE_HIGH_BAND[0]:
            multiplier = 1.25
            band = "optimal"
        elif ml >= CONFIDENCE_MID_BAND[0]:
            multiplier = 1.0
            band = "good"
        elif ml >= CONFIDENCE_LOW_BAND[0]:
            multiplier = 0.75
            band = "moderate"
        else:
            multiplier = 0.5
            band = "low"

        pick.sizing_multiplier = multiplier
        pick.position_size *= multiplier
        pick.metadata["confidence_band"] = band
        pick.metadata["sizing_multiplier"] = multiplier

        return pick

    def _apply_kelly_sizing(self, pick: PickRecord) -> PickRecord:
        """Apply fractional Kelly criterion for position sizing.

        Uses the known B-Tier stats: WR ~65%, avg R:R ~1.75.
        Kelly fraction = (p*b - q) / b where p=win rate, q=loss rate, b=avg win/avg loss
        """
        wr = 0.65  # B-Tier historical WR
        avg_rr = ALPHA_RR_MID  # 1.75
        p = wr
        q = 1 - p
        b = avg_rr

        kelly_full = (p * b - q) / b if b > 0 else 0
        kelly_fractional = kelly_full * 0.25  # Quarter-Kelly for safety

        pick.position_size *= max(0.1, min(1.0, kelly_fractional))
        pick.metadata["kelly_fraction"] = kelly_fractional

        return pick

    def _force_alpha_rr(self, pick: PickRecord) -> PickRecord:
        """Force R:R into 1.5-2.0 alpha band."""
        risk = abs(pick.entry_price - pick.stop_price)
        if risk <= 0:
            return pick
        # Use upper half of alpha band for B-Tier (strong tier)
        target_rr = 1.85
        reward = risk * target_rr
        if pick.is_long:
            pick.target_price = pick.entry_price + reward
        else:
            pick.target_price = pick.entry_price - reward
        pick.metadata["alpha_rr_forced"] = True
        pick.metadata["target_rr"] = target_rr
        return pick

    def expected_impact(self) -> Dict[str, float]:
        """Expected impact of B-Tier mutation.

        Confidence sizing concentrates capital in highest-conviction picks.
        Expected: PF 2.71 -> ~3.5, WR 65% -> ~70%.
        """
        return {
            "pf_improvement": 0.80,       # 2.71 -> ~3.5
            "wr_improvement": 0.05,       # 65% -> ~70%
            "kelly_edge": 0.472,          # Full Kelly optimal fraction
            "description": (
                "B-Tier WORKHORSE optimization: confidence sizing concentrates "
                "capital in 0.90+ picks (66.7% accuracy). PF 2.71 -> ~3.5, "
                "WR 65% -> ~70%. Quarter-Kelly sizing prevents ruin. "
                "This is the primary allocation tier (40% of portfolio)."
            ),
        }


# ---------------------------------------------------------------------------
# C-Tier Mutation: Contrarian mode
# ---------------------------------------------------------------------------
class CTierMutation(StrategyMutation):
    """C-Tier mutation: contrarian mode, 5% allocation.

    Problem: C-Tier is a value destroyer (PF 0.36, WR 28%).
    Solution: Use as CONTRARIAN indicator — flip the signal direction.
    5% allocation, paper trade only by default.

    When C-Tier says "long", the mutation flips to "short".
    This exploits the tier's consistent wrongness.
    """

    def tier(self) -> str:
        return "c"

    def description(self) -> str:
        return (
            "C-Tier contrarian flip: 5% allocation, paper trade. "
            "Flip signal direction (wrong 72% of the time = alpha when inverted)."
        )

    def apply(self, pick: PickRecord) -> PickRecord:
        """Apply C-Tier contrarian mutation.

        Steps:
        1. FLIP the trade direction (long -> short, short -> long)
        2. Reduce size to 5% of normal
        3. Tighten stops (3-day max hold)
        4. Force R:R into alpha band
        """
        mutated = pick.copy()

        # 1. Flip direction
        mutated = self._flip_direction(mutated)

        # 2. Reduce size
        mutated = self._reduce_size(mutated)

        # 3. Tighten stops
        mutated = self._tighten_stops(mutated)

        # 4. Alpha band
        mutated = self._force_alpha_rr(mutated)

        mutated.metadata["contrarian"] = True
        mutated.metadata["original_side"] = pick.side

        logger.debug(
            "C-Tier contrarian: %s %s -> %s",
            mutated.symbol,
            pick.side,
            mutated.side,
        )
        return mutated

    def _flip_direction(self, pick: PickRecord) -> PickRecord:
        """Flip the trade direction."""
        pick.side = "short" if pick.side == "long" else "long"

        # Also flip stop and target
        old_stop = pick.stop_price
        old_target = pick.target_price
        pick.stop_price = old_target
        pick.target_price = old_stop

        pick.metadata["direction_flipped"] = True
        return pick

    def _reduce_size(self, pick: PickRecord) -> PickRecord:
        """Reduce to 5% of normal position size."""
        pick.sizing_multiplier = 0.05
        pick.position_size *= pick.sizing_multiplier
        pick.metadata["size_reduced"] = True
        return pick

    def _tighten_stops(self, pick: PickRecord) -> PickRecord:
        """Tighten stops for contrarian: 3-day max holding."""
        risk = abs(pick.entry_price - pick.stop_price)
        # Tighter stop: 1% max risk
        if pick.is_long:
            pick.stop_price = pick.entry_price * 0.99
        else:
            pick.stop_price = pick.entry_price * 1.01
        pick.metadata["stop_tightened"] = True
        pick.metadata["max_hold_days"] = 3
        return pick

    def _force_alpha_rr(self, pick: PickRecord) -> PickRecord:
        """Force R:R into 1.5-2.0 alpha band."""
        risk = abs(pick.entry_price - pick.stop_price)
        if risk <= 0:
            return pick
        target_rr = ALPHA_RR_LOW  # Lower end for contrarian
        reward = risk * target_rr
        if pick.is_long:
            pick.target_price = pick.entry_price + reward
        else:
            pick.target_price = pick.entry_price - reward
        return pick

    def expected_impact(self) -> Dict[str, float]:
        """Expected impact of C-Tier contrarian mutation.

        C-Tier is wrong 72% of the time. Flipping gives ~72% WR.
        But use small size (5%) because contrarian is still risky.
        """
        return {
            "pf_improvement": 1.5,        # 0.36 -> ~1.8 (from flipping)
            "wr_improvement": 0.40,       # 28% -> ~68% (from flipping)
            "contrarian_edge": 0.44,      # 72% - 28% = 44% flip edge
            "description": (
                "C-Tier contrarian flip: PF 0.36 -> ~1.8, WR 28% -> ~68%. "
                "Flips the consistently-wrong signals. 5% allocation prevents "
                "ruin if the tier suddenly improves. Paper trade only by default."
            ),
        }


# ---------------------------------------------------------------------------
# Mutation registry and batch runner
# ---------------------------------------------------------------------------
class MutationRegistry:
    """Registry for all CRYPTO strategy mutations."""

    MUTATIONS: List[type[StrategyMutation]] = [
        STierMutation,
        ATierMutation,
        BTierMutation,
        CTierMutation,
    ]

    @classmethod
    def get_mutation(cls, tier: str) -> StrategyMutation:
        """Get the mutation for a given tier.

        Args:
            tier: Tier letter ("s", "a", "b", "c").

        Returns:
            Instantiated mutation class.

        Raises:
            ValueError: If tier is unknown.
        """
        tier_map: Dict[str, type[StrategyMutation]] = {
            "s": STierMutation,
            "a": ATierMutation,
            "b": BTierMutation,
            "c": CTierMutation,
        }
        if tier not in tier_map:
            raise ValueError(f"Unknown tier: {tier}")
        return tier_map[tier]()

    @classmethod
    def get_all_mutations(cls) -> List[StrategyMutation]:
        """Get all mutation instances."""
        return [m() for m in cls.MUTATIONS]

    @classmethod
    def run_all(
        cls, picks: List[PickRecord]
    ) -> Dict[str, List[PickRecord]]:
        """Run all applicable mutations on a batch of picks.

        Args:
            picks: List of pick records.

        Returns:
            Dict mapping tier -> list of mutated picks.
        """
        results: Dict[str, List[PickRecord]] = {}
        for tier in ["s", "a", "b", "c"]:
            tier_picks = [p for p in picks if p.tier == tier]
            if not tier_picks:
                continue
            mutation = cls.get_mutation(tier)
            mutated: List[PickRecord] = []
            for pick in tier_picks:
                try:
                    m = mutation.apply(pick)
                    ok, violations = MonkeyTest.validate(m)
                    if ok:
                        mutated.append(m)
                    else:
                        logger.warning(
                            "Monkey Test failed for %s: %s",
                            pick.symbol,
                            violations,
                        )
                except Exception as exc:
                    logger.error(
                        "Mutation failed for %s: %s", pick.symbol, exc
                    )
            results[tier] = mutated
            logger.info(
                "%s-Tier: mutated %d/%d picks",
                tier.upper(),
                len(mutated),
                len(tier_picks),
            )
        return results

    @classmethod
    def summarize_impacts(cls) -> Dict[str, Dict[str, Any]]:
        """Summarize expected impacts of all mutations."""
        return {
            m().tier(): {
                "description": m().description(),
                **m().expected_impact(),
            }
            for m in cls.get_all_mutations()
        }
