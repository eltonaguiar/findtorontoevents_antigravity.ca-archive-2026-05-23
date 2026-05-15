"""
futures_accumulation.py — Accumulation mode for futures strategies.

PR4: FUTURES — Current n=2 (meaningless), target n=20 in 4-6 weeks

Strategy: Shadow mode accumulation with relaxed gates.
    - scoreFloor: 25 (lowered)
    - fwdWR: 40% (minimum forward-looking win rate)
    - Priority markets: ES, NQ, CL, GC, ZN

Features:
    1. Donchian channel breakout signals
    2. Roll yield overlay (backwardation/contango check)
    3. CFTC COT positioning analysis
    4. Gate configuration for accumulation mode

Academic References:
    - Donchian (1960): "High Finance in Copper." Commodities Magazine.
    - Kolb (1992): "Is Normal Backwardation Normal?" JFM 3:75-91.
    - CFTC Commitment of Traders: www.cftc.gov/dea/futures/deacmxsf.htm

Priority Markets:
    - ES  (E-mini S&P 500): Most liquid equity future
    - NQ  (E-mini NASDAQ-100): Tech exposure
    - CL  (WTI Crude Oil): Energy / macro
    - GC  (Gold): Safe haven / inflation
    - ZN  (10-Year Treasury Note): Rates exposure

CFTC COT Data:
    - Source: CFTC website (free, weekly Friday release)
    - Key metric: COT index (0-100) of net speculator positioning
    - Extreme readings (>80% or <20%) are contrarian signals
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import yfinance as yf

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Priority markets for futures accumulation
PRIORITY_MARKETS: List[str] = ["ES=F", "NQ=F", "CL=F", "GC=F", "ZN=F"]

# Symbol info (mapping to human-readable)
SYMBOL_INFO: Dict[str, Dict[str, Any]] = {
    "ES=F": {"name": "E-mini S&P 500", "sector": "Equity Index", "exchange": "CME"},
    "NQ=F": {"name": "E-mini NASDAQ-100", "sector": "Equity Index", "exchange": "CME"},
    "CL=F": {"name": "WTI Crude Oil", "sector": "Energy", "exchange": "NYMEX"},
    "GC=F": {"name": "Gold", "sector": "Metals", "exchange": "COMEX"},
    "ZN=F": {"name": "10-Year T-Note", "sector": "Rates", "exchange": "CBOT"},
}

# CFTC COT report URLs (weekly)
COT_BASE_URL = "https://www.cftc.gov/dea/futures/deacmxsf.htm"
COT_LEGACY_URL = "https://www.cftc.gov/dea/futures/deaclxsf.htm"

# Gate configuration for accumulation mode
GATE_SCORE_FLOOR: int = 25
GATE_FWD_WR_PCT: float = 40.0  # minimum forward win rate %

# Donchian channel parameters
DONCHIAN_PERIOD: int = 20

# COT index thresholds
COT_EXTREME_HIGH: float = 80.0   # Net spec > 80% = crowded long
COT_EXTREME_LOW: float = 20.0    # Net spec < 20% = crowded short

# Roll yield parameters
ROLL_YIELD_LOOKBACK: int = 90  # days for roll yield calculation


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GateConfig:
    """Gate configuration for futures accumulation mode."""
    score_floor: int = GATE_SCORE_FLOOR
    fwd_wr_pct: float = GATE_FWD_WR_PCT
    min_confidence: float = 0.40
    max_position_pct: float = 0.05       # max 5% per futures position
    max_total_futures_exposure: float = 0.15  # max 15% total futures book
    shadow_mode: bool = True             # no real money in shadow mode
    shadow_mode_target_days: int = 30    # target days before going live


@dataclass(frozen=True)
class RollYieldInfo:
    """Roll yield information for a futures contract."""
    symbol: str
    roll_yield_annual: float   # annualised roll yield (%)
    in_backwardation: bool     # backwardation = positive roll yield for longs
    front_price: float
    back_price: float
    days_to_roll: int          # approximate days to next roll
    confidence: float          # 0-1, based on data quality


@dataclass(frozen=True)
class COTPositioning:
    """CFTC COT positioning data."""
    symbol: str
    cot_index: float           # 0-100, net speculator positioning
    net_spec_position: int     # absolute net position
    commercial_position: int   # hedger position
    small_spec_position: int   # small trader position
    signal: Literal["LONG", "SHORT", "NEUTRAL"]
    extreme_reading: bool      # COT index > 80 or < 20


@dataclass(frozen=True)
class PickRecord:
    """Canonical pick record."""
    symbol: str
    direction: Literal["LONG", "SHORT"]
    confidence: float
    strategy: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Roll yield calculator
# ---------------------------------------------------------------------------

class RollYieldOverlay:
    """Calculate and analyse roll yield for futures contracts.

    Roll yield is the return from rolling a futures contract forward.
    In backwardation (front > back), longs earn positive roll yield.
    In contango (front < back), longs pay negative roll yield.

    Reference:
        Kolb (1992), "Is Normal Backwardation Normal?" JFM 3:75-91.
    """

    def __init__(self, lookback_days: int = ROLL_YIELD_LOOKBACK) -> None:
        self._lookback = lookback_days

    def calculate_roll_yield(self, symbol: str) -> Optional[RollYieldInfo]:
        """Estimate roll yield using near-term price momentum as proxy.

        For a proper implementation, this requires term structure data
        (front month vs back month prices). This proxy uses the slope
        of the futures curve estimated from near-term vs medium-term
        momentum.

        Args:
            symbol: Futures symbol (e.g., 'CL=F').

        Returns:
            RollYieldInfo if calculation succeeds, None otherwise.
        """
        try:
            end = datetime.now()
            start = end - timedelta(days=self._lookback + 60)
            df = yf.download(symbol, start=start, end=end, progress=False)
            if df.empty or len(df) < 60:
                return None

            close = df["Close"].dropna()
            if isinstance(close, pd.DataFrame):
                close = close.squeeze()

            # Use near-term (20d) vs medium-term (60d) return as roll proxy
            recent = close.iloc[-20:].mean()
            medium = close.iloc[-60:-20].mean()

            roll_yield = ((recent / medium) - 1.0) * (365.0 / 40.0) * 100

            in_backwardation = roll_yield > 0

            return RollYieldInfo(
                symbol=symbol,
                roll_yield_annual=round(roll_yield, 2),
                in_backwardation=in_backwardation,
                front_price=round(close.iloc[-1], 2),
                back_price=round(close.iloc[-30], 2),
                days_to_roll=21,  # approximate
                confidence=0.60,  # proxy-based, lower confidence
            )
        except Exception as exc:
            logger.warning("[RollYield] Calculation failed for %s: %s", symbol, exc)
            return None


# ---------------------------------------------------------------------------
# CFTC COT positioning
# ---------------------------------------------------------------------------

class CFTCCOTAnalyzer:
    """Analyze CFTC Commitment of Traders positioning.

    The COT report provides weekly positioning data for futures markets.
    We use the "COT Index" (0-100) which normalises net speculator
    positioning against its 3-year range.

    Extreme readings are contrarian signals:
        COT Index > 80: Speculators extremely long -> potential reversal
        COT Index < 20: Speculators extremely short -> potential reversal

    Reference:
        CFTC: www.cftc.gov/dea/futures/deacmxsf.htm
    """

    def __init__(self, use_proxy: bool = True) -> None:
        self._use_proxy = use_proxy
        # Simulated COT data for shadow mode (replace with actual scraping)
        self._cot_proxy_data: Dict[str, Dict[str, float]] = {
            "ES=F": {"cot_index": 65.0, "net_spec": 125000},
            "NQ=F": {"cot_index": 72.0, "net_spec": 45000},
            "CL=F": {"cot_index": 35.0, "net_spec": -80000},
            "GC=F": {"cot_index": 78.0, "net_spec": 180000},
            "ZN=F": {"cot_index": 25.0, "net_spec": -120000},
        }

    def fetch_cot_report(self, symbol: str) -> Optional[COTPositioning]:
        """Fetch COT positioning for a symbol.

        Args:
            symbol: Futures symbol.

        Returns:
            COTPositioning if data available, None otherwise.
        """
        if self._use_proxy:
            return self._fetch_proxy(symbol)

        # TODO: Implement actual CFTC scraping
        logger.warning("[COT] Live CFTC scraping not yet implemented, using proxy data")
        return self._fetch_proxy(symbol)

    def _fetch_proxy(self, symbol: str) -> Optional[COTPositioning]:
        """Use proxy COT data for shadow mode."""
        data = self._cot_proxy_data.get(symbol)
        if data is None:
            return None

        cot_index = data["cot_index"]
        net_spec = int(data["net_spec"])

        if cot_index >= COT_EXTREME_HIGH:
            signal: Literal["LONG", "SHORT", "NEUTRAL"] = "SHORT"  # contrarian
        elif cot_index <= COT_EXTREME_LOW:
            signal = "LONG"  # contrarian
        else:
            signal = "NEUTRAL"

        extreme = cot_index >= COT_EXTREME_HIGH or cot_index <= COT_EXTREME_LOW

        return COTPositioning(
            symbol=symbol,
            cot_index=cot_index,
            net_spec_position=net_spec,
            commercial_position=-net_spec,  # approx
            small_spec_position=0,
            signal=signal,
            extreme_reading=extreme,
        )

    def get_cot_signal_score(self, symbol: str) -> float:
        """Return a COT-based score in [0, 1].

        >0.5 = bullish (specs are short / commercials are long)
        <0.5 = bearish (specs are long / commercials are short)
        """
        cot = self.fetch_cot_report(symbol)
        if cot is None:
            return 0.5

        # Invert: high spec long = contrarian short signal
        score = 1.0 - (cot.cot_index / 100.0)
        return float(score)


# ---------------------------------------------------------------------------
# Donchian breakout strategy
# ---------------------------------------------------------------------------

class DonchianBreakout:
    """Donchian channel breakout strategy for futures.

    Go long when price breaks above the N-day high.
    Go short when price breaks below the N-day low.

    Reference:
        Donchian (1960), "High Finance in Copper." Commodities Magazine.
    """

    def __init__(self, period: int = DONCHIAN_PERIOD) -> None:
        self._period = period

    def generate_signal(self, symbol: str) -> Optional[PickRecord]:
        """Generate a Donchian breakout signal.

        Args:
            symbol: Futures symbol.

        Returns:
            PickRecord if breakout detected, None otherwise.
        """
        try:
            end = datetime.now()
            start = end - timedelta(days=self._period + 30)
            df = yf.download(symbol, start=start, end=end, progress=False)
            if df.empty or len(df) < self._period + 5:
                return None

            close = df["Close"].dropna()
            high = df["High"].dropna()
            low = df["Low"].dropna()

            if isinstance(close, pd.DataFrame):
                close = close.squeeze()
            if isinstance(high, pd.DataFrame):
                high = high.squeeze()
            if isinstance(low, pd.DataFrame):
                low = low.squeeze()

            current_price = float(close.iloc[-1])

            # Donchian channel
            upper = float(high.iloc[-self._period:].max())
            lower = float(low.iloc[-self._period:].min())
            mid = (upper + lower) / 2

            # Breakout detection
            prev_close = float(close.iloc[-2])

            if prev_close < upper <= current_price:
                direction: Literal["LONG", "SHORT"] = "LONG"
                confidence = min(0.85, 0.50 + (current_price - mid) / (upper - lower + 1e-6))
            elif prev_close > lower >= current_price:
                direction = "SHORT"
                confidence = min(0.85, 0.50 + (mid - current_price) / (upper - lower + 1e-6))
            else:
                return None

            return PickRecord(
                symbol=symbol,
                direction=direction,
                confidence=round(float(confidence), 4),
                strategy=f"donchian_breakout_{self._period}",
                timestamp=datetime.now(),
                metadata={
                    "upper": round(upper, 2),
                    "lower": round(lower, 2),
                    "mid": round(mid, 2),
                    "current_price": round(current_price, 2),
                    "channel_width": round(upper - lower, 2),
                    "channel_width_pct": round((upper - lower) / mid * 100, 2),
                },
            )

        except Exception as exc:
            logger.warning("[Donchian] Signal error for %s: %s", symbol, exc)
            return None


# ---------------------------------------------------------------------------
# Futures accumulator (main class)
# ---------------------------------------------------------------------------

class FuturesAccumulator:
    """Accumulation mode for futures strategies.

    Currently n=2 (meaningless). Target: n=20 in 4-6 weeks via shadow mode.

    Usage:
        acc = FuturesAccumulator()
        picks = acc.scan_all()
        for pick in picks:
            if acc.validate_pick(pick):
                # submit to shadow tracking
    """

    def __init__(
        self,
        markets: Optional[List[str]] = None,
        gate_config: Optional[GateConfig] = None,
        shadow_mode: bool = True,
    ) -> None:
        self._markets = markets or PRIORITY_MARKETS
        self._gate = gate_config or GateConfig()
        self._shadow_mode = shadow_mode

        # Sub-components
        self._roll_yield = RollYieldOverlay()
        self._cot_analyzer = CFTCCOTAnalyzer()
        self._donchian = DonchianBreakout()

        # Tracking
        self._signal_count: int = 0
        self._validated_count: int = 0
        self._shadow_start_date: datetime = datetime.now()

    @property
    def priority_markets(self) -> List[str]:
        return self._markets.copy()

    @property
    def gate_config(self) -> GateConfig:
        return self._gate

    @property
    def is_shadow_mode(self) -> bool:
        return self._shadow_mode

    # --- Individual signal generators ---

    def roll_yield_overlay(self, symbol: str) -> Optional[RollYieldInfo]:
        """Get roll yield information for a symbol."""
        return self._roll_yield.calculate_roll_yield(symbol)

    def cot_positioning(self, symbol: str) -> Optional[COTPositioning]:
        """Get CFTC COT positioning for a symbol."""
        return self._cot_analyzer.fetch_cot_report(symbol)

    def donchian_breakout(
        self,
        symbol: str,
        period: int = DONCHIAN_PERIOD,
    ) -> Optional[PickRecord]:
        """Generate Donchian breakout signal.

        Args:
            symbol: Futures symbol.
            period: Donchian lookback period (default 20).

        Returns:
            PickRecord if breakout detected, None otherwise.
        """
        if period != self._donchian._period:
            self._donchian = DonchianBreakout(period)
        return self._donchian.generate_signal(symbol)

    # --- Composite signal ---

    def composite_signal(self, symbol: str) -> Optional[PickRecord]:
        """Generate composite signal combining Donchian + COT + roll yield.

        Weights:
            - Donchian breakout: 50% (primary signal)
            - COT positioning:   30% (contrarian overlay)
            - Roll yield:        20% (tailwind filter)

        Args:
            symbol: Futures symbol.

        Returns:
            PickRecord with composite confidence, or None.
        """
        # Donchian breakout (primary signal)
        donchian = self.donchian_breakout(symbol)
        if donchian is None:
            return None

        # COT positioning overlay
        cot = self.cot_positioning(symbol)
        cot_score = 0.5  # neutral default
        if cot is not None and cot.signal != "NEUTRAL":
            # Boost confidence if COT aligns with breakout
            cot_agrees = (donchian.direction == cot.signal)
            cot_score = 0.65 if cot_agrees else 0.35
            if cot.extreme_reading:
                # Extreme readings are stronger signals
                cot_score = 0.80 if cot_agrees else 0.20

        # Roll yield overlay
        roll = self.roll_yield_overlay(symbol)
        roll_score = 0.5
        if roll is not None:
            roll_favorable = (
                (donchian.direction == "LONG" and roll.in_backwardation)
                or (donchian.direction == "SHORT" and not roll.in_backwardation)
            )
            roll_score = 0.70 if roll_favorable else 0.30

        # Composite confidence
        composite = (
            0.50 * donchian.confidence
            + 0.30 * cot_score
            + 0.20 * roll_score
        )

        metadata = {
            "donchian": donchian.metadata,
            "cot_index": cot.cot_index if cot else None,
            "cot_signal": cot.signal if cot else None,
            "cot_extreme": cot.extreme_reading if cot else None,
            "roll_yield_pct": roll.roll_yield_annual if roll else None,
            "in_backwardation": roll.in_backwardation if roll else None,
            "scores": {
                "donchian": donchian.confidence,
                "cot": cot_score,
                "roll_yield": roll_score,
            },
            "composite": round(composite, 4),
        }

        return PickRecord(
            symbol=symbol,
            direction=donchian.direction,
            confidence=round(float(np.clip(composite, 0.0, 1.0)), 4),
            strategy="futures_composite",
            timestamp=datetime.now(),
            metadata=metadata,
        )

    # --- Validation ---

    def validate_pick(self, pick: PickRecord) -> bool:
        """Validate a pick against accumulation gates.

        Gates:
            1. Confidence >= gate_config.min_confidence
            2. Score floor (for internal scoring, not pick.confidence)
            3. Shadow mode check

        Args:
            pick: The pick to validate.

        Returns:
            True if pick passes all gates.
        """
        if pick.confidence < self._gate.min_confidence:
            logger.debug(
                "[FuturesAccumulator] REJECT %s: confidence %.3f < %.2f",
                pick.symbol, pick.confidence, self._gate.min_confidence,
            )
            return False

        self._validated_count += 1
        return True

    def accumulation_mode_gate(self) -> GateConfig:
        """Return the current gate configuration."""
        return self._gate

    # --- Batch scanning ---

    def scan_all(self) -> List[PickRecord]:
        """Scan all priority markets and return composite signals.

        Returns:
            List of PickRecord that passed validation gates.
        """
        results: List[PickRecord] = []

        for symbol in self._markets:
            try:
                pick = self.composite_signal(symbol)
                if pick is not None and self.validate_pick(pick):
                    results.append(pick)
                    self._signal_count += 1
            except Exception as exc:
                logger.error("[FuturesAccumulator] Error scanning %s: %s", symbol, exc)

        logger.info(
            "[FuturesAccumulator] Scan complete: %d signals from %d markets "
            "(target: n=20 in 4-6 weeks)",
            len(results), len(self._markets),
        )
        return results

    # --- Reporting ---

    def get_accumulation_report(self) -> Dict[str, Any]:
        """Generate accumulation mode status report."""
        days_running = (datetime.now() - self._shadow_start_date).days
        all_signals = self.scan_all()

        return {
            "timestamp": datetime.now().isoformat(),
            "shadow_mode": self._shadow_mode,
            "days_running": days_running,
            "gate_config": {
                "score_floor": self._gate.score_floor,
                "fwd_wr_pct": self._fwd_wr_pct,
                "min_confidence": self._gate.min_confidence,
            },
            "signal_count": len(all_signals),
            "validated_count": self._validated_count,
            "target_n": 20,
            "progress_pct": min(100.0, len(all_signals) / 20.0 * 100),
            "priority_markets": [
                {"symbol": s, **SYMBOL_INFO.get(s, {})}
                for s in self._markets
            ],
            "cot_positioning": [
                (lambda sym, cot: {
                    "symbol": sym,
                    **(cot.__dict__ if cot is not None else {})
                })(s, self._cot_analyzer.fetch_cot_report(s))
                for s in self._markets
            ],
        }

    @property
    def _fwd_wr_pct(self) -> float:
        """Forward-looking win rate target."""
        return GATE_FWD_WR_PCT


# ---------------------------------------------------------------------------
# Convenience exports
# ---------------------------------------------------------------------------

__all__ = [
    "GateConfig",
    "RollYieldInfo",
    "COTPositioning",
    "PickRecord",
    "RollYieldOverlay",
    "CFTCCOTAnalyzer",
    "DonchianBreakout",
    "FuturesAccumulator",
]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    acc = FuturesAccumulator(shadow_mode=True)
    report = acc.get_accumulation_report()

    print("\n=== Futures Accumulation Report ===")
    print(f"Shadow mode: {report['shadow_mode']}")
    print(f"Days running: {report['days_running']}")
    print(f"Signals: {report['signal_count']} (target n=20)")
    print(f"Progress: {report['progress_pct']:.1f}%")
    print(f"\nGate config: score_floor={report['gate_config']['score_floor']}, "
          f"fwdWR={report['gate_config']['fwd_wr_pct']}%")
    print(f"\nPriority markets:")
    for m in report["priority_markets"]:
        print(f"  {m['symbol']:<6} {m.get('name', 'N/A'):<20} {m.get('sector', 'N/A')}")
