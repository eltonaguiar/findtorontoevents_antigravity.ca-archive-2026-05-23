#!/usr/bin/env python3
"""
Hourly validator for Claude Gainer short-term predictor health.

Data source:
- audit_dashboard/data/dashboard_data.json

Targets:
- source_system in {"claude_gainer_st", "claude_gainer"}
- strategy == "claude_gainer_1h"

Exit code:
- 0 when health checks pass
- 1 when any critical check fails (unless --no-fail is used)
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_JSON = ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_JSON = ROOT / "alpha_engine" / "data" / "claude_gainer_short_term_validation.json"

TRACKED_SOURCES = {"claude_gainer_st", "claude_gainer"}
TRACKED_STRATEGY = "claude_gainer_1h"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_time(value: Any) -> Optional[datetime]:
    if not value:
        return None
    s = str(value).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _to_float(value: Any) -> Optional[float]:
    try:
        f = float(value)
        if f != f:
            return None
        return f
    except Exception:
        return None


def _extract_pnl_pct(pick: Dict[str, Any]) -> Optional[float]:
    for k in ("pnl_pct", "realized_pnl_pct", "pnl"):
        if k in pick:
            f = _to_float(pick.get(k))
            if f is None:
                continue
            # Normalize decimal to percent if needed.
            if 0 < abs(f) < 1:
                return f * 100.0
            return f
    return None


def _collect_picks(node: Any, active: List[Dict[str, Any]], closed: List[Dict[str, Any]]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("active", "active_picks") and isinstance(v, list):
                active.extend(x for x in v if isinstance(x, dict))
            elif k in ("closed", "closed_picks", "recent_closed", "resolved_closed") and isinstance(v, list):
                closed.extend(x for x in v if isinstance(x, dict))
            else:
                _collect_picks(v, active, closed)
    elif isinstance(node, list):
        for item in node:
            _collect_picks(item, active, closed)


def _is_target_pick(pick: Dict[str, Any]) -> bool:
    source = str(pick.get("source_system") or pick.get("source") or "").strip().lower()
    strategy = str(pick.get("strategy") or "").strip().lower()
    return source in TRACKED_SOURCES or strategy == TRACKED_STRATEGY


def _compute_metrics(picks: List[Dict[str, Any]]) -> Dict[str, Any]:
    pnl_values: List[float] = []
    wins = 0
    losses = 0
    unattributed = 0

    for p in picks:
        pnl = _extract_pnl_pct(p)
        if pnl is None:
            unattributed += 1
            continue
        pnl_values.append(pnl)
        if pnl > 0:
            wins += 1
        elif pnl < 0:
            losses += 1

    gross_profit = sum(x for x in pnl_values if x > 0)
    gross_loss = -sum(x for x in pnl_values if x < 0)
    profit_factor = (gross_profit / gross_loss) if gross_loss > 1e-9 else (99.0 if gross_profit > 0 else 0.0)
    resolved = wins + losses
    win_rate = (wins / resolved) if resolved > 0 else 0.0

    return {
        "total": len(picks),
        "resolved": resolved,
        "wins": wins,
        "losses": losses,
        "unattributed": unattributed,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "total_pnl_pct": sum(pnl_values) if pnl_values else 0.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Claude Gainer short-term predictor health.")
    parser.add_argument("--no-fail", action="store_true", help="Always exit 0 (for local diagnostics).")
    args = parser.parse_args()

    if not DASHBOARD_JSON.exists():
        print(f"ERROR: missing dashboard data file: {DASHBOARD_JSON}")
        return 1

    data = json.loads(DASHBOARD_JSON.read_text(encoding="utf-8"))
    active: List[Dict[str, Any]] = []
    closed: List[Dict[str, Any]] = []
    _collect_picks(data, active, closed)

    target_active = [p for p in active if _is_target_pick(p)]
    target_closed = [p for p in closed if _is_target_pick(p)]
    one_h_closed = [p for p in closed if str(p.get("strategy") or "").strip().lower() == TRACKED_STRATEGY]

    now = _now()
    lookback_24h = now - timedelta(hours=24)
    recent_closed = []
    for p in target_closed:
        dt = _parse_time(p.get("closed_at") or p.get("resolved_at") or p.get("timestamp"))
        if dt and dt >= lookback_24h:
            recent_closed.append(p)

    metrics_all = _compute_metrics(target_closed)
    metrics_1h = _compute_metrics(one_h_closed)
    metrics_recent = _compute_metrics(recent_closed)

    min_resolved = 25
    min_wr = 0.45
    min_pf = 1.0
    min_recent_closed = 1
    max_unattributed_ratio = 0.30

    unattributed_ratio = (
        metrics_all["unattributed"] / metrics_all["total"] if metrics_all["total"] > 0 else 1.0
    )

    checks = {
        "has_min_resolved_trades": metrics_all["resolved"] >= min_resolved,
        "win_rate_floor": metrics_all["win_rate"] >= min_wr,
        "profit_factor_floor": metrics_all["profit_factor"] >= min_pf,
        "recent_activity_24h": metrics_recent["total"] >= min_recent_closed,
        "attribution_quality": unattributed_ratio <= max_unattributed_ratio,
    }
    healthy = all(checks.values())

    payload = {
        "generated_at": now.isoformat(),
        "target": {
            "sources": sorted(TRACKED_SOURCES),
            "strategy": TRACKED_STRATEGY,
        },
        "thresholds": {
            "min_resolved_trades": min_resolved,
            "min_win_rate": min_wr,
            "min_profit_factor": min_pf,
            "min_recent_closed_24h": min_recent_closed,
            "max_unattributed_ratio": max_unattributed_ratio,
        },
        "summary": {
            "healthy": healthy,
            "checks": checks,
        },
        "metrics": {
            "all_claude_gainer_short_term": metrics_all,
            "claude_gainer_1h_only": metrics_1h,
            "recent_24h": metrics_recent,
            "active_count": len(target_active),
            "closed_count": len(target_closed),
            "unattributed_ratio": unattributed_ratio,
        },
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("Claude Gainer short-term validation report written:")
    print(f"- {OUT_JSON}")
    print(
        f"- healthy={healthy} resolved={metrics_all['resolved']} "
        f"wr={metrics_all['win_rate']:.2%} pf={metrics_all['profit_factor']:.2f} "
        f"recent24h={metrics_recent['total']} unattributed_ratio={unattributed_ratio:.2%}"
    )

    if healthy or args.no_fail:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
