#!/usr/bin/env python3
"""
Generate Baby Strat Dashboard Data
=================================

Builds a fresh `baby_strats_dashboard.json` from:
1) Current strategy files under `incubator/agents/**`
2) Per-strategy metadata (`.meta.json`) when present
3) Latest real-data sweep results (`incubator/backtest_results/real_data_sweep_*.json`)

Outputs:
- `incubator/config/baby_strats_dashboard.json`
- `battleground/data/baby_strats_dashboard.json`
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


ROOT = Path(__file__).resolve().parents[2]
AGENTS_ROOT = ROOT / "incubator" / "agents"
SWEEP_ROOT = ROOT / "incubator" / "backtest_results"
OUTPUT_MAIN = ROOT / "incubator" / "config" / "baby_strats_dashboard.json"
OUTPUT_PUBLIC = ROOT / "battleground" / "data" / "baby_strats_dashboard.json"


def _safe_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    try:
        return float(v)
    except Exception:
        return None


def _norm_pct(v: Any) -> Optional[float]:
    x = _safe_float(v)
    if x is None:
        return None
    if abs(x) <= 1.5:
        return round(x * 100.0, 2)
    return round(x, 2)


def _latest_sweep_file() -> Optional[Path]:
    files = sorted(SWEEP_ROOT.glob("real_data_sweep_*.json"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def _load_latest_sweep() -> Dict[Tuple[str, str], Dict[str, Any]]:
    f = _latest_sweep_file()
    if not f:
        return {}

    data = json.loads(f.read_text(encoding="utf-8"))
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for r in data.get("results", []):
        key = (str(r.get("agent_id", "")).strip(), str(r.get("strategy_name", "")).strip())
        if not all(key):
            continue
        out[key] = r
    return out


def _map_status(meta_status: str, sweep_status: Optional[str], total_trades: int) -> str:
    meta_status = (meta_status or "").strip().lower()
    sweep_status = (sweep_status or "").strip().lower() if sweep_status else None

    # Preserve forward stage if already advanced.
    if meta_status in {"paper_trading", "graduated", "live"}:
        return meta_status

    if sweep_status == "passed":
        return "backtest_passed"
    if sweep_status == "failed_insufficient_trades":
        return "insufficient_data"
    if sweep_status == "failed":
        return "backtest_failed"
    if sweep_status in {"timeout", "error"}:
        return "backtest_error"

    if meta_status in {"backtest_passed"}:
        return "backtest_passed"
    if meta_status in {"backtest_failed", "failed"}:
        return "backtest_failed"
    if meta_status in {"awaiting_backtest", "backtest_pending", "validating", ""}:
        return "validating"

    # Conservative fallback.
    if total_trades and total_trades < 3:
        return "insufficient_data"
    return "validating"


def _read_meta(meta_path: Path) -> Dict[str, Any]:
    if not meta_path.exists():
        return {}
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _build_strategy_entry(
    py_file: Path,
    sweep_map: Dict[Tuple[str, str], Dict[str, Any]],
) -> Dict[str, Any]:
    agent_id = py_file.parent.name
    name = py_file.stem
    meta_path = Path(str(py_file) + ".meta.json")
    meta = _read_meta(meta_path)
    sweep = sweep_map.get((agent_id, name))

    meta_metrics = meta.get("backtest_metrics", {}) if isinstance(meta.get("backtest_metrics"), dict) else {}

    # Prefer latest sweep metrics when available.
    if sweep:
        win_rate = _norm_pct(sweep.get("win_rate"))
        max_dd = _norm_pct(sweep.get("max_drawdown"))
        sharpe = _safe_float(sweep.get("sharpe"))
        trades = int(sweep.get("total_trades") or 0)
        pf = _safe_float(sweep.get("profit_factor"))
        total_return = _norm_pct(sweep.get("total_return"))
        status_raw = sweep.get("status")
        failure_reason = None
        if status_raw == "failed_insufficient_trades":
            failure_reason = f"Insufficient trades: {trades} (need >= 3)."
        elif status_raw == "timeout":
            failure_reason = sweep.get("error_message") or "Backtest timed out."
        elif status_raw == "error":
            failure_reason = sweep.get("error_message") or "Backtest error."
        elif status_raw == "failed":
            failure_reason = "Failed validation metrics (Sharpe / WR / Max DD gate)."
    else:
        win_rate = _norm_pct(meta_metrics.get("win_rate"))
        max_dd = _norm_pct(meta_metrics.get("max_drawdown"))
        sharpe = _safe_float(meta_metrics.get("sharpe"))
        trades = int(meta_metrics.get("total_trades") or 0)
        pf = _safe_float(meta_metrics.get("profit_factor"))
        total_return = _norm_pct(meta_metrics.get("total_return"))
        status_raw = None
        failure_reason = meta.get("failure_reason")

    status = _map_status(str(meta.get("status", "")), status_raw, trades)

    entry: Dict[str, Any] = {
        "name": name,
        "agent_id": agent_id,
        "category": meta.get("strategy_type", "unknown"),
        "status": status,
        "stage": 2 if status == "paper_trading" else 3 if status in {"graduated", "live"} else 0,
        "backtest_metrics": {
            "win_rate": win_rate,
            "sharpe": round(sharpe, 4) if sharpe is not None else None,
            "max_drawdown": max_dd,
            "total_trades": trades,
            "profit_factor": round(pf, 4) if pf is not None else None,
            "total_return": total_return,
            "period_days": 180,
            "data_source": "real_crypto_db",
            "updated_from": "real_data_sweep" if sweep else "meta_json",
        },
        "unique_value": meta.get("unique_value", f"Strategy by {agent_id}"),
    }

    if failure_reason and status in {"backtest_failed", "insufficient_data", "backtest_error"}:
        entry["failure_reason"] = failure_reason

    paper = meta.get("paper_trading")
    if isinstance(paper, dict):
        # Normalize names for dashboard consumption.
        entry["paper_trading"] = {
            "started_at": paper.get("started_at"),
            "end_date": paper.get("end_date"),
            "days_remaining": paper.get("days_remaining"),
            "days_elapsed": paper.get("days_elapsed"),
            "trades_count": paper.get("trades_count") or paper.get("total_trades") or 0,
            "current_pnl": paper.get("current_pnl"),
            "progress_pct": paper.get("progress_pct"),
        }

    if status in {"graduated", "live"}:
        fwd = meta.get("forward_metrics", {}) if isinstance(meta.get("forward_metrics"), dict) else {}
        entry["forward_metrics"] = {
            "win_rate": _norm_pct(fwd.get("win_rate")),
            "sharpe": _safe_float(fwd.get("sharpe")),
            "max_drawdown": _norm_pct(fwd.get("max_drawdown")),
            "total_trades": int(fwd.get("total_trades") or 0),
        }

    return entry


def _discover_strategy_files(sweep_keys: set[Tuple[str, str]]) -> List[Path]:
    out: List[Path] = []
    for p in sorted(AGENTS_ROOT.rglob("*.py")):
        s = str(p).replace("\\", "/")
        if "/__pycache__/" in s:
            continue
        if p.name.startswith("test_"):
            continue
        meta_exists = Path(str(p) + ".meta.json").exists()
        in_sweep = (p.parent.name, p.stem) in sweep_keys
        if not (meta_exists or in_sweep):
            continue
        out.append(p)
    return out


def generate_dashboard() -> Dict[str, Any]:
    sweep_map = _load_latest_sweep()
    files = _discover_strategy_files(set(sweep_map.keys()))
    strategies = [_build_strategy_entry(f, sweep_map) for f in files]

    by_agent: Dict[str, int] = {}
    for s in strategies:
        by_agent[s["agent_id"]] = by_agent.get(s["agent_id"], 0) + 1

    dashboard = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": {
            "strategy_files": len(files),
            "latest_sweep_file": str(_latest_sweep_file().relative_to(ROOT)) if _latest_sweep_file() else None,
        },
        "total_strategies": len(strategies),
        "passed_backtest": sum(1 for s in strategies if s["status"] in {"backtest_passed", "paper_trading", "graduated", "live"}),
        "failed_backtest": sum(1 for s in strategies if s["status"] in {"backtest_failed", "insufficient_data", "backtest_error"}),
        "in_paper_trading": sum(1 for s in strategies if s["status"] == "paper_trading"),
        "graduated": sum(1 for s in strategies if s["status"] in {"graduated", "live"}),
        "strategies": strategies,
        "summary": {
            "total": len(strategies),
            "by_agent": by_agent,
        },
    }
    return dashboard


def write_dashboard(payload: Dict[str, Any]) -> None:
    OUTPUT_MAIN.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2)
    OUTPUT_MAIN.write_text(text, encoding="utf-8")
    OUTPUT_PUBLIC.write_text(text, encoding="utf-8")


def main() -> int:
    payload = generate_dashboard()
    write_dashboard(payload)
    print(f"Wrote {payload['total_strategies']} strategies")
    print(f"Main:   {OUTPUT_MAIN}")
    print(f"Public: {OUTPUT_PUBLIC}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
