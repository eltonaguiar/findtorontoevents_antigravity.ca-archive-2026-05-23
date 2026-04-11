"""
Calendar-anchored walk-forward validator (complement to walkforward_validator.py).

Where walkforward_validator.py uses trade-COUNT windows (train_size=20 trades),
this module uses calendar-time windows (252 / 63 days), per Kimi Swarm
recommendation 2026-04-11. Time-anchored folds prevent strategies with very
different firing frequencies from being compared on incompatible windows and
catch out-of-sample decay that trade-count windows miss.

Output: alpha_engine/data/walkforward_calendar_results.json

Surfaces in dashboard via audit_trail/dashboard_generator.py (analogous to the
existing walkforward_results.json wiring at lines 10518-10527) using the new
field `wf_calendar_decay_flagged` consumed by template.html `_signalInsight`.

Read-only over closed picks. No code in alpha_engine/scanner.py invokes this.
Schedule via .github/workflows/audit-dashboard.yml after dashboard_data.json is
materialized.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "alpha_engine" / "data" / "walkforward_calendar_results.json"

TRAIN_DAYS = 252            # ~1 trading year in-sample
TEST_DAYS = 63              # ~1 quarter out-of-sample
STEP_DAYS = 63              # non-overlapping OOS windows (autocorrelation safe)
MIN_IS_TRADES = 5
MIN_OOS_TRADES = 3
MIN_FOLDS_FOR_FLAG = 3
DECAY_FLAG_THRESHOLD = 0.30  # WR drop > 30% IS->OOS flags strategy


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    s = str(value).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _pnl(trade: dict) -> float | None:
    for k in ("pnl_pct", "pnl_percent", "pnl", "return_pct", "result_pct"):
        v = trade.get(k)
        if v is None:
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def _trade_ts(trade: dict) -> datetime | None:
    for k in ("closed_at", "exit_time", "close_time", "resolved_at", "timestamp", "ts", "time"):
        dt = _parse_ts(trade.get(k))
        if dt:
            return dt
    return None


def load_closed_picks(path: Path = DASHBOARD_DATA) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, list):
        return data
    for key in ("closed_picks", "closed", "picks_closed", "all_closed"):
        if key in data and isinstance(data[key], list):
            return data[key]
    picks = data.get("picks") if isinstance(data, dict) else None
    if isinstance(picks, dict):
        for key in ("closed", "recent_closed", "all_closed"):
            if key in picks and isinstance(picks[key], list):
                return picks[key]
    return []


def _strategy_key(trade: dict) -> str:
    return str(trade.get("strategy") or trade.get("source_system") or trade.get("source") or "_unknown")


def group_by_strategy(picks: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for p in picks:
        ts = _trade_ts(p)
        pnl = _pnl(p)
        if ts is None or pnl is None:
            continue
        out[_strategy_key(p)].append({"ts": ts, "pnl": pnl})
    for k in out:
        out[k].sort(key=lambda r: r["ts"])
    return out


def _wr(trades: list[dict]) -> float:
    if not trades:
        return 0.0
    return sum(1 for t in trades if t["pnl"] > 0) / len(trades)


def _profit_factor(trades: list[dict]) -> float:
    gw = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    gl = abs(sum(t["pnl"] for t in trades if t["pnl"] < 0))
    if gl == 0:
        return 99.9 if gw > 0 else 0.0
    return gw / gl


def _expectancy(trades: list[dict]) -> float:
    if not trades:
        return 0.0
    return sum(t["pnl"] for t in trades) / len(trades)


def _filter_window(trades: list[dict], start: datetime, end: datetime) -> list[dict]:
    return [t for t in trades if start <= t["ts"] < end]


def calendar_walk_forward(trades: list[dict]) -> dict:
    if not trades:
        return {"folds": 0, "folds_detail": []}
    first_ts = trades[0]["ts"]
    last_ts = trades[-1]["ts"]
    train = timedelta(days=TRAIN_DAYS)
    test = timedelta(days=TEST_DAYS)
    step = timedelta(days=STEP_DAYS)

    folds_detail: list[dict] = []
    anchor = first_ts
    while anchor + train + test <= last_ts + timedelta(days=1):
        is_window = _filter_window(trades, anchor, anchor + train)
        oos_window = _filter_window(trades, anchor + train, anchor + train + test)
        if len(is_window) >= MIN_IS_TRADES and len(oos_window) >= MIN_OOS_TRADES:
            is_wr = _wr(is_window)
            oos_wr = _wr(oos_window)
            wr_decay = (is_wr - oos_wr) / is_wr if is_wr > 0 else None
            is_pf = _profit_factor(is_window)
            oos_pf = _profit_factor(oos_window)
            pf_decay = (is_pf - oos_pf) / is_pf if is_pf > 0 else None
            folds_detail.append({
                "anchor_date": anchor.date().isoformat(),
                "is_trades": len(is_window),
                "oos_trades": len(oos_window),
                "is_wr": round(is_wr, 4),
                "oos_wr": round(oos_wr, 4),
                "wr_decay": round(wr_decay, 4) if wr_decay is not None else None,
                "is_pf": round(is_pf, 4),
                "oos_pf": round(oos_pf, 4),
                "pf_decay": round(pf_decay, 4) if pf_decay is not None else None,
                "is_expectancy": round(_expectancy(is_window), 4),
                "oos_expectancy": round(_expectancy(oos_window), 4),
            })
        anchor += step

    if not folds_detail:
        return {"folds": 0, "folds_detail": []}

    valid_decays = [f["wr_decay"] for f in folds_detail if f["wr_decay"] is not None]
    mean_wr_decay = sum(valid_decays) / len(valid_decays) if valid_decays else None
    mean_oos_wr = sum(f["oos_wr"] for f in folds_detail) / len(folds_detail)
    mean_oos_pf = sum(f["oos_pf"] for f in folds_detail) / len(folds_detail)
    mean_oos_expectancy = sum(f["oos_expectancy"] for f in folds_detail) / len(folds_detail)
    flagged = (
        len(folds_detail) >= MIN_FOLDS_FOR_FLAG
        and mean_wr_decay is not None
        and mean_wr_decay > DECAY_FLAG_THRESHOLD
    )
    return {
        "folds": len(folds_detail),
        "mean_oos_wr": round(mean_oos_wr, 4),
        "mean_oos_pf": round(mean_oos_pf, 4),
        "mean_oos_expectancy": round(mean_oos_expectancy, 4),
        "mean_wr_decay": round(mean_wr_decay, 4) if mean_wr_decay is not None else None,
        "oos_decay_flagged": flagged,
        "folds_detail": folds_detail,
    }


def run() -> dict:
    picks = load_closed_picks()
    by_strat = group_by_strategy(picks)
    results = []
    for strat, trades in by_strat.items():
        wf = calendar_walk_forward(trades)
        results.append({
            "strategy": strat,
            "total_trades": len(trades),
            "wf_folds": wf["folds"],
            "mean_oos_wr": wf.get("mean_oos_wr"),
            "mean_oos_pf": wf.get("mean_oos_pf"),
            "mean_oos_expectancy": wf.get("mean_oos_expectancy"),
            "mean_wr_decay": wf.get("mean_wr_decay"),
            "oos_decay_flagged": wf.get("oos_decay_flagged", False),
            "folds_detail": wf.get("folds_detail", []),
        })
    results.sort(key=lambda r: (not r["oos_decay_flagged"], -(r["wf_folds"] or 0)))
    output = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "train_days": TRAIN_DAYS,
        "test_days": TEST_DAYS,
        "step_days": STEP_DAYS,
        "decay_threshold": DECAY_FLAG_THRESHOLD,
        "min_is_trades": MIN_IS_TRADES,
        "min_oos_trades": MIN_OOS_TRADES,
        "min_folds_for_flag": MIN_FOLDS_FOR_FLAG,
        "total_strategies": len(results),
        "flagged_count": sum(1 for r in results if r["oos_decay_flagged"]),
        "strategies": results,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(output, indent=2, default=str), encoding="utf-8")
    return output


if __name__ == "__main__":
    out = run()
    print(f"walkforward_calendar: {out['total_strategies']} strategies, "
          f"{out['flagged_count']} flagged for OOS decay > {DECAY_FLAG_THRESHOLD:.0%}")
