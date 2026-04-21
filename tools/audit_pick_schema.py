"""
Audit pick schema health for HC dashboard.

Usage:
    python tools/audit_pick_schema.py [--data PATH] [--out PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
DEFAULT_DATA = REPO / "audit_dashboard" / "data" / "dashboard_data.json"

REQUIRED_CLOSED_FIELDS = [
    "symbol", "asset_class", "score", "trust_score",
    "strat_fwd_wr", "strat_fwd_trades", "pnl_pct", "direction", "confidence",
]
REQUIRED_ACTIVE_FIELDS = [
    "symbol", "asset_class", "score", "trust_score",
    "strat_fwd_wr", "strat_fwd_trades", "direction", "confidence",
]


def _count_nulls(picks: list[dict], fields: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for field in fields:
        cnt = sum(1 for p in picks if p.get(field) is None or p.get(field) == "" or p.get(field) == "null")
        out[field] = cnt
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    data = json.loads(args.data.read_text(encoding="utf-8"))
    picks = data.get("picks", {})
    closed = picks.get("recent_closed", picks.get("closed_picks", []))
    active = picks.get("active", [])

    report = {
        "source": str(args.data),
        "closed_count": len(closed),
        "active_count": len(active),
        "closed_nulls": _count_nulls(closed, REQUIRED_CLOSED_FIELDS),
        "active_nulls": _count_nulls(active, REQUIRED_ACTIVE_FIELDS),
    }

    sys.path.insert(0, str(REPO))
    from tools.dashboard_hc_rules import passes_high_conviction_pick
    hc_active = [p for p in active if passes_high_conviction_pick(p)]
    report["active_hc_pass_rate"] = round(len(hc_active) / len(active), 4) if active else 0
    report["active_hc_pass_count"] = len(hc_active)

    print(json.dumps(report, indent=2))
    if args.out:
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
