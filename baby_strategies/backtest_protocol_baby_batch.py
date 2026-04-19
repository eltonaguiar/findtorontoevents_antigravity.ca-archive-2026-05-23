"""
Protocol-aligned baby-strategy batch backtest (TESTING_PROTOCOL.MD Layer 1–2 + Layer 5 bootstrap)

- Layer 2 split: first 70% in-sample bars, next 15% OOS, final 15% holdout (by bar index).
- Layer 5: Monte Carlo bootstrap (resampled trade returns) for OOS trades → 95% CI for mean return.

Execution model matches `backtest_asset_class_baby_strategies.py` (same-bar close entry proxy;
high/low path for TP/SL; non-overlapping trades).

Outputs:
- `protocol_baby_batch_results.json` — round 1 (skew / Connors / 52w / vol-compression)
- `protocol_baby_batch_round2_results.json` — round 2 (squeeze breakout / trend breakout / low-vol / 12–1)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit("yfinance is required. Install with: pip install yfinance") from exc

from commodity_mom12_1_trend_dip import CommodityMom121TrendDipStrategy
from commodity_vol_compression_trend_pullback import CommodityVolCompressionTrendPullbackStrategy
from crypto_bb_squeeze_breakout_momentum import CryptoBbSqueezeBreakoutMomentumStrategy
from crypto_realized_skew_contrarian import CryptoRealizedSkewContrarianStrategy
from equity_52w_high_pullback_momentum import Equity52wHighPullbackMomentumStrategy
from equity_low_vol_momentum_pullback import EquityLowVolMomentumPullbackStrategy
from forex_connors_rsi2_regime import ForexConnorsRsi2RegimeStrategy
from forex_trend_breakout_atr_confirm import ForexTrendBreakoutAtrConfirmStrategy


@dataclass
class TradeOut:
    ret: float
    split: str
    bar_index: int
    symbol: str


def _to_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    cols = [c for c in ["open", "high", "low", "close", "volume"] if c in out.columns]
    out = out[cols]
    if "volume" in out.columns:
        out["volume"] = pd.to_numeric(out["volume"], errors="coerce").fillna(0.0)
    return out.dropna(subset=["open", "high", "low", "close"], how="any")


def _split_label(bar_index: int, n: int) -> str:
    c1 = int(0.70 * n)
    c2 = int(0.85 * n)
    if bar_index < c1:
        return "IS"
    if bar_index < c2:
        return "OOS"
    return "HOLDOUT"


def _simulate_trades(df: pd.DataFrame, signals: list[dict], symbol: str) -> list[TradeOut]:
    if not signals:
        return []

    close = df["close"].astype(float).to_numpy()
    high = df["high"].astype(float).to_numpy()
    low = df["low"].astype(float).to_numpy()
    n = len(df)

    out: list[TradeOut] = []
    next_allowed = 0

    for sig in sorted(signals, key=lambda x: int(x.get("bar_index", 0))):
        i = int(sig.get("bar_index", 0))
        if i >= n - 2 or i < next_allowed:
            continue

        side = str(sig.get("side", "LONG")).upper()
        entry = float(sig["entry_price"])
        tp = float(sig["take_profit"])
        sl = float(sig["stop_loss"])
        max_hold = int(sig.get("max_hold_days", 10))

        exit_px = float(close[min(i + max_hold, n - 1)])
        exit_idx = min(i + max_hold, n - 1)

        for j in range(i + 1, min(i + max_hold + 1, n)):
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

        out.append(
            TradeOut(
                ret=float(ret),
                split=_split_label(i, n),
                bar_index=i,
                symbol=symbol,
            )
        )
        next_allowed = exit_idx + 1

    return out


def _bootstrap_mean_ci(rets: list[float], n_sims: int = 8000, seed: int = 42) -> dict:
    if len(rets) < 2:
        return {
            "n": len(rets),
            "mean_pct": None,
            "ci95_low_pct": None,
            "ci95_high_pct": None,
        }
    rng = np.random.default_rng(seed)
    arr = np.asarray(rets, dtype=float)
    means = np.empty(n_sims, dtype=float)
    for s in range(n_sims):
        sample = arr[rng.integers(0, len(arr), size=len(arr))]
        means[s] = float(sample.mean())
    return {
        "n": len(rets),
        "mean_pct": round(float(arr.mean() * 100.0), 4),
        "ci95_low_pct": round(float(np.percentile(means, 2.5) * 100.0), 4),
        "ci95_high_pct": round(float(np.percentile(means, 97.5) * 100.0), 4),
    }


def _download(symbol: str, years: str = "10y") -> pd.DataFrame:
    df = yf.download(symbol, period=years, interval="1d", auto_adjust=False, progress=False)
    if df is None or len(df) < 320:
        return pd.DataFrame()
    return _to_ohlcv(df)


def _run_universe(
    universe: dict,
    *,
    monte_carlo_sims: int,
    out_filename: str,
    round_label: str,
) -> dict:
    rows: list[dict] = []
    for asset_class, cfg in universe.items():
        strat = cfg["strategy"]
        for symbol in cfg["symbols"]:
            df = _download(symbol)
            if df.empty or not {"high", "low", "close"}.issubset(df.columns):
                continue

            signals = strat.generate_signals(df, symbol)
            trades = _simulate_trades(df, signals, symbol)
            if not trades:
                continue

            by_split: dict[str, list[float]] = {"IS": [], "OOS": [], "HOLDOUT": []}
            for t in trades:
                by_split[t.split].append(t.ret)

            def _agg(name: str, xs: list[float]) -> dict:
                if not xs:
                    return {"trades": 0, "win_rate_pct": None, "mean_ret_pct": None}
                w = sum(1 for r in xs if r > 0)
                return {
                    "trades": len(xs),
                    "win_rate_pct": round(100.0 * w / len(xs), 2),
                    "mean_ret_pct": round(float(np.mean(xs) * 100.0), 4),
                }

            oos_mc = _bootstrap_mean_ci(by_split["OOS"], n_sims=monte_carlo_sims)
            hold_mc = _bootstrap_mean_ci(by_split["HOLDOUT"], n_sims=monte_carlo_sims)

            all_rets = [t.ret for t in trades]
            wins = sum(1 for r in all_rets if r > 0)
            row = {
                "round": round_label,
                "asset_class": asset_class,
                "symbol": symbol,
                "strategy_id": strat.NAME,
                "protocol": "TESTING_PROTOCOL.MD Layer2 split 70/15/15 + Layer5 bootstrap on OOS/HOLDOUT",
                "total_trades": len(trades),
                "total_win_rate_pct": round(100.0 * wins / len(trades), 2),
                "splits": {
                    "IS": _agg("IS", by_split["IS"]),
                    "OOS": _agg("OOS", by_split["OOS"]),
                    "HOLDOUT": _agg("HOLDOUT", by_split["HOLDOUT"]),
                },
                "monte_carlo_mean_return_pct": {
                    "OOS_bootstrap_95ci": oos_mc,
                    "HOLDOUT_bootstrap_95ci": hold_mc,
                },
            }
            rows.append(row)

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "round": round_label,
        "monte_carlo_simulations": monte_carlo_sims,
        "results": rows,
    }

    out_path = Path(__file__).resolve().parent / out_filename
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    print(f"\nSaved: {out_path}")
    return payload


def run(*, monte_carlo_sims: int = 8000) -> dict:
    universe = {
        "CRYPTO": {
            "symbols": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"],
            "strategy": CryptoRealizedSkewContrarianStrategy(),
        },
        "FOREX": {
            "symbols": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
            "strategy": ForexConnorsRsi2RegimeStrategy(),
        },
        "EQUITY": {
            "symbols": ["SPY", "QQQ", "NVDA", "MSFT"],
            "strategy": Equity52wHighPullbackMomentumStrategy(),
        },
        "COMMODITY": {
            "symbols": ["GLD", "SLV", "USO", "DBC"],
            "strategy": CommodityVolCompressionTrendPullbackStrategy(),
        },
    }
    return _run_universe(
        universe,
        monte_carlo_sims=monte_carlo_sims,
        out_filename="protocol_baby_batch_results.json",
        round_label="round1_protocol_apr2026",
    )


def run_round2(*, monte_carlo_sims: int = 8000) -> dict:
    universe = {
        "CRYPTO": {
            "symbols": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"],
            "strategy": CryptoBbSqueezeBreakoutMomentumStrategy(),
        },
        "FOREX": {
            "symbols": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
            "strategy": ForexTrendBreakoutAtrConfirmStrategy(),
        },
        "EQUITY": {
            "symbols": ["SPY", "QQQ", "NVDA", "MSFT"],
            "strategy": EquityLowVolMomentumPullbackStrategy(),
        },
        "COMMODITY": {
            "symbols": ["GLD", "SLV", "USO", "DBC"],
            "strategy": CommodityMom121TrendDipStrategy(),
        },
    }
    return _run_universe(
        universe,
        monte_carlo_sims=monte_carlo_sims,
        out_filename="protocol_baby_batch_round2_results.json",
        round_label="round2_protocol_apr2026",
    )


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "round2":
        run_round2()
    else:
        run()
