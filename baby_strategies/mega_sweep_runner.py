"""
Mega sweep: run ~60+ parameterized templates × full per–asset-class symbol universes.

- Caches OHLCV once per symbol (yfinance daily).
- Same TP/SL simulator as other baby backtests.
- Ranks by composite strength score (PF, win rate, return, drawdown, trade count).

Output: baby_strategies/mega_sweep_results.json

Run from baby_strategies/:

    python mega_sweep_runner.py
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit("pip install yfinance") from exc

from mega_universe_symbols import COMMODITY_ETF, CRYPTO_USD, EQUITY_UNIVERSE, FOREX_MAJOR
from sweep_parameterized_strategies import build_all_sweep_strategies, coerce_ohlcv


@dataclass
class SimMetrics:
    trades: int
    win_rate: float
    profit_factor: float
    total_return_pct: float
    max_drawdown_pct: float


def _simulate(df: pd.DataFrame, signals: list[dict]) -> SimMetrics:
    if not signals:
        return SimMetrics(0, 0.0, 0.0, 0.0, 0.0)

    close = df["close"].astype(float).to_numpy()
    high = df["high"].astype(float).to_numpy()
    low = df["low"].astype(float).to_numpy()

    rets: list[float] = []
    equity = [1.0]
    next_allowed = 0

    for sig in sorted(signals, key=lambda x: int(x.get("bar_index", 0))):
        i = int(sig.get("bar_index", 0))
        if i >= len(df) - 2 or i < next_allowed:
            continue

        side = str(sig.get("side", "LONG")).upper()
        entry = float(sig["entry_price"])
        tp = float(sig["take_profit"])
        sl = float(sig["stop_loss"])
        max_hold = int(sig.get("max_hold_days", 10))

        exit_px = close[min(i + max_hold, len(df) - 1)]
        exit_idx = min(i + max_hold, len(df) - 1)

        for j in range(i + 1, min(i + max_hold + 1, len(df))):
            if side == "LONG":
                if high[j] >= tp:
                    exit_px = tp
                    exit_idx = j
                    break
                if low[j] <= sl:
                    exit_px = sl
                    exit_idx = j
                    break
            else:
                if low[j] <= tp:
                    exit_px = tp
                    exit_idx = j
                    break
                if high[j] >= sl:
                    exit_px = sl
                    exit_idx = j
                    break

        if side == "LONG":
            ret = (exit_px - entry) / max(1e-9, entry)
        else:
            ret = (entry - exit_px) / max(1e-9, entry)

        rets.append(float(ret))
        equity.append(equity[-1] * (1.0 + ret))
        next_allowed = exit_idx + 1

    if not rets:
        return SimMetrics(0, 0.0, 0.0, 0.0, 0.0)

    wins = [r for r in rets if r > 0]
    losses = [r for r in rets if r <= 0]
    wr = 100.0 * len(wins) / len(rets)
    gw, gl = sum(wins), abs(sum(losses))
    pf = gw / gl if gl > 0 else 999.0
    total_ret = (equity[-1] - 1.0) * 100.0
    eq = np.array(equity)
    rm = np.maximum.accumulate(eq)
    dd = abs(float(np.min((eq - rm) / np.maximum(rm, 1e-9)) * 100.0))

    return SimMetrics(
        trades=len(rets),
        win_rate=round(wr, 2),
        profit_factor=round(float(min(pf, 99.0)), 2),
        total_return_pct=round(float(total_ret), 2),
        max_drawdown_pct=round(dd, 2),
    )


def _strength_score(m: SimMetrics) -> float:
    """Higher = better; penalize few trades and deep drawdowns."""
    if m.trades < 8:
        return -1e9
    wr = max(m.win_rate / 100.0, 0.01)
    pf = float(np.clip(m.profit_factor, 0.01, 20.0))
    tr = max(m.total_return_pct / 100.0, -0.99)
    dd = max(m.max_drawdown_pct / 100.0, 0.01)
    # Composite: PF × win × log(trades) × return uplift × inverse DD stress
    return float(pf * wr * np.log1p(m.trades) * (1.0 + tr) / dd)


def _download(symbol: str, years: str = "10y") -> pd.DataFrame:
    df = yf.download(symbol, period=years, interval="1d", auto_adjust=False, progress=False)
    if df is None or len(df) < 280:
        return pd.DataFrame()
    return coerce_ohlcv(df)


def run() -> dict[str, Any]:
    strategies = build_all_sweep_strategies()
    universes: dict[str, list[str]] = {
        "CRYPTO": CRYPTO_USD,
        "FOREX": FOREX_MAJOR,
        "EQUITY": EQUITY_UNIVERSE,
        "COMMODITY": COMMODITY_ETF,
    }

    cache: dict[str, pd.DataFrame] = {}
    for syms in universes.values():
        for sym in syms:
            if sym not in cache:
                cache[sym] = _download(sym)

    rows: list[dict[str, Any]] = []
    n_total = 0
    for asset_class, symbols in universes.items():
        for symbol in symbols:
            df = cache.get(symbol)
            if df is None or df.empty:
                continue
            for strat in strategies:
                n_total += 1
                try:
                    sigs = strat.generate_signals(df, symbol)
                    m = _simulate(df, sigs)
                except Exception:
                    continue
                if m.trades == 0:
                    continue
                sc = _strength_score(m)
                rows.append(
                    {
                        "asset_class": asset_class,
                        "symbol": symbol,
                        "strategy_id": strat.NAME,
                        "trades": m.trades,
                        "win_rate": m.win_rate,
                        "profit_factor": m.profit_factor,
                        "total_return_pct": m.total_return_pct,
                        "max_drawdown_pct": m.max_drawdown_pct,
                        "strength_score": round(sc, 4),
                    }
                )

    rows.sort(key=lambda x: x["strength_score"], reverse=True)
    top = rows[:80]
    robust = [r for r in rows if r["trades"] >= 20]
    top_robust = robust[:50]

    # Best per (asset_class, symbol)
    best_by_class_symbol: dict[str, dict[str, Any]] = {}
    for r in rows:
        key = f"{r['asset_class']}::{r['symbol']}"
        if key not in best_by_class_symbol:
            best_by_class_symbol[key] = r

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "n_strategy_templates": len(strategies),
        "n_total_runs_attempted": n_total,
        "n_nonempty_results": len(rows),
        "methodology": {
            "score": "PF × win_rate × log1p(trades) × (1+total_return) / max_drawdown; min 8 trades",
            "data": "Yahoo daily, 10y, non-adjusted OHLCV (matches other baby backtests)",
        },
        "top_80_by_strength_score": top,
        "top_50_robust_min_20_trades": top_robust,
        "best_strategy_per_asset_class_symbol": list(best_by_class_symbol.values()),
    }

    out = Path(__file__).resolve().parent / "mega_sweep_results.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {len(rows)} results; top strength {top[0]['strength_score'] if top else 'n/a'}")
    if top_robust:
        print(f"Top robust (>=20 trades): {top_robust[0]['strategy_id']} {top_robust[0]['symbol']} score={top_robust[0]['strength_score']}")
    print(f"Written: {out}")
    return payload


if __name__ == "__main__":
    run()
