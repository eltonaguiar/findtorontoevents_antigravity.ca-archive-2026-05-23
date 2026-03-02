"""
Master-Picks Performance Tracker

Tracks all signals sent to #master-picks Discord channel
Monitors performance and calculates health-score
"""

import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

DATA_DIR = Path("signal_aggregator/data")
TRACKER_FILE = DATA_DIR / "master_picks_tracker.json"
HISTORY_FILE = DATA_DIR / "master_picks_history.json"


@dataclass
class MasterPick:
    """Represents a single master-pick signal"""
    id: str
    timestamp: str
    symbol: str
    direction: str
    entry_price: float
    tp_price: float
    sl_price: float
    confidence: float
    systems: List[str]
    status: str = "active"  # active, hit_tp, hit_sl, expired, manual_close
    exit_price: Optional[float] = None
    exit_time: Optional[str] = None
    pnl_percent: Optional[float] = None
    notes: str = ""
    
    @property
    def r_multiple(self) -> Optional[float]:
        """Calculate R-multiple (profit in terms of risk units)"""
        if self.pnl_percent is None:
            return None
        risk_percent = abs(self.tp_price - self.sl_price) / self.entry_price * 100
        if risk_percent == 0:
            return None
        return self.pnl_percent / risk_percent
    
    @property
    def duration_hours(self) -> Optional[float]:
        """Calculate trade duration in hours"""
        if not self.exit_time:
            return None
        entry = datetime.fromisoformat(self.timestamp.replace('Z', '+00:00'))
        exit_t = datetime.fromisoformat(self.exit_time.replace('Z', '+00:00'))
        return (exit_t - entry).total_seconds() / 3600


class MasterPicksTracker:
    """Tracks and monitors master-picks performance"""
    
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.tracker_data = self._load_tracker()
        self.history_data = self._load_history()
    
    def _load_tracker(self) -> Dict:
        """Load current tracker data"""
        if TRACKER_FILE.exists():
            try:
                with open(TRACKER_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading tracker: {e}")
        return {
            "version": "1.0",
            "last_updated": datetime.utcnow().isoformat(),
            "active_picks": [],
            "stats": {
                "total_picks": 0,
                "winning_picks": 0,
                "losing_picks": 0,
                "total_pnl": 0.0
            }
        }
    
    def _load_history(self) -> List[Dict]:
        """Load historical closed picks"""
        if HISTORY_FILE.exists():
            try:
                with open(HISTORY_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading history: {e}")
        return []
    
    def _save_tracker(self):
        """Save tracker data"""
        self.tracker_data["last_updated"] = datetime.utcnow().isoformat()
        with open(TRACKER_FILE, 'w') as f:
            json.dump(self.tracker_data, f, indent=2)
    
    def _save_history(self):
        """Save history data"""
        with open(HISTORY_FILE, 'w') as f:
            json.dump(self.history_data, f, indent=2)
    
    def add_pick(self, signal: Dict, systems: List[str]) -> str:
        """Add a new master-pick to tracking"""
        pick_id = f"{signal['symbol']}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        
        pick = MasterPick(
            id=pick_id,
            timestamp=datetime.utcnow().isoformat(),
            symbol=signal['symbol'],
            direction=signal['direction'],
            entry_price=signal.get('entry_price', 0),
            tp_price=signal.get('tp_price', 0),
            sl_price=signal.get('sl_price', 0),
            confidence=signal.get('consensus_score', signal.get('confidence', 0)),
            systems=systems,
            status="active"
        )
        
        # Add to active picks
        self.tracker_data["active_picks"].append(asdict(pick))
        self.tracker_data["stats"]["total_picks"] += 1
        self._save_tracker()
        
        logger.info(f"Added master-pick: {pick_id}")
        return pick_id
    
    def update_pick_status(self, pick_id: str, status: str, 
                           exit_price: Optional[float] = None,
                           notes: str = "") -> bool:
        """Update status of an active pick"""
        for pick in self.tracker_data["active_picks"]:
            if pick["id"] == pick_id:
                pick["status"] = status
                pick["exit_time"] = datetime.utcnow().isoformat()
                pick["exit_price"] = exit_price
                pick["notes"] = notes
                
                # Calculate PnL
                if exit_price:
                    if pick["direction"] == "LONG":
                        pick["pnl_percent"] = ((exit_price - pick["entry_price"]) / 
                                               pick["entry_price"] * 100)
                    else:
                        pick["pnl_percent"] = ((pick["entry_price"] - exit_price) / 
                                               pick["entry_price"] * 100)
                
                # Move to history if closed
                if status in ["hit_tp", "hit_sl", "expired", "manual_close"]:
                    self.history_data.append(pick)
                    self.tracker_data["active_picks"].remove(pick)
                    
                    # Update stats
                    if pick.get("pnl_percent", 0) > 0:
                        self.tracker_data["stats"]["winning_picks"] += 1
                    else:
                        self.tracker_data["stats"]["losing_picks"] += 1
                    self.tracker_data["stats"]["total_pnl"] += pick.get("pnl_percent", 0)
                
                self._save_tracker()
                self._save_history()
                return True
        
        return False
    
    def get_active_picks(self) -> List[Dict]:
        """Get all currently active picks"""
        return self.tracker_data["active_picks"]
    
    def get_recent_history(self, days: int = 30) -> List[Dict]:
        """Get picks from last N days"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent = []
        for pick in self.history_data:
            try:
                pick_time = datetime.fromisoformat(pick["timestamp"].replace('Z', '+00:00'))
                if pick_time >= cutoff:
                    recent.append(pick)
            except:
                continue
        return recent
    
    def calculate_health_score(self, days: int = 7) -> Dict:
        """
        Calculate comprehensive health score for master-picks
        Returns score 0-100 with breakdown
        """
        recent_picks = self.get_recent_history(days)
        
        # Add active picks that are older than 1 hour (avoid skewing with brand new picks)
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        for pick in self.tracker_data["active_picks"]:
            try:
                pick_time = datetime.fromisoformat(pick["timestamp"].replace('Z', '+00:00'))
                if pick_time < one_hour_ago:
                    recent_picks.append(pick)
            except:
                continue
        
        if not recent_picks:
            return {
                "overall_score": 50,  # Neutral when no data
                "grade": "N/A (No Data)",
                "win_rate": 0,
                "profit_factor": 0,
                "avg_trade": 0,
                "total_trades": 0,
                "gross_profit": 0,
                "gross_loss": 0,
                "period_days": days,
                "components": {
                    "win_rate_score": 50,
                    "profit_factor_score": 50,
                    "consistency_score": 50,
                    "recency_score": 50
                }
            }
        
        # Calculate metrics
        winning_trades = [p for p in recent_picks if p.get("pnl_percent", 0) > 0]
        losing_trades = [p for p in recent_picks if p.get("pnl_percent", 0) <= 0]
        
        total_trades = len(recent_picks)
        win_rate = len(winning_trades) / total_trades * 100 if total_trades > 0 else 0
        
        gross_profit = sum(p.get("pnl_percent", 0) for p in winning_trades)
        gross_loss = abs(sum(p.get("pnl_percent", 0) for p in losing_trades))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        avg_trade = sum(p.get("pnl_percent", 0) for p in recent_picks) / total_trades
        
        # Calculate component scores (0-100)
        # Win rate: 50%+ is good (100 score), <30% is bad (0 score)
        win_rate_score = min(100, max(0, (win_rate - 30) / 20 * 100))
        
        # Profit factor: 2.0+ is excellent (100), 1.0 is breakeven (50), <0.5 is bad (0)
        if profit_factor == float('inf'):
            profit_factor_score = 100
        else:
            profit_factor_score = min(100, max(0, (profit_factor - 0.5) / 1.5 * 100))
        
        # Consistency: Standard deviation of returns (lower is better)
        if len(recent_picks) > 1:
            import statistics
            returns = [p.get("pnl_percent", 0) for p in recent_picks]
            try:
                std_dev = statistics.stdev(returns)
                # Lower std dev is better, target <5% std dev
                consistency_score = min(100, max(0, (10 - std_dev) / 10 * 100))
            except:
                consistency_score = 50
        else:
            consistency_score = 50
        
        # Recency: More recent trades = more reliable data
        # Scale from 0-20 trades (0 trades = 0 score, 20+ = 100)
        recency_score = min(100, total_trades / 20 * 100)
        
        # Calculate overall score (weighted average)
        overall_score = (
            win_rate_score * 0.35 +
            profit_factor_score * 0.30 +
            consistency_score * 0.20 +
            recency_score * 0.15
        )
        
        # Determine grade
        if overall_score >= 80:
            grade = "A (Excellent)"
        elif overall_score >= 65:
            grade = "B (Good)"
        elif overall_score >= 50:
            grade = "C (Fair)"
        elif overall_score >= 35:
            grade = "D (Poor)"
        else:
            grade = "F (Failing)"
        
        return {
            "overall_score": round(overall_score, 1),
            "grade": grade,
            "win_rate": round(win_rate, 1),
            "profit_factor": round(profit_factor, 2) if profit_factor != float('inf') else "∞",
            "avg_trade": round(avg_trade, 2),
            "total_trades": total_trades,
            "period_days": days,
            "gross_profit": round(gross_profit, 2),
            "gross_loss": round(gross_loss, 2),
            "components": {
                "win_rate_score": round(win_rate_score, 1),
                "profit_factor_score": round(profit_factor_score, 1),
                "consistency_score": round(consistency_score, 1),
                "recency_score": round(recency_score, 1)
            }
        }
    
    def format_health_embed(self) -> Dict:
        """Format health score as Discord embed"""
        health = self.calculate_health_score(days=7)
        
        # Color based on score
        if health["overall_score"] >= 70:
            color = 0x00ff00  # Green
            emoji = "[HEALTHY]"
        elif health["overall_score"] >= 50:
            color = 0xffaa00  # Orange
            emoji = "[CAUTION]"
        else:
            color = 0xff0000  # Red
            emoji = "[WARNING]"
        
        # Progress bar
        score = health["overall_score"]
        filled = int(score / 10)
        empty = 10 - filled
        progress_bar = "█" * filled + "░" * empty
        
        embed = {
            "title": f"{emoji} Master-Picks Health Score",
            "description": f"**{progress_bar} {score}/100**\nGrade: **{health['grade']}**",
            "color": color,
            "fields": [
                {
                    "name": "Performance (7d)",
                    "value": (
                        f"```\n"
                        f"Win Rate:      {health['win_rate']}%\n"
                        f"Profit Factor: {health['profit_factor']}\n"
                        f"Avg Trade:     {health['avg_trade']}%\n"
                        f"Total Trades:  {health['total_trades']}\n"
                        f"```"
                    ),
                    "inline": False
                },
                {
                    "name": "Component Scores",
                    "value": (
                        f"```\n"
                        f"Win Rate:     {health['components']['win_rate_score']:.0f}/100\n"
                        f"Profit Factor: {health['components']['profit_factor_score']:.0f}/100\n"
                        f"Consistency:  {health['components']['consistency_score']:.0f}/100\n"
                        f"Sample Size:  {health['components']['recency_score']:.0f}/100\n"
                        f"```"
                    ),
                    "inline": False
                },
                {
                    "name": "P&L Breakdown",
                    "value": (
                        f"```diff\n"
                        f"+ Gross Profit: {health['gross_profit']}%\n"
                        f"- Gross Loss:   {health['gross_loss']}%\n"
                        f"= Net P&L:      {health['gross_profit'] - health['gross_loss']:.2f}%\n"
                        f"```"
                    ),
                    "inline": False
                }
            ],
            "footer": {
                "text": f"Updated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')} | Next update in 1 hour"
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Add active picks count
        active_count = len(self.tracker_data["active_picks"])
        if active_count > 0:
            embed["fields"].append({
                "name": "Active Picks",
                "value": f"{active_count} signal(s) currently being tracked",
                "inline": False
            })
        
        return embed


# Singleton instance
_tracker_instance: Optional[MasterPicksTracker] = None


def get_tracker() -> MasterPicksTracker:
    """Get singleton tracker instance"""
    global _tracker_instance
    if _tracker_instance is None:
        _tracker_instance = MasterPicksTracker()
    return _tracker_instance


if __name__ == "__main__":
    # Test
    tracker = get_tracker()
    
    # Add test pick
    test_signal = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "entry_price": 50000,
        "tp_price": 55000,
        "sl_price": 48000,
        "consensus_score": 85
    }
    
    pick_id = tracker.add_pick(test_signal, ["alpha_engine", "mercury2"])
    print(f"Added pick: {pick_id}")
    
    # Get health score
    health = tracker.calculate_health_score()
    print(f"\nHealth Score: {health['overall_score']}/100 ({health['grade']})")
    print(f"Win Rate: {health['win_rate']}%")
    print(f"Profit Factor: {health['profit_factor']}")
