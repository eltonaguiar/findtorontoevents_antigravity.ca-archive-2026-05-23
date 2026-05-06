"""
Strategy Staleness Detector

Part of P2-C: Auto-archive/no-picks strategies after 14+ days.
Flag strategies with no picks in 7+ days (warn but don't block).

Usage:
    from alpha_engine.staleness_detector import StalenessDetector, check_staleness
    detector = StalenessDetector()
    decisions = detector.check_all_strategies(active_picks, closed_picks)
    # decisions: {strategy_name: 'ACTIVE' | 'STALE' | 'ARCHIVED'}

Wired into production_scanner.py quality gates.
"""

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional

# Thresholds (configurable via env)
STALE_THRESHOLD_DAYS = int(__import__("os").environ.get("STALE_THRESHOLD_DAYS", "7"))
ARCHIVED_THRESHOLD_DAYS = int(__import__("os").environ.get("ARCHIVED_THRESHOLD_DAYS", "14"))

# Persistence
STALENESS_STATE_PATH = Path(__file__).resolve().parent / "data" / "staleness_state.json"


class StalenessDetector:
    """Track strategy staleness and auto-archive stale strategies."""

    def __init__(self, state_path: Optional[Path] = None):
        self.state_path = state_path or STALENESS_STATE_PATH
        self._archived: set[str] = set()
        self._stale: set[str] = set()
        self._last_pick_dates: Dict[str, str] = {}
        self._load_state()

    @property
    def is_disabled(self) -> bool:
        return __import__("os").environ.get("STALENESS_DETECTOR_DISABLED", "").strip() == "1"

    def check_all_strategies(
        self,
        active_picks: List[dict],
        closed_picks: List[dict],
    ) -> Dict[str, str]:
        """Check staleness for ALL strategies.
        
        Returns {strategy_name: status} where status is:
            'ACTIVE'    — picks within 7 days
            'STALE'     — no picks in 7-13 days
            'ARCHIVED'  — no picks in 14+ days
        """
        if self.is_disabled:
            return {}

        now = datetime.now(timezone.utc)
        
        # Build strategy → last pick date map
        strategy_dates: Dict[str, str] = {}
        
        for p in active_picks:
            strat = str(p.get("strategy") or "").strip()
            if not strat:
                continue
            ts = p.get("timestamp") or p.get("created_at") or ""
            if ts and (strat not in strategy_dates or ts > strategy_dates[strat]):
                strategy_dates[strat] = ts

        for p in closed_picks:
            strat = str(p.get("strategy") or "").strip()
            if not strat:
                continue
            ts = p.get("closed_at") or p.get("timestamp") or p.get("exit_date") or ""
            if ts and (strat not in strategy_dates or ts > strategy_dates[strat]):
                strategy_dates[strat] = ts

        decisions: Dict[str, str] = {}
        for strat, last_date_str in strategy_dates.items():
            try:
                last_dt = datetime.fromisoformat(last_date_str.replace("Z", "+00:00"))
                days_since = (now - last_dt).total_seconds() / 86400
            except Exception:
                days_since = STALE_THRESHOLD_DAYS + 1  # Treat unparseable as stale

            if days_since > ARCHIVED_THRESHOLD_DAYS:
                decisions[strat] = "ARCHIVED"
                self._archived.add(strat)
                if strat in self._stale:
                    self._stale.discard(strat)
            elif days_since > STALE_THRESHOLD_DAYS:
                decisions[strat] = "STALE"
                self._stale.add(strat)
            else:
                decisions[strat] = "ACTIVE"
                # Remove from stale/archived if back in action
                self._stale.discard(strat)
                self._archived.discard(strat)

            self._last_pick_dates[strat] = last_date_str

        self._save_state()
        return decisions

    def get_status(self, strategy_name: str) -> str:
        """Get staleness status for a specific strategy."""
        if strategy_name in self._archived:
            return "ARCHIVED"
        if strategy_name in self._stale:
            return "STALE"
        return "ACTIVE"

    def is_archived(self, strategy_name: str) -> bool:
        return strategy_name in self._archived

    def is_stale(self, strategy_name: str) -> bool:
        return strategy_name in self._stale

    def get_archived_list(self) -> set[str]:
        return set(self._archived)

    def get_stale_list(self) -> set[str]:
        return set(self._stale)

    # ── Persistence ───────────────────────────────────────────────────────

    def _load_state(self) -> None:
        try:
            if self.state_path.exists():
                with open(self.state_path, "r") as f:
                    state = json.load(f)
                self._archived = set(state.get("archived", []))
                self._stale = set(state.get("stale", []))
                self._last_pick_dates = state.get("last_pick_dates", {})
        except Exception:
            pass

    def _save_state(self) -> None:
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_path, "w") as f:
                json.dump({
                    "archived": sorted(self._archived),
                    "stale": sorted(self._stale),
                    "last_pick_dates": self._last_pick_dates,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }, f, indent=2)
        except Exception:
            pass


# ── Singleton ─────────────────────────────────────────────────────────────────

_detector: Optional[StalenessDetector] = None


def get_staleness_detector() -> StalenessDetector:
    global _detector
    if _detector is None:
        _detector = StalenessDetector()
    return _detector


def check_staleness(active_picks, closed_picks) -> Dict[str, str]:
    """Convenience: check all strategies for staleness."""
    return get_staleness_detector().check_all_strategies(active_picks, closed_picks)


def is_stale_strategy(strategy_name: str) -> bool:
    """Check if a strategy is stale (no picks in 7+ days)."""
    return get_staleness_detector().is_stale(strategy_name)


def is_archived_strategy(strategy_name: str) -> bool:
    """Check if a strategy is archived (no picks in 14+ days)."""
    return get_staleness_detector().is_archived(strategy_name)
