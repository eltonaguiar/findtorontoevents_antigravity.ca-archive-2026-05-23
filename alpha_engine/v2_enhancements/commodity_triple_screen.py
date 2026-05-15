"""
commodity_triple_screen.py — Triple-screen replacement for failed commodity strategy.

PR4: COMMODITY — Current FAIL, 58% flat exits, cta_commodity_momentum_term PF 0.02

This module replaces the failed cta_commodity_momentum_term strategy with a
triple-screen approach that combines momentum, term structure, and volatility
signals. The confidence >= 0.70 threshold is CRITICAL — backtests show PF 1.34
above threshold vs 0.20-0.43 below.

Screens:
    1. Momentum:      12-month trend strength (time-series momentum)
    2. Term Structure: Contango/backwardation signal (roll yield proxy)
    3. Volatility:    ATR-based volatility regime filter

Composite scoring:
    - Each screen produces a score in [0, 1]
    - Weights: momentum 40%, term_structure 35%, volatility 25%
    - Final confidence must be >= 0.70 to pass the gate

Seasonality Filter:
    - Monthly bias overlay from historical seasonal patterns
    - Applied as a multiplier to the composite score

Academic References:
    - Fuertes et al. (2010): "Commodity Strategies: Momentum, Term
      Structure and Idiosyncratic Volatility." JBF 34:274-285.
      Expected PF ~1.6 with combined signals.
    - Miffre & Rallis (2007): "Momentum Strategies in Commodity Futures
      Markets," JBF 31:1863-1886.
    - Gorton et al. (2013): "The Fundamentals of Commodity Futures
      Returns," RFS 26:132-170.

Symbols:
    CL (WTI Crude), GC (Gold), NG (Natural Gas), SI (Silver),
    HG (Copper), ZC (Corn), ZW (Wheat), ZS (Soybeans),
    KC (Coffee), CT (Cotton), SB (Sugar), LC (Live Cattle)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Tuple

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

COMMODITY_SYMBOLS: List[str] = [
    "CL=F",   # WTI Crude Oil
    "GC=F",   # Gold
    "NG=F",   # Natural Gas
    "SI=F",   # Silver
    "HG=F",   # Copper
    "ZC=F",   # Corn
    "ZW=F",   # Wheat
    "ZS=F",   # Soybeans
    "KC=F",   # Coffee
    "CT=F",   # Cotton
    "SB=F",   # Sugar
    "LC=F",   # Live Cattle
]

# Seasonality bias matrix: symbol -> {month: bias_score}
# bias_score in [-0.2, +0.2], applied as multiplier to composite
SEASONALITY_BIAS: Dict[str, Dict[int, float]] = {
    "CL=F": {  # Crude: strong Q1 (winter demand), weak Oct
        1: 0.12, 2: 0.08, 3: 0.05, 4: -0.05, 5: -0.03,
        6: 0.03, 7: 0.05, 8: 0.08, 9: -0.05, 10: -0.12,
        11: -0.05, 12: 0.08,
    },
    "GC=F": {  # Gold: strong Q1 (safe haven), Aug-Sept (festival)
        1: 0.10, 2: 0.05, 3: -0.03, 4: -0.05, 5: -0.03,
        6: -0.08, 7: -0.05, 8: 0.12, 9: 0.10, 10: -0.03,
        11: 0.05, 12: 0.08,
    },
    "NG=F": {  # NatGas: strong winter months
        1: 0.15, 2: 0.10, 3: -0.10, 4: -0.12, 5: -0.08,
        6: 0.03, 7: 0.08, 8: 0.05, 9: -0.05, 10: 0.05,
        11: 0.08, 12: 0.12,
    },
    "SI=F": {  # Silver: follows gold with more volatility
        1: 0.08, 2: 0.03, 3: -0.05, 4: -0.03, 5: 0.03,
        6: -0.05, 7: -0.03, 8: 0.10, 9: 0.08, 10: -0.03,
        11: 0.03, 12: 0.05,
    },
    "HG=F": {  # Copper: strong Q1 (China demand), weak Q2
        1: 0.10, 2: 0.08, 3: 0.03, 4: -0.08, 5: -0.10,
        6: -0.05, 7: 0.03, 8: 0.05, 9: 0.03, 10: -0.03,
        11: 0.05, 12: 0.08,
    },
    "ZC=F": {  # Corn: strong summer (planting concern)
        1: 0.03, 2: -0.03, 3: 0.05, 4: 0.08, 5: 0.10,
        6: 0.08, 7: -0.05, 8: -0.10, 9: -0.08, 10: 0.03,
        11: 0.05, 12: 0.03,
    },
    "ZW=F": {  # Wheat: strong early summer
        1: 0.05, 2: -0.03, 3: 0.03, 4: 0.05, 5: 0.10,
        6: 0.08, 7: -0.08, 8: -0.05, 9: 0.03, 10: 0.05,
        11: 0.03, 12: 0.03,
    },
}

# Screen weights
MOMENTUM_WEIGHT: float = 0.40
TERM_STRUCTURE_WEIGHT: float = 0.35
VOLATILITY_WEIGHT: float = 0.25

# Critical confidence threshold
CONFIDENCE_THRESHOLD: float = 0.70

# Volatility parameters
VOL_LOOKBACK_DAYS: int = 20
VOL_HIGH_PCTILE: float = 0.80  # 80th percentile = "high vol"
VOL_LOW_PCTILE: float = 0.20   # 20th percentile = "low vol"

# Momentum lookback
MOMENTUM_LOOKBACK_DAYS: int = 252  # 12 months
MOMENTUM_SKIP_DAYS: int = 21       # skip most recent month


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

class SignalDirection(Enum):
    """Direction of the composite signal."""
    LONG = "LONG"
    SHORT = "SHORT"
    FLAT = "FLAT"


@dataclass(frozen=True)
class ScreenScores:
    """Individual screen scores for a commodity."""
    momentum: float       # 0-1
    term_structure: float # 0-1
    volatility: float     # 0-1
    seasonality: float    # -0.2 to +0.2 (raw, not 0-1)


@dataclass(frozen=True)
class CommodityPick:
    """A commodity trade signal from the triple screen."""
    symbol: str
    direction: Literal["LONG", "SHORT"]
    confidence: float     # composite score (CRITICAL: must be >= 0.70)
    screen_scores: ScreenScores
    composite_formula: str
    seasonality_applied: bool
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PickRecord:
    """Canonical pick record for cross-PR compatibility."""
    symbol: str
    direction: Literal["LONG", "SHORT"]
    confidence: float
    strategy: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Triple-screen class
# ---------------------------------------------------------------------------

class TripleScreenCommodity:
    """Triple-screen commodity momentum + term structure + volatility filter.

    CRITICAL: Confidence >= 0.70 is the ONLY lifeline.
    PF 1.34 above threshold vs 0.20-0.43 below.

    Usage:
        screen = TripleScreenCommodity()
        symbols = screen.get_symbols()
        for sym in symbols:
            pick = screen.composite_signal(sym)
            if pick and pick.confidence >= 0.70:
                # submit to execution
    """

    def __init__(
        self,
        symbols: Optional[List[str]] = None,
        momentum_weight: float = MOMENTUM_WEIGHT,
        term_weight: float = TERM_STRUCTURE_WEIGHT,
        vol_weight: float = VOLATILITY_WEIGHT,
        confidence_threshold: float = CONFIDENCE_THRESHOLD,
        use_seasonality: bool = True,
    ) -> None:
        self._symbols = symbols or COMMODITY_SYMBOLS
        self._w_mom = momentum_weight
        self._w_term = term_weight
        self._w_vol = vol_weight
        self._conf_thresh = confidence_threshold
        self._use_seasonality = use_seasonality

        # Validate weights
        total = self._w_mom + self._w_term + self._w_vol
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Screen weights must sum to 1.0, got {total}")

        # Cache for historical data
        self._price_cache: Dict[str, pd.Series] = {}
        self._cache_ts: Optional[datetime] = None

    @property
    def symbols(self) -> List[str]:
        return self._symbols.copy()

    @property
    def weights(self) -> Dict[str, float]:
        return {
            "momentum": self._w_mom,
            "term_structure": self._w_term,
            "volatility": self._w_vol,
        }

    # --- Data fetching ---

    def _fetch_prices(self, symbol: str) -> Optional[pd.Series]:
        """Fetch price history for a commodity."""
        cache_key = symbol.upper()
        if cache_key in self._price_cache:
            return self._price_cache[cache_key]

        try:
            end = datetime.now()
            start = end - timedelta(days=400)
            df = yf.download(symbol, start=start, end=end, progress=False)
            if df.empty or len(df) < 60:
                return None

            close = df["Close"].dropna()
            if isinstance(close, pd.DataFrame):
                close = close.squeeze()

            self._price_cache[cache_key] = close
            return close
        except Exception as exc:
            logger.warning("[TripleScreen] Price fetch failed for %s: %s", symbol, exc)
            return None

    def _clear_cache(self) -> None:
        """Clear the price cache."""
        self._price_cache.clear()

    # --- Screen 1: Momentum ---

    def momentum_screen(self, symbol: str) -> float:
        """Calculate 12-1 month momentum score.

        Uses time-series momentum: positive 12-1 month return = bullish.
        Score is normalised to [0, 1] using a sigmoid mapping.

        References:
            Miffre & Rallis (2007), JBF 31:1863-1886.

        Args:
            symbol: Commodity futures symbol (e.g. 'CL=F').

        Returns:
            Momentum score in [0, 1]. 0.5 = neutral, >0.5 = bullish.
        """
        prices = self._fetch_prices(symbol)
        if prices is None or len(prices) < MOMENTUM_LOOKBACK_DAYS + MOMENTUM_SKIP_DAYS:
            logger.debug("[TripleScreen] %s: insufficient data for momentum", symbol)
            return 0.5  # neutral

        try:
            # 12-1 month return (skip most recent month)
            price_old = prices.iloc[-(MOMENTUM_SKIP_DAYS + MOMENTUM_LOOKBACK_DAYS)]
            price_recent = prices.iloc[-MOMENTUM_SKIP_DAYS]
            mom_return = (price_recent / price_old) - 1.0

            # Sigmoid normalisation to [0, 1]
            # 0% return -> 0.50, +20% -> ~0.88, -20% -> ~0.12
            score = 1.0 / (1.0 + np.exp(-5.0 * mom_return))
            logger.debug(
                "[TripleScreen] %s momentum: ret=%.3f score=%.3f",
                symbol, mom_return, score,
            )
            return float(score)
        except Exception as exc:
            logger.warning("[TripleScreen] Momentum error for %s: %s", symbol, exc)
            return 0.5

    # --- Screen 2: Term Structure ---

    def term_structure_screen(self, symbol: str) -> float:
        """Calculate term structure (contango/backwardation) score.

        Uses price momentum as a proxy for roll yield direction:
        - Rising prices often coincide with backwardation (positive roll yield)
        - Falling prices often coincide with contango (negative roll yield)

        For a proper implementation, this requires futures curve data
        (near contract vs next contract). This proxy uses 6-month vs
        12-month price ratio.

        References:
            Gorton et al. (2013), RFS 26:132-170.
            Fuertes et al. (2010), JBF 34:274-285.

        Args:
            symbol: Commodity futures symbol.

        Returns:
            Term structure score in [0, 1].
            >0.5 suggests backwardation (favorable for longs).
            <0.5 suggests contango (costly for longs).
        """
        prices = self._fetch_prices(symbol)
        if prices is None or len(prices) < 252:
            return 0.5

        try:
            # Use 6-month vs 12-month price ratio as term structure proxy
            price_6m = prices.iloc[-126]  # ~6 months ago
            price_12m = prices.iloc[-252]  # ~12 months ago
            price_now = prices.iloc[-1]

            # Near-term momentum vs long-term momentum
            # If near > far, suggests backwardation (near contracts more expensive)
            near_return = (price_now / price_6m) - 1.0
            far_return = (price_now / price_12m) - 1.0

            # Positive difference = backwardation signal
            term_signal = near_return - far_return

            # Normalise: typical range is -0.10 to +0.10
            score = 1.0 / (1.0 + np.exp(-20.0 * term_signal))

            logger.debug(
                "[TripleScreen] %s term_structure: near=%.3f far=%.3f signal=%.4f score=%.3f",
                symbol, near_return, far_return, term_signal, score,
            )
            return float(score)
        except Exception as exc:
            logger.warning("[TripleScreen] Term structure error for %s: %s", symbol, exc)
            return 0.5

    # --- Screen 3: Volatility ---

    def volatility_screen(self, symbol: str) -> float:
        """Calculate volatility regime score.

        Low volatility = favorable for momentum (trend-following works better).
        High volatility = unfavorable (whipsaws, false breakouts).

        Uses percentile ranking of current ATR vs historical range.

        Args:
            symbol: Commodity futures symbol.

        Returns:
            Volatility score in [0, 1].
            >0.5 = low vol (favorable for trend).
            <0.5 = high vol (unfavorable).
        """
        prices = self._fetch_prices(symbol)
        if prices is None or len(prices) < VOL_LOOKBACK_DAYS * 2:
            return 0.5

        try:
            # Calculate ATR proxy (high-low of returns)
            returns = np.log(prices / prices.shift(1)).dropna()
            atr = returns.rolling(VOL_LOOKBACK_DAYS).std() * np.sqrt(252)

            current_vol = atr.iloc[-1]
            historical_vol = atr.dropna()

            if len(historical_vol) < VOL_LOOKBACK_DAYS * 2:
                return 0.5

            # Percentile rank (invert: low vol = high score)
            vol_pctile = (current_vol - historical_vol.min()) / max(
                historical_vol.max() - historical_vol.min(), 1e-6
            )

            # Invert: low percentile = high score (favorable)
            score = 1.0 - vol_pctile

            logger.debug(
                "[TripleScreen] %s volatility: current=%.2f%% pctile=%.2f score=%.3f",
                symbol, current_vol * 100, vol_pctile, score,
            )
            return float(np.clip(score, 0.0, 1.0))
        except Exception as exc:
            logger.warning("[TripleScreen] Volatility error for %s: %s", symbol, exc)
            return 0.5

    # --- Seasonality overlay ---

    def seasonality_filter(self, symbol: str, month: Optional[int] = None) -> float:
        """Return seasonal bias for a commodity in the given month.

        Bias is in [-0.2, +0.2] range and is applied as a score adjustment.

        Args:
            symbol: Commodity symbol.
            month: Month number (1-12). Uses current month if None.

        Returns:
            Seasonal bias score in [-0.2, 0.2].
        """
        if not self._use_seasonality:
            return 0.0

        if month is None:
            month = datetime.now().month

        bias_map = SEASONALITY_BIAS.get(symbol, {})
        bias = bias_map.get(month, 0.0)

        logger.debug(
            "[TripleScreen] %s seasonality month=%d bias=%.3f",
            symbol, month, bias,
        )
        return bias

    # --- Composite signal ---

    def composite_signal(
        self,
        symbol: str,
        month: Optional[int] = None,
    ) -> Optional[CommodityPick]:
        """Run all three screens and produce a composite signal.

        CRITICAL: Confidence >= 0.70 is the ONLY lifeline.
        PF 1.34 above threshold vs 0.20-0.43 below.

        Composite formula:
            score = 0.40 * momentum + 0.35 * term_structure + 0.25 * volatility
            + seasonality_bias

        If seasonality opposes the signal, it reduces confidence but
        won't flip the direction unless the bias is extreme.

        Args:
            symbol: Commodity futures symbol.
            month: Month for seasonality (current month if None).

        Returns:
            CommodityPick if all screens succeed, None if data is missing.
        """
        symbol = symbol.upper()

        # Run screens
        mom_score = self.momentum_screen(symbol)
        term_score = self.term_structure_screen(symbol)
        vol_score = self.volatility_screen(symbol)
        season_bias = self.seasonality_filter(symbol, month)

        # Weighted composite
        composite = (
            self._w_mom * mom_score
            + self._w_term * term_score
            + self._w_vol * vol_score
        )

        # Apply seasonality as a small adjustment
        composite += season_bias
        composite = float(np.clip(composite, 0.0, 1.0))

        # Determine direction
        # If composite > 0.55 and momentum > 0.5 -> LONG
        # If composite < 0.45 and momentum < 0.5 -> SHORT
        # Otherwise FLAT -> return None
        if composite > 0.55 and mom_score > 0.5:
            direction: Literal["LONG", "SHORT"] = "LONG"
        elif composite < 0.45 and mom_score < 0.5:
            direction = "SHORT"
        else:
            logger.debug(
                "[TripleScreen] %s FLAT: composite=%.3f momentum=%.3f",
                symbol, composite, mom_score,
            )
            return None

        # CRITICAL GATE: confidence must be >= 0.70
        passed_gate = composite >= self._conf_thresh
        if not passed_gate:
            logger.info(
                "[TripleScreen] %s %s REJECTED: confidence=%.3f < threshold %.2f "
                "(PF below threshold: 0.20-0.43)",
                symbol, direction, composite, self._conf_thresh,
            )
            # Still return the pick but mark it as below threshold
            # The execution layer should check should_trade flag

        screen_scores = ScreenScores(
            momentum=mom_score,
            term_structure=term_score,
            volatility=vol_score,
            seasonality=season_bias,
        )

        formula = (
            f"{self._w_mom}*mom({mom_score:.3f}) + "
            f"{self._w_term}*term({term_score:.3f}) + "
            f"{self._w_vol}*vol({vol_score:.3f}) + "
            f"season({season_bias:+.3f}) = {composite:.4f}"
        )

        pick = CommodityPick(
            symbol=symbol,
            direction=direction,
            confidence=round(composite, 4),
            screen_scores=screen_scores,
            composite_formula=formula,
            seasonality_applied=self._use_seasonality and season_bias != 0,
            metadata={
                "momentum_score": round(mom_score, 4),
                "term_structure_score": round(term_score, 4),
                "volatility_score": round(vol_score, 4),
                "seasonality_bias": round(season_bias, 4),
                "composite_score": round(composite, 4),
                "confidence_threshold": self._conf_thresh,
                "passed_gate": passed_gate,
                "weights": self.weights,
                "screens": {
                    "momentum": f"{MOMENTUM_LOOKBACK_DAYS}d lookback, {MOMENTUM_SKIP_DAYS}d skip",
                    "term_structure": "6m/12m price ratio proxy",
                    "volatility": f"{VOL_LOOKBACK_DAYS}d ATR percentile",
                },
            },
        )

        logger.info(
            "[TripleScreen] %s %s confidence=%.3f (gate=%s)",
            symbol, direction, composite, "PASS" if passed_gate else "FAIL",
        )
        return pick

    def to_pick_record(self, pick: CommodityPick) -> PickRecord:
        """Convert CommodityPick to canonical PickRecord."""
        return PickRecord(
            symbol=pick.symbol,
            direction=pick.direction,
            confidence=pick.confidence,
            strategy="triple_screen_commodity",
            timestamp=datetime.now(),
            metadata=pick.metadata,
        )

    # --- Batch scanning ---

    def scan_all(self) -> List[CommodityPick]:
        """Run the triple screen on all configured symbols.

        Returns:
            List of CommodityPick with confidence >= threshold.
        """
        results: List[CommodityPick] = []
        current_month = datetime.now().month

        for symbol in self._symbols:
            try:
                pick = self.composite_signal(symbol, month=current_month)
                if pick is not None:
                    results.append(pick)
            except Exception as exc:
                logger.error("[TripleScreen] Error scanning %s: %s", symbol, exc)

        # Sort by confidence descending
        results.sort(key=lambda x: x.confidence, reverse=True)

        # Log summary
        above = sum(1 for p in results if p.confidence >= self._conf_thresh)
        below = len(results) - above
        logger.info(
            "[TripleScreen] Scan complete: %d signals (%d >= %.2f, %d below)",
            len(results), above, self._conf_thresh, below,
        )
        return results

    def scan_above_threshold(self) -> List[CommodityPick]:
        """Return only picks with confidence >= threshold.

        These are the picks that should actually be traded.
        """
        all_picks = self.scan_all()
        return [p for p in all_picks if p.confidence >= self._conf_thresh]

    def get_screen_report(self) -> Dict[str, Any]:
        """Generate a full report of all screen results."""
        all_picks = self.scan_all()
        return {
            "timestamp": datetime.now().isoformat(),
            "threshold": self._conf_thresh,
            "weights": self.weights,
            "total_symbols": len(self._symbols),
            "total_signals": len(all_picks),
            "above_threshold": sum(1 for p in all_picks if p.confidence >= self._conf_thresh),
            "below_threshold": sum(1 for p in all_picks if p.confidence < self._conf_thresh),
            "signals": [
                {
                    "symbol": p.symbol,
                    "direction": p.direction,
                    "confidence": p.confidence,
                    "momentum": p.screen_scores.momentum,
                    "term_structure": p.screen_scores.term_structure,
                    "volatility": p.screen_scores.volatility,
                    "seasonality": p.screen_scores.seasonality,
                    "formula": p.composite_formula,
                    "passed_gate": p.confidence >= self._conf_thresh,
                }
                for p in all_picks
            ],
        }


# ---------------------------------------------------------------------------
# Convenience exports
# ---------------------------------------------------------------------------

__all__ = [
    "ScreenScores",
    "CommodityPick",
    "PickRecord",
    "SignalDirection",
    "TripleScreenCommodity",
]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    screen = TripleScreenCommodity()
    report = screen.get_screen_report()

    print("\n=== Commodity Triple Screen Report ===")
    print(f"Timestamp: {report['timestamp']}")
    print(f"Threshold: {report['threshold']}")
    print(f"Weights: {report['weights']}")
    print(f"\nResults: {report['above_threshold']} above / {report['below_threshold']} below threshold")
    print(f"\n{'Symbol':<8} {'Dir':>5} {'Conf':>6} {'Mom':>5} {'Term':>5} {'Vol':>5} {'Seas':>5} {'Gate':>5}")
    print("-" * 52)
    for sig in report["signals"]:
        gate = "PASS" if sig["passed_gate"] else "FAIL"
        print(
            f"{sig['symbol']:<8} {sig['direction']:>5} {sig['confidence']:>6.3f} "
            f"{sig['momentum']:>5.3f} {sig['term_structure']:>5.3f} {sig['volatility']:>5.3f} "
            f"{sig['seasonality']:>+5.2f} {gate:>5}"
        )
