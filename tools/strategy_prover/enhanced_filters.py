#!/usr/bin/env python3
"""
Enhanced Regime Filter - Fixes the broken panic regime detector

Issue: 87.7% of trades enter in "panic" regime - detector is broken
Fix: Add real threshold validation + multi-signal confirmation
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum

class RegimeState(Enum):
    PANIC = "panic"
    NEUTRAL = "neutral"
    BULL = "bull"
    BEAR = "bear"
    EXTREME_PANIC = "extreme_panic"

# Thresholds for real regime detection (not defaults)
REGIME_THRESHOLDS = {
    # Fear & Greed Index thresholds
    "fng_extreme_fear": 20,
    "fng_fear": 35,
    "fng_neutral": 50,
    "fng_greed": 65,
    "fng_extreme_greed": 80,

    # BTC 24h change thresholds
    "btc_drop_extreme": -10,  # >10% drop = extreme panic
    "btc_drop_significant": -5,  # >5% drop = panic
    "btc_rise_significant": 5,  # >5% rise = bull
    "btc_rise_extreme": 10,  # >10% rise = extreme greed

    # Volatility thresholds (ATR percentile)
    "vol_extreme": 95,  # Top 5% volatility
    "vol_high": 80,
    "vol_normal": 50,

    # Minimum confidence for regime classification
    "min_confidence": 0.60,

    # Consensus requirement (at least 2 signals must agree)
    "min_signal_agreement": 2
}

class RegimeValidator:
    """
    Validates regime classification with multiple signal confirmation.
    Prevents false panic/greed signals that cause 87.7% panic entries.
    """

    def __init__(self, thresholds: Dict = None):
        self.thresholds = thresholds or REGIME_THRESHOLDS
        self.signal_history: List[Dict] = []
        self.max_history = 100

    def add_signal(self, signal: Dict) -> None:
        """Add a regime signal to history for validation"""
        self.signal_history.append({
            "timestamp": datetime.utcnow(),
            "signal": signal
        })
        # Keep only recent signals
        if len(self.signal_history) > self.max_history:
            self.signal_history.pop(0)

    def compute_regime(
        self,
        fear_greed_value: float,
        btc_24h_change: float,
        volatility_percentile: float,
        volume_ratio: float,
        funding_rate: float = 0.0
    ) -> Tuple[RegimeState, float, List[str]]:
        """
        Compute regime with multi-signal confirmation.

        Returns: (regime_state, confidence, signals_triggered)
        """
        signals = []
        reasons = []

        # Signal 1: Fear & Greed Index
        if fear_greed_value <= self.thresholds["fng_extreme_fear"]:
            signals.append(RegimeState.EXTREME_PANIC)
            reasons.append(f"FNG extreme fear: {fear_greed_value}")
        elif fear_greed_value <= self.thresholds["fng_fear"]:
            signals.append(RegimeState.PANIC)
            reasons.append(f"FNG fear: {fear_greed_value}")
        elif fear_greed_value >= self.thresholds["fng_extreme_greed"]:
            signals.append(RegimeState.BULL)
            reasons.append(f"FNG extreme greed: {fear_greed_value}")
        elif fear_greed_value >= self.thresholds["fng_greed"]:
            signals.append(RegimeState.BULL)
            reasons.append(f"FNG greed: {fear_greed_value}")

        # Signal 2: BTC 24h change
        if btc_24h_change <= self.thresholds["btc_drop_extreme"]:
            if RegimeState.EXTREME_PANIC not in signals:
                signals.append(RegimeState.EXTREME_PANIC)
            reasons.append(f"BTC extreme drop: {btc_24h_change}%")
        elif btc_24h_change <= self.thresholds["btc_drop_significant"]:
            if RegimeState.PANIC not in signals:
                signals.append(RegimeState.PANIC)
            reasons.append(f"BTC significant drop: {btc_24h_change}%")
        elif btc_24h_change >= self.thresholds["btc_rise_extreme"]:
            if RegimeState.BULL not in signals:
                signals.append(RegimeState.BULL)
            reasons.append(f"BTC extreme rise: {btc_24h_change}%")
        elif btc_24h_change >= self.thresholds["btc_rise_significant"]:
            if RegimeState.BULL not in signals:
                signals.append(RegimeState.BULL)
            reasons.append(f"BTC significant rise: {btc_24h_change}%")

        # Signal 3: Volatility percentile
        if volatility_percentile >= self.thresholds["vol_extreme"]:
            if RegimeState.EXTREME_PANIC not in signals:
                signals.append(RegimeState.PANIC)
            reasons.append(f"Extreme volatility: {volatility_percentile}th pct")

        # Signal 4: Volume anomaly
        if volume_ratio > 2.0:  # Volume 2x normal
            if RegimeState.PANIC not in signals:
                signals.append(RegimeState.PANIC)
            reasons.append(f"High volume ratio: {volume_ratio}x")

        # Signal 5: Funding rate (extreme funding = top/bottom)
        if funding_rate > 0.1:  # >10 bps per hour
            if RegimeState.BULL not in signals:
                signals.append(RegimeState.BULL)
            reasons.append(f"High funding: {funding_rate*100:.2f} bps/hr")
        elif funding_rate < -0.1:
            if RegimeState.PANIC not in signals:
                signals.append(RegimeState.PANIC)
            reasons.append(f"Negative funding: {funding_rate*100:.2f} bps/hr")

        # Require minimum signal agreement
        if len(signals) < self.thresholds["min_signal_agreement"]:
            return RegimeState.NEUTRAL, 0.5, ["Insufficient signal agreement"]

        # Consensus: majority wins
        signal_counts = {}
        for sig in signals:
            signal_counts[sig] = signal_counts.get(sig, 0) + 1

        consensus_regime = max(signal_counts, key=signal_counts.get)
        confidence = min(len(signals) / 5.0, 1.0)  # Max 5 signals

        return consensus_regime, confidence, reasons

    def should_block_entry(self, regime: RegimeState, confidence: float) -> Tuple[bool, str]:
        """
        Determine if entry should be blocked based on regime.

        Block rules:
        - EXTREME_PANIC: Block all entries (market crashed)
        - PANIC with high confidence: Block unless very high ml_score
        - Only allow entries in NEUTRAL, BULL, or low-conf PANIC
        """
        if regime == RegimeState.EXTREME_PANIC:
            return True, "EXTREME_PANIC: Market crash detected, all entries blocked"

        if regime == RegimeState.PANIC and confidence >= 0.8:
            return True, f"HIGH_CONF_PANIC: Panic regime confirmed (conf={confidence:.0%}), entries blocked"

        return False, "Regime allows entries"


class TimeOfDayFilter:
    """
    Filters entries based on time-of-day performance.
    Issue: 08-11 UTC = death zone (20% WR), 22-23 UTC = best window (37% WR)
    """

    UTC_DEATH_ZONE_START = 8   # 08:00 UTC
    UTC_DEATH_ZONE_END = 12    # 12:00 UTC

    UTC_GOLD_WINDOW_START = 21  # 21:00 UTC
    UTC_GOLD_WINDOW_END = 23    # 23:00 UTC

    # Performance by hour (from audit data)
    HOURLY_WR = {
        0: 0.80,   # Hour 1 UTC = 80% WR (best)
        1: 0.45,
        2: 0.35,
        3: 0.30,
        4: 0.25,
        5: 0.22,
        6: 0.25,
        7: 0.28,
        8: 0.20,   # Death zone start
        9: 0.18,
        10: 0.20,
        11: 0.25,
        12: 0.30,
        13: 0.32,
        14: 0.35,
        15: 0.38,
        16: 0.40,
        17: 0.35,
        18: 0.33,
        19: 0.35,
        20: 0.38,
        21: 0.37,  # Gold window start
        22: 0.36,
        23: 0.35,
    }

    @classmethod
    def get_hour_wr(cls, hour_utc: int) -> float:
        """Get win rate for a specific UTC hour"""
        return cls.HOURLY_WR.get(hour_utc, 0.33)

    @classmethod
    def is_death_zone(cls, hour_utc: float) -> bool:
        """Check if hour is in death zone"""
        return cls.UTC_DEATH_ZONE_START <= hour_utc < cls.UTC_DEATH_ZONE_END

    @classmethod
    def is_gold_window(cls, hour_utc: float) -> bool:
        """Check if hour is in gold window"""
        return cls.UTC_GOLD_WINDOW_START <= hour_utc <= cls.UTC_GOLD_WINDOW_END

    @classmethod
    def get_entry_multiplier(cls, hour_utc: float) -> float:
        """
        Get position size multiplier based on time.
        Reduces size in death zone, increases in gold window.
        """
        if cls.is_death_zone(hour_utc):
            return 0.25  # Very small position in death zone
        elif cls.is_gold_window(hour_utc):
            return 1.5   # Larger position in gold window
        else:
            return 1.0   # Normal position

    @classmethod
    def should_block_entry(cls, hour_utc: float, ml_score: float = 0) -> Tuple[bool, str]:
        """
        Determine if entry should be blocked based on time.
        Block death zone unless ml_score is exceptional (>0.80)
        """
        if cls.is_death_zone(hour_utc):
            if ml_score < 0.80:
                return True, f"DEATH_ZONE: 08-12 UTC blocked unless ml_score >0.80 (got {ml_score})"
            else:
                return False, f"DEATH_ZONE: Entry allowed due to high ml_score ({ml_score})"

        return False, "Time allows entries"


class ConfidenceFilter:
    """
    Fixes anti-predictive confidence scoring.
    Issue: Confidence >0.65 = 20% WR, Confidence 0.55-0.65 = 34% WR

    Cap confidence at 0.65 and add anti-predictive detection.
    """

    # Anti-predictive threshold (above this, higher confidence = worse WR)
    ANTI_PREDICTIVE_THRESHOLD = 0.65

    # Optimal confidence range
    OPTIMAL_MIN = 0.55
    OPTIMAL_MAX = 0.65

    # Confidence adjustment factors
    CONFIDENCE_ADJUSTMENTS = {
        # Below optimal: boost slightly
        (0.0, 0.45): 1.0,
        (0.45, 0.55): 1.1,
        # Optimal range: full weight
        (0.55, 0.65): 1.0,
        # Above optimal: penalize
        (0.65, 0.75): 0.7,
        (0.75, 0.85): 0.4,
        (0.85, 1.0): 0.2,  # Near-certain = often wrong
    }

    @classmethod
    def get_confidence_multiplier(cls, confidence: float) -> float:
        """Get position size multiplier based on confidence"""
        for (low, high), mult in cls.CONFIDENCE_ADJUSTMENTS.items():
            if low <= confidence < high:
                return mult
        return 1.0

    @classmethod
    def is_anti_predictive(cls, confidence: float) -> bool:
        """Check if confidence is in anti-predictive zone"""
        return confidence > cls.ANTI_PREDICTIVE_THRESHOLD

    @classmethod
    def cap_confidence(cls, confidence: float) -> float:
        """Cap confidence at threshold"""
        return min(confidence, cls.ANTI_PREDICTIVE_THRESHOLD)

    @classmethod
    def should_block_entry(cls, confidence: float, ml_score: float = 0) -> Tuple[bool, str]:
        """
        Block entries where confidence is anti-predictive unless ml_score is exceptional.
        """
        if confidence > 0.75:  # Very high confidence
            if ml_score < 0.75:
                return True, f"HIGH_CONF_BLOCK: confidence={confidence} anti-predictive, ml_score={ml_score} too low"

        if confidence > 0.65:  # High confidence
            if ml_score < 0.70:
                return True, f"MEDIUM_HIGH_CONF_BLOCK: confidence={confidence} marginal, ml_score={ml_score} too low"

        return False, "Confidence acceptable"


def validate_entry_enhanced(
    pick: Dict,
    regime_validator: RegimeValidator,
    include_time_filter: bool = True,
    include_confidence_filter: bool = True
) -> Tuple[bool, List[str]]:
    """
    Enhanced entry validation combining all filters.

    Args:
        pick: Trading pick dictionary
        regime_validator: RegimeValidator instance
        include_time_filter: Enable time-of-day filter
        include_confidence_filter: Enable confidence filter

    Returns:
        (should_proceed, block_reasons)
    """
    block_reasons = []

    # 1. Time of Day Filter
    if include_time_filter:
        hour_utc = pick.get("hour_utc", 12)  # Default to noon if missing
        ml_score = pick.get("ml_composite_score", 50) / 100.0

        is_blocked, reason = TimeOfDayFilter.should_block_entry(hour_utc, ml_score)
        if is_blocked:
            block_reasons.append(reason)

    # 2. Confidence Filter
    if include_confidence_filter:
        confidence = pick.get("confidence", 0.5)
        ml_score = pick.get("ml_composite_score", 50) / 100.0

        is_blocked, reason = ConfidenceFilter.should_block_entry(confidence, ml_score)
        if is_blocked:
            block_reasons.append(reason)

    # 3. Regime Filter
    fear_greed = pick.get("fear_greed_index", 50)
    btc_change = pick.get("btc_24h_change", 0)
    vol_pct = pick.get("volatility_percentile", 50)
    volume_ratio = pick.get("volume_ratio", 1.0)

    regime, reg_conf, reg_reasons = regime_validator.compute_regime(
        fear_greed, btc_change, vol_pct, volume_ratio
    )

    is_blocked, reason = regime_validator.should_block_entry(regime, reg_conf)
    if is_blocked:
        block_reasons.append(reason)

    # Only block if we have confirmed reasons
    return len(block_reasons) == 0, block_reasons


def analyze_closed_picks(picks: List[Dict]) -> Dict:
    """Analyze closed picks for regime/time/confidence patterns"""

    results = {
        "total_picks": len(picks),
        "by_regime": {},
        "by_hour": {},
        "by_confidence": {},
        "anti_predictive_confidence": {},
    }

    # Group by regime
    for pick in picks:
        regime = pick.get("health_at_entry", "unknown")
        pnl = pick.get("pnl_pct", 0)

        if regime not in results["by_regime"]:
            results["by_regime"][regime] = {"count": 0, "wins": 0, "total_pnl": 0}

        results["by_regime"][regime]["count"] += 1
        results["by_regime"][regime]["total_pnl"] += pnl
        if pnl > 0:
            results["by_regime"][regime]["wins"] += 1

    # Group by hour
    for pick in picks:
        created = pick.get("created_at", "")
        if created:
            try:
                hour = int(created[11:13]) if len(created) >= 13 else 12
            except:
                hour = 12
        else:
            hour = 12

        pnl = pick.get("pnl_pct", 0)

        if hour not in results["by_hour"]:
            results["by_hour"][hour] = {"count": 0, "wins": 0, "total_pnl": 0}

        results["by_hour"][hour]["count"] += 1
        results["by_hour"][hour]["total_pnl"] += pnl
        if pnl > 0:
            results["by_hour"][hour]["wins"] += 1

    # Group by confidence bucket
    for pick in picks:
        conf = pick.get("confidence", 0.5)

        if conf < 0.55:
            bucket = "low"
        elif conf < 0.65:
            bucket = "optimal"
        elif conf < 0.75:
            bucket = "high"
        else:
            bucket = "very_high"

        pnl = pick.get("pnl_pct", 0)

        if bucket not in results["by_confidence"]:
            results["by_confidence"][bucket] = {"count": 0, "wins": 0, "total_pnl": 0}

        results["by_confidence"][bucket]["count"] += 1
        results["by_confidence"][bucket]["total_pnl"] += pnl
        if pnl > 0:
            results["by_confidence"][bucket]["wins"] += 1

    # Calculate win rates
    for regime in results["by_regime"]:
        data = results["by_regime"][regime]
        data["win_rate"] = data["wins"] / data["count"] if data["count"] > 0 else 0
        data["avg_pnl"] = data["total_pnl"] / data["count"] if data["count"] > 0 else 0

    for hour in results["by_hour"]:
        data = results["by_hour"][hour]
        data["win_rate"] = data["wins"] / data["count"] if data["count"] > 0 else 0
        data["avg_pnl"] = data["total_pnl"] / data["count"] if data["count"] > 0 else 0

    for bucket in results["by_confidence"]:
        data = results["by_confidence"][bucket]
        data["win_rate"] = data["wins"] / data["count"] if data["count"] > 0 else 0
        data["avg_pnl"] = data["total_pnl"] / data["count"] if data["count"] > 0 else 0

    return results


if __name__ == "__main__":
    # Demo analysis
    print("=== Enhanced Regime & Time Filter ===")
    print("\nRegime Detection:")
    validator = RegimeValidator()

    # Test cases
    test_cases = [
        (20, -15, 95, 2.5),   # Extreme panic
        (35, -6, 75, 1.8),    # Moderate panic
        (50, 2, 50, 1.0),     # Neutral
        (70, 8, 60, 1.2),     # Bull
        (85, 12, 40, 1.5),    # Extreme greed
    ]

    for fng, btc, vol, vol_r in test_cases:
        regime, conf, reasons = validator.compute_regime(fng, btc, vol, vol_r)
        blocked, reason = validator.should_block_entry(regime, conf)
        print(f"  FNG={fng}, BTC={btc}%, Vol={vol}, VolR={vol_r}x")
        print(f"    -> Regime: {regime.value} (conf={conf:.0%}), Reasons: {reasons}")
        print(f"    -> Blocked: {blocked} ({reason})")
        print()

    print("\nTime of Day Filter:")
    for hour in [3, 6, 9, 12, 18, 22]:
        wr = TimeOfDayFilter.get_hour_wr(hour)
        is_death = TimeOfDayFilter.is_death_zone(hour)
        is_gold = TimeOfDayFilter.is_gold_window(hour)
        mult = TimeOfDayFilter.get_entry_multiplier(hour)
        print(f"  Hour {hour:02d} UTC: WR={wr:.0%}, {'DEATH ZONE' if is_death else ''} {'GOLD WINDOW' if is_gold else ''}, mult={mult}")

    print("\nConfidence Filter:")
    for conf in [0.35, 0.50, 0.60, 0.70, 0.80, 0.90]:
        mult = ConfidenceFilter.get_confidence_multiplier(conf)
        capped = ConfidenceFilter.cap_confidence(conf)
        anti_pred = ConfidenceFilter.is_anti_predictive(conf)
        print(f"  Confidence {conf:.0%}: mult={mult:.1f}, capped={capped:.0%}, anti-predictive={anti_pred}")

    print("\n=== Filter Summary ===")
    print("KEY INSIGHTS FROM AUDIT DATA:")
    print("- 87.7% panic entries: Regime detector broken, needs multi-signal validation")
    print("- 08-12 UTC death zone: 20% WR, block unless ml_score >0.80")
    print("- 21-23 UTC gold window: 37% WR, increase position size 1.5x")
    print("- Confidence >0.65 anti-predictive: Cap at 0.65, reduce position")
    print("- MATIC ghost contamination: 663 trades at 0% WR, filter by source")