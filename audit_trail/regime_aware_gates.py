"""
Regime-Aware Quality Gates — Adaptive Filtering Per Market Regime.

Addresses HEDGE_FUND_LEVEL_ROOT_CAUSE_ANALYSIS.md Deficiency #2:
Strategies are deployed uniformly regardless of market regime.

Top quant funds use regime decomposition to:
1. Select regime-appropriate strategies
2. Adjust position sizing (reduce in high-vol regimes)
3. Filter signals (some strategies only work in specific regimes)
4. Decompose performance by regime for attribution

Usage:
    from audit_trail.regime_aware_gates import (
        get_current_regime,
        regime_adjusted_confidence,
        regime_adjusted_score_bonus,
        should_admit_pick_by_regime,
    )
"""

from __future__ import annotations
import json
import logging
import os
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, Optional, Tuple, List
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class MarketRegime(Enum):
    """Market regime classification."""
    STRONG_BULL = "STRONG_BULL"
    BULL = "BULL"
    NEUTRAL = "NEUTRAL"
    BEAR = "BEAR"
    STRONG_BEAR = "STRONG_BEAR"
    HIGH_VOLATILITY = "HIGH_VOL"
    LOW_VOLATILITY = "LOW_VOL"
    UNKNOWN = "UNKNOWN"


class RegimeSource(Enum):
    """Where regime data comes from."""
    REGIME_REPORT = "regime_report"       # alpha_engine/data/regime_report.json
    VIX_PROXY = "vix_proxy"               # VIX level as vol regime
    BTC_TREND = "btc_trend"               # BTC 50d MA trend
    FEAR_GREED = "fear_greed"             # Crypto Fear & Greed Index
    MANUAL = "manual"                      # Operator override


@dataclass
class RegimeState:
    """Current market regime with confidence and source."""
    regime: MarketRegime
    confidence: float            # 0.0-1.0, how confident we are in this classification
    source: RegimeSource
    details: Dict[str, Any]      # Raw data used for classification
    timestamp: str               # ISO timestamp of classification

    @property
    def is_bullish(self) -> bool:
        return self.regime in (MarketRegime.STRONG_BULL, MarketRegime.BULL)

    @property
    def is_bearish(self) -> bool:
        return self.regime in (MarketRegime.STRONG_BEAR, MarketRegime.BEAR)

    @property
    def is_volatile(self) -> bool:
        return self.regime == MarketRegime.HIGH_VOLATILITY

    @property
    def direction_bias(self) -> str:
        """Return LONG/SHORT/NEUTRAL based on regime."""
        if self.is_bullish:
            return "LONG"
        if self.is_bearish:
            return "SHORT"
        return "NEUTRAL"


# ── REGIME DATA PATHS ─────────────────────────────────────────────────
_REGIME_REPORT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "alpha_engine", "data", "regime_report.json",
)
_FEAR_GREED_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "alpha_engine", "data", "fear_greed_index.json",
)

# ── CACHE ─────────────────────────────────────────────────────────────
_regime_cache: Dict[str, Any] = {"mtime": 0.0, "state": None}

# ── REGIME-STRATEGY COMPATIBILITY MATRIX ──────────────────────────────
# Strategies that work well in each regime.
# Format: {strategy_pattern: set_of_compatible_regimes}
# If a strategy is NOT listed, it's assumed compatible with ALL regimes.
REGIME_STRATEGY_COMPATIBILITY: Dict[str, set] = {
    # Momentum strategies: work best in trending markets
    "momentum": {MarketRegime.STRONG_BULL, MarketRegime.BULL, MarketRegime.BEAR, MarketRegime.STRONG_BEAR},
    "trend": {MarketRegime.STRONG_BULL, MarketRegime.BULL, MarketRegime.BEAR, MarketRegime.STRONG_BEAR},
    "breakout": {MarketRegime.STRONG_BULL, MarketRegime.STRONG_BEAR, MarketRegime.HIGH_VOLATILITY},

    # Mean-reversion: works best in range-bound/neutral markets
    "mean_reversion": {MarketRegime.NEUTRAL, MarketRegime.LOW_VOLATILITY},
    "rsi_reversion": {MarketRegime.NEUTRAL, MarketRegime.LOW_VOLATILITY},
    "bollinger": {MarketRegime.NEUTRAL, MarketRegime.LOW_VOLATILITY},

    # Carry strategies: work in calm markets
    "carry": {MarketRegime.NEUTRAL, MarketRegime.LOW_VOLATILITY, MarketRegime.BULL},
    "funding_rate": {MarketRegime.NEUTRAL, MarketRegime.BULL},

    # Vol strategies: work in high-vol
    "volatility": {MarketRegime.HIGH_VOLATILITY, MarketRegime.STRONG_BEAR},
    "straddle": {MarketRegime.HIGH_VOLATILITY},

    # Short/bearish strategies: work in bear markets
    "short": {MarketRegime.BEAR, MarketRegime.STRONG_BEAR, MarketRegime.HIGH_VOLATILITY},
    "inverse": {MarketRegime.BEAR, MarketRegime.STRONG_BEAR},
}


def _load_regime_report() -> Optional[Dict[str, Any]]:
    """Load regime_report.json with mtime caching."""
    try:
        st = os.stat(_REGIME_REPORT_PATH)
    except OSError:
        return None
    if st.st_mtime == _regime_cache.get("mtime") and _regime_cache.get("state"):
        return _regime_cache["state"]
    try:
        with open(_REGIME_REPORT_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        _regime_cache.update(mtime=st.st_mtime, state=data)
        return data
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("Failed to load regime_report.json: %s", e)
        return None


def get_current_regime() -> RegimeState:
    """Determine current market regime from available data sources.

    Priority:
    1. regime_report.json (produced by regime_router.py)
    2. BTC trend proxy (50d MA)
    3. Conservative default: NEUTRAL
    """
    report = _load_regime_report()

    if report:
        regime_label = str(report.get("regime", "") or "").upper().strip()
        btc_trend = str(report.get("btc_trend", "") or "").upper().strip()
        fg_value = report.get("fear_greed_value")

        # Map regime_report labels to our enum
        label_map = {
            "STRONG_BULL": MarketRegime.STRONG_BULL,
            "BULL": MarketRegime.BULL,
            "BULLISH": MarketRegime.BULL,
            "TRENDING_UP": MarketRegime.BULL,
            "NEUTRAL": MarketRegime.NEUTRAL,
            "CHOPPY": MarketRegime.NEUTRAL,
            "RANGING": MarketRegime.NEUTRAL,
            "FLAT": MarketRegime.NEUTRAL,
            "BEAR": MarketRegime.BEAR,
            "BEARISH": MarketRegime.BEAR,
            "TRENDING_DOWN": MarketRegime.BEAR,
            "STRONG_BEAR": MarketRegime.STRONG_BEAR,
        }

        regime = label_map.get(regime_label, MarketRegime.UNKNOWN)

        # Refine with Fear & Greed if available
        confidence = 0.7  # Base confidence for regime_report
        if fg_value is not None:
            try:
                fg = int(fg_value)
                if fg < 20 and regime in (MarketRegime.BEAR, MarketRegime.NEUTRAL):
                    regime = MarketRegime.STRONG_BEAR
                    confidence = 0.85
                elif fg > 80 and regime in (MarketRegime.BULL, MarketRegime.NEUTRAL):
                    regime = MarketRegime.STRONG_BULL
                    confidence = 0.85
            except (TypeError, ValueError):
                pass

        # Detect high volatility
        vix = report.get("vix") or report.get("vix_level")
        if vix is not None:
            try:
                v = float(vix)
                if v > 30:
                    regime = MarketRegime.HIGH_VOLATILITY
                    confidence = 0.8
                elif v < 15:
                    if regime == MarketRegime.UNKNOWN:
                        regime = MarketRegime.LOW_VOLATILITY
                    confidence = max(confidence, 0.75)
            except (TypeError, ValueError):
                pass

        if regime == MarketRegime.UNKNOWN:
            # Fall back to BTC trend
            if btc_trend in ("UP", "BULLISH"):
                regime = MarketRegime.BULL
                confidence = 0.5
            elif btc_trend in ("DOWN", "BEARISH"):
                regime = MarketRegime.BEAR
                confidence = 0.5
            else:
                regime = MarketRegime.NEUTRAL
                confidence = 0.3

        return RegimeState(
            regime=regime,
            confidence=confidence,
            source=RegimeSource.REGIME_REPORT,
            details=report,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    # No regime data available — conservative default
    return RegimeState(
        regime=MarketRegime.NEUTRAL,
        confidence=0.2,
        source=RegimeSource.MANUAL,
        details={"reason": "no regime_report.json found"},
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def regime_adjusted_confidence(
    base_confidence: float,
    regime: RegimeState,
    asset_class: str = "CRYPTO",
    direction: str = "LONG",
) -> float:
    """Adjust pick confidence based on current market regime.

    In aligned regimes (bull + LONG), boost confidence.
    In contra regimes (bull + SHORT), penalize.
    In high volatility, reduce all confidence.
    """
    ac = str(asset_class or "").upper()
    d = str(direction or "").upper()

    # High volatility penalty: reduce confidence across the board
    if regime.is_volatile:
        base_confidence *= 0.85

    # Direction alignment bonus/penalty
    if d == "LONG":
        if regime.is_bullish:
            base_confidence *= 1.10  # Aligned: bull + LONG
        elif regime.is_bearish:
            base_confidence *= 0.85  # Contra: bear + LONG
    elif d == "SHORT":
        if regime.is_bearish:
            base_confidence *= 1.10  # Aligned: bear + SHORT
        elif regime.is_bullish:
            base_confidence *= 0.80  # Contra: bull + SHORT (crypto SHORT already weak)

    # Crypto-specific: bull regime SHORT penalty (from Phase 2-A findings)
    if ac == "CRYPTO" and d == "SHORT" and regime.is_bullish:
        base_confidence *= 0.75  # Heavy penalty — crypto SHORT PF=1.00 in bull

    # Forex: less regime-sensitive (macro-driven)
    if ac == "FOREX":
        base_confidence *= 0.95  # Slight dampening — regime model less reliable for FX

    return max(0.0, min(1.0, base_confidence))


def regime_adjusted_score_bonus(
    base_score: float,
    regime: RegimeState,
    asset_class: str = "CRYPTO",
    direction: str = "LONG",
) -> float:
    """Compute score adjustment based on regime alignment.

    Returns the BONUS to add to the base score (can be negative).
    """
    d = str(direction or "").upper()
    ac = str(asset_class or "").upper()
    bonus = 0.0

    # Direction alignment
    if d == "LONG" and regime.is_bullish:
        bonus += 5.0
    elif d == "SHORT" and regime.is_bearish:
        bonus += 5.0
    elif d == "LONG" and regime.is_bearish:
        bonus -= 3.0
    elif d == "SHORT" and regime.is_bullish:
        bonus -= 5.0  # Heavy penalty for contra-trend shorts

    # High volatility: small penalty (uncertainty)
    if regime.is_volatile:
        bonus -= 2.0

    # Crypto SHORT in bull: additional penalty
    if ac == "CRYPTO" and d == "SHORT" and regime.is_bullish:
        bonus -= 8.0

    return bonus


def should_admit_pick_by_regime(
    pick: Dict[str, Any],
    regime: Optional[RegimeState] = None,
) -> Tuple[bool, str]:
    """Check if a pick should be admitted given current regime.

    Returns (admitted, reason).
    """
    if regime is None:
        regime = get_current_regime()

    strategy = str(pick.get("strategy") or "").lower()
    direction = str(pick.get("direction") or pick.get("signal_type") or "").upper()
    ac = str(pick.get("asset_class") or "CRYPTO").upper()

    # Check strategy-regime compatibility
    for pattern, compatible_regimes in REGIME_STRATEGY_COMPATIBILITY.items():
        if pattern in strategy:
            if regime.regime not in compatible_regimes:
                return False, (
                    f"regime_mismatch: strategy '{strategy}' incompatible with "
                    f"regime {regime.regime.value} (confidence {regime.confidence:.0%})"
                )
            break

    # Crypto SHORT hard-gate in bull regime (Phase 2-A recommendation)
    if ac == "CRYPTO" and direction == "SHORT" and regime.is_bullish and regime.confidence > 0.6:
        return False, "crypto_short_blocked_in_bull_regime"

    return True, "regime_ok"


def get_regime_performance_decomposition(
    closed_picks: list,
) -> Dict[str, Dict[str, Any]]:
    """Decompose closed-pick performance by regime at entry time.

    Returns:
        {regime_label: {count, wins, losses, wr, avg_pnl, pf}}

    Note: This uses regime_report state — for historical decomposition,
    you'd need regime labels stamped on each pick at entry time.
    """
    from collections import defaultdict

    stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "count": 0, "wins": 0, "losses": 0, "pnl_sum": 0.0,
        "gross_win": 0.0, "gross_loss": 0.0,
    })

    for pick in closed_picks:
        if not isinstance(pick, dict):
            continue
        # Use stamped regime if available, else "UNKNOWN"
        regime_label = str(pick.get("regime_at_entry") or pick.get("regime") or "UNKNOWN").upper()
        pnl = 0.0
        for k in ("pnl_pct", "net_pnl_pct"):
            v = pick.get(k)
            if v is not None:
                try:
                    pnl = float(v)
                    break
                except (TypeError, ValueError):
                    continue

        s = stats[regime_label]
        s["count"] += 1
        s["pnl_sum"] += pnl
        if pnl > 0:
            s["wins"] += 1
            s["gross_win"] += pnl
        elif pnl < 0:
            s["losses"] += 1
            s["gross_loss"] += abs(pnl)

    # Compute derived metrics
    result = {}
    for label, s in stats.items():
        count = s["count"]
        wr = s["wins"] / max(1, count)
        pf = s["gross_win"] / max(0.01, s["gross_loss"])
        result[label] = {
            "count": count,
            "wins": s["wins"],
            "losses": s["losses"],
            "win_rate": round(wr, 4),
            "avg_pnl": round(s["pnl_sum"] / max(1, count), 4),
            "profit_factor": round(pf, 4),
            "total_pnl": round(s["pnl_sum"], 4),
        }

    return result
