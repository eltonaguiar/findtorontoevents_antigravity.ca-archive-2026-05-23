"""
Backtest Q2 Quality Batch (real yfinance data)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit("yfinance is required. Install with: pip install yfinance") from exc

from crypto_adx_pullback_continuation import CryptoAdxPullbackContinuationStrategy
from forex_range_reclaim_reversion import ForexRangeReclaimReversionStrategy
from equity_gap_continuation_volume import EquityGapContinuationVolumeStrategy
from bond_vol_compression_breakout import BondVolCompressionBreakoutStrategy
from commodity_breakout_reclaim_trend import CommodityBreakoutReclaimTrendStrategy


@dataclass
class Metrics:
    trades: int
    win_rate: float
    profit_factor: float
    total_return_pct: float
    avg_trade_pct: float
    max_drawdown_pct: float
    sharpe_proxy: float


def _download(symbol: str, years: int = 10) -> pd.DataFrame:
    df = yf.download(symbol, period=f"{years}y", interval="1d", auto_adjust=False, progress=False)
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(c[0]).lower() for c in df.columns]
    else:
        df.columns = [str(c).lower() for c in df.columns]
    keep = [c for c in ["open", "high", "low", "close", "volume"] if c in df.columns]
    return df[keep].dropna().copy()


def _simulate(df: pd.DataFrame, signals: list[dict]) -> Metrics:
    if not signals:
        return Metrics(0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    bars = {int(s.get("bar_index", -1)): s for s in signals if int(s.get("bar_index", -1)) >= 0}
    eq = 1.0
    curve = [eq]
    rets: list[float] = []
    i = 0
    n = len(df)
    while i < n - 1:
        if i not in bars:
            i += 1
            continue
        s = bars[i]
        side = str(s["side"]).upper()
        entry = float(s["entry_price"])
        tp = float(s["take_profit"])
        sl = float(s["stop_loss"])
        max_hold = int(s.get("max_hold_days", 10))

        exit_ret = 0.0
        exit_idx = min(i + max_hold, n - 1)
        for j in range(i + 1, min(i + max_hold + 1, n)):
            hi = float(df["high"].iloc[j])
            lo = float(df["low"].iloc[j])
            cl = float(df["close"].iloc[j])
            if side == "LONG":
                if lo <= sl:
                    exit_ret = (sl - entry) / entry
                    exit_idx = j
                    break
                if hi >= tp:
                    exit_ret = (tp - entry) / entry
                    exit_idx = j
                    break
                if j == min(i + max_hold, n - 1):
                    exit_ret = (cl - entry) / entry
                    exit_idx = j
            else:
                if hi >= sl:
                    exit_ret = (entry - sl) / entry
                    exit_idx = j
                    break
                if lo <= tp:
                    exit_ret = (entry - tp) / entry
                    exit_idx = j
                    break
                if j == min(i + max_hold, n - 1):
                    exit_ret = (entry - cl) / entry
                    exit_idx = j

        rets.append(exit_ret)
        eq *= 1.0 + exit_ret
        curve.append(eq)
        i = exit_idx + 1

    if not rets:
        return Metrics(0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    arr = np.array(rets, dtype=float)
    wins = arr[arr > 0]
    losses = arr[arr <= 0]
    pf = float(wins.sum() / abs(losses.sum())) if losses.size and abs(losses.sum()) > 1e-12 else 0.0
    peak = curve[0]
    max_dd = 0.0
    for v in curve:
        if v > peak:
            peak = v
        dd = (peak - v) / peak if peak > 0 else 0.0
        max_dd = max(max_dd, dd)
    std = float(arr.std(ddof=1)) if arr.size > 1 else 0.0
    sharpe = float((arr.mean() / std) * np.sqrt(252)) if std > 1e-12 else 0.0

    return Metrics(
        trades=int(arr.size),
        win_rate=float((arr > 0).mean() * 100.0),
        profit_factor=pf,
        total_return_pct=float((eq - 1.0) * 100.0),
        avg_trade_pct=float(arr.mean() * 100.0),
        max_drawdown_pct=float(max_dd * 100.0),
        sharpe_proxy=sharpe,
    )


def run() -> dict:
    universe = {
        "CRYPTO": {
            "strategy": CryptoAdxPullbackContinuationStrategy(),
            "symbols": ["BTC-USD", "ETH-USD", "SOL-USD"],
        },
        "FOREX": {
            "strategy": ForexRangeReclaimReversionStrategy(),
            "symbols": ["EURUSD=X", "GBPUSD=X", "USDJPY=X"],
        },
        "EQUITY": {
            "strategy": EquityGapContinuationVolumeStrategy(),
            "symbols": ["SPY", "QQQ", "NVDA", "MSFT"],
        },
        "BOND": {
            "strategy": BondVolCompressionBreakoutStrategy(),
            "symbols": ["TLT", "IEF", "LQD", "BND"],
        },
        "COMMODITY": {
            "strategy": CommodityBreakoutReclaimTrendStrategy(),
            "symbols": ["GLD", "USO", "DBC", "DBA"],
        },
    }

    out: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "quality_gates": {
            "min_trades": 10,
            "min_profit_factor": 1.2,
            "min_total_return_pct": 0.0,
            "min_sharpe_proxy": 1.0,
            "max_drawdown_pct": 20.0,
        },
        "top_notch_gates": {
            "min_trades": 20,
            "min_profit_factor": 1.3,
            "min_total_return_pct": 5.0,
            "min_sharpe_proxy": 1.5,
            "max_drawdown_pct": 20.0,
        },
        "results": {},
    }

    for cls, cfg in universe.items():
        strat = cfg["strategy"]
        rows = []
        for sym in cfg["symbols"]:
            df = _download(sym)
            if df.empty:
                continue
            sigs = strat.generate_signals(df, symbol=sym)
            m = _simulate(df, sigs)
            row = {"symbol": sym, "strategy": strat.NAME, **asdict(m)}
            row["passes_quality"] = (
                row["trades"] >= out["quality_gates"]["min_trades"]
                and row["profit_factor"] >= out["quality_gates"]["min_profit_factor"]
                and row["total_return_pct"] >= out["quality_gates"]["min_total_return_pct"]
                and row["sharpe_proxy"] >= out["quality_gates"]["min_sharpe_proxy"]
                and row["max_drawdown_pct"] <= out["quality_gates"]["max_drawdown_pct"]
            )
            row["passes_top_notch"] = (
                row["trades"] >= out["top_notch_gates"]["min_trades"]
                and row["profit_factor"] >= out["top_notch_gates"]["min_profit_factor"]
                and row["total_return_pct"] >= out["top_notch_gates"]["min_total_return_pct"]
                and row["sharpe_proxy"] >= out["top_notch_gates"]["min_sharpe_proxy"]
                and row["max_drawdown_pct"] <= out["top_notch_gates"]["max_drawdown_pct"]
            )
            rows.append(row)

        out["results"][cls] = {
            "strategy": strat.NAME,
            "symbols": rows,
            "passed_symbols": [r["symbol"] for r in rows if r["passes_quality"]],
            "top_notch_symbols": [r["symbol"] for r in rows if r["passes_top_notch"]],
        }

    return out


if __name__ == "__main__":
    results = run()
    output = Path(__file__).with_name("q2_quality_batch_backtest_results.json")
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved: {output}")
    for cls, payload in results["results"].items():
        print(f"{cls}: {len(payload['passed_symbols'])} passed -> {payload['passed_symbols']}")
