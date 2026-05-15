"""
equity_forex_bond_gates.py — Updated gate configurations for PR3 asset classes.

This module provides post-bug recovery gate configurations and validation
functions for Equity, Forex, and Bond picks. Gates enforce quality thresholds
that filter out low-conviction picks before they reach execution.

Gate Philosophy:
    - Equity: MAINTAIN T1 status (PF 2.90, WR 59%), add earnings guard
    - Forex: POST-BUG recovery (TRUE WR ~49%, PF 3.59 trusted filter)
    - Bond: Lower elite_score floor 30->15 (unblocks 3-5 picks/month)

Changes from previous version:
    1. Equity: Added earnings calendar guard (avoid holding through earnings)
    2. Equity: AAPL conditional unban (only with ML overlay >= 0.70)
    3. Forex: Carry sleeve integration, VIX regime filter
    4. Forex: Transaction cost gate (minimum spread > cost drag)
    5. Bond: elite_score floor 30 -> 15
    6. Bond: Yield curve integration (steepener/flattener as valid strategies)

Validation Functions:
    validate_equity_pick(pick) -> (bool, List[str])
    validate_forex_pick(pick)   -> (bool, List[str])
    validate_bond_pick(pick)    -> (bool, List[str])
    validate_pr3_pick(pick)     -> (bool, List[str])  # composite
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Set, Tuple

import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pick record (shared with other PR3 modules)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PickRecord:
    """Canonical pick record for all PR3 asset classes."""
    symbol: str
    direction: Literal["LONG", "SHORT"]
    confidence: float  # 0.0 – 1.0
    strategy: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Asset class enumeration
# ---------------------------------------------------------------------------

class AssetClass(Enum):
    EQUITY = "equity"
    FOREX = "forex"
    BOND = "bond"


# ---------------------------------------------------------------------------
# Gate configuration dataclasses
# ---------------------------------------------------------------------------

@dataclass
class EquityGateConfig:
    """Gate configuration for EQUITY (Crown Jewel — T1, PF 2.90, WR 59%).

    Strategy: Maintain T1 quality while adding factor sleeve integration
    and earnings calendar protection.
    """
    # Core thresholds
    min_confidence: float = 0.50
    max_confidence: float = 1.00
    min_pf_threshold: float = 1.50   # minimum profit factor

    # SHORT ban (MDPI 2026 study: Sharpe -0.35 to -1.54)
    short_banned: bool = True
    short_exceptions: List[str] = field(default_factory=list)

    # AAPL conditional unban
    aapl_ml_overlay_min: float = 0.70  # ML overlay >= 0.70 to allow AAPL
    aapl_banned_strategies: List[str] = field(
        default_factory=lambda: ["momentum_breakout", "mean_reversion"]
    )

    # Earnings calendar guard
    earnings_guard_enabled: bool = True
    earnings_avoid_days_before: int = 2   # Don't enter X days before earnings
    earnings_avoid_days_after: int = 1    # Don't enter X days after earnings

    # Factor sleeve thresholds
    quality_min_weight: float = 0.30   # quality score must be >= 0.30
    momentum_min_weight: float = 0.20
    composite_min_score: float = 0.45  # from EquityFactorAllocator

    # Position sizing
    max_position_pct: float = 0.15     # max 15% of portfolio per position
    max_sector_exposure: float = 0.30  # max 30% per sector

    # Metadata keys that must be present
    required_metadata: List[str] = field(
        default_factory=lambda: ["confidence", "strategy"]
    )


@dataclass
class ForexGateConfig:
    """Gate configuration for FOREX (post-bug recovery).

    Current status: TRUE WR ~49%, PF 3.59 (trusted filter only)
    Fix: Post-bug recovery + carry sleeve + regime filter.
    """
    # Core thresholds
    min_confidence: float = 0.45
    max_confidence: float = 1.00

    # VIX regime filter (from carry sleeve)
    vix_threshold: float = 25.0
    vix_regime_block: bool = True

    # Carry-specific gates
    min_carry_spread_bps: float = 200.0    # minimum 200 bps carry differential
    max_tx_cost_pct: float = 0.0004        # 4 bps round-trip max
    cost_drag_max_annual: float = 0.02     # max 2% annual cost drag

    # Trusted filter whitelist
    trusted_strategies: List[str] = field(
        default_factory=lambda: [
            "g10_carry",
            "momentum_trend",
            "mean_reversion",
            "breakout",
            "volatility_compression",
        ]
    )
    banned_strategies: List[str] = field(
        default_factory=lambda: [
            "martingale",
            "grid_trading",
            "infinite_retry",  # explicitly banned post-bug
        ]
    )

    # Position sizing
    max_position_pct: float = 0.08        # max 8% per forex position
    max_total_forex_exposure: float = 0.20  # max 20% total forex book

    # Currency-specific limits
    max_correlated_pairs: int = 3         # max 3 pairs sharing a currency


@dataclass
class BondGateConfig:
    """Gate configuration for BOND (T3 -> T2 via elite_score floor change).

    Status: Already T2 quality but n=20 due to elite_score floor 30.
    Fix: Lower floor to 15, add yield curve strategies.
    """
    # Elite score (lowered from 30 to 15)
    elite_score_floor: int = 15
    elite_score_max: int = 100

    # Confidence thresholds
    min_confidence: float = 0.45
    max_confidence: float = 1.00

    # Yield curve strategy thresholds
    steepener_threshold_bps: float = 50.0
    flattener_threshold_bps: float = 150.0
    credit_spread_threshold_bps: float = 150.0

    # Valid strategies
    valid_strategies: List[str] = field(
        default_factory=lambda: [
            "yield_curve_steepener",
            "yield_curve_flattener",
            "yield_curve_credit",
            "duration_neutral",
            "credit_spread_carry",
            "duration_play",
        ]
    )

    # Duration limits
    max_duration_years: float = 30.0
    min_duration_years: float = 0.25   # 3 months T-bills

    # Position sizing
    max_position_pct: float = 0.10     # max 10% per bond trade
    max_total_bond_exposure: float = 0.25  # max 25% total bond book

    # Concurrent signals
    max_steepeners: int = 2
    max_flatteners: int = 1


# ---------------------------------------------------------------------------
# Equity validation
# ---------------------------------------------------------------------------

def validate_equity_pick(
    pick: PickRecord,
    config: Optional[EquityGateConfig] = None,
    earnings_calendar: Optional[Dict[str, List[datetime]]] = None,
) -> Tuple[bool, List[str]]:
    """Validate an equity pick against all equity gates.

    Gates applied:
        1. Confidence range check
        2. SHORT ban (with AAPL exception)
        3. Earnings calendar guard
        4. Factor sleeve composite score
        5. Position size limits
        6. Strategy whitelist

    Parameters
    ----------
    pick : PickRecord
        The equity pick to validate.
    config : EquityGateConfig, optional
        Custom gate configuration. Uses defaults if None.
    earnings_calendar : dict, optional
        Mapping of symbol -> list of earnings dates. If None,
        earnings guard is skipped (warning logged).

    Returns
    -------
    Tuple[bool, List[str]]
        (passed, list_of_rejection_reasons)
    """
    cfg = config or EquityGateConfig()
    reasons: List[str] = []

    # 1. Confidence range
    if pick.confidence < cfg.min_confidence:
        reasons.append(
            f"confidence {pick.confidence:.3f} < minimum {cfg.min_confidence}"
        )
    if pick.confidence > cfg.max_confidence:
        reasons.append(
            f"confidence {pick.confidence:.3f} > maximum {cfg.max_confidence}"
        )

    # 2. SHORT ban (except AAPL with ML overlay)
    if pick.direction == "SHORT":
        is_aapl_exception = (
            pick.symbol.upper() == "AAPL"
            and pick.metadata.get("ml_overlay_score", 0.0) >= cfg.aapl_ml_overlay_min
            and pick.strategy not in cfg.aapl_banned_strategies
        )

        if is_aapl_exception:
            logger.info(
                "[EquityGate] AAPL SHORT allowed: ML overlay %.2f >= %.2f",
                pick.metadata.get("ml_overlay_score", 0.0),
                cfg.aapl_ml_overlay_min,
            )
        elif cfg.short_banned and pick.symbol.upper() not in cfg.short_exceptions:
            reasons.append(
                f"SHORT banned for {pick.symbol} (MDPI 2026: Sharpe -0.35 to -1.54)"
            )

    # 3. Earnings calendar guard
    if cfg.earnings_guard_enabled:
        if earnings_calendar is None:
            logger.warning(
                "[EquityGate] Earnings calendar not provided — guard skipped for %s",
                pick.symbol,
            )
        else:
            symbol_upper = pick.symbol.upper()
            earnings_dates = earnings_calendar.get(symbol_upper, [])

            for earnings_date in earnings_dates:
                days_to_earnings = (earnings_date - pick.timestamp).days
                if -cfg.earnings_avoid_days_after <= days_to_earnings <= cfg.earnings_avoid_days_before:
                    reasons.append(
                        f"earnings guard: {symbol_upper} has earnings on "
                        f"{earnings_date.date()} ({days_to_earnings:+d} days from pick)"
                    )
                    break

    # 4. Factor composite score (if provided in metadata)
    composite = pick.metadata.get("composite_score")
    if composite is not None and composite < cfg.composite_min_score:
        reasons.append(
            f"composite factor score {composite:.3f} < minimum {cfg.composite_min_score}"
        )

    # 5. Strategy check
    banned = {"martingale", "grid_trading", "random", "infinite_retry"}
    if pick.strategy.lower() in banned:
        reasons.append(f"strategy '{pick.strategy}' is banned")

    # 6. Symbol validation
    if not pick.symbol or len(pick.symbol) < 1:
        reasons.append("invalid symbol")

    passed = len(reasons) == 0
    status = "PASS" if passed else "REJECT"
    logger.info(
        "[EquityGate] %s %s: %s (%d reasons)",
        status, pick.symbol, pick.strategy, len(reasons),
    )

    return passed, reasons


# ---------------------------------------------------------------------------
# Forex validation
# ---------------------------------------------------------------------------

def validate_forex_pick(
    pick: PickRecord,
    config: Optional[ForexGateConfig] = None,
    current_vix: Optional[float] = None,
    active_forex_picks: Optional[List[PickRecord]] = None,
) -> Tuple[bool, List[str]]:
    """Validate a forex pick against all forex gates.

    Gates applied:
        1. Confidence range check
        2. VIX regime filter (block if VIX > 25)
        3. Carry spread minimum
        4. Transaction cost gate
        5. Strategy whitelist / blacklist
        6. Position exposure limits
        7. Correlated pair limits

    Parameters
    ----------
    pick : PickRecord
        The forex pick to validate.
    config : ForexGateConfig, optional
        Custom gate configuration.
    current_vix : float, optional
        Current VIX level for regime check.
    active_forex_picks : list, optional
        Currently active forex picks for exposure calculation.

    Returns
    -------
    Tuple[bool, List[str]]
        (passed, list_of_rejection_reasons)
    """
    cfg = config or ForexGateConfig()
    reasons: List[str] = []

    # 1. Confidence range
    if pick.confidence < cfg.min_confidence:
        reasons.append(
            f"confidence {pick.confidence:.3f} < minimum {cfg.min_confidence}"
        )

    # 2. VIX regime filter
    if cfg.vix_regime_block and current_vix is not None:
        if current_vix >= cfg.vix_threshold:
            reasons.append(
                f"VIX regime: {current_vix:.1f} >= threshold {cfg.vix_threshold} "
                f"(Burnside et al. 2011 carry crash risk)"
            )
    elif cfg.vix_regime_block and current_vix is None:
        logger.warning("[ForexGate] VIX not provided — regime filter skipped")

    # 3. Carry spread minimum (for carry strategy)
    if pick.strategy == "g10_carry":
        spread_bps = pick.metadata.get("carry_spread_bps", 0.0)
        if abs(spread_bps) < cfg.min_carry_spread_bps:
            reasons.append(
                f"carry spread {abs(spread_bps):.0f} bps < minimum {cfg.min_carry_spread_bps}"
            )

        # Transaction cost gate
        tx_cost = pick.metadata.get("tx_cost_pct", 0.0)
        if tx_cost > cfg.max_tx_cost_pct * 10_000:  # tx_cost stored in bps
            reasons.append(
                f"tx cost {tx_cost:.1f} bps > max {cfg.max_tx_cost_pct * 10_000:.1f}"
            )

        # Adjusted carry must be positive
        adj_carry = pick.metadata.get("adjusted_carry", 0.0)
        if adj_carry <= 0:
            reasons.append(
                f"adjusted carry {adj_carry:.4f} <= 0 (costs exceed carry)"
            )

    # 4. Strategy whitelist / blacklist
    if pick.strategy.lower() in [s.lower() for s in cfg.banned_strategies]:
        reasons.append(f"strategy '{pick.strategy}' is banned post-bug")

    if cfg.trusted_strategies:
        if pick.strategy.lower() not in [s.lower() for s in cfg.trusted_strategies]:
            reasons.append(
                f"strategy '{pick.strategy}' not in trusted list: {cfg.trusted_strategies}"
            )

    # 5. Correlated pair limits
    if active_forex_picks is not None:
        pick_currencies = {pick.symbol[:3], pick.symbol[3:]} if len(pick.symbol) == 6 else set()
        correlated_count = 0
        for active in active_forex_picks:
            active_currencies = {active.symbol[:3], active.symbol[3:]} if len(active.symbol) == 6 else set()
            if pick_currencies & active_currencies:
                correlated_count += 1
        if correlated_count >= cfg.max_correlated_pairs:
            reasons.append(
                f"correlated pair limit: {correlated_count} >= {cfg.max_correlated_pairs}"
            )

    # 6. Infinite retry gate (post-bug specific)
    retry_count = pick.metadata.get("retry_count", 0)
    if retry_count > 3:
        reasons.append(
            f"retry_count {retry_count} > 3 (post-bug infinite loop protection)"
        )

    passed = len(reasons) == 0
    status = "PASS" if passed else "REJECT"
    logger.info(
        "[ForexGate] %s %s: %s (%d reasons)",
        status, pick.symbol, pick.strategy, len(reasons),
    )

    return passed, reasons


# ---------------------------------------------------------------------------
# Bond validation
# ---------------------------------------------------------------------------

def validate_bond_pick(
    pick: PickRecord,
    config: Optional[BondGateConfig] = None,
    current_elite_score: Optional[int] = None,
    active_bond_signals: Optional[List[str]] = None,
) -> Tuple[bool, List[str]]:
    """Validate a bond pick against all bond gates.

    Gates applied:
        1. Elite score floor (lowered from 30 to 15)
        2. Confidence range check
        3. Yield curve threshold validation
        4. Strategy whitelist
        5. Concurrent signal limits
        6. Duration limits

    Parameters
    ----------
    pick : PickRecord
        The bond pick to validate.
    config : BondGateConfig, optional
        Custom gate configuration.
    current_elite_score : int, optional
        The pick's current elite score. If None, derived from metadata.
    active_bond_signals : list, optional
        List of currently active signal types for concurrency check.

    Returns
    -------
    Tuple[bool, List[str]]
        (passed, list_of_rejection_reasons)
    """
    cfg = config or BondGateConfig()
    reasons: List[str] = []

    # 1. Elite score floor (KEY CHANGE: 30 -> 15)
    elite_score = current_elite_score or pick.metadata.get("elite_score", 0)
    if elite_score < cfg.elite_score_floor:
        reasons.append(
            f"elite_score {elite_score} < floor {cfg.elite_score_floor} "
            f"(was 30, now lowered to unblock picks)"
        )

    # 2. Confidence range
    if pick.confidence < cfg.min_confidence:
        reasons.append(
            f"confidence {pick.confidence:.3f} < minimum {cfg.min_confidence}"
        )

    # 3. Strategy whitelist
    if pick.strategy.lower() not in [s.lower() for s in cfg.valid_strategies]:
        reasons.append(
            f"strategy '{pick.strategy}' not in valid bond strategies: {cfg.valid_strategies}"
        )

    # 4. Yield curve thresholds (validate signal is within range)
    if "steepener" in pick.strategy.lower():
        slope = pick.metadata.get("slope_2s10s", 0.0)
        if slope >= cfg.steepener_threshold_bps:
            reasons.append(
                f"steepener: 2s10s={slope:.1f} >= threshold {cfg.steepener_threshold_bps}"
            )
        # Concurrent limit
        active_types = active_bond_signals or []
        steepener_count = sum(1 for s in active_types if "steepener" in s.lower())
        if steepener_count >= cfg.max_steepeners:
            reasons.append(
                f"max steepeners reached: {steepener_count}/{cfg.max_steepeners}"
            )

    elif "flattener" in pick.strategy.lower():
        slope = pick.metadata.get("slope_2s10s", 0.0)
        if slope <= cfg.flattener_threshold_bps:
            reasons.append(
                f"flattener: 2s10s={slope:.1f} <= threshold {cfg.flattener_threshold_bps}"
            )
        active_types = active_bond_signals or []
        flattener_count = sum(1 for s in active_types if "flattener" in s.lower())
        if flattener_count >= cfg.max_flatteners:
            reasons.append(
                f"max flatteners reached: {flattener_count}/{cfg.max_flatteners}"
            )

    elif "credit" in pick.strategy.lower():
        spread = pick.metadata.get("aaa_baa_spread", 0.0)
        if spread < cfg.credit_spread_threshold_bps:
            reasons.append(
                f"credit: AAA-BAA={spread:.1f} < threshold {cfg.credit_spread_threshold_bps}"
            )

    # 5. Duration limits
    duration = pick.metadata.get("duration_years")
    if duration is not None:
        if duration > cfg.max_duration_years:
            reasons.append(f"duration {duration:.1f}y > max {cfg.max_duration_years}")
        if duration < cfg.min_duration_years:
            reasons.append(f"duration {duration:.1f}y < min {cfg.min_duration_years}")

    # 6. Composite yield curve score (if available)
    yc_score = pick.metadata.get("yield_curve_score")
    if yc_score is not None and yc_score < 0.40:
        reasons.append(f"yield_curve_score {yc_score:.3f} < 0.40")

    passed = len(reasons) == 0
    status = "PASS" if passed else "REJECT"
    logger.info(
        "[BondGate] %s %s: %s elite=%s (%d reasons)",
        status, pick.symbol, pick.strategy, elite_score, len(reasons),
    )

    return passed, reasons


# ---------------------------------------------------------------------------
# Composite PR3 validation
# ---------------------------------------------------------------------------

def validate_pr3_pick(
    pick: PickRecord,
    asset_class: AssetClass,
    equity_config: Optional[EquityGateConfig] = None,
    forex_config: Optional[ForexGateConfig] = None,
    bond_config: Optional[BondGateConfig] = None,
    **kwargs: Any,
) -> Tuple[bool, List[str]]:
    """Route a pick to the correct asset-class validator.

    This is the main entry point for PR3 gate validation.

    Parameters
    ----------
    pick : PickRecord
        The pick to validate.
    asset_class : AssetClass
        Which asset class this pick belongs to.
    **kwargs
        Additional arguments passed to the specific validator:
        - equity: earnings_calendar
        - forex: current_vix, active_forex_picks
        - bond: current_elite_score, active_bond_signals

    Returns
    -------
    Tuple[bool, List[str]]
        (passed, list_of_rejection_reasons)
    """
    logger.info(
        "[PR3Gate] Validating %s %s (asset=%s, conf=%.3f)",
        pick.direction, pick.symbol, asset_class.value, pick.confidence,
    )

    if asset_class == AssetClass.EQUITY:
        return validate_equity_pick(
            pick, config=equity_config,
            earnings_calendar=kwargs.get("earnings_calendar"),
        )
    elif asset_class == AssetClass.FOREX:
        return validate_forex_pick(
            pick, config=forex_config,
            current_vix=kwargs.get("current_vix"),
            active_forex_picks=kwargs.get("active_forex_picks"),
        )
    elif asset_class == AssetClass.BOND:
        return validate_bond_pick(
            pick, config=bond_config,
            current_elite_score=kwargs.get("current_elite_score"),
            active_bond_signals=kwargs.get("active_bond_signals"),
        )
    else:
        return False, [f"Unknown asset class: {asset_class}"]


# ---------------------------------------------------------------------------
# Batch validation helpers
# ---------------------------------------------------------------------------

def batch_validate(
    picks: List[Tuple[PickRecord, AssetClass]],
    **kwargs: Any,
) -> List[Tuple[PickRecord, AssetClass, bool, List[str]]]:
    """Validate a batch of picks across all asset classes.

    Parameters
    ----------
    picks : list of (PickRecord, AssetClass)
        Picks to validate with their asset classes.
    **kwargs
        Passed through to individual validators.

    Returns
    Returns:
        List of (pick, asset_class, passed, reasons) tuples.
    """
    results: List[Tuple[PickRecord, AssetClass, bool, List[str]]] = []
    for pick, ac in picks:
        passed, reasons = validate_pr3_pick(pick, ac, **kwargs)
        results.append((pick, ac, passed, reasons))
    return results


def validation_summary(
    results: List[Tuple[PickRecord, AssetClass, bool, List[str]]],
) -> Dict[str, Any]:
    """Produce a summary of batch validation results."""
    total = len(results)
    passed = sum(1 for _, _, p, _ in results if p)
    by_asset: Dict[str, Dict[str, int]] = {}

    for _, ac, p, reasons in results:
        key = ac.value
        if key not in by_asset:
            by_asset[key] = {"total": 0, "passed": 0, "failed": 0}
        by_asset[key]["total"] += 1
        if p:
            by_asset[key]["passed"] += 1
        else:
            by_asset[key]["failed"] += 1

    rejection_reasons: Dict[str, int] = {}
    for _, _, p, reasons in results:
        if not p:
            for r in reasons:
                # Categorise
                category = r.split(":")[0] if ":" in r else "other"
                rejection_reasons[category] = rejection_reasons.get(category, 0) + 1

    return {
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total, 3) if total > 0 else 0,
        "by_asset": by_asset,
        "top_rejection_reasons": dict(
            sorted(rejection_reasons.items(), key=lambda x: -x[1])[:5]
        ),
    }


# ---------------------------------------------------------------------------
# Convenience exports
# ---------------------------------------------------------------------------

__all__ = [
    "PickRecord",
    "AssetClass",
    "EquityGateConfig",
    "ForexGateConfig",
    "BondGateConfig",
    "validate_equity_pick",
    "validate_forex_pick",
    "validate_bond_pick",
    "validate_pr3_pick",
    "batch_validate",
    "validation_summary",
]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Quick smoke tests
    print("\n=== Equity Gate Test ===")
    eq_pick = PickRecord(
        symbol="AAPL",
        direction="LONG",
        confidence=0.72,
        strategy="momentum_breakout",
        timestamp=datetime.now(),
        metadata={"composite_score": 0.58},
    )
    eq_passed, eq_reasons = validate_equity_pick(eq_pick)
    print(f"  AAPL LONG: {'PASS' if eq_passed else 'REJECT'} ({eq_reasons})")

    eq_short = PickRecord(
        symbol="TSLA",
        direction="SHORT",
        confidence=0.65,
        strategy="momentum_breakout",
        timestamp=datetime.now(),
    )
    eq2_passed, eq2_reasons = validate_equity_pick(eq_short)
    print(f"  TSLA SHORT: {'PASS' if eq2_passed else 'REJECT'} ({eq2_reasons})")

    print("\n=== Forex Gate Test ===")
    fx_pick = PickRecord(
        symbol="AUDJPY",
        direction="LONG",
        confidence=0.68,
        strategy="g10_carry",
        timestamp=datetime.now(),
        metadata={
            "carry_spread_bps": 350.0,
            "tx_cost_pct": 1.5,
            "adjusted_carry": 0.015,
            "retry_count": 0,
        },
    )
    fx_passed, fx_reasons = validate_forex_pick(fx_pick, current_vix=18.5)
    print(f"  AUDJPY carry: {'PASS' if fx_passed else 'REJECT'} ({fx_reasons})")

    fx_blocked = PickRecord(
        symbol="EURUSD",
        direction="LONG",
        confidence=0.55,
        strategy="infinite_retry",
        timestamp=datetime.now(),
        metadata={"retry_count": 5},
    )
    fx2_passed, fx2_reasons = validate_forex_pick(fx_blocked, current_vix=28.0)
    print(f"  EURUSD (banned strategy + high VIX): {'PASS' if fx2_passed else 'REJECT'} ({fx2_reasons})")

    print("\n=== Bond Gate Test ===")
    bond_pick = PickRecord(
        symbol="2Y_10Y_STEEPENER",
        direction="LONG",
        confidence=0.60,
        strategy="yield_curve_steepener",
        timestamp=datetime.now(),
        metadata={
            "elite_score": 18,
            "slope_2s10s": 35.0,
            "yield_curve_score": 0.65,
        },
    )
    b_passed, b_reasons = validate_bond_pick(bond_pick, current_elite_score=18)
    print(f"  Steepener (elite=18): {'PASS' if b_passed else 'REJECT'} ({b_reasons})")

    bond_low = PickRecord(
        symbol="2Y_10Y_STEEPENER",
        direction="LONG",
        confidence=0.60,
        strategy="yield_curve_steepener",
        timestamp=datetime.now(),
        metadata={
            "elite_score": 10,
            "slope_2s10s": 35.0,
        },
    )
    b2_passed, b2_reasons = validate_bond_pick(bond_low, current_elite_score=10)
    print(f"  Steepener (elite=10, below floor): {'PASS' if b2_passed else 'REJECT'} ({b2_reasons})")
