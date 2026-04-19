#!/usr/bin/env python3
"""
Backtest Academic Six — 6 Brand-New Strategies (2 per Asset Class)
===================================================================

Batch D (Apr 2026 Academic Research Set):

CRYPTO:
  1. Amihud Illiquidity Reversal         — Amihud (2002) J. Financial Markets
  2. Garman-Klass Volatility Efficiency   — Garman & Klass (1980) J. Business

EQUITY:
  3. Jegadeesh Short-Term Reversal        — Jegadeesh (1990) J. Finance
  4. OBV Divergence Reversal             — Granville (1963) / Llorente et al (2002) Rev. Fin. Studies

FOREX:
  5. Variance Ratio Mean Reversion        — Lo & MacKinlay (1988) Rev. Fin. Studies
  6. CLV Accumulation Reversal           — Easley & O'Hara (1987) J. Fin. Economics

Data source: yfinance daily OHLCV (real market data, 10-year lookback)
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit("yfinance is required. Install with: pip install yfinance") from exc

from baby_strategies.amihud_illiquidity_reversal import AmihudIlliquidityReversalStrategy
from baby_strategies.garman_klass_volatility_efficiency import GarmanKlassVolatilityEfficiencyStrategy
from baby_strategies.jegadeesh_short_term_reversal import JegadeeshShortTermReversalStrategy
from baby_strategies.obv_divergence_reversal import OBVDivergenceReversalStrategy
from baby_strategies.variance_ratio_mean_reversion import VarianceRatioMeanReversionStrategy
from baby_strategies.clv_accumulation_reversal import CLVAccumulationReversalStrategy


# ─────────────────────────────────────────────────────────────────────
# Data structures
# ─────────────────────────────────────────────────────────────────────

@dataclass
class BacktestMetrics:
    symbol: str
    asset_class: str
    strategy: str
    trades: int
    win_rate: float
    profit_factor: float
    total_return_pct: float
    avg_trade_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float
    avg_days_held: float
    max_consec_loss: int
    binomial_p: float
    significant: bool


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────

def _binomial_p(wins: int, n: int, p_null: float = 0.5) -> float:
    """Exact binomial p-value: probability of >= wins successes under H0."""
    if n == 0:
        return 1.0
    p_val = 0.0
    for k in range(wins, n + 1):
        p_val += math.comb(n, k) * (p_null ** k) * ((1 - p_null) ** (n - k))
    return p_val


def _calc_sharpe(rets: list[float], annualize: float = 252.0) -> float:
    if len(rets) < 2:
        return 0.0
    arr = np.array(rets)
    mean = np.mean(arr)
    std = np.std(arr, ddof=1)
    if std == 0:
        return 0.0
    return float((mean / std) * np.sqrt(annualize))


def _to_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    out = out[[c for c in ["open", "high", "low", "close", "volume"] if c in out.columns]]
    return out.dropna()


def _download(symbol: str, years: str = "10y") -> pd.DataFrame:
    df = yf.download(symbol, period=years, interval="1d", auto_adjust=False, progress=False)
    if df is None or len(df) < 300:
        return pd.DataFrame()
    return _to_ohlcv(df)


# ─────────────────────────────────────────────────────────────────────
# Trade simulator — walks forward bar-by-bar checking TP/SL/max_hold
# ─────────────────────────────────────────────────────────────────────

def _simulate(df: pd.DataFrame, signals: list[dict]) -> BacktestMetrics:
    if not signals:
        return BacktestMetrics("", "", "", 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0, 1.0, False)

    close = df["close"].astype(float).to_numpy()
    high = df["high"].astype(float).to_numpy()
    low = df["low"].astype(float).to_numpy()

    rets: list[float] = []
    days_held: list[int] = []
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
        max_hold = int(sig.get("max_hold_days", 15))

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
        days_held.append(exit_idx - i)
        equity.append(equity[-1] * (1.0 + ret))
        next_allowed = exit_idx + 1

    if not rets:
        return BacktestMetrics("", "", "", 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0, 1.0, False)

    wins = [r for r in rets if r > 0]
    losses = [r for r in rets if r <= 0]
    win_count = len(wins)
    n_trades = len(rets)
    win_rate = 100.0 * win_count / n_trades
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = gross_win / gross_loss if gross_loss > 0 else 999.0
    total_return_pct = (equity[-1] - 1.0) * 100.0
    avg_trade_pct = np.mean(rets) * 100.0

    eq = np.array(equity)
    run_max = np.maximum.accumulate(eq)
    drawdown = (eq - run_max) / np.maximum(run_max, 1e-9)
    max_drawdown_pct = abs(float(drawdown.min() * 100.0))

    sharpe = _calc_sharpe(rets)

    avg_days = float(np.mean(days_held))

    # Max consecutive losses
    max_cl = 0
    cl = 0
    for r in rets:
        if r <= 0:
            cl += 1
            max_cl = max(max_cl, cl)
        else:
            cl = 0

    binom_p = _binomial_p(win_count, n_trades)
    significant = binom_p < 0.05

    return BacktestMetrics(
        symbol="",
        asset_class="",
        strategy="",
        trades=n_trades,
        win_rate=round(win_rate, 2),
        profit_factor=round(float(profit_factor), 2),
        total_return_pct=round(float(total_return_pct), 2),
        avg_trade_pct=round(float(avg_trade_pct), 3),
        max_drawdown_pct=round(float(max_drawdown_pct), 2),
        sharpe_ratio=round(sharpe, 3),
        avg_days_held=round(avg_days, 1),
        max_consec_loss=max_cl,
        binomial_p=round(binom_p, 6),
        significant=significant,
    )


# ─────────────────────────────────────────────────────────────────────
# Main runner
# ─────────────────────────────────────────────────────────────────────

def run() -> dict:
    batches: list[tuple[str, dict]] = [
        (
            "academic_crypto",
            {
                "CRYPTO": {
                    "symbols": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"],
                    "strategies": [
                        AmihudIlliquidityReversalStrategy(),
                        GarmanKlassVolatilityEfficiencyStrategy(),
                    ],
                },
            },
        ),
        (
            "academic_equity",
            {
                "EQUITY": {
                    "symbols": ["SPY", "QQQ", "NVDA", "MSFT"],
                    "strategies": [
                        JegadeeshShortTermReversalStrategy(),
                        OBVDivergenceReversalStrategy(),
                    ],
                },
            },
        ),
        (
            "academic_forex",
            {
                "FOREX": {
                    "symbols": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
                    "strategies": [
                        VarianceRatioMeanReversionStrategy(),
                        CLVAccumulationReversalStrategy(),
                    ],
                },
            },
        ),
    ]

    rows: list[dict] = []
    class_rollup: dict[str, dict] = {}

    for batch_name, universe in batches:
        for asset_class, cfg in universe.items():
            for strat in cfg["strategies"]:
                class_returns: list[float] = []
                class_trades = 0
                class_wins_weight = 0.0
                batch_rows: list[dict] = []

                for symbol in cfg["symbols"]:
                    print(f"  Downloading {symbol} ({strat.NAME})...")
                    df = _download(symbol)
                    if df.empty:
                        print(f"    SKIP: no data for {symbol}")
                        continue

                    signals = strat.generate_signals(df, symbol)

                    # Attach bar_index for the simulator
                    for idx, sig in enumerate(signals):
                        if "bar_index" not in sig:
                            # Find approximate bar index from entry price
                            entry = sig["entry_price"]
                            close_vals = df["close"].astype(float).to_numpy()
                            best_i = np.argmin(np.abs(close_vals - entry))
                            sig["bar_index"] = int(best_i)

                    m = _simulate(df, signals)
                    if m.trades == 0:
                        print(f"    {symbol}: 0 trades generated")
                        continue

                    m.symbol = symbol
                    m.asset_class = asset_class
                    m.strategy = strat.NAME
                    d = asdict(m)
                    d["batch"] = batch_name
                    d["academic_source"] = strat.ACADEMIC_SOURCE
                    rows.append(d)
                    batch_rows.append(d)

                    sig_mark = "✓ SIGNIFICANT" if m.significant else "✗ not significant"
                    print(f"    {symbol}: {m.trades} trades, WR={m.win_rate:.1f}%, "
                          f"PF={m.profit_factor:.2f}, Sharpe={m.sharpe_ratio:.3f}, "
                          f"Ret={m.total_return_pct:+.1f}%, DD={m.max_drawdown_pct:.1f}% "
                          f"[{sig_mark}]")

                    class_returns.append(m.total_return_pct)
                    class_trades += m.trades
                    class_wins_weight += m.win_rate * m.trades

                if class_trades > 0:
                    key = f"{batch_name}::{asset_class}::{strat.NAME}"
                    class_rollup[key] = {
                        "batch": batch_name,
                        "asset_class": asset_class,
                        "strategy": strat.NAME,
                        "academic_source": strat.ACADEMIC_SOURCE,
                        "symbols_tested": len(batch_rows),
                        "total_trades": class_trades,
                        "avg_win_rate": round(class_wins_weight / class_trades, 2),
                        "avg_total_return_pct": round(float(np.mean(class_returns)), 2),
                        "best_symbol": max(batch_rows, key=lambda x: x["total_return_pct"])["symbol"],
                        "avg_sharpe": round(float(np.mean([r["sharpe_ratio"] for r in batch_rows])), 3),
                    }

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "description": "Academic Six — 6 brand-new strategies (2 per asset class), 10y daily backtest",
        "strategies": [
            {"name": "amihud_illiquidity_reversal", "asset_class": "CRYPTO", "source": "Amihud (2002) J. Financial Markets"},
            {"name": "garman_klass_volatility_efficiency", "asset_class": "CRYPTO", "source": "Garman & Klass (1980) J. Business"},
            {"name": "jegadeesh_short_term_reversal", "asset_class": "EQUITY", "source": "Jegadeesh (1990) J. Finance"},
            {"name": "obv_divergence_reversal", "asset_class": "EQUITY", "source": "Granville (1963) / Llorente et al (2002)"},
            {"name": "variance_ratio_mean_reversion", "asset_class": "FOREX", "source": "Lo & MacKinlay (1988) Rev. Fin. Studies"},
            {"name": "clv_accumulation_reversal", "asset_class": "FOREX", "source": "Easley & O'Hara (1987) J. Fin. Economics"},
        ],
        "results": rows,
        "asset_class_summary": class_rollup,
    }

    out_path = Path(__file__).resolve().parent / "backtest_academic_six_results.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # ── Pretty-print summary ──────────────────────────────────────
    print()
    print("=" * 100)
    print("  ACADEMIC SIX — BACKTEST SUMMARY")
    print(f"  Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 100)
    print()

    for key, summary in class_rollup.items():
        sig_count = sum(1 for r in rows if r["strategy"] == summary["strategy"] and r["significant"])
        total_syms = summary["symbols_tested"]
        sig_mark = f"({sig_count}/{total_syms} sig)" if sig_count > 0 else "(0 sig)"

        print(f"  {summary['strategy']:<40} {summary['asset_class']:<10} "
              f"WR={summary['avg_win_rate']:>5.1f}%  "
              f"Trades={summary['total_trades']:>4}  "
              f"Ret={summary['avg_total_return_pct']:>+7.1f}%  "
              f"Sharpe={summary['avg_sharpe']:>5.3f}  "
              f"Best={summary['best_symbol']:<10}  "
              f"{sig_mark}")
        print(f"    Source: {summary['academic_source']}")
        print()

    # Per-symbol detail table
    print()
    print(f"  {'Strategy':<40} {'Symbol':<12} {'AC':<8} {'Trades':>6} {'WR%':>7} "
          f"{'PF':>6} {'Ret%':>8} {'DD%':>6} {'Sharpe':>7} {'p-val':>9} {'Sig':>4}")
    print("  " + "-" * 120)

    for r in sorted(rows, key=lambda x: (x["strategy"], x["symbol"])):
        sig_mark = "✓" if r["significant"] else "✗"
        print(f"  {r['strategy']:<40} {r['symbol']:<12} {r['asset_class']:<8} "
              f"{r['trades']:>6} {r['win_rate']:>6.1f}% "
              f"{r['profit_factor']:>5.2f} {r['total_return_pct']:>+7.1f}% "
              f"{r['max_drawdown_pct']:>5.1f}% {r['sharpe_ratio']:>6.3f} "
              f"{r['binomial_p']:>8.6f} {sig_mark:>4}")

    print("  " + "-" * 120)
    print()

    n_significant = sum(1 for r in rows if r["significant"])
    print(f"  Total strategies tested: {len(class_rollup)}")
    print(f"  Total symbol-strategy pairs: {len(rows)}")
    print(f"  Statistically significant (p < 0.05): {n_significant}/{len(rows)}")
    print(f"\n  Results saved to: {out_path}")

    return payload


if __name__ == "__main__":
    run()
