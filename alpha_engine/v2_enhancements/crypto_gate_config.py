"""
CRYPTO Asset Class Gate Configuration (PR Package 2)
====================================================
Updated gate configuration for all CRYPTO tiers based on Foolproof Action Plan
findings. Addresses survivorship bias, time-decay, and MEME coin dynamics.

Key findings driving these gates:
- S-Tier: PF 30.17, WR 85.7% — but n=14, survivorship bias
- A-Tier: PF 1.58 L50, time-decay confirmed (1.23 L100)
- B-Tier: PF 2.71, WR 65% — THE WORKHORSE, most reliable
- C-Tier: PF 0.36, WR 28% — value destroyer
- MEME coins: WR 65.6% but avg PnL -12.96% (pump-and-dump risk)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# The 1.5-2.0 R:R band has PF 5.81, Kelly +47.2% — this is where ALL alpha lives
ALPHA_RR_BAND: Tuple[float, float] = (1.5, 2.0)
KELLYS_OPTIMAL_FRACTION: float = 0.472

# MEME coin constants
MEME_PUMP_VOLUME_THRESHOLD: float = 3.0  # 3x avg volume = pump signal
MEME_PUMP_SOCIAL_THRESHOLD: int = 500    # social mention spike threshold
MEME_POSITION_CAP: float = 0.02          # 2% per pick
MEME_PORTFOLIO_CAP: float = 0.05         # 5% total portfolio

# Signal Quality ML thresholds
SQ_HIGH_CONFIDENCE: float = 0.90   # 66.7% accuracy (vs 39.3% for 0.8-0.9)
SQ_MID_CONFIDENCE: float = 0.80
SQ_MIN_CONFIDENCE: float = 0.70

# Confidence-based sizing bands (B-Tier WORKHORSE)
CONFIDENCE_BANDS: Dict[str, Tuple[float, float]] = {
    "low": (0.70, 0.85),     # 0.75x sizing
    "medium": (0.85, 0.90),  # 1.0x sizing
    "high": (0.90, 1.00),    # 1.25x sizing
}


# ---------------------------------------------------------------------------
# Tier enum
# ---------------------------------------------------------------------------
class CryptoTier(Enum):
    """CRYPTO asset tiers based on signal quality and historical performance."""

    S_TIER = "s_tier"      # Top decile — PF > 2.5, WR > 70%, strictest gates
    A_TIER = "a_tier"      # Upper middle — PF 1.2-2.5, WR 50-70%, lookback L50
    B_TIER = "b_tier"      # WORKHORSE — PF 2.0-3.0, WR 60-70%, confidence sizing
    C_TIER = "c_tier"      # Contrarian/value destroyer — PF < 1.0, WR < 35%
    MEME = "meme"          # MEME coins — separate asset class, pump detection


# ---------------------------------------------------------------------------
# Data transfer objects
# ---------------------------------------------------------------------------
@dataclass
class PickRecord:
    """A single trade pick record with all metadata needed for gating."""

    symbol: str
    side: str                       # "long" | "short"
    entry_price: float
    target_price: float
    stop_price: float
    tier: CryptoTier
    confidence: float               # signal-quality score 0-1
    ml_score: float = 0.0           # ML predictor score 0-1
    lookback_days: int = 20         # e.g. L20, L50, L100
    created_at: Optional[datetime] = None
    status: str = "open"            # "open" | "closed" | "stopped"
    pnl_pct: Optional[float] = None
    is_meme: bool = False
    funding_rate: Optional[float] = None
    spread_pct: Optional[float] = None
    volume_24h: Optional[float] = None
    avg_volume_30d: Optional[float] = None
    social_mentions_24h: int = 0
    # On-chain metrics (S-Tier)
    mvrv_ratio: Optional[float] = None
    sopr_ratio: Optional[float] = None
    exchange_inflow: Optional[float] = None
    exchange_outflow: Optional[float] = None
    # Position sizing
    position_size: float = 0.0
    sizing_multiplier: float = 1.0
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def rr_ratio(self) -> float:
        """Risk:reward ratio for this pick."""
        if self.side == "long":
            risk = self.entry_price - self.stop_price
            reward = self.target_price - self.entry_price
        else:
            risk = self.stop_price - self.entry_price
            reward = self.entry_price - self.target_price
        if risk <= 0:
            return 0.0
        return reward / risk

    @property
    def days_open(self) -> int:
        """Number of days this pick has been open."""
        if self.created_at is None:
            return 0
        return (datetime.utcnow() - self.created_at).days

    def copy(self) -> "PickRecord":
        """Deep copy this pick record."""
        import copy
        return copy.deepcopy(self)


@dataclass
class GateConfig:
    """Complete gating configuration for a single CRYPTO tier."""

    # Identity
    tier: CryptoTier
    description: str

    # Profit-Factor gates
    min_pf: float
    max_lookback_days: int

    # Win-rate gates
    min_wr: float
    max_wr: Optional[float] = None

    # R:R band (THE alpha band)
    rr_band: Tuple[float, float] = field(default_factory=lambda: ALPHA_RR_BAND)

    # Signal-quality ML thresholds
    ml_score_min: float = 0.0
    ml_score_optimal: float = 0.90

    # Sizing
    max_position_pct: float = 0.02       # max % of portfolio per pick
    max_portfolio_pct: float = 0.10      # max % of portfolio for this tier
    kelly_fraction: float = 0.25         # fractional Kelly (quarter-Kelly default)
    confidence_sizing: bool = False      # enable confidence-based sizing

    # Time-based stops
    hard_stop_days: int = 10             # hard close after N days
    track_for_days: int = 120            # full tracking window

    # MEME-specific
    is_meme: bool = False
    pump_detection: bool = False
    paper_trade_only: bool = False
    contrarian_mode: bool = False

    # On-chain requirements (S-Tier)
    require_onchain: bool = False
    mvrv_min: Optional[float] = None
    mvrv_max: Optional[float] = None
    sopr_min: Optional[float] = None
    sopr_max: Optional[float] = None

    # Volatility filter
    max_btc_30d_vol: Optional[float] = None   # e.g. 0.80 = 80%
    max_vix: Optional[float] = None

    # Meta
    expected_pf_improvement: float = 0.0
    expected_wr_improvement: float = 0.0


# ---------------------------------------------------------------------------
# Tier configuration factory
# ---------------------------------------------------------------------------
def get_tier_config(tier: CryptoTier) -> GateConfig:
    """Return the canonical GateConfig for a given CRYPTO tier.

    Args:
        tier: The crypto tier enum value.

    Returns:
        A fully populated GateConfig dataclass.

    Raises:
        ValueError: If the tier is not recognised.
    """
    configs: Dict[CryptoTier, GateConfig] = {
        # --------------------------------------------------------------------
        # S-TIER: Maintain quality but REDUCE survivorship bias
        # Current: PF 30.17, WR 85.7%, n=14 — survivorship bias risk
        # --------------------------------------------------------------------
        CryptoTier.S_TIER: GateConfig(
            tier=CryptoTier.S_TIER,
            description=(
                "Top-decile CRYPTO signals — integrate on-chain data to "
                "reduce survivorship bias. PF > 2.5, WR > 70%."
            ),
            min_pf=2.5,
            max_lookback_days=20,          # Keep tight lookback
            min_wr=0.70,
            ml_score_min=0.85,
            ml_score_optimal=0.90,
            max_position_pct=0.03,         # 3% per pick (slightly larger)
            max_portfolio_pct=0.15,        # 15% total allocation
            kelly_fraction=0.35,
            hard_stop_days=7,              # Tight stop — alpha decays fast
            track_for_days=120,
            require_onchain=True,
            mvrv_min=0.8,
            mvrv_max=3.5,
            sopr_min=0.95,
            sopr_max=1.05,
            expected_pf_improvement=-5.0,  # Reduce inflated PF to realistic
            expected_wr_improvement=-5.0,  # Reduce WR to realistic level
        ),

        # --------------------------------------------------------------------
        # A-TIER: Cap at L50, add 10-day hard stop
        # Current: PF 1.58 L50 -> 1.23 L100 (time-decay confirmed)
        # --------------------------------------------------------------------
        CryptoTier.A_TIER: GateConfig(
            tier=CryptoTier.A_TIER,
            description=(
                "Upper-middle CRYPTO signals — cap lookback at L50, "
                "add volatility filter. PF 1.2-2.5, WR 50-70%."
            ),
            min_pf=1.2,
            max_lookback_days=50,          # HARD CAP: never exceed L50
            min_wr=0.50,
            max_wr=0.70,
            ml_score_min=0.70,
            ml_score_optimal=0.85,
            max_position_pct=0.02,
            max_portfolio_pct=0.20,
            kelly_fraction=0.25,
            hard_stop_days=10,
            track_for_days=120,
            max_btc_30d_vol=0.80,         # Skip if BTC 30d vol > 80%
            max_vix=30.0,
            expected_pf_improvement=0.15,
            expected_wr_improvement=0.03,
        ),

        # --------------------------------------------------------------------
        # B-TIER: THE WORKHORSE — primary allocation, confidence-based sizing
        # Current: PF 2.71, WR 65% — most reliable tier
        # --------------------------------------------------------------------
        CryptoTier.B_TIER: GateConfig(
            tier=CryptoTier.B_TIER,
            description=(
                "Primary allocation WORKHORSE — confidence-based position sizing. "
                "PF 2.0-3.0, WR 60-70%. Gets the largest capital allocation."
            ),
            min_pf=2.0,
            max_lookback_days=20,
            min_wr=0.60,
            max_wr=0.75,
            ml_score_min=0.65,
            ml_score_optimal=0.85,
            max_position_pct=0.025,       # 2.5% per pick (confidence-scaled)
            max_portfolio_pct=0.40,        # 40% allocation — THE WORKHORSE
            kelly_fraction=0.30,
            confidence_sizing=True,        # 0.75x for 0.70-0.85, 1.0x for 0.85+
            hard_stop_days=10,
            track_for_days=120,
            expected_pf_improvement=0.10,
            expected_wr_improvement=0.05,
        ),

        # --------------------------------------------------------------------
        # C-TIER: Value destroyer — contrarian mode, 5% alloc, paper trade
        # Current: PF 0.36, WR 28% — use as contrarian indicator
        # --------------------------------------------------------------------
        CryptoTier.C_TIER: GateConfig(
            tier=CryptoTier.C_TIER,
            description=(
                "Contrarian/value-destroyer tier — 5% allocation, paper trade only. "
                "PF < 1.0, WR < 35%. Use signals as contrarian indicators."
            ),
            min_pf=0.0,                    # No min — it's a value destroyer
            max_lookback_days=100,
            min_wr=0.0,
            max_wr=0.35,
            ml_score_min=0.70,             # Confidence floor
            ml_score_optimal=0.80,
            max_position_pct=0.01,         # 1% per pick
            max_portfolio_pct=0.05,        # 5% total allocation
            kelly_fraction=0.10,
            hard_stop_days=5,
            track_for_days=60,
            paper_trade_only=True,
            contrarian_mode=True,
            expected_pf_improvement=0.50,  # Big improvement from contrarian flip
            expected_wr_improvement=0.10,
        ),

        # --------------------------------------------------------------------
        # MEME: NEW asset class — pump detection, 5% cap, 2% per pick
        # Current: 41 shadow picks, WR 65.6% but avg PnL -12.96%
        # --------------------------------------------------------------------
        CryptoTier.MEME: GateConfig(
            tier=CryptoTier.MEME,
            description=(
                "MEME coin asset class — separate from CRYPTO. "
                "5% portfolio cap, 2% per pick, mandatory pump detection."
            ),
            min_pf=1.0,
            max_lookback_days=7,           # Very short lookback
            min_wr=0.50,
            ml_score_min=0.70,
            ml_score_optimal=0.85,
            max_position_pct=MEME_POSITION_CAP,    # 2% per pick
            max_portfolio_pct=MEME_PORTFOLIO_CAP,  # 5% total
            kelly_fraction=0.15,
            hard_stop_days=3,              # Very tight — MEME moves fast
            track_for_days=72,             # 72h tracking window
            is_meme=True,
            pump_detection=True,
            expected_pf_improvement=0.20,
            expected_wr_improvement=-0.05,  # Lower WR but better risk-adjusted
        ),
    }

    if tier not in configs:
        raise ValueError(f"Unknown CRYPTO tier: {tier}")
    return configs[tier]


# ---------------------------------------------------------------------------
# Validation engine
# ---------------------------------------------------------------------------
def _check_pf(config: GateConfig, pick: PickRecord) -> Tuple[bool, str]:
    """Check profit-factor constraints."""
    actual_pf = pick.metadata.get("actual_pf", 0.0)
    if actual_pf > 0 and actual_pf < config.min_pf:
        return False, f"PF {actual_pf:.2f} < min {config.min_pf}"
    return True, ""


def _check_wr(config: GateConfig, pick: PickRecord) -> Tuple[bool, str]:
    """Check win-rate constraints."""
    actual_wr = pick.metadata.get("actual_wr", 0.0)
    if actual_wr > 0 and actual_wr < config.min_wr:
        return False, f"WR {actual_wr:.1%} < min {config.min_wr:.1%}"
    if config.max_wr is not None and actual_wr > 0 and actual_wr > config.max_wr:
        return False, f"WR {actual_wr:.1%} > max {config.max_wr:.1%}"
    return True, ""


def _check_rr_band(config: GateConfig, pick: PickRecord) -> Tuple[bool, str]:
    """Check R:R is in the alpha band (1.5-2.0)."""
    rr = pick.rr_ratio
    lo, hi = config.rr_band
    if not (lo <= rr <= hi):
        return False, f"R:R {rr:.2f} outside alpha band [{lo}, {hi}]"
    return True, ""


def _check_ml_score(config: GateConfig, pick: PickRecord) -> Tuple[bool, str]:
    """Check ML signal-quality score."""
    if pick.ml_score > 0 and pick.ml_score < config.ml_score_min:
        return False, f"ml_score {pick.ml_score:.2f} < min {config.ml_score_min}"
    return True, ""


def _check_lookback(config: GateConfig, pick: PickRecord) -> Tuple[bool, str]:
    """Check lookback window is within tier limits."""
    if pick.lookback_days > config.max_lookback_days:
        return False, (
            f"lookback {pick.lookback_days}d > max {config.max_lookback_days}d"
        )
    return True, ""


def _check_onchain(config: GateConfig, pick: PickRecord) -> Tuple[bool, str]:
    """Check on-chain metric constraints (S-Tier only)."""
    if not config.require_onchain:
        return True, ""

    if pick.mvrv_ratio is not None:
        if config.mvrv_min is not None and pick.mvrv_ratio < config.mvrv_min:
            return False, f"MVRV {pick.mvrv_ratio:.2f} < min {config.mvrv_min}"
        if config.mvrv_max is not None and pick.mvrv_ratio > config.mvrv_max:
            return False, f"MVRV {pick.mvrv_ratio:.2f} > max {config.mvrv_max}"

    if pick.sopr_ratio is not None:
        if config.sopr_min is not None and pick.sopr_ratio < config.sopr_min:
            return False, f"SOPR {pick.sopr_ratio:.2f} < min {config.sopr_min}"
        if config.sopr_max is not None and pick.sopr_ratio > config.sopr_max:
            return False, f"SOPR {pick.sopr_ratio:.2f} > max {config.sopr_max}"

    return True, ""


def _check_pump(config: GateConfig, pick: PickRecord) -> Tuple[bool, str]:
    """Check pump-detection criteria (MEME tier only)."""
    if not config.pump_detection:
        return True, ""

    # Volume spike > 3x average = pump signal
    if pick.volume_24h and pick.avg_volume_30d:
        vol_ratio = pick.volume_24h / pick.avg_volume_30d
        if vol_ratio > MEME_PUMP_VOLUME_THRESHOLD:
            return False, (
                f"PUMP DETECTED: volume {vol_ratio:.1f}x avg "
                f"(threshold {MEME_PUMP_VOLUME_THRESHOLD}x)"
            )

    # Social mention spike
    if pick.social_mentions_24h > MEME_PUMP_SOCIAL_THRESHOLD:
        return False, (
            f"PUMP DETECTED: {pick.social_mentions_24h} social mentions "
            f"(threshold {MEME_PUMP_SOCIAL_THRESHOLD})"
        )

    return True, ""


def _check_paper_trade(config: GateConfig) -> Tuple[bool, str]:
    """Check if tier is paper-trade only."""
    if config.paper_trade_only:
        return False, "PAPER_TRADE_ONLY: C-Tier executions are simulated"
    return True, ""


def _check_funding_rate(pick: PickRecord) -> Tuple[bool, str]:
    """Check funding rate is not excessively negative for longs."""
    if pick.funding_rate is None:
        return True, ""
    # Extreme negative funding on longs = crowded short = caution
    if pick.side == "long" and pick.funding_rate < -0.005:
        return False, f"funding_rate {pick.funding_rate:.4%} too negative for long"
    # Extreme positive funding on shorts = caution
    if pick.side == "short" and pick.funding_rate > 0.005:
        return False, f"funding_rate {pick.funding_rate:.4%} too positive for short"
    return True, ""


def _check_open_tracking(pick: PickRecord) -> Tuple[bool, str]:
    """Check 72.7% of picks still open at 24h — need 120h tracking."""
    # If pick has been open > 24h without status update, flag for extended tracking
    if pick.status == "open" and pick.days_open >= 1:
        # This is informational — not a hard reject
        logger.debug(
            "Pick %s open for %dh — ensure 120h tracking window",
            pick.symbol,
            pick.days_open * 24,
        )
    return True, ""


def validate_pick(
    pick: PickRecord, tier: CryptoTier
) -> Tuple[bool, List[str]]:
    """Validate a single pick against its tier's gate configuration.

    Runs the full validation pipeline:
      1. R:R alpha-band check
      2. ML signal-quality score check
      3. Lookback window check
      4. Profit-factor check
      5. Win-rate check
      6. On-chain metrics check (S-Tier only)
      7. Pump-detection check (MEME only)
      8. Paper-trade check (C-Tier)
      9. Funding-rate sanity check
      10. Open-tracking advisory

    Args:
        pick: The pick record to validate.
        tier: The tier to validate against.

    Returns:
        Tuple of (passed: bool, reasons: List[str]).
        If passed is True, reasons is empty.
        If passed is False, reasons contains all failure messages.
    """
    config = get_tier_config(tier)
    failures: List[str] = []

    checks = [
        _check_rr_band(config, pick),
        _check_ml_score(config, pick),
        _check_lookback(config, pick),
        _check_pf(config, pick),
        _check_wr(config, pick),
        _check_onchain(config, pick),
        _check_pump(config, pick),
        _check_paper_trade(config),
        _check_funding_rate(pick),
        _check_open_tracking(pick),
    ]

    for ok, msg in checks:
        if not ok and msg:
            failures.append(msg)

    if failures:
        logger.info(
            "Pick %s FAILED %s gates: %s",
            pick.symbol,
            tier.value,
            "; ".join(failures),
        )
        return False, failures

    logger.debug("Pick %s PASSED %s gates", pick.symbol, tier.value)
    return True, []


# ---------------------------------------------------------------------------
# Batch validation
# ---------------------------------------------------------------------------
def validate_batch(
    picks: List[PickRecord],
) -> Dict[CryptoTier, Tuple[List[PickRecord], List[PickRecord]]]:
    """Validate a batch of picks, grouped by their assigned tier.

    Returns:
        Dict mapping each tier -> (passed_picks, failed_picks).
    """
    results: Dict[CryptoTier, Tuple[List[PickRecord], List[PickRecord]]] = {}
    for tier in CryptoTier:
        tier_picks = [p for p in picks if p.tier == tier]
        passed: List[PickRecord] = []
        failed: List[PickRecord] = []
        for pick in tier_picks:
            ok, _ = validate_pick(pick, tier)
            (passed if ok else failed).append(pick)
        results[tier] = (passed, failed)
        logger.info(
            "%s: %d passed / %d failed",
            tier.value,
            len(passed),
            len(failed),
        )
    return results


# ---------------------------------------------------------------------------
# Confidence-based sizing (B-Tier WORKHORSE)
# ---------------------------------------------------------------------------
def compute_position_size(
    pick: PickRecord,
    config: GateConfig,
    portfolio_value: float,
) -> float:
    """Compute dollar position size with confidence-based scaling.

    B-Tier scaling rules:
      - ml_score 0.70-0.85: 0.75x base size
      - ml_score 0.85-0.90: 1.0x base size
      - ml_score >= 0.90: 1.25x base size (optimal band)

    Args:
        pick: The pick record.
        config: The tier gate configuration.
        portfolio_value: Total portfolio value in USD.

    Returns:
        Dollar position size.
    """
    base_pct = config.max_position_pct

    if config.confidence_sizing and pick.ml_score > 0:
        if pick.ml_score >= 0.90:
            multiplier = 1.25
        elif pick.ml_score >= 0.85:
            multiplier = 1.0
        elif pick.ml_score >= 0.70:
            multiplier = 0.75
        else:
            multiplier = 0.50
        base_pct *= multiplier
        logger.debug(
            "Confidence sizing: ml_score=%.2f -> %.2fx multiplier",
            pick.ml_score,
            multiplier,
        )

    # Kelly-adjusted sizing
    dollar_size = portfolio_value * base_pct * config.kelly_fraction

    # Cap at tier portfolio limit
    tier_cap = portfolio_value * config.max_portfolio_pct
    if dollar_size > tier_cap:
        dollar_size = tier_cap
        logger.debug("Capped at tier portfolio limit: $%.2f", tier_cap)

    return round(dollar_size, 2)
