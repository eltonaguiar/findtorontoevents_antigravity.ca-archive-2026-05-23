#!/usr/bin/env python3
"""VectorBT signal bridge for fast validation.

Purpose
- Provide a drop-in bridge similar to vectorbt workflows without forcing a hard dependency.
- If vectorbt is installed, run a true vectorbt backtest.
- If not installed, run a deterministic numpy fallback so CI and local checks still work.

Input CSV requirements
- close: close price
- entry: 1/0 long entry signal
- exit: 1/0 long exit signal

Usage
  python tools/vectorbt_signal_bridge.py --input data/signals.csv
  python tools/vectorbt_signal_bridge.py --input data/signals.csv --out tools/data/vectorbt_bridge_report.json
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO / "tools" / "data" / "vectorbt_bridge_report.json"


def _normalize_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.fillna(0).astype(float).astype(int).astype(bool)


def _simple_fallback_backtest(close: np.ndarray, entries: np.ndarray, exits: np.ndarray) -> Dict[str, Any]:
    in_pos = False
    entry_px = 0.0
    trade_returns = []

    for i in range(len(close)):
        if not in_pos and entries[i]:
            in_pos = True
            entry_px = float(close[i])
            continue

        if in_pos and exits[i]:
            exit_px = float(close[i])
            if entry_px > 0:
                trade_returns.append((exit_px - entry_px) / entry_px)
            in_pos = False
            entry_px = 0.0

    # Close any open position at final bar for deterministic accounting.
    if in_pos and entry_px > 0:
        trade_returns.append((float(close[-1]) - entry_px) / entry_px)

    arr = np.array(trade_returns, dtype=np.float64)
    total_return = float(np.prod(1.0 + arr) - 1.0) if len(arr) else 0.0
    win_rate = float((arr > 0).mean()) if len(arr) else 0.0
    avg_trade = float(arr.mean()) if len(arr) else 0.0

    return {
        "engine": "numpy_fallback",
        "trades": int(len(arr)),
        "total_return": total_return,
        "win_rate": win_rate,
        "avg_trade_return": avg_trade,
    }


def run_bridge(df: pd.DataFrame) -> Dict[str, Any]:
    req = {"close", "entry", "exit"}
    missing = sorted(req - set(df.columns))
    if missing:
        raise ValueError("Missing required columns: %s" % ", ".join(missing))

    close = pd.to_numeric(df["close"], errors="coerce").astype(float)
    if close.isna().any():
        raise ValueError("Column 'close' contains non-numeric values")

    entries = _normalize_bool(df["entry"])
    exits = _normalize_bool(df["exit"])

    # Try true vectorbt first.
    try:
        import vectorbt as vbt  # type: ignore

        pf = vbt.Portfolio.from_signals(
            close=close,
            entries=entries,
            exits=exits,
            init_cash=10_000.0,
            fees=0.001,
            slippage=0.0005,
            direction="longonly",
        )

        # Keep metrics basic and JSON-safe.
        stats = {
            "engine": "vectorbt",
            "trades": int(pf.trades.count()),
            "total_return": float(pf.total_return()),
            "win_rate": float(pf.trades.win_rate()) if int(pf.trades.count()) else 0.0,
            "sharpe_ratio": float(pf.sharpe_ratio()),
            "max_drawdown": float(pf.max_drawdown()),
        }
        return stats

    except Exception:
        # Fallback preserves functionality on machines without vectorbt.
        return _simple_fallback_backtest(
            close.to_numpy(dtype=np.float64),
            entries.to_numpy(dtype=bool),
            exits.to_numpy(dtype=bool),
        )


def main() -> int:
    ap = argparse.ArgumentParser(description="VectorBT signal bridge")
    ap.add_argument("--input", required=True, type=str, help="CSV with close,entry,exit columns")
    ap.add_argument("--out", type=str, default=str(DEFAULT_OUT))
    args = ap.parse_args()

    in_path = Path(args.input)
    if not in_path.is_file():
        raise SystemExit("Input file not found: %s" % in_path)

    df = pd.read_csv(in_path)
    metrics = run_bridge(df)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input": str(in_path).replace("\\", "/"),
        "rows": int(len(df)),
        "metrics": metrics,
        "note": "Use this bridge for fast external-stack parity checks before expensive full backtests.",
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("wrote %s" % out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
