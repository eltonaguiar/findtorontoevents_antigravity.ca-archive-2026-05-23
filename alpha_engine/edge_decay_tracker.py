"""
Edge Decay Monitor (STRAT-010)
================================
Tracks rolling 30-day WR vs peak WR for every strategy.
Auto-detects edge erosion and triggers probation/kill.

Thresholds:
  - DECAY > 15 pp from peak → KILL (auto-disable)
  - DECAY > 10 pp from peak → PROBATION (flag for review)

Usage:
    from alpha_engine.edge_decay_tracker import EdgeDecayMonitor, run_decay_check
    monitor = EdgeDecayMonitor()
    decisions = monitor.check_all_strategies(closed_picks)
    # decisions: {'forex_rsi2_mean_reversion': 'KILL', 'some_strategy': 'HEALTHY', ...}

Wired into production_scanner.py's quality gates — strategies in KILL state
are rejected at pick emission time.
"""

import json
import os
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path

# ── Constants ────────────────────────────────────────────────────────────────
DECAY_THRESHOLD_PROBATION = 0.10   # 10pp decay → PROBATION
DECAY_THRESHOLD_KILL = 0.15        # 15pp decay → KILL
ROLLING_WINDOW_DAYS = 30           # Lookback for rolling WR
MIN_TRADES_FOR_CHECK = 10          # Minimum closed trades to perform decay check
PEAK_LOOKBACK_TRADES = 30          # Number of trades in rolling window for peak

# Rollback: set EDGE_DECAY_DISABLED=1 to bypass the decay gate entirely
DISABLED_FLAG = "EDGE_DECAY_DISABLED"

# Persistence: decay state file for cross-session continuity
DECAY_STATE_PATH = Path(__file__).resolve().parent / "data" / "decay_state.json"

# ── Core Monitor ─────────────────────────────────────────────────────────────


class EdgeDecayMonitor:
    """Monitors strategy edge decay from peak WR."""

    def __init__(self, state_path: Optional[Path] = None):
        self.state_path = state_path or DECAY_STATE_PATH
        self._killed: set[str] = set()
        self._probation: set[str] = set()
        self._load_state()

    # ── public API ──────────────────────────────────────────────────────

    @property
    def is_disabled(self) -> bool:
        return os.environ.get(DISABLED_FLAG, "").strip() == "1"

    def check_all_strategies(
        self,
        closed_picks: List[Dict],
        perf_data: Optional[Dict] = None,
    ) -> Dict[str, str]:
        """Run decay check on ALL strategies. Returns {strategy_name: status}.

        Status is one of: 'HEALTHY', 'PROBATION', 'KILL', 'INSUFFICIENT_DATA'.

        Args:
            closed_picks: List of closed pick dicts (must have 'strategy',
                          'pnl_pct', 'closed_at' fields).
            perf_data: Optional strategy_performance.json dict for peak WR
                       lookup. Falls back to computing from closed_picks.
        """
        if self.is_disabled:
            return {}

        # Group picks by strategy
        by_strategy: Dict[str, List[Dict]] = {}
        for p in closed_picks:
            strat = str(p.get("strategy") or "").strip()
            if not strat:
                continue
            by_strategy.setdefault(strat, []).append(p)

        decisions: Dict[str, str] = {}
        for strat, picks in by_strategy.items():
            status, _metrics = self._check_strategy(strat, picks, perf_data)
            decisions[strat] = status

        self._save_state()
        return decisions

    def is_killed(self, strategy_name: str) -> bool:
        """Check if a strategy has been killed by decay detection."""
        return strategy_name in self._killed

    def is_probation(self, strategy_name: str) -> bool:
        """Check if a strategy is on probation due to decay."""
        return strategy_name in self._probation

    def get_status(self, strategy_name: str) -> str:
        """Get current decay status for a strategy."""
        if strategy_name in self._killed:
            return "KILL"
        if strategy_name in self._probation:
            return "PROBATION"
        return "HEALTHY"

    def get_kill_list(self) -> set[str]:
        """Return set of all killed strategy names."""
        return set(self._killed)

    def get_probation_list(self) -> set[str]:
        """Return set of all strategies on probation."""
        return set(self._probation)

    # ── internal ────────────────────────────────────────────────────────

    def _check_strategy(
        self,
        strat: str,
        picks: List[Dict],
        perf_data: Optional[Dict] = None,
    ) -> Tuple[str, Dict]:
        """Check a single strategy for decay. Returns (status, metrics)."""
        # Sort picks by close date
        picks_sorted = sorted(
            picks,
            key=lambda p: _parse_timestamp(p.get("closed_at") or p.get("timestamp") or ""),
        )

        # Need minimum trades
        if len(picks_sorted) < MIN_TRADES_FOR_CHECK:
            return "INSUFFICIENT_DATA", {"count": len(picks_sorted)}

        # Compute PnL array
        pnls = []
        for p in picks_sorted:
            pnl = p.get("pnl_pct")
            if pnl is not None:
                try:
                    pnls.append(float(pnl))
                except (ValueError, TypeError):
                    pnls.append(0.0)

        if not pnls:
            return "INSUFFICIENT_DATA", {"count": 0}

        # Current rolling WR (last 30 days of trades)
        recent = picks_sorted[-PEAK_LOOKBACK_TRADES:]
        recent_wins = sum(
            1 for p in recent
            if float(p.get("pnl_pct", 0) or 0) > 0
        )
        current_wr = recent_wins / max(len(recent), 1)

        # Peak WR from rolling windows across entire history
        peak_wr = 0.0
        for i in range(len(picks_sorted) - PEAK_LOOKBACK_TRADES + 1):
            window = picks_sorted[i : i + PEAK_LOOKBACK_TRADES]
            window_wins = sum(
                1 for p in window
                if float(p.get("pnl_pct", 0) or 0) > 0
            )
            peak_wr = max(peak_wr, window_wins / len(window))

        if peak_wr == 0.0:
            peak_wr = current_wr

        # If perf_data available, use its peak_wr if higher
        if perf_data and strat in perf_data:
            sp = perf_data[strat]
            all_time_wr = float(sp.get("win_rate", 0) or 0)
            if all_time_wr > peak_wr:
                peak_wr = all_time_wr

        decay = peak_wr - current_wr

        # Also check Profit Factor on recent trades
        gross_wins = sum(
            max(0, float(p.get("pnl_pct", 0) or 0)) for p in recent
        )
        gross_losses = abs(sum(
            min(0, float(p.get("pnl_pct", 0) or 0)) for p in recent
        ))
        pf = gross_wins / gross_losses if gross_losses > 0 else float("inf")

        metrics = {
            "strategy": strat,
            "total_trades": len(picks_sorted),
            "recent_trades": len(recent),
            "current_wr": round(current_wr, 4),
            "peak_wr": round(peak_wr, 4),
            "decay": round(decay, 4),
            "profit_factor_recent": round(min(pf, 99.99), 3),
        }

        # Decision gates
        if decay > DECAY_THRESHOLD_KILL or pf < 0.9:
            self._killed.add(strat)
            return "KILL", metrics

        if decay > DECAY_THRESHOLD_PROBATION or pf < 1.0:
            self._probation.add(strat)
            return "PROBATION", metrics

        # If it was previously killed/probation but decay has recovered,
        # keep the kill if PF is still below 0.9; downgrade probation if PF > 1.0
        if strat in self._killed:
            # Only unkill if PF recovered above 0.9 AND decay below 15pp
            if pf >= 0.95 and decay <= 0.12:
                self._killed.discard(strat)
                return "HEALTHY", metrics
            return "KILL", metrics

        if strat in self._probation:
            if pf >= 1.0 and decay <= 0.08:
                self._probation.discard(strat)
                return "HEALTHY", metrics
            return "PROBATION", metrics

        return "HEALTHY", metrics

    # ── persistence ─────────────────────────────────────────────────────

    def _load_state(self) -> None:
        """Load killed/probation state from disk."""
        try:
            if self.state_path.exists():
                with open(self.state_path, "r") as f:
                    state = json.load(f)
                self._killed = set(state.get("killed", []))
                self._probation = set(state.get("probation", []))
        except Exception:
            pass  # First run or corrupted file — start fresh

    def _save_state(self) -> None:
        """Persist killed/probation state to disk."""
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_path, "w") as f:
                json.dump(
                    {
                        "killed": sorted(self._killed),
                        "probation": sorted(self._probation),
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    },
                    f,
                    indent=2,
                )
        except Exception:
            pass  # Non-fatal — state will be reloaded from closed picks next cycle


# ── Helpers ──────────────────────────────────────────────────────────────────


def _parse_timestamp(ts: str) -> float:
    """Parse ISO timestamp string to epoch seconds. Returns 0 on failure."""
    if not ts:
        return 0.0
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.timestamp()
    except (ValueError, TypeError):
        return 0.0


# ── Singleton accessor ───────────────────────────────────────────────────────

_edge_decay_monitor: Optional[EdgeDecayMonitor] = None


def get_decay_monitor() -> EdgeDecayMonitor:
    """Get or create the singleton EdgeDecayMonitor."""
    global _edge_decay_monitor
    if _edge_decay_monitor is None:
        _edge_decay_monitor = EdgeDecayMonitor()
    return _edge_decay_monitor


def run_decay_check(closed_picks: List[Dict], perf_data: Optional[Dict] = None) -> Dict[str, str]:
    """Convenience: run decay check and return decisions."""
    return get_decay_monitor().check_all_strategies(closed_picks, perf_data)


def is_decay_killed(strategy_name: str) -> bool:
    """Check if a strategy is killed by decay."""
    return get_decay_monitor().is_killed(strategy_name)


def is_decay_probation(strategy_name: str) -> bool:
    """Check if a strategy is on probation due to decay."""
    return get_decay_monitor().is_probation(strategy_name)
