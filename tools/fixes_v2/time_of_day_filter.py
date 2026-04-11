"""
Time-of-Day Entry Filter
=========================
Live data shows massive WR variation by hour of day:
- 08-11 UTC: 20% WR, -0.27% avg PnL (DEATH ZONE — European open stop-hunting)
- 22-23 UTC: 37% WR, -0.07% avg PnL (best window)
- 00-07 UTC: 31% WR, -0.16% avg PnL (Asian session, acceptable)

This filter blocks or penalizes entries during the worst hours
and boosts entries during the best hours.

Usage:
    from tools.fixes_v2.time_of_day_filter import TimeOfDayFilter
    
    tod = TimeOfDayFilter()
    decision = tod.evaluate(entry_hour_utc=9)
    # Returns: {"action": "BLOCK", "reason": "Death zone 08-11 UTC (20% WR)"}

Author: Live Performance Analysis Fix
Date: 2026-04-11
"""
import logging
from datetime import datetime, timezone
from typing import Dict, Optional

logger = logging.getLogger(__name__)


# Empirical WR and PnL by hour (from 3,242 closed picks analysis)
HOUR_STATS = {
    0:  {"wr": 29, "avg_pnl": -0.145, "trades": 98},
    1:  {"wr": 32, "avg_pnl": -0.181, "trades": 123},
    2:  {"wr": 27, "avg_pnl": -0.270, "trades": 15},
    3:  {"wr": 34, "avg_pnl": -0.101, "trades": 109},
    4:  {"wr": 32, "avg_pnl": -0.173, "trades": 108},
    5:  {"wr": 31, "avg_pnl": -0.154, "trades": 127},
    6:  {"wr": 28, "avg_pnl": -0.163, "trades": 136},
    7:  {"wr": 32, "avg_pnl": -0.143, "trades": 120},
    8:  {"wr": 18, "avg_pnl": -0.283, "trades": 146},
    9:  {"wr": 18, "avg_pnl": -0.272, "trades": 114},
    10: {"wr": 22, "avg_pnl": -0.260, "trades": 115},
    11: {"wr": 24, "avg_pnl": -0.261, "trades": 166},
    12: {"wr": 29, "avg_pnl": -0.180, "trades": 139},
    13: {"wr": 32, "avg_pnl": -0.116, "trades": 126},
    14: {"wr": 29, "avg_pnl": -0.142, "trades": 124},
    15: {"wr": 29, "avg_pnl": -0.174, "trades": 139},
    16: {"wr": 22, "avg_pnl": -0.202, "trades": 135},
    17: {"wr": 28, "avg_pnl": -0.188, "trades": 156},
    18: {"wr": 31, "avg_pnl": -0.124, "trades": 144},
    19: {"wr": 28, "avg_pnl": -0.174, "trades": 185},
    20: {"wr": 25, "avg_pnl": -0.194, "trades": 198},
    21: {"wr": 27, "avg_pnl": -0.157, "trades": 195},
    22: {"wr": 43, "avg_pnl": -0.002, "trades": 122},
    23: {"wr": 33, "avg_pnl": -0.122, "trades": 201},
}

# Hour classifications
BLOCKED_HOURS = {8, 9, 10, 11}         # 20-24% WR — European open death zone
CAUTION_HOURS = {16, 20}               # 22-25% WR — US close / evening dip
PREFERRED_HOURS = {22, 23, 3, 13}      # 33-43% WR — Late night / early afternoon
NEUTRAL_HOURS = set(range(24)) - BLOCKED_HOURS - CAUTION_HOURS - PREFERRED_HOURS


class TimeOfDayFilter:
    """
    Filter or adjust picks based on entry hour.
    
    Modes:
    - "strict": Block all entries during death zone (08-11 UTC)
    - "penalty": Apply score penalty during bad hours, bonus during good hours
    - "info": Just return stats, don't block
    """
    
    def __init__(self, mode: str = "strict"):
        self.mode = mode
        self.stats = HOUR_STATS
    
    def evaluate(self, entry_hour_utc: int) -> Dict:
        """
        Evaluate whether a pick should proceed based on entry hour.
        
        Args:
            entry_hour_utc: Hour of intended entry (0-23 UTC)
            
        Returns:
            Dict with: action, score_adjustment, reason, hour_stats
        """
        h = entry_hour_utc % 24
        hour_data = self.stats.get(h, {"wr": 28, "avg_pnl": -0.17, "trades": 0})
        
        result = {
            "hour_utc": h,
            "historical_wr": hour_data["wr"],
            "historical_avg_pnl": hour_data["avg_pnl"],
            "historical_trades": hour_data["trades"],
        }
        
        if h in BLOCKED_HOURS:
            if self.mode == "strict":
                result["action"] = "BLOCK"
                result["score_adjustment"] = -100  # Kill score
                result["reason"] = (
                    f"BLOCKED: Hour {h:02d} UTC is in the death zone (08-11 UTC). "
                    f"Historical WR: {hour_data['wr']}%, avg PnL: {hour_data['avg_pnl']:+.3f}%. "
                    f"European open session — stop-hunting is prevalent."
                )
            else:
                result["action"] = "PENALIZE"
                result["score_adjustment"] = -25
                result["reason"] = f"CAUTION: Hour {h:02d} UTC has {hour_data['wr']}% WR"
        
        elif h in CAUTION_HOURS:
            result["action"] = "PENALIZE"
            result["score_adjustment"] = -10
            result["reason"] = (
                f"Caution: Hour {h:02d} UTC has below-average WR ({hour_data['wr']}%). "
                f"Reduce position size or require higher conviction."
            )
        
        elif h in PREFERRED_HOURS:
            result["action"] = "BOOST"
            result["score_adjustment"] = +5
            result["reason"] = (
                f"Preferred: Hour {h:02d} UTC has above-average WR ({hour_data['wr']}%). "
                f"Lower adversarial selection during thin liquidity."
            )
        
        else:
            result["action"] = "PASS"
            result["score_adjustment"] = 0
            result["reason"] = f"Neutral: Hour {h:02d} UTC ({hour_data['wr']}% WR)"
        
        return result
    
    def get_current_assessment(self) -> Dict:
        """Get assessment for the current hour."""
        now = datetime.now(timezone.utc)
        return self.evaluate(now.hour)
    
    def apply_to_score(self, base_score: float, entry_hour_utc: int) -> float:
        """
        Apply time-of-day adjustment to a pick's score.
        
        Args:
            base_score: Original pick score (0-100)
            entry_hour_utc: Hour of entry
            
        Returns:
            Adjusted score
        """
        assessment = self.evaluate(entry_hour_utc)
        adjusted = base_score + assessment["score_adjustment"]
        return max(0, min(100, adjusted))
    
    def summary(self) -> str:
        """Print human-readable summary of hour classifications."""
        lines = ["Time-of-Day Filter Summary (based on 3,242 live trades):"]
        lines.append("")
        lines.append("  BLOCKED (08-11 UTC) — European Open Death Zone:")
        for h in sorted(BLOCKED_HOURS):
            s = self.stats[h]
            lines.append(f"    Hour {h:02d}: WR={s['wr']}%, avg PnL={s['avg_pnl']:+.3f}% ({s['trades']} trades)")
        lines.append("")
        lines.append("  PREFERRED (22-23, 03, 13 UTC) — Best Windows:")
        for h in sorted(PREFERRED_HOURS):
            s = self.stats[h]
            lines.append(f"    Hour {h:02d}: WR={s['wr']}%, avg PnL={s['avg_pnl']:+.3f}% ({s['trades']} trades)")
        return "\n".join(lines)
