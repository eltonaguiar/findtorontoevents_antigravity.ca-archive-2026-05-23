"""
Decay Tracker — Rolling-90d vs Rolling-365d Sharpe per Source-System
=====================================================================

Implements Theme F's live-decay signal: when a source-system's
short-window Sharpe drops below ~50% of its long-window Sharpe, the
edge is decaying and the source should be auto-demoted in the
allocator. This is the canonical Two Sigma "model rotation" signal.

Design notes
------------
* Stateless: callers pass a list of dicts ``{ts: ISO-8601, pnl: float,
  source_system: str}`` (the same shape as ``closed_picks.json`` rows)
  and receive back a per-source-system decay block ready for
  ``dashboard_payload.json``.
* No file I/O — the dashboard generator owns persistence.
* Robust to thin sources: any source with fewer than
  ``min_long_window_trades`` is reported as ``status="insufficient"``
  rather than crashing.

Wiring plan
-----------
Opt-in sidecar today. Target production caller is
``audit_trail/dashboard_generator.py`` (Week 2 of the plan), which
will call :func:`compute_decay_blocks` once per render and emit a
``decay`` block per source-system into the payload. The audit page
template renders that as a coloured tile (green/amber/red) so a
visitor sees in one glance whether the source's edge is fading.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Sequence

from .statistical_rigor import sharpe


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------
def _parse_ts(ts) -> datetime | None:
    """Best-effort parse of the closed_picks.json timestamp formats."""
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    if not isinstance(ts, str) or not ts:
        return None
    s = ts.strip()
    # Accept Z suffix
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        try:
            # Common alt format
            dt = datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def compute_decay_blocks(
    closed_picks: Iterable[dict],
    *,
    short_days: int = 90,
    long_days: int = 365,
    min_short_window_trades: int = 10,
    min_long_window_trades: int = 30,
    decay_threshold: float = 0.5,
    now: datetime | None = None,
    pnl_field: str = "pnl_pct",
    ts_field: str = "closed_at",
    source_field: str = "source_system",
) -> dict:
    """Per-source-system decay block.

    Args:
        closed_picks: iterable of closed-pick dicts.
        short_days: short window length (default 90 days).
        long_days: long window length (default 365 days).
        min_short_window_trades: minimum trades for a valid short Sharpe.
        min_long_window_trades: minimum trades for a valid long Sharpe.
        decay_threshold: ratio below which we flag decay (default 0.5
            per the plan: "auto-demote when the ratio drops below 0.5").
        now: reference time (defaults to UTC now); injectable for tests.
        pnl_field/ts_field/source_field: schema overrides for callers
            with non-canonical column names.

    Returns:
        ``{source_system: {sharpe_short, sharpe_long, ratio, status,
        n_short, n_long}}``. ``status`` is one of:

            * ``"healthy"``   — ratio >= decay_threshold
            * ``"decaying"``  — ratio < decay_threshold
            * ``"insufficient"`` — not enough trades in either window
    """
    ref = now or datetime.now(timezone.utc)
    short_cut = ref - timedelta(days=short_days)
    long_cut = ref - timedelta(days=long_days)

    # Bucket per source-system
    short_pnl: dict[str, list[float]] = {}
    long_pnl: dict[str, list[float]] = {}
    for p in closed_picks:
        src = p.get(source_field) or "unknown"
        ts = _parse_ts(p.get(ts_field) or p.get("resolved_at") or p.get("timestamp"))
        if ts is None:
            continue
        pnl = p.get(pnl_field)
        if pnl is None:
            continue
        try:
            pnl_f = float(pnl)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(pnl_f):
            continue
        if ts >= long_cut:
            long_pnl.setdefault(src, []).append(pnl_f)
        if ts >= short_cut:
            short_pnl.setdefault(src, []).append(pnl_f)

    out: dict[str, dict] = {}
    sources = set(long_pnl) | set(short_pnl)
    for src in sources:
        short_returns = short_pnl.get(src, [])
        long_returns = long_pnl.get(src, [])
        n_short = len(short_returns)
        n_long = len(long_returns)
        if n_short < min_short_window_trades or n_long < min_long_window_trades:
            out[src] = {
                "sharpe_short": None,
                "sharpe_long": None,
                "ratio": None,
                "status": "insufficient",
                "n_short": n_short,
                "n_long": n_long,
            }
            continue
        sh_short = sharpe(short_returns, periods_per_year=252.0)
        sh_long = sharpe(long_returns, periods_per_year=252.0)
        if sh_long == 0:
            ratio = None
            status = "insufficient"
        else:
            ratio = sh_short / sh_long
            status = "healthy" if ratio >= decay_threshold else "decaying"
        out[src] = {
            "sharpe_short": sh_short,
            "sharpe_long": sh_long,
            "ratio": ratio,
            "status": status,
            "n_short": n_short,
            "n_long": n_long,
        }
    return out


__all__ = ["compute_decay_blocks"]
