"""
MEME Coin Asset Class Manager (PR Package 2)
=============================================
NEW asset class: MEME coins split from CRYPTO main strategy.

Current MEME landscape:
- 41 shadow picks, WR 65.6% but avg PnL -12.96%
- Pump-and-dump dynamics dominate returns
- Spread-adjusted R:R needed (avg spread 0.53% for MEME)

Integration with LunarCrush API (25/day free) for social sentiment.
Mandatory pump-detection: volume spike > 3x + social mention spike = auto-reject.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# MEME coin universe (top-30 by market cap as of 2024)
MEME_SYMBOLS: Set[str] = {
    "doge", "shib", "pepe", "bonk", "floki", "wojak", "bob",
    "turbo", "meme", "brett", "mog", "spx6900", "giga", "popcat",
    "mew", "bome", "wif", "sloth", "myro", "slerf", "duko",
    "ponke", "hugh", "mini", "kiki", "wolf", "elmo", "snek",
    "copium", "apu", "milady", "harrypotter", "bitcoin"  # HPOS10I etc.
}

MEME_TICKER_PATTERNS: List[str] = [
    "doge", "shib", "pepe", "bonk", "floki", "wojak", "bob",
    "turbo", "meme", "brett", "mog", "spx", "giga", "popcat",
    "mew", "bome", "wif", "sloth", "myro", "slerf", "duko",
    "ponke", "hugh", "kiki", "wolf", "elmo", "snek", "copium",
    "apu", "milady", "hpos", "harry", "based", "gen", "ladys",
    "ben", "psyop", "rfd", "xrp", "pndc", "hoge", "akita",
    "corgi", "samo", "kishu", "starlink", "leash", "bone",
    "tsuka", "volt", "saitama", "jasmy", "lunc", "luna",
]

# Spread adjustment for MEME coins (avg 0.53%)
MEME_AVG_SPREAD_PCT: float = 0.0053

# Pump detection thresholds
PUMP_VOLUME_THRESHOLD: float = 3.0       # 3x average volume
PUMP_SOCIAL_THRESHOLD: int = 500         # social mention spike
PUMP_PRICE_CHANGE_1H: float = 0.20       # 20% in 1 hour = pump
PUMP_PRICE_CHANGE_24H: float = 0.50      # 50% in 24h = mega pump
PUMP_LIQUIDITY_DROP_PCT: float = 0.30    # 30% liquidity drop = exit scam risk

# Position sizing caps
MEME_POSITION_CAP: float = 0.02          # 2% per pick
MEME_PORTFOLIO_CAP: float = 0.05         # 5% total portfolio

# LunarCrush API
LUNARCRUSH_API_BASE: str = "https://api.lunarcrush.com/v4"
LUNARCRUSH_RATE_LIMIT: int = 25  # free tier: 25 requests/day

# Hard stops for MEME (tighter than main CRYPTO)
MEME_HARD_STOP_HOURS: int = 3
MEME_TRACKING_HOURS: int = 72


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------
@dataclass
class MemeCoinMetrics:
    """On-chain and social metrics for a MEME coin."""

    symbol: str
    price: float = 0.0
    price_change_1h: float = 0.0
    price_change_24h: float = 0.0
    volume_24h: float = 0.0
    avg_volume_7d: float = 0.0
    avg_volume_30d: float = 0.0
    market_cap: float = 0.0
    liquidity_usd: float = 0.0
    liquidity_change_24h: float = 0.0
    holder_count: int = 0
    holder_change_24h: float = 0.0
    # Social metrics (from LunarCrush)
    social_mentions_24h: int = 0
    social_engagement_24h: int = 0
    social_sentiment: float = 0.5   # 0-1, 0.5 = neutral
    social_contributors: int = 0
    social_dominance: float = 0.0
    # On-chain
    transaction_count_24h: int = 0
    unique_buyers_24h: int = 0
    unique_sellers_24h: int = 0
    smart_money_inflow: float = 0.0
    smart_money_outflow: float = 0.0
    # Risk flags
    is_contract_verified: bool = False
    is_honeypot: bool = False
    mint_authority_active: bool = False
    freeze_authority_active: bool = False
    # Pump detection
    volume_spike_ratio: float = 1.0
    social_spike_ratio: float = 1.0
    price_velocity: float = 0.0


@dataclass
class PickRecord:
    """Minimal pick record for MEME coin validation."""

    symbol: str
    side: str = "long"
    entry_price: float = 0.0
    target_price: float = 0.0
    stop_price: float = 0.0
    confidence: float = 0.0
    ml_score: float = 0.0
    is_meme: bool = True
    volume_24h: Optional[float] = None
    avg_volume_30d: Optional[float] = None
    social_mentions_24h: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def rr_ratio(self) -> float:
        """Risk:reward ratio."""
        risk = abs(self.entry_price - self.stop_price)
        reward = abs(self.target_price - self.entry_price)
        if risk <= 0:
            return 0.0
        return reward / risk


# ---------------------------------------------------------------------------
# LunarCrush API client
# ---------------------------------------------------------------------------
class LunarCrushClient:
    """LunarCrush API client for social sentiment data.

    Free tier: 25 requests/day.
    Provides social mentions, engagement, sentiment, and dominance metrics.
    """

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key or os.environ.get("LUNARCRUSH_API_KEY", "")
        self.session = requests.Session()
        self._request_count: int = 0
        self._last_reset: datetime = datetime.utcnow()

    def _check_rate_limit(self) -> None:
        """Check and enforce daily rate limit."""
        now = datetime.utcnow()
        if (now - self._last_reset).days >= 1:
            self._request_count = 0
            self._last_reset = now
        if self._request_count >= LUNARCRUSH_RATE_LIMIT:
            raise RuntimeError(
                f"LunarCrush daily rate limit ({LUNARCRUSH_RATE_LIMIT}) reached"
            )

    def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Make a GET request to LunarCrush API."""
        self._check_rate_limit()
        params = params or {}
        if self.api_key:
            params["key"] = self.api_key
        url = f"{LUNARCRUSH_API_BASE}{endpoint}"
        try:
            resp = self.session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            self._request_count += 1
            return resp.json()
        except requests.RequestException as exc:
            logger.error("LunarCrush API error: %s", exc)
            raise

    def get_coin_social(self, symbol: str) -> Dict[str, Any]:
        """Get social metrics for a coin.

        Args:
            symbol: Coin symbol (e.g. "DOGE").

        Returns:
            Dict with social metrics.
        """
        data = self._get(
            "/coins",
            params={
                "symbol": symbol.upper(),
                "data_points": 1,
            },
        )
        return data.get("data", [{}])[0] if data else {}

    def get_coins_social_batch(self, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
        """Get social metrics for multiple coins in one call.

        Args:
            symbols: List of coin symbols.

        Returns:
            Dict mapping symbol -> social metrics.
        """
        if not symbols:
            return {}
        symbols_str = ",".join(s.upper() for s in symbols)
        data = self._get(
            "/coins",
            params={"symbol": symbols_str, "data_points": 1},
        )
        results: Dict[str, Dict[str, Any]] = {}
        for item in data.get("data", []):
            sym = item.get("symbol", "").lower()
            results[sym] = item
        return results


# ---------------------------------------------------------------------------
# MEME Coin Manager
# ---------------------------------------------------------------------------
class MemeCoinManager:
    """Manager for MEME coin asset class.

    Handles MEME coin classification, spread-adjusted R:R calculation,
    pump detection, and position cap enforcement.

    Key rule: volume spike > 3x + social mention spike = auto-reject.
    """

    def __init__(
        self,
        lunarcrush_key: Optional[str] = None,
        spread_pct: float = MEME_AVG_SPREAD_PCT,
        position_cap: float = MEME_POSITION_CAP,
        portfolio_cap: float = MEME_PORTFOLIO_CAP,
        pump_detection: bool = True,
    ) -> None:
        """Initialise the MEME coin manager.

        Args:
            lunarcrush_key: LunarCrush API key. Reads from env if not provided.
            spread_pct: Average spread % for MEME coins.
            position_cap: Max % per pick.
            portfolio_cap: Max % total portfolio.
            pump_detection: Enable pump-and-dump detection.
        """
        self.spread_pct = spread_pct
        self.position_cap = position_cap
        self.portfolio_cap = portfolio_cap
        self.pump_detection = pump_detection
        self.lunarcrush = LunarCrushClient(api_key=lunarcrush_key)

        # Track current portfolio allocation
        self.current_allocations: Dict[str, float] = {}
        self.total_allocated: float = 0.0

        # Cache for metrics
        self._metrics_cache: Dict[str, Tuple[MemeCoinMetrics, datetime]] = {}
        self._cache_ttl: timedelta = timedelta(minutes=15)

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    @classmethod
    def classify_meme(cls, symbol: str) -> bool:
        """Classify a symbol as a MEME coin.

        Checks against known MEME coin universe and ticker patterns.

        Args:
            symbol: Trading pair or base symbol (e.g. "DOGEUSDT" or "DOGE").

        Returns:
            True if the symbol is classified as a MEME coin.
        """
        # Normalize: extract base symbol
        base = symbol.lower().split("usdt")[0].split("usd")[0].split("btc")[0]

        # Direct match
        if base in MEME_SYMBOLS:
            return True

        # Pattern match
        for pattern in MEME_TICKER_PATTERNS:
            if pattern in base:
                return True

        return False

    # ------------------------------------------------------------------
    # Spread-adjusted R:R
    # ------------------------------------------------------------------
    def apply_spread_adjusted_rr(
        self,
        nominal_rr: float,
        spread_pct: Optional[float] = None,
    ) -> float:
        """Apply spread adjustment to nominal R:R ratio.

        MEME coins have wider spreads (~0.53% avg) which must be
        subtracted from expected returns.

        Args:
            nominal_rr: The unadjusted risk:reward ratio.
            spread_pct: Actual spread %. Uses default if None.

        Returns:
            Spread-adjusted R:R ratio.
        """
        spread = spread_pct or self.spread_pct
        # Each trade pays spread twice (entry + exit)
        total_spread_cost = spread * 2
        # Adjust reward by spread cost
        adjusted_rr = max(0.0, nominal_rr - total_spread_cost * 10)  # scale factor
        logger.debug(
            "Spread adjustment: nominal R:R %.2f -> adjusted %.2f (spread %.4f%%)",
            nominal_rr,
            adjusted_rr,
            spread * 100,
        )
        return adjusted_rr

    # ------------------------------------------------------------------
    # Pump detection
    # ------------------------------------------------------------------
    def pump_detection_check(
        self,
        volume: float,
        avg_volume: float,
        social_mentions: int,
        price_change_1h: float = 0.0,
        price_change_24h: float = 0.0,
        liquidity_change: float = 0.0,
    ) -> Tuple[bool, Optional[str]]:
        """Detect pump-and-dump patterns.

        Mandatory auto-reject if:
        - Volume spike > 3x average
        - Social mention spike > 500 (or > 3x baseline)
        - Price +20% in 1h or +50% in 24h
        - Liquidity drops > 30% (exit scam risk)

        Args:
            volume: Current 24h volume.
            avg_volume: Average volume (7d or 30d).
            social_mentions: 24h social mentions count.
            price_change_1h: 1h price change %.
            price_change_24h: 24h price change %.
            liquidity_change: 24h liquidity change %.

        Returns:
            Tuple of (is_pump: bool, reason: Optional[str]).
        """
        reasons: List[str] = []

        if not self.pump_detection:
            return False, None

        # Volume spike check
        if avg_volume > 0:
            vol_ratio = volume / avg_volume
            if vol_ratio > PUMP_VOLUME_THRESHOLD:
                reasons.append(
                    f"Volume {vol_ratio:.1f}x avg (threshold {PUMP_VOLUME_THRESHOLD}x)"
                )

        # Social mention spike
        if social_mentions > PUMP_SOCIAL_THRESHOLD:
            reasons.append(
                f"Social mentions {social_mentions} (threshold {PUMP_SOCIAL_THRESHOLD})"
            )

        # Price velocity
        if abs(price_change_1h) > PUMP_PRICE_CHANGE_1H:
            reasons.append(
                f"Price {price_change_1h:+.1%} in 1h (threshold {PUMP_PRICE_CHANGE_1H:.0%})"
            )
        if abs(price_change_24h) > PUMP_PRICE_CHANGE_24H:
            reasons.append(
                f"Price {price_change_24h:+.1%} in 24h (threshold {PUMP_PRICE_CHANGE_24H:.0%})"
            )

        # Liquidity drain (exit scam risk)
        if liquidity_change < -PUMP_LIQUIDITY_DROP_PCT:
            reasons.append(
                f"Liquidity drained {liquidity_change:+.1%} (threshold {-PUMP_LIQUIDITY_DROP_PCT:.0%})"
            )

        if reasons:
            return True, "PUMP DETECTED: " + "; ".join(reasons)
        return False, None

    def is_pump(
        self,
        metrics: MemeCoinMetrics,
    ) -> Tuple[bool, Optional[str]]:
        """Check if metrics indicate a pump."""
        return self.pump_detection_check(
            volume=metrics.volume_24h,
            avg_volume=metrics.avg_volume_7d or metrics.avg_volume_30d or 1.0,
            social_mentions=metrics.social_mentions_24h,
            price_change_1h=metrics.price_change_1h,
            price_change_24h=metrics.price_change_24h,
            liquidity_change=metrics.liquidity_change_24h,
        )

    # ------------------------------------------------------------------
    # Position caps
    # ------------------------------------------------------------------
    def get_position_cap(self) -> float:
        """Return the per-pick position cap.

        Returns:
            Position cap as a decimal (0.02 = 2%).
        """
        return self.position_cap

    def get_portfolio_cap(self) -> float:
        """Return the total portfolio cap for MEME.

        Returns:
            Portfolio cap as a decimal (0.05 = 5%).
        """
        return self.portfolio_cap

    def remaining_portfolio_capacity(self) -> float:
        """Remaining portfolio allocation capacity.

        Returns:
            Remaining capacity as decimal.
        """
        return max(0.0, self.portfolio_cap - self.total_allocated)

    def can_add_position(self, size_pct: float) -> bool:
        """Check if a new position can be added without exceeding caps.

        Args:
            size_pct: Proposed position size as % of portfolio.

        Returns:
            True if the position can be added.
        """
        if size_pct > self.position_cap:
            logger.warning(
                "Position size %.2f%% exceeds per-pick cap %.2f%%",
                size_pct * 100,
                self.position_cap * 100,
            )
            return False
        if self.total_allocated + size_pct > self.portfolio_cap:
            logger.warning(
                "Adding %.2f%% would exceed portfolio cap %.2f%% (current %.2f%%)",
                size_pct * 100,
                self.portfolio_cap * 100,
                self.total_allocated * 100,
            )
            return False
        return True

    def allocate_position(self, symbol: str, size_pct: float) -> bool:
        """Allocate a position and track it.

        Args:
            symbol: Position symbol.
            size_pct: Size as % of portfolio.

        Returns:
            True if allocation succeeded.
        """
        if not self.can_add_position(size_pct):
            return False
        self.current_allocations[symbol] = size_pct
        self.total_allocated += size_pct
        logger.info(
            "Allocated %.2f%% to %s (total MEME: %.2f%%)",
            size_pct * 100,
            symbol,
            self.total_allocated * 100,
        )
        return True

    def release_position(self, symbol: str) -> None:
        """Release a position allocation."""
        size = self.current_allocations.pop(symbol, 0.0)
        self.total_allocated = max(0.0, self.total_allocated - size)
        logger.info(
            "Released %s (%.2f%%). Total MEME: %.2f%%",
            symbol,
            size * 100,
            self.total_allocated * 100,
        )

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def validate_meme_pick(
        self,
        pick: PickRecord,
        check_pump: bool = True,
    ) -> Tuple[bool, List[str]]:
        """Validate a MEME coin pick against all MEME-specific gates.

        Checks:
        1. Symbol is actually a MEME coin
        2. Spread-adjusted R:R is positive
        3. No pump detected
        4. Position size within caps
        5. Portfolio allocation within caps
        6. ML score >= 0.70

        Args:
            pick: The pick to validate.
            check_pump: Whether to run pump detection.

        Returns:
            Tuple of (passed, list_of_failure_reasons).
        """
        failures: List[str] = []

        # 1. MEME classification
        if not self.classify_meme(pick.symbol):
            failures.append(f"{pick.symbol} is not classified as a MEME coin")

        # 2. Spread-adjusted R:R
        adjusted_rr = self.apply_spread_adjusted_rr(pick.rr_ratio)
        if adjusted_rr <= 0:
            failures.append(
                f"Spread-adjusted R:R {adjusted_rr:.2f} <= 0 (nominal: {pick.rr_ratio:.2f})"
            )

        # 3. Pump detection
        if check_pump:
            volume = pick.volume_24h or 0.0
            avg_vol = pick.avg_volume_30d or 1.0
            is_pump, reason = self.pump_detection_check(
                volume=volume,
                avg_volume=avg_vol,
                social_mentions=pick.social_mentions_24h,
            )
            if is_pump and reason:
                failures.append(reason)

        # 4. Position size cap
        position_size = pick.metadata.get("position_size_pct", self.position_cap)
        if position_size > self.position_cap:
            failures.append(
                f"Position {position_size:.2%} > cap {self.position_cap:.2%}"
            )

        # 5. Portfolio cap
        if not self.can_add_position(position_size):
            failures.append(
                f"Portfolio cap {self.portfolio_cap:.2%} would be exceeded"
            )

        # 6. ML score floor
        ml_score = pick.metadata.get("ml_score", pick.ml_score)
        if ml_score < 0.70:
            failures.append(f"ML score {ml_score:.2f} < minimum 0.70")

        # 7. Hard stop check
        hard_stop = pick.metadata.get("hard_stop_hours", MEME_HARD_STOP_HOURS)
        if hard_stop > MEME_HARD_STOP_HOURS:
            failures.append(
                f"Hard stop {hard_stop}h > max {MEME_HARD_STOP_HOURS}h for MEME"
            )

        if failures:
            logger.info(
                "MEME pick %s FAILED: %s",
                pick.symbol,
                "; ".join(failures),
            )
            return False, failures

        logger.debug("MEME pick %s PASSED all gates", pick.symbol)
        return True, []

    # ------------------------------------------------------------------
    # Social data integration
    # ------------------------------------------------------------------
    def fetch_social_metrics(self, symbol: str) -> Dict[str, Any]:
        """Fetch social metrics from LunarCrush for a symbol.

        Args:
            symbol: Coin symbol.

        Returns:
            Dict with social metrics.
        """
        try:
            data = self.lunarcrush.get_coin_social(symbol)
            return {
                "social_mentions_24h": data.get("social_mentions_24h", 0),
                "social_engagement_24h": data.get("social_engagement_24h", 0),
                "social_sentiment": data.get("average_sentiment", 0.5),
                "social_contributors": data.get("social_contributors", 0),
                "social_dominance": data.get("social_dominance", 0.0),
            }
        except Exception as exc:
            logger.warning(
                "Failed to fetch social metrics for %s: %s", symbol, exc
            )
            return {}

    # ------------------------------------------------------------------
    # MEME coin scoring
    # ------------------------------------------------------------------
    def score_meme_opportunity(
        self,
        metrics: MemeCoinMetrics,
    ) -> float:
        """Score a MEME coin opportunity on a 0-1 scale.

        Higher score = better risk-adjusted opportunity.
        Penalizes pump signals and high volatility.

        Args:
            metrics: MEME coin metrics.

        Returns:
            Score from 0.0 to 1.0.
        """
        is_pump, _ = self.is_pump(metrics)
        if is_pump:
            return 0.0  # Auto-reject

        score = 0.5  # Base score

        # Volume trend (rising but not spiking)
        if metrics.avg_volume_7d > 0:
            vol_ratio = metrics.volume_24h / metrics.avg_volume_7d
            if 1.2 <= vol_ratio <= 2.0:
                score += 0.15  # Healthy volume growth
            elif vol_ratio > PUMP_VOLUME_THRESHOLD:
                score -= 0.3  # Pump volume

        # Social sentiment (bullish but not euphoric)
        if 0.55 <= metrics.social_sentiment <= 0.75:
            score += 0.10
        elif metrics.social_sentiment > 0.85:
            score -= 0.15  # Euphoria = top signal

        # Holder growth (organic adoption)
        if metrics.holder_change_24h > 0.05:
            score += 0.10
        elif metrics.holder_change_24h < -0.10:
            score -= 0.15  # Holder exodus

        # Smart money flow
        net_smart = metrics.smart_money_inflow - metrics.smart_money_outflow
        if net_smart > 0:
            score += 0.10
        elif net_smart < 0:
            score -= 0.10

        # Contract safety
        if not metrics.is_honeypot and metrics.is_contract_verified:
            score += 0.05
        if metrics.mint_authority_active or metrics.freeze_authority_active:
            score -= 0.20  # Centralization risk

        return max(0.0, min(1.0, score))

    # ------------------------------------------------------------------
    # Batch operations
    # ------------------------------------------------------------------
    def filter_meme_picks(
        self,
        picks: List[PickRecord],
    ) -> Tuple[List[PickRecord], List[Tuple[PickRecord, List[str]]]]:
        """Filter a batch of picks, separating valid MEME picks from rejected.

        Args:
            picks: List of pick records.

        Returns:
            Tuple of (valid_picks, rejected_picks_with_reasons).
        """
        valid: List[PickRecord] = []
        rejected: List[Tuple[PickRecord, List[str]]] = []
        for pick in picks:
            ok, reasons = self.validate_meme_pick(pick)
            if ok:
                valid.append(pick)
            else:
                rejected.append((pick, reasons))
        logger.info(
            "MEME filter: %d valid, %d rejected", len(valid), len(rejected)
        )
        return valid, rejected
