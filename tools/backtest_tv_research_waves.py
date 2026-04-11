"""Backtest TV-research Wave 1-4 strategies against cached OHLCV data.

Loads each strategy from alpha_engine/tradingview_strategies*.py, generates
signals on cached 4h bars, then walks forward to TP/SL/timeout to compute:
  trades, wins, win_rate, profit_factor, avg_rr_realized, wilson_lower_95.

Outputs alpha_engine/data/tv_research_waves_backtest.json.

Usage: python tools/backtest_tv_research_waves.py
"""
from __future__ import annotations
import json
import math
import os
import sys
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "alpha_engine"))

CACHE_DIR = os.path.join(ROOT, "genome", "data", "ohlcv_cache")
OUTPUT = os.path.join(ROOT, "alpha_engine", "data", "tv_research_waves_backtest.json")
WALK_FORWARD_BARS = 30
MIN_RR = 1.0


def load_cached_ohlcv() -> dict[str, pd.DataFrame]:
    """Load all *_4h_750.npz files and convert to capital-cased OHLCV DataFrames."""
    out: dict[str, pd.DataFrame] = {}
    if not os.path.isdir(CACHE_DIR):
        print(f"[ERR] cache dir not found: {CACHE_DIR}")
        return out
    for fn in sorted(os.listdir(CACHE_DIR)):
        if not fn.endswith(".npz"):
            continue
        # Cache files use BTCUSDT, but TV strategies expect Yahoo-style BTC-USD.
        raw_sym = fn.split("_")[0]
        if raw_sym.endswith("USDT"):
            symbol = raw_sym[:-4] + "-USD"
        elif raw_sym.endswith("USD"):
            symbol = raw_sym[:-3] + "-USD"
        else:
            symbol = raw_sym
        d = np.load(os.path.join(CACHE_DIR, fn), allow_pickle=True)
        try:
            df = pd.DataFrame({
                "Open": d["open"], "High": d["high"], "Low": d["low"],
                "Close": d["close"], "Volume": d["volume"],
            })
            df.index = pd.to_datetime(d["timestamp"], unit="s", errors="coerce")
            out[symbol] = df
        except Exception as e:
            print(f"[WARN] {fn}: {e}")
    print(f"[load] {len(out)} symbols loaded")
    return out


def walk_forward(df: pd.DataFrame, entry_idx: int, direction: str,
                 entry: float, tp: float, sl: float) -> tuple[str, float]:
    """Walk forward up to WALK_FORWARD_BARS to determine outcome.

    Returns (outcome, realized_pnl_pct) where outcome in {tp, sl, time}.
    """
    end = min(entry_idx + 1 + WALK_FORWARD_BARS, len(df))
    for i in range(entry_idx + 1, end):
        hi = df["High"].iloc[i]
        lo = df["Low"].iloc[i]
        if direction == "LONG":
            if lo <= sl:
                return "sl", (sl - entry) / entry * 100
            if hi >= tp:
                return "tp", (tp - entry) / entry * 100
        else:
            if hi >= sl:
                return "sl", (entry - sl) / entry * 100
            if lo <= tp:
                return "tp", (entry - tp) / entry * 100
    final = df["Close"].iloc[end - 1]
    pnl = (final - entry) / entry * 100 if direction == "LONG" else (entry - final) / entry * 100
    return "time", pnl


def wilson_lower_95(wins: int, n: int) -> float:
    if n == 0:
        return 0.0
    z = 1.96
    p = wins / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    spread = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return max(0.0, (centre - spread) / denom)


def evaluate_strategy(name: str, fn, full_data: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Run strategy on rolling history snapshots, walk-forward each signal."""
    signals_seen: list[dict] = []
    wins = 0
    losses = 0
    pnls: list[float] = []
    rr_realized: list[float] = []
    by_outcome = {"tp": 0, "sl": 0, "time": 0}

    # Strategy can only see history up to bar i; emit signal then walk forward
    # We sample every 8 bars (≈32h on 4h chart) to keep runtime bounded
    SAMPLE_STEP = 8
    MIN_HISTORY = 200

    for symbol, df in full_data.items():
        if len(df) < MIN_HISTORY + WALK_FORWARD_BARS + 5:
            continue
        for i in range(MIN_HISTORY, len(df) - WALK_FORWARD_BARS - 1, SAMPLE_STEP):
            hist = {symbol: df.iloc[: i + 1]}
            try:
                sigs = fn(hist) or []
            except Exception:
                continue
            for sig in sigs:
                if sig.get("symbol") != symbol:
                    continue
                raw_dir = (sig.get("direction") or sig.get("signal_type") or "").upper()
                if raw_dir in ("BUY", "LONG"):
                    direction = "LONG"
                elif raw_dir in ("SELL", "SHORT"):
                    direction = "SHORT"
                else:
                    continue
                entry = float(sig.get("entry_price") or sig.get("entry") or df["Close"].iloc[i])
                tp = float(sig.get("take_profit") or sig.get("tp") or 0)
                sl = float(sig.get("stop_loss") or sig.get("sl") or 0)
                if tp <= 0 or sl <= 0 or entry <= 0:
                    continue
                # Sanity: TP/SL must be on the right side
                if direction == "LONG" and not (sl < entry < tp):
                    continue
                if direction == "SHORT" and not (tp < entry < sl):
                    continue
                rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 1e-9 else 0
                if rr < MIN_RR:
                    continue
                outcome, pnl = walk_forward(df, i, direction, entry, tp, sl)
                signals_seen.append({"symbol": symbol, "outcome": outcome, "pnl": pnl})
                by_outcome[outcome] += 1
                pnls.append(pnl)
                if outcome == "tp" or (outcome == "time" and pnl > 0):
                    wins += 1
                    rr_realized.append(rr)
                else:
                    losses += 1

    n = wins + losses
    wr = wins / n if n else 0.0
    gross_win = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    pf = gross_win / gross_loss if gross_loss > 1e-9 else float("inf") if gross_win > 0 else 0.0
    avg_pnl = sum(pnls) / len(pnls) if pnls else 0.0
    return {
        "strategy": name,
        "trades": n,
        "wins": wins,
        "losses": losses,
        "wr_pct": round(wr * 100, 2),
        "wilson_lower_95_pct": round(wilson_lower_95(wins, n) * 100, 2),
        "profit_factor": round(pf, 2) if pf != float("inf") else 99.0,
        "avg_pnl_pct": round(avg_pnl, 3),
        "by_outcome": by_outcome,
        "signals_emitted": len(signals_seen),
    }


def load_strategies() -> dict[str, callable]:
    """Import all 4 wave registries and merge."""
    out: dict[str, callable] = {}
    for mod_name in (
        "alpha_engine.tradingview_strategies",
        "alpha_engine.tradingview_strategies_wave2",
        "alpha_engine.tradingview_strategies_wave3",
        "alpha_engine.tradingview_strategies_wave4",
    ):
        try:
            mod = __import__(mod_name, fromlist=["*"])
        except Exception as e:
            print(f"[skip] {mod_name}: {e}")
            continue
        for attr in ("TV_RESEARCH_STRATEGIES", "TV_RESEARCH_STRATEGIES_W2",
                     "TV_RESEARCH_STRATEGIES_W3", "TV_RESEARCH_STRATEGIES_W4"):
            reg = getattr(mod, attr, None)
            if isinstance(reg, dict):
                out.update(reg)
                print(f"[load] {mod_name}.{attr}: +{len(reg)} strategies")
    return out


def main() -> int:
    print("[start] TV research waves backtest")
    data = load_cached_ohlcv()
    if not data:
        print("[ERR] no cached OHLCV data")
        return 1
    strategies = load_strategies()
    if not strategies:
        print("[ERR] no strategies loaded")
        return 1
    print(f"[plan] {len(strategies)} strategies x {len(data)} symbols")

    results = []
    for name, fn in sorted(strategies.items()):
        print(f"  - evaluating {name} ...", end=" ", flush=True)
        try:
            r = evaluate_strategy(name, fn, data)
            results.append(r)
            print(f"n={r['trades']:4d} wr={r['wr_pct']:5.1f}% wilson={r['wilson_lower_95_pct']:5.1f}% pf={r['profit_factor']:.2f}")
        except Exception as e:
            print(f"FAIL: {e}")
            results.append({"strategy": name, "error": str(e)})

    # Two promotion paths:
    #  WR-based: wilson_lower >= 50, pf >= 1.4, n >= 30 (high-WR strategies)
    #  PF-based: pf >= 1.5, wilson_lower >= 35, n >= 30 (high-RR strategies that win less often but bigger)
    def _wr_path(r):
        return (r.get("wilson_lower_95_pct", 0) >= 50
                and r.get("profit_factor", 0) >= 1.4
                and r.get("trades", 0) >= 30)
    def _pf_path(r):
        return (r.get("profit_factor", 0) >= 1.5
                and r.get("wilson_lower_95_pct", 0) >= 35
                and r.get("trades", 0) >= 30)
    promoted = [r for r in results if _wr_path(r) or _pf_path(r)]

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_strategies": len(strategies),
        "total_symbols": len(data),
        "walk_forward_bars": WALK_FORWARD_BARS,
        "min_rr": MIN_RR,
        "auto_promote_thresholds": {
            "wr_path": "wilson_lower>=50 AND pf>=1.4 AND n>=30",
            "pf_path": "pf>=1.5 AND wilson_lower>=35 AND n>=30",
        },
        "promoted_strategies": [r["strategy"] for r in promoted],
        "results": sorted(results, key=lambda r: r.get("wilson_lower_95_pct", 0), reverse=True),
    }
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n[done] wrote {OUTPUT}")
    print(f"[promoted] {len(promoted)}/{len(strategies)} strategies pass auto-promote thresholds")
    for p in promoted:
        print(f"  [PROMOTE] {p['strategy']:40s} n={p['trades']} wr={p['wr_pct']}% pf={p['profit_factor']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
