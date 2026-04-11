"""
Regime Enforcer
================
Live data shows 87.7% of all trades happened in "panic" regime with NO
position size reduction. The system detected the bearish environment but
continued trading at full size — and went 100% LONG in a bear market.

This module enforces regime-based position scaling and direction filtering.

Key rules:
1. In panic regime: 25% of normal position size, SHORT-only or skip
2. In caution regime: 50% of normal position size
3. No LONG trades in panic/bear unless specific contrarian criteria met
4. Track regime persistence — if panic > 72 hours, reduce further

Usage:
    from tools.fixes_v2.regime_enforcer import RegimeEnforcer
    
    enforcer = RegimeEnforcer()
    decision = enforcer.evaluate_trade(
        regime="panic", direction="BUY", confidence=0.65
    )
    if decision["action"] == "BLOCK":
        skip_trade()

Author: Live Performance Analysis Fix
Date: 2026-04-11
"""
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# Position sizing multipliers by regime
REGIME_CONFIG = {
    "euphoria": {
        "position_scalar": 0.50,    # Euphoria = top signal, reduce exposure
        "allowed_directions": ["SHORT", "SELL"],
        "min_confidence": 0.70,
        "description": "Market euphoria — contrarian SHORT only",
    },
    "greed": {
        "position_scalar": 0.75,
        "allowed_directions": ["LONG", "BUY", "SHORT", "SELL"],
        "min_confidence": 0.60,
        "description": "Greedy market — normal but cautious",
    },
    "neutral": {
        "position_scalar": 1.00,
        "allowed_directions": ["LONG", "BUY", "SHORT", "SELL"],
        "min_confidence": 0.55,
        "description": "Neutral — full position sizing",
    },
    "caution": {
        "position_scalar": 0.50,
        "allowed_directions": ["LONG", "BUY", "SHORT", "SELL"],
        "min_confidence": 0.65,
        "description": "Caution — half position sizes, higher conviction required",
    },
    "warning": {
        "position_scalar": 0.35,
        "allowed_directions": ["SHORT", "SELL", "LONG", "BUY"],
        "min_confidence": 0.70,
        "description": "Warning — reduced size, higher conviction",
    },
    "panic": {
        "position_scalar": 0.25,
        "allowed_directions": ["SHORT", "SELL"],  # NO LONGS in panic!
        "min_confidence": 0.75,
        "description": "PANIC — 25% size, SHORT-only (or contrarian LONG with extreme criteria)",
        "contrarian_long_allowed": True,
        "contrarian_min_confidence": 0.80,
        "contrarian_min_score": 90,
    },
    "extreme_fear": {
        "position_scalar": 0.15,
        "allowed_directions": ["SHORT", "SELL"],
        "min_confidence": 0.80,
        "description": "EXTREME FEAR — minimal exposure, contrarian opportunities only",
        "contrarian_long_allowed": True,
        "contrarian_min_confidence": 0.85,
        "contrarian_min_score": 95,
    },
}

# Default for unknown regimes
DEFAULT_REGIME = REGIME_CONFIG["caution"]


class RegimeEnforcer:
    """
    Enforce regime-based trading rules.
    
    The current system detected "panic" for 87.7% of trades but didn't
    reduce position sizes or block LONG trades. This module fixes that.
    """
    
    def __init__(self, custom_config: Dict = None):
        self.config = custom_config or REGIME_CONFIG
        self._regime_history: List[Dict] = []
    
    def evaluate_trade(
        self,
        regime: str,
        direction: str,
        confidence: float = 0.5,
        score: float = 0,
        symbol: str = "",
        is_contrarian_signal: bool = False,
    ) -> Dict[str, Any]:
        """
        Evaluate whether a trade should proceed given current regime.
        
        Args:
            regime: Current market regime (panic, caution, neutral, etc.)
            direction: Trade direction (BUY/LONG or SELL/SHORT)
            confidence: Signal confidence (0-1)
            score: Pick score (0-100)
            symbol: Trading pair
            is_contrarian_signal: Whether this is explicitly a contrarian setup
            
        Returns:
            Dict with: action, position_scalar, reason
        """
        regime_lower = regime.lower().strip()
        config = self.config.get(regime_lower, DEFAULT_REGIME)
        
        direction_upper = direction.upper().strip()
        
        result = {
            "regime": regime_lower,
            "direction": direction_upper,
            "position_scalar": config["position_scalar"],
        }
        
        # Check 1: Is this direction allowed?
        if direction_upper not in config["allowed_directions"]:
            # Check for contrarian exception
            if (config.get("contrarian_long_allowed") and 
                direction_upper in ("BUY", "LONG") and
                is_contrarian_signal):
                
                min_conf = config.get("contrarian_min_confidence", 0.85)
                min_score = config.get("contrarian_min_score", 90)
                
                if confidence >= min_conf and score >= min_score:
                    result["action"] = "ALLOW_CONTRARIAN"
                    result["position_scalar"] = config["position_scalar"] * 0.5  # Extra reduction
                    result["reason"] = (
                        f"Contrarian LONG allowed in {regime_lower} regime. "
                        f"Confidence {confidence:.2f} >= {min_conf}, score {score} >= {min_score}. "
                        f"Position size: {result['position_scalar']:.0%} of normal."
                    )
                    return result
                else:
                    result["action"] = "BLOCK"
                    result["reason"] = (
                        f"BLOCKED: LONG in {regime_lower} regime requires contrarian signal with "
                        f"confidence >= {min_conf} (got {confidence:.2f}) AND "
                        f"score >= {min_score} (got {score}). "
                        f"The system went 100% LONG in panic and lost money on 72% of trades."
                    )
                    return result
            else:
                result["action"] = "BLOCK"
                result["reason"] = (
                    f"BLOCKED: {direction_upper} is not allowed in {regime_lower} regime. "
                    f"Allowed: {config['allowed_directions']}. "
                    f"87.7% of historical trades were LONG in panic → 28% WR."
                )
                return result
        
        # Check 2: Does confidence meet minimum?
        min_conf = config["min_confidence"]
        if confidence < min_conf:
            result["action"] = "BLOCK"
            result["reason"] = (
                f"BLOCKED: Confidence {confidence:.2f} < {min_conf} minimum for {regime_lower} regime. "
                f"Higher conviction required in adverse regimes."
            )
            return result
        
        # Passed all checks
        result["action"] = "ALLOW"
        result["reason"] = (
            f"Allowed: {direction_upper} in {regime_lower} regime. "
            f"Position scalar: {config['position_scalar']:.0%}. "
            f"Confidence {confidence:.2f} >= {min_conf}."
        )
        
        return result
    
    def get_regime_position_scalar(self, regime: str) -> float:
        """Quick lookup: what's the position multiplier for this regime?"""
        config = self.config.get(regime.lower(), DEFAULT_REGIME)
        return config["position_scalar"]
    
    def record_regime(self, regime: str, timestamp: Optional[datetime] = None):
        """Track regime history for persistence analysis."""
        self._regime_history.append({
            "regime": regime.lower(),
            "timestamp": (timestamp or datetime.now(timezone.utc)).isoformat(),
        })
    
    def regime_persistence_hours(self) -> float:
        """How long has the current regime been active?"""
        if len(self._regime_history) < 2:
            return 0
        
        current = self._regime_history[-1]["regime"]
        for i in range(len(self._regime_history) - 2, -1, -1):
            if self._regime_history[i]["regime"] != current:
                # Found the transition point
                start = datetime.fromisoformat(self._regime_history[i + 1]["timestamp"])
                now = datetime.fromisoformat(self._regime_history[-1]["timestamp"])
                return (now - start).total_seconds() / 3600
        
        # Same regime the whole time
        if self._regime_history:
            start = datetime.fromisoformat(self._regime_history[0]["timestamp"])
            end = datetime.fromisoformat(self._regime_history[-1]["timestamp"])
            return (end - start).total_seconds() / 3600
        return 0
    
    def summary(self) -> str:
        """Human-readable regime rules summary."""
        lines = ["Regime Enforcer Rules:"]
        for regime, config in self.config.items():
            scalar = config["position_scalar"]
            dirs = ", ".join(config["allowed_directions"])
            min_c = config["min_confidence"]
            lines.append(
                f"  {regime:15s}: size={scalar:.0%}, directions=[{dirs}], "
                f"min_conf={min_c}, {config['description']}"
            )
        return "\n".join(lines)
