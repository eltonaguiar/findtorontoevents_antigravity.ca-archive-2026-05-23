"""
Outcome Resolver v2 — The CRITICAL Resolver Gap Fix
====================================================

This module closes the outcome-resolution gap: **0 of 3,500 picks** currently
have WIN/LOSS outcomes.  The root cause is a too-short tracking window.
Data shows **72.7% of picks are still open at 24h**; this system implements
the full **120-hour tracking window** from the FOOLPROOF_ACTION_PLAN before
marking a pick as FLAT.

Key features:
- Multi-method resolution (TP hit, SL hit, time expiry, manual, overridden)
- 120-hour (5-day) default expiry window
- Batch resolution against OHLC data
- Backfill engine to process the existing ~3,500 unresolved picks
- Rich statistics sliced by asset class, strategy, and time bucket

Typical usage::

    from outcome_resolver_v2 import OutcomeResolver, PickRecord

    resolver = OutcomeResolver()
    result = resolver.resolve_pick(pick, current_price=150.0, timestamp=now)
    print(result.outcome, result.pnl_pct)

Author:      Quantitative Engineering
Version:     2.0.0
Last update: 2025-06-18
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum, auto
from typing import Dict, List, Optional, Tuple, Any, Callable

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class PickOutcome(Enum):
    """Terminal (or pending) classification for a single pick."""

    UNRESOLVED = auto()   # Still being tracked; no outcome determined yet
    WIN = auto()          # Take-profit was hit (or equivalent positive close)
    LOSS = auto()         # Stop-loss was hit (or equivalent negative close)
    FLAT = auto()         # Expired the 120h window without hitting TP or SL
    EXPIRED = auto()      # Explicitly expired by system (e.g. corporate action)
    ERROR = auto()        # Resolution failed due to data or logic error


class ResolutionMethod(Enum):
    """Mechanism by which the outcome was determined."""

    TP_HIT = auto()        # Price touched or exceeded take-profit level
    SL_HIT = auto()        # Price touched or breached stop-loss level
    TIME_EXPIRED = auto()  # 120-hour (or configured) tracking window elapsed
    MANUAL = auto()        # Human trader manually set the outcome
    OVERRIDDEN = auto()    # Previous outcome was overridden by authorized user


class PickDirection(Enum):
    """Direction of the pick/trade."""

    LONG = auto()
    SHORT = auto()


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class OHLC:
    """A single OHLC bar for price-based resolution.

    Attributes:
        symbol: Trading symbol, e.g. ``"AAPL"``.
        open: Opening price.
        high: High price (used for TP/SL trigger detection).
        low: Low price (used for TP/SL trigger detection).
        close: Closing price.
        timestamp: Bar timestamp (UTC).
    """

    symbol: str
    open: float
    high: float
    low: float
    close: float
    timestamp: datetime

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["timestamp"] = self.timestamp.isoformat()
        return d


@dataclass
class PickRecord:
    """A single trade pick awaiting outcome resolution.

    Attributes:
        pick_id: Unique identifier (UUID or sequential).
        symbol: Trading symbol.
        direction: LONG or SHORT.
        entry_price: Price at which the pick was entered.
        tp_price: Take-profit target price.
        sl_price: Stop-loss limit price.
        entry_time: UTC timestamp of entry.
        asset_class: E.g. ``"US_TECH"``.
        strategy_id: E.g. ``"momentum_21d"``.
        ml_score: Model confidence score (0.0–1.0).
        resolved: Whether the pick has been resolved.
        outcome: Current outcome (default UNRESOLVED).
        resolution_method: How the outcome was determined (default None).
        metadata: Free-form dict for extensions.
    """

    pick_id: str
    symbol: str
    direction: PickDirection
    entry_price: float
    tp_price: float
    sl_price: float
    entry_time: datetime
    asset_class: str = ""
    strategy_id: str = ""
    ml_score: float = 0.0
    resolved: bool = False
    outcome: PickOutcome = PickOutcome.UNRESOLVED
    resolution_method: Optional[ResolutionMethod] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def target_rr(self) -> float:
        """Calculate the reward:risk ratio embedded in the pick."""
        risk = abs(self.entry_price - self.sl_price)
        reward = abs(self.tp_price - self.entry_price)
        if risk == 0:
            return 0.0
        return reward / risk

    def hours_since_entry(self, now: Optional[datetime] = None) -> float:
        """Return hours elapsed since entry_time."""
        now = now or datetime.utcnow()
        delta = now - self.entry_time
        return delta.total_seconds() / 3600.0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["direction"] = self.direction.name
        d["entry_time"] = self.entry_time.isoformat()
        d["outcome"] = self.outcome.name
        d["resolution_method"] = self.resolution_method.name if self.resolution_method else None
        return d


@dataclass
class OutcomeRecord:
    """Immutable(ish) record of a resolved pick outcome.

    Attributes:
        pick_id: Matches the PickRecord.pick_id.
        symbol: Trading symbol.
        direction: LONG or SHORT.
        entry_price: Original entry price.
        tp_price: Original take-profit.
        sl_price: Original stop-loss.
        outcome: WIN, LOSS, FLAT, EXPIRED, or ERROR.
        resolution_method: Mechanism that produced the outcome.
        pnl_pct: Profit/loss as a percentage of entry price.
        resolved_at: UTC timestamp when the outcome was determined.
        hours_to_resolution: Hours from entry to resolution.
        resolution_price: The price that triggered resolution (if applicable).
        notes: Human-readable notes or error messages.
    """

    pick_id: str
    symbol: str
    direction: PickDirection
    entry_price: float
    tp_price: float
    sl_price: float
    outcome: PickOutcome
    resolution_method: ResolutionMethod
    pnl_pct: float
    resolved_at: datetime
    hours_to_resolution: float = 0.0
    resolution_price: Optional[float] = None
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["direction"] = self.direction.name
        d["outcome"] = self.outcome.name
        d["resolution_method"] = self.resolution_method.name
        d["resolved_at"] = self.resolved_at.isoformat()
        return d


@dataclass
class ResolutionStats:
    """Aggregate statistics produced by ``get_resolution_stats``."""

    total_picks: int = 0
    unresolved: int = 0
    resolved: int = 0
    wins: int = 0
    losses: int = 0
    flats: int = 0
    expired: int = 0
    errors: int = 0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    avg_pnl_pct: float = 0.0
    avg_hours_to_resolution: float = 0.0
    by_asset_class: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    by_strategy: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    by_time_bucket: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Core resolver engine
# ---------------------------------------------------------------------------


class OutcomeResolver:
    """Resolves trade-pick outcomes against price data and time rules.

    The resolver is the **critical gap fix** for the system.  Currently 0 of
    ~3,500 picks have outcomes because the previous implementation used a
    24-hour tracking window.  72.7% of picks are still open at 24h.  This
    version uses a **120-hour (5 trading days)** default expiry, aligning
    with the FOOLPROOF_ACTION_PLAN.

    Args:
        default_expiry_hours: Hours to wait before marking a pick FLAT.
            Default is **120** (5 trading days).
        store: Optional backing store (dict) for pick records.
    """

    def __init__(self, default_expiry_hours: int = 120, store: Optional[Dict[str, PickRecord]] = None) -> None:
        self.default_expiry_hours = default_expiry_hours
        self._store: Dict[str, PickRecord] = store or {}
        self._outcomes: Dict[str, OutcomeRecord] = {}

    # ------------------------------------------------------------------
    # Core resolution methods
    # ------------------------------------------------------------------

    def resolve_pick(
        self,
        pick: PickRecord,
        current_price: float,
        timestamp: Optional[datetime] = None,
    ) -> OutcomeRecord:
        """Resolve a single pick using the *current* (or most recent) price.

        Resolution logic (in order of priority):
        1. If the pick is already resolved → return cached outcome.
        2. LONG:  if current_price >= tp_price → WIN (TP_HIT)
           LONG:  if current_price <= sl_price → LOSS (SL_HIT)
           SHORT: if current_price <= tp_price → WIN (TP_HIT)
           SHORT: if current_price >= sl_price → LOSS (SL_HIT)
        3. If elapsed >= default_expiry_hours → FLAT (TIME_EXPIRED)
        4. Otherwise → UNRESOLVED (no outcome yet)

        Args:
            pick: The pick to resolve.
            current_price: Latest known price for the symbol.
            timestamp: UTC timestamp of the price observation (default: now).

        Returns:
            An ``OutcomeRecord`` with the resolved (or pending) outcome.
        """
        timestamp = timestamp or datetime.utcnow()

        # Already resolved?
        if pick.pick_id in self._outcomes:
            return self._outcomes[pick.pick_id]

        # Pre-compute elapsed time
        hours_elapsed = pick.hours_since_entry(timestamp)

        outcome: PickOutcome = PickOutcome.UNRESOLVED
        method: ResolutionMethod = ResolutionMethod.MANUAL  # placeholder
        pnl_pct: float = 0.0
        resolution_price: Optional[float] = None
        notes: str = ""

        if pick.direction == PickDirection.LONG:
            # Check TP
            if current_price >= pick.tp_price:
                outcome = PickOutcome.WIN
                method = ResolutionMethod.TP_HIT
                resolution_price = pick.tp_price
                pnl_pct = (pick.tp_price - pick.entry_price) / pick.entry_price * 100.0

            # Check SL
            elif current_price <= pick.sl_price:
                outcome = PickOutcome.LOSS
                method = ResolutionMethod.SL_HIT
                resolution_price = pick.sl_price
                pnl_pct = (pick.sl_price - pick.entry_price) / pick.entry_price * 100.0

            # Check expiry
            elif hours_elapsed >= self.default_expiry_hours:
                outcome = PickOutcome.FLAT
                method = ResolutionMethod.TIME_EXPIRED
                resolution_price = current_price
                pnl_pct = (current_price - pick.entry_price) / pick.entry_price * 100.0
                notes = f"Expired after {hours_elapsed:.1f}h without hitting TP/SL"

            else:
                outcome = PickOutcome.UNRESOLVED
                method = ResolutionMethod.MANUAL  # not used for unresolved
                notes = f"Still open; {hours_elapsed:.1f}h elapsed"

        else:  # SHORT
            # Check TP (price goes down for short)
            if current_price <= pick.tp_price:
                outcome = PickOutcome.WIN
                method = ResolutionMethod.TP_HIT
                resolution_price = pick.tp_price
                pnl_pct = (pick.entry_price - pick.tp_price) / pick.entry_price * 100.0

            # Check SL (price goes up for short)
            elif current_price >= pick.sl_price:
                outcome = PickOutcome.LOSS
                method = ResolutionMethod.SL_HIT
                resolution_price = pick.sl_price
                pnl_pct = (pick.entry_price - pick.sl_price) / pick.entry_price * 100.0

            # Check expiry
            elif hours_elapsed >= self.default_expiry_hours:
                outcome = PickOutcome.FLAT
                method = ResolutionMethod.TIME_EXPIRED
                resolution_price = current_price
                pnl_pct = (pick.entry_price - current_price) / pick.entry_price * 100.0
                notes = f"Expired after {hours_elapsed:.1f}h without hitting TP/SL"

            else:
                outcome = PickOutcome.UNRESOLVED
                method = ResolutionMethod.MANUAL
                notes = f"Still open; {hours_elapsed:.1f}h elapsed"

        record = OutcomeRecord(
            pick_id=pick.pick_id,
            symbol=pick.symbol,
            direction=pick.direction,
            entry_price=pick.entry_price,
            tp_price=pick.tp_price,
            sl_price=pick.sl_price,
            outcome=outcome,
            resolution_method=method if outcome != PickOutcome.UNRESOLVED else ResolutionMethod.MANUAL,
            pnl_pct=round(pnl_pct, 4),
            resolved_at=timestamp,
            hours_to_resolution=round(hours_elapsed, 2) if outcome != PickOutcome.UNRESOLVED else 0.0,
            resolution_price=resolution_price,
            notes=notes,
        )

        # Cache and update pick record
        if outcome != PickOutcome.UNRESOLVED:
            self._outcomes[pick.pick_id] = record
            pick.resolved = True
            pick.outcome = outcome
            pick.resolution_method = method

        return record

    def resolve_by_tp_sl(
        self,
        pick: PickRecord,
        high: float,
        low: float,
        close: float,
        timestamp: Optional[datetime] = None,
    ) -> OutcomeRecord:
        """Resolve a pick using a full OHLC bar.

        This is the **preferred** resolution method because it checks whether
        TP or SL was *touched* at any point during the bar (using high/low),
        not just the closing price.

        Resolution priority (same-bar ambiguity):
        1. If both TP and SL could have been hit in the same bar, we use
           a configurable tie-breaker (default: ``"conservative"`` assumes
           the worse outcome hit first).

        Args:
            pick: The pick to resolve.
            high: High price of the observation bar.
            low: Low price of the observation bar.
            close: Close price of the observation bar.
            timestamp: UTC timestamp of the bar.

        Returns:
            An ``OutcomeRecord``.
        """
        timestamp = timestamp or datetime.utcnow()
        hours_elapsed = pick.hours_since_entry(timestamp)

        # Check expiry first
        if hours_elapsed >= self.default_expiry_hours:
            return self._resolve_expired(pick, close, timestamp, hours_elapsed)

        tp_hit = False
        sl_hit = False

        if pick.direction == PickDirection.LONG:
            tp_hit = high >= pick.tp_price
            sl_hit = low <= pick.sl_price
        else:  # SHORT
            tp_hit = low <= pick.tp_price
            sl_hit = high >= pick.sl_price

        # Both hit in same bar — conservative: assume SL hit first
        if tp_hit and sl_hit:
            logger.warning(
                "Pick %s: both TP and SL hit in same bar (conservative=SL)",
                pick.pick_id,
            )
            outcome = PickOutcome.LOSS
            method = ResolutionMethod.SL_HIT
            resolution_price = pick.sl_price
            pnl_pct = self._compute_pnl(pick, pick.sl_price)
            notes = "Both TP and SL hit in same bar; conservative SL assumed"

        elif tp_hit:
            outcome = PickOutcome.WIN
            method = ResolutionMethod.TP_HIT
            resolution_price = pick.tp_price
            pnl_pct = self._compute_pnl(pick, pick.tp_price)
            notes = "Take-profit hit"

        elif sl_hit:
            outcome = PickOutcome.LOSS
            method = ResolutionMethod.SL_HIT
            resolution_price = pick.sl_price
            pnl_pct = self._compute_pnl(pick, pick.sl_price)
            notes = "Stop-loss hit"

        else:
            # Neither hit — treat as current-price check with close
            return self.resolve_pick(pick, close, timestamp)

        record = OutcomeRecord(
            pick_id=pick.pick_id,
            symbol=pick.symbol,
            direction=pick.direction,
            entry_price=pick.entry_price,
            tp_price=pick.tp_price,
            sl_price=pick.sl_price,
            outcome=outcome,
            resolution_method=method,
            pnl_pct=round(pnl_pct, 4),
            resolved_at=timestamp,
            hours_to_resolution=round(hours_elapsed, 2),
            resolution_price=resolution_price,
            notes=notes,
        )

        self._outcomes[pick.pick_id] = record
        pick.resolved = True
        pick.outcome = outcome
        pick.resolution_method = method
        return record

    def resolve_expired(
        self,
        pick: PickRecord,
        expiry_hours: Optional[int] = None,
        current_price: Optional[float] = None,
        timestamp: Optional[datetime] = None,
    ) -> OutcomeRecord:
        """Explicitly resolve a pick as FLAT if it has exceeded the expiry window.

        Args:
            pick: The pick to evaluate.
            expiry_hours: Override the default expiry (default: ``self.default_expiry_hours``).
            current_price: Price to use for PnL calc (default: entry_price → 0%% PnL).
            timestamp: UTC timestamp of resolution.

        Returns:
            An ``OutcomeRecord`` with ``FLAT`` or ``UNRESOLVED``.
        """
        timestamp = timestamp or datetime.utcnow()
        expiry = expiry_hours or self.default_expiry_hours
        hours_elapsed = pick.hours_since_entry(timestamp)

        if hours_elapsed < expiry:
            # Not expired yet
            return OutcomeRecord(
                pick_id=pick.pick_id,
                symbol=pick.symbol,
                direction=pick.direction,
                entry_price=pick.entry_price,
                tp_price=pick.tp_price,
                sl_price=pick.sl_price,
                outcome=PickOutcome.UNRESOLVED,
                resolution_method=ResolutionMethod.TIME_EXPIRED,
                pnl_pct=0.0,
                resolved_at=timestamp,
                hours_to_resolution=0.0,
                notes=f"Not expired; only {hours_elapsed:.1f}h / {expiry}h elapsed",
            )

        price = current_price if current_price is not None else pick.entry_price
        return self._resolve_expired(pick, price, timestamp, hours_elapsed)

    # ------------------------------------------------------------------
    # Batch operations
    # ------------------------------------------------------------------

    def batch_resolve(
        self,
        picks: List[PickRecord],
        price_data: Dict[str, OHLC],
    ) -> List[OutcomeRecord]:
        """Resolve many picks in one pass.

        Args:
            picks: List of ``PickRecord`` objects to resolve.
            price_data: Dict mapping ``symbol`` → ``OHLC``.  Symbols not found
                in *price_data* are skipped with an ERROR outcome.

        Returns:
            A list of ``OutcomeRecord`` objects, one per input pick.
        """
        results: List[OutcomeRecord] = []
        for pick in picks:
            if pick.resolved and pick.pick_id in self._outcomes:
                results.append(self._outcomes[pick.pick_id])
                continue

            ohlc = price_data.get(pick.symbol)
            if ohlc is None:
                logger.warning("No price data for symbol %s (pick %s)", pick.symbol, pick.pick_id)
                record = OutcomeRecord(
                    pick_id=pick.pick_id,
                    symbol=pick.symbol,
                    direction=pick.direction,
                    entry_price=pick.entry_price,
                    tp_price=pick.tp_price,
                    sl_price=pick.sl_price,
                    outcome=PickOutcome.ERROR,
                    resolution_method=ResolutionMethod.MANUAL,
                    pnl_pct=0.0,
                    resolved_at=datetime.utcnow(),
                    notes=f"No price data available for symbol {pick.symbol}",
                )
                results.append(record)
                continue

            record = self.resolve_by_tp_sl(
                pick, ohlc.high, ohlc.low, ohlc.close, ohlc.timestamp
            )
            results.append(record)

        return results

    def backfill_resolutions(
        self,
        picks: List[PickRecord],
        price_history: Dict[str, List[OHLC]],
    ) -> int:
        """Backfill outcomes for the existing backlog of unresolved picks.

        This is the **critical gap-fix method**.  It walks the price history
        for each pick chronologically, looking for the first bar where TP or
        SL was hit.  If neither is hit within ``default_expiry_hours``, the
        pick is marked FLAT.

        Args:
            picks: The backlog of unresolved picks (e.g. the ~3,500).
            price_history: Dict mapping ``symbol`` → chronological list of OHLC.

        Returns:
            Number of picks successfully resolved.
        """
        resolved_count = 0
        for pick in picks:
            if pick.resolved:
                continue

            bars = price_history.get(pick.symbol)
            if not bars:
                logger.warning("No price history for %s (pick %s)", pick.symbol, pick.pick_id)
                continue

            # Sort bars chronologically
            bars_sorted = sorted(bars, key=lambda b: b.timestamp)

            outcome_found = False
            for bar in bars_sorted:
                # Only consider bars after entry
                if bar.timestamp <= pick.entry_time:
                    continue

                hours_elapsed = (bar.timestamp - pick.entry_time).total_seconds() / 3600.0
                if hours_elapsed >= self.default_expiry_hours:
                    # Mark FLAT
                    flat_record = self._resolve_expired(
                        pick, bar.close, bar.timestamp, hours_elapsed
                    )
                    self._outcomes[pick.pick_id] = flat_record
                    pick.resolved = True
                    pick.outcome = PickOutcome.FLAT
                    pick.resolution_method = ResolutionMethod.TIME_EXPIRED
                    resolved_count += 1
                    outcome_found = True
                    break

                # Check TP/SL using high/low
                tp_hit = False
                sl_hit = False
                if pick.direction == PickDirection.LONG:
                    tp_hit = bar.high >= pick.tp_price
                    sl_hit = bar.low <= pick.sl_price
                else:
                    tp_hit = bar.low <= pick.tp_price
                    sl_hit = bar.high >= pick.sl_price

                if tp_hit or sl_hit:
                    record = self.resolve_by_tp_sl(
                        pick, bar.high, bar.low, bar.close, bar.timestamp
                    )
                    if record.outcome != PickOutcome.UNRESOLVED:
                        resolved_count += 1
                        outcome_found = True
                        break

            if not outcome_found:
                logger.info("Pick %s: no resolution found in available price history", pick.pick_id)

        logger.info("Backfill complete: %d / %d picks resolved", resolved_count, len(picks))
        return resolved_count

    # ------------------------------------------------------------------
    # Queries / analytics
    # ------------------------------------------------------------------

    def get_unresolved_count(self) -> int:
        """Return the number of picks that are still ``UNRESOLVED``."""
        return sum(1 for p in self._store.values() if not p.resolved)

    def get_resolution_stats(self) -> Dict[str, Any]:
        """Compute aggregate resolution statistics.

        Returns a dictionary with:
        - Overall counts (total, unresolved, wins, losses, flats, etc.)
        - Slicing by asset_class, strategy_id, and time bucket
        - Computed metrics (win rate, profit factor, avg PnL, avg hours)
        """
        stats = ResolutionStats()
        stats.total_picks = len(self._store)
        stats.unresolved = self.get_unresolved_count()
        stats.resolved = stats.total_picks - stats.unresolved

        if not self._outcomes:
            return stats.to_dict()

        total_pnl_wins = 0.0
        total_pnl_losses = 0.0
        total_hours = 0.0
        total_pnl = 0.0

        # Time bucket counters (key = "0-24h", "24-48h", etc.)
        time_buckets: Dict[str, int] = {}

        for outcome in self._outcomes.values():
            if outcome.outcome == PickOutcome.WIN:
                stats.wins += 1
                total_pnl_wins += abs(outcome.pnl_pct)
            elif outcome.outcome == PickOutcome.LOSS:
                stats.losses += 1
                total_pnl_losses += abs(outcome.pnl_pct)
            elif outcome.outcome == PickOutcome.FLAT:
                stats.flats += 1
            elif outcome.outcome == PickOutcome.EXPIRED:
                stats.expired += 1
            elif outcome.outcome == PickOutcome.ERROR:
                stats.errors += 1

            total_pnl += outcome.pnl_pct
            total_hours += outcome.hours_to_resolution

            # Time bucket
            h = outcome.hours_to_resolution
            if h <= 24:
                bucket = "0-24h"
            elif h <= 48:
                bucket = "24-48h"
            elif h <= 72:
                bucket = "48-72h"
            elif h <= 96:
                bucket = "72-96h"
            elif h <= 120:
                bucket = "96-120h"
            else:
                bucket = "120h+"
            time_buckets[bucket] = time_buckets.get(bucket, 0) + 1

        stats.by_time_bucket = time_buckets

        # Win rate
        resolved_with_outcome = stats.wins + stats.losses
        stats.win_rate = round(stats.wins / resolved_with_outcome, 4) if resolved_with_outcome else 0.0

        # Profit factor
        stats.profit_factor = (
            round(total_pnl_wins / total_pnl_losses, 4) if total_pnl_losses else float("inf")
        )

        # Averages
        resolved_count = stats.resolved
        stats.avg_pnl_pct = round(total_pnl / resolved_count, 4) if resolved_count else 0.0
        stats.avg_hours_to_resolution = round(total_hours / resolved_count, 2) if resolved_count else 0.0

        # By asset class and strategy
        stats.by_asset_class = self._slice_by("asset_class")
        stats.by_strategy = self._slice_by("strategy_id")

        return stats.to_dict()

    def _slice_by(self, key_attr: str) -> Dict[str, Dict[str, Any]]:
        """Slice outcomes by a PickRecord attribute (asset_class or strategy_id)."""
        slices: Dict[str, Dict[str, Any]] = {}
        for pick in self._store.values():
            key = getattr(pick, key_attr, "unknown")
            if key not in slices:
                slices[key] = {"total": 0, "wins": 0, "losses": 0, "flats": 0, "unresolved": 0}
            slices[key]["total"] += 1
            if not pick.resolved:
                slices[key]["unresolved"] += 1
            elif pick.outcome == PickOutcome.WIN:
                slices[key]["wins"] += 1
            elif pick.outcome == PickOutcome.LOSS:
                slices[key]["losses"] += 1
            elif pick.outcome == PickOutcome.FLAT:
                slices[key]["flats"] += 1
        # Compute win rates per slice
        for key, data in slices.items():
            resolved = data["wins"] + data["losses"]
            data["win_rate"] = round(data["wins"] / resolved, 4) if resolved else 0.0
        return slices

    # ------------------------------------------------------------------
    # Manual overrides
    # ------------------------------------------------------------------

    def override_outcome(
        self,
        pick_id: str,
        new_outcome: PickOutcome,
        reason: str,
        user: str = "system",
    ) -> OutcomeRecord:
        """Manually override a previously resolved outcome.

        Args:
            pick_id: The pick to override.
            new_outcome: The new outcome value.
            reason: Human-readable justification.
            user: Who performed the override.

        Returns:
            The updated ``OutcomeRecord``.

        Raises:
            KeyError: If *pick_id* is not known.
        """
        pick = self._store[pick_id]
        old = self._outcomes.get(pick_id)
        old_outcome_name = old.outcome.name if old else "UNRESOLVED"

        pick.outcome = new_outcome
        pick.resolution_method = ResolutionMethod.OVERRIDDEN
        pick.resolved = True

        pnl_pct = old.pnl_pct if old else 0.0
        record = OutcomeRecord(
            pick_id=pick_id,
            symbol=pick.symbol,
            direction=pick.direction,
            entry_price=pick.entry_price,
            tp_price=pick.tp_price,
            sl_price=pick.sl_price,
            outcome=new_outcome,
            resolution_method=ResolutionMethod.OVERRIDDEN,
            pnl_pct=pnl_pct,
            resolved_at=datetime.utcnow(),
            hours_to_resolution=old.hours_to_resolution if old else 0.0,
            notes=f"OVERRIDDEN by {user}: {reason} (was {old_outcome_name})",
        )
        self._outcomes[pick_id] = record
        logger.info("Outcome override: %s → %s by %s", pick_id, new_outcome.name, user)
        return record

    # ------------------------------------------------------------------
    # Pick store management
    # ------------------------------------------------------------------

    def add_pick(self, pick: PickRecord) -> None:
        """Register a pick in the resolver's internal store."""
        self._store[pick.pick_id] = pick

    def add_picks(self, picks: List[PickRecord]) -> None:
        """Bulk-register picks."""
        for pick in picks:
            self._store[pick.pick_id] = pick

    def get_pick(self, pick_id: str) -> Optional[PickRecord]:
        """Retrieve a ``PickRecord`` by ID."""
        return self._store.get(pick_id)

    def get_outcome(self, pick_id: str) -> Optional[OutcomeRecord]:
        """Retrieve an ``OutcomeRecord`` by pick ID."""
        return self._outcomes.get(pick_id)

    def list_unresolved(self) -> List[PickRecord]:
        """Return all picks that are still unresolved."""
        return [p for p in self._store.values() if not p.resolved]

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def export_outcomes_json(self, path: str) -> None:
        """Serialise all outcomes to a JSON file."""
        data = {oid: oc.to_dict() for oid, oc in self._outcomes.items()}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, default=str)
        logger.info("Exported %d outcomes to %s", len(data), path)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _compute_pnl(self, pick: PickRecord, exit_price: float) -> float:
        """Compute PnL %% for a pick given an exit price."""
        if pick.direction == PickDirection.LONG:
            return (exit_price - pick.entry_price) / pick.entry_price * 100.0
        else:
            return (pick.entry_price - exit_price) / pick.entry_price * 100.0

    def _resolve_expired(
        self,
        pick: PickRecord,
        price: float,
        timestamp: datetime,
        hours_elapsed: float,
    ) -> OutcomeRecord:
        """Internal: create a FLAT outcome record."""
        pnl_pct = self._compute_pnl(pick, price)
        record = OutcomeRecord(
            pick_id=pick.pick_id,
            symbol=pick.symbol,
            direction=pick.direction,
            entry_price=pick.entry_price,
            tp_price=pick.tp_price,
            sl_price=pick.sl_price,
            outcome=PickOutcome.FLAT,
            resolution_method=ResolutionMethod.TIME_EXPIRED,
            pnl_pct=round(pnl_pct, 4),
            resolved_at=timestamp,
            hours_to_resolution=round(hours_elapsed, 2),
            resolution_price=price,
            notes=f"Expired after {hours_elapsed:.1f}h without hitting TP/SL (120h window)",
        )
        self._outcomes[pick.pick_id] = record
        pick.resolved = True
        pick.outcome = PickOutcome.FLAT
        pick.resolution_method = ResolutionMethod.TIME_EXPIRED
        return record

    def __repr__(self) -> str:
        unresolved = self.get_unresolved_count()
        return (
            f"<OutcomeResolver "
            f"picks={len(self._store)} "
            f"resolved={len(self._outcomes)} "
            f"unresolved={unresolved} "
            f"expiry={self.default_expiry_hours}h>"
        )
