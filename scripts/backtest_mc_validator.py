#!/usr/bin/env python3
"""
Backtest Monte Carlo Validator
==============================
Validates baby strategies according to the Strategy Lifecycle Policy v1.1
and Monte Carlo Validation standards.

Usage:
    python scripts/backtest_mc_validator.py \
        --strategy baby_strategies/my_strategy.py \
        --symbols BTC-USD,ETH-USD,AAPL,MSFT,EURUSD=X

Outputs a comprehensive JSON report to stdout and saves to
scripts/backtest_mc_report_{strategy}_{timestamp}.json
"""
from __future__ import annotations

import argparse
import importlib.util
import inspect
import json
import math
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit("yfinance is required. Install with: pip install yfinance") from exc

warnings.filterwarnings("ignore", category=FutureWarning)

# ---------------------------------------------------------------------------
# Policy thresholds
# ---------------------------------------------------------------------------
MIN_WFA_FOLDS = 3
MIN_WFA_DAYS_PER_FOLD = 180
MC_SHUFFLES = 1_000
MC_SUBSETS = 1_000
MC_NOISE_RUNS = 1_000
PARAM_BOOTSTRAP_N = 200
COST_STEPS = [0.0, 0.001, 0.002, 0.003, 0.004, 0.005]

MIN_SHARPE = 1.0
MIN_PF = 1.5
MAX_DD = 25.0
MIN_TRADES = 100
MIN_WR_CI_LOWER = 50.0

RANDOM_SEED = 42


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------
def _normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Flatten MultiIndex columns and keep standard OHLCV names."""
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    rename_map = {
        "open": "open",
        "high": "high",
        "low": "low",
        "close": "close",
        "volume": "volume",
        "adj close": "close",
        "adj_close": "close",
    }
    out = out.rename(columns=rename_map)
    standard = ["open", "high", "low", "close", "volume"]
    seen = set()
    idx_to_keep = []
    for i, c in enumerate(out.columns):
        if c in standard and c not in seen:
            idx_to_keep.append(i)
            seen.add(c)
    out = out.iloc[:, idx_to_keep]
    out = out[[c for c in standard if c in out.columns]]
    return out.dropna()


def _atr_14(df: pd.DataFrame) -> pd.Series:
    """Average True Range (14)."""
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=14, min_periods=14).mean()


def _adx_14(df: pd.DataFrame) -> pd.Series:
    """Average Directional Index (14) using Wilder smoothing."""
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    prev_high = high.shift(1)
    prev_low = low.shift(1)

    plus_dm = high - prev_high
    minus_dm = prev_low - low
    plus_dm = np.where((plus_dm > minus_dm) & (plus_dm > 0), plus_dm, 0.0)
    minus_dm = np.where((minus_dm > plus_dm) & (minus_dm > 0), minus_dm, 0.0)

    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    alpha = 1.0 / 14.0
    atr = tr.ewm(alpha=alpha, adjust=False).mean()
    plus_di = 100.0 * pd.Series(plus_dm, index=df.index).ewm(alpha=alpha, adjust=False).mean() / atr
    minus_di = 100.0 * pd.Series(minus_dm, index=df.index).ewm(alpha=alpha, adjust=False).mean() / atr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    adx = dx.ewm(alpha=alpha, adjust=False).mean()
    return adx


def regime_detection(df: pd.DataFrame) -> pd.DataFrame:
    """Tag each bar as TRENDING_BULL / TRENDING_BEAR / CHOPPY using SMA50/SMA200 + ADX."""
    df = df.copy()
    close = df["close"].astype(float)
    df["sma50"] = close.rolling(50, min_periods=50).mean()
    df["sma200"] = close.rolling(200, min_periods=200).mean()
    df["adx14"] = _adx_14(df)

    def _label(row: pd.Series) -> str:
        if pd.isna(row["sma50"]) or pd.isna(row["sma200"]) or pd.isna(row["adx14"]):
            return "UNKNOWN"
        if row["sma50"] > row["sma200"] and row["adx14"] > 25:
            return "TRENDING_BULL"
        if row["sma50"] < row["sma200"] and row["adx14"] > 25:
            return "TRENDING_BEAR"
        return "CHOPPY"

    df["regime"] = df.apply(_label, axis=1)
    return df


# ---------------------------------------------------------------------------
# Signal normalisation
# ---------------------------------------------------------------------------
def _signals_to_dicts(signals: List[Any]) -> List[dict]:
    """Convert dataclass / namedtuple / custom Signal objects to plain dicts."""
    out: List[dict] = []
    for s in signals:
        if isinstance(s, dict):
            out.append(dict(s))
        elif hasattr(s, "__dataclass_fields__"):
            from dataclasses import asdict
            out.append(asdict(s))
        elif hasattr(s, "_asdict"):
            out.append(s._asdict())
        elif hasattr(s, "__dict__"):
            out.append(vars(s))
        else:
            raise ValueError(f"Unrecognised signal type: {type(s)}")
    return out


# ---------------------------------------------------------------------------
# Trade simulation
# ---------------------------------------------------------------------------
def _infer_bar_index(df: pd.DataFrame, signals: List[dict], start_after: int = -1) -> List[Tuple[int, dict]]:
    """Match signal entry_price to the closest bar close price."""
    close = df["close"].astype(float).to_numpy()
    out: List[Tuple[int, dict]] = []
    scan_from = start_after + 1
    for sig in signals:
        entry = float(sig.get("entry_price", 0.0))
        if entry <= 0:
            continue
        best_idx = None
        best_err = float("inf")
        # Only scan forward to preserve temporal ordering
        for i in range(scan_from, len(close)):
            err = abs(close[i] - entry) / max(entry, 1e-9)
            if err < best_err:
                best_err = err
                best_idx = i
            if err < 0.005:
                break
        if best_idx is not None and best_err < 0.02:
            out.append((best_idx, sig))
            scan_from = best_idx + 1
    return out


def simulate_one_trade(df: pd.DataFrame, signal: dict) -> Tuple[float, int]:
    """
    Simulate a single trade with TP/SL/max-hold exit.
    Returns (return_fraction, exit_bar_index).
    """
    i = int(signal.get("bar_index", 0))
    if i >= len(df) - 1:
        return 0.0, i

    side_raw = str(signal.get("side", signal.get("direction", "LONG"))).upper()
    side = "LONG" if side_raw in ("LONG", "BUY") else "SHORT"
    entry = float(signal["entry_price"])
    tp = float(signal["take_profit"])
    sl = float(signal["stop_loss"])
    max_hold = int(signal.get("max_hold_days", 10))

    high = df["high"].astype(float).to_numpy()
    low = df["low"].astype(float).to_numpy()
    close = df["close"].astype(float).to_numpy()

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
        ret = (exit_px - entry) / max(entry, 1e-9)
    else:
        ret = (entry - exit_px) / max(entry, 1e-9)

    return float(ret), int(exit_idx)


def _empty_metrics() -> dict:
    return {
        "trades": 0,
        "win_rate": 0.0,
        "sharpe": 0.0,
        "profit_factor": 0.0,
        "max_drawdown_pct": 0.0,
        "total_return_pct": 0.0,
        "avg_trade_pct": 0.0,
        "trade_rets": [],
        "regimes": [],
    }


def backtest_strategy(df: pd.DataFrame, signals: List[dict], cost_pct: float = 0.0) -> dict:
    """Run full backtest on a list of signal dicts."""
    signals = _signals_to_dicts(signals)
    if not signals:
        return _empty_metrics()

    # Resolve bar indices
    if all("bar_index" in s for s in signals):
        indexed = [(int(s["bar_index"]), s) for s in signals]
    else:
        indexed = _infer_bar_index(df, signals)

    indexed.sort(key=lambda x: x[0])

    trade_rets: List[float] = []
    regimes: List[str] = []
    next_allowed = 0

    for idx, sig in indexed:
        if idx >= len(df) - 2 or idx < next_allowed:
            continue
        sig["bar_index"] = idx
        ret, exit_idx = simulate_one_trade(df, sig)
        ret -= cost_pct
        trade_rets.append(ret)
        if "regime" in df.columns:
            regimes.append(str(df["regime"].iloc[idx]))
        else:
            regimes.append("UNKNOWN")
        next_allowed = exit_idx + 1

    if not trade_rets:
        return _empty_metrics()

    rets_arr = np.array(trade_rets)
    wins = rets_arr[rets_arr > 0]
    losses = rets_arr[rets_arr <= 0]
    n = len(rets_arr)
    wr = 100.0 * len(wins) / n
    gross_win = float(np.sum(wins))
    gross_loss = abs(float(np.sum(losses)))
    pf = gross_win / gross_loss if gross_loss > 0 else 999.0
    avg_trade = float(np.mean(rets_arr)) * 100.0

    equity = np.cumprod(1.0 + rets_arr)
    total_return_pct = (equity[-1] - 1.0) * 100.0
    run_max = np.maximum.accumulate(equity)
    drawdown = (equity - run_max) / np.maximum(run_max, 1e-9)
    maxdd = abs(float(drawdown.min() * 100.0))

    # Trade-level Sharpe (annualised)
    n_days = max(len(df), 1)
    sharpe = _trade_level_sharpe(rets_arr, n_days)

    return {
        "trades": n,
        "win_rate": round(wr, 2),
        "sharpe": round(sharpe, 3),
        "profit_factor": round(pf, 2),
        "max_drawdown_pct": round(maxdd, 2),
        "total_return_pct": round(total_return_pct, 2),
        "avg_trade_pct": round(avg_trade, 3),
        "trade_rets": rets_arr.tolist(),
        "regimes": regimes,
    }


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def _trade_level_sharpe(trade_rets: np.ndarray, n_days: int) -> float:
    if len(trade_rets) < 2 or n_days <= 0:
        return 0.0
    mean_ret = float(np.mean(trade_rets))
    std_ret = float(np.std(trade_rets, ddof=1))
    if std_ret == 0 or math.isnan(std_ret):
        return 0.0
    trades_per_year = len(trade_rets) / (n_days / 252.0)
    return mean_ret / std_ret * math.sqrt(max(trades_per_year, 1.0))


def wilson_ci(wins: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    """Wilson score interval for binomial proportion (returns %)."""
    if n == 0:
        return 0.0, 0.0
    p = wins / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denom
    width = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return max(0.0, (centre - width) * 100.0), min(100.0, (centre + width) * 100.0)


# ---------------------------------------------------------------------------
# Monte Carlo
# ---------------------------------------------------------------------------
def _mc_metrics_from_rets(rets: np.ndarray) -> dict:
    if len(rets) == 0:
        return {"total_return_pct": 0.0, "maxdd_pct": 0.0, "profitable": False, "ruin": False}
    eq = np.cumprod(1.0 + rets)
    tr = (eq[-1] - 1.0) * 100.0
    run_max = np.maximum.accumulate(eq)
    dd = (eq - run_max) / np.maximum(run_max, 1e-9)
    maxdd = abs(float(dd.min() * 100.0))
    return {
        "total_return_pct": tr,
        "maxdd_pct": maxdd,
        "profitable": tr > 0,
        "ruin": maxdd > 50.0 or eq[-1] < 0.5,
    }


def monte_carlo_shuffle(trade_rets: np.ndarray, n: int = MC_SHUFFLES) -> dict:
    rng = np.random.default_rng(RANDOM_SEED)
    totals = []
    prof = 0
    ruin = 0
    for _ in range(n):
        shuffled = rng.permutation(trade_rets)
        m = _mc_metrics_from_rets(shuffled)
        totals.append(m["total_return_pct"])
        prof += int(m["profitable"])
        ruin += int(m["ruin"])
    totals_arr = np.array(totals)
    return {
        "percentiles": {
            "p5": round(float(np.percentile(totals_arr, 5)), 2),
            "p50": round(float(np.percentile(totals_arr, 50)), 2),
            "p95": round(float(np.percentile(totals_arr, 95)), 2),
        },
        "pct_profitable_sims": round(100.0 * prof / n, 1),
        "pct_ruin": round(100.0 * ruin / n, 1),
    }


def monte_carlo_subset(trade_rets: np.ndarray, n: int = MC_SUBSETS, subset_pct: float = 0.8) -> dict:
    rng = np.random.default_rng(RANDOM_SEED + 1)
    totals = []
    prof = 0
    ruin = 0
    k = max(1, int(len(trade_rets) * subset_pct))
    for _ in range(n):
        idx = rng.choice(len(trade_rets), size=k, replace=True)
        subset = trade_rets[idx]
        m = _mc_metrics_from_rets(subset)
        totals.append(m["total_return_pct"])
        prof += int(m["profitable"])
        ruin += int(m["ruin"])
    totals_arr = np.array(totals)
    return {
        "percentiles": {
            "p5": round(float(np.percentile(totals_arr, 5)), 2),
            "p50": round(float(np.percentile(totals_arr, 50)), 2),
            "p95": round(float(np.percentile(totals_arr, 95)), 2),
        },
        "pct_profitable_sims": round(100.0 * prof / n, 1),
        "pct_ruin": round(100.0 * ruin / n, 1),
    }


def monte_carlo_noise(trade_rets: np.ndarray, n: int = MC_NOISE_RUNS, noise_pct: float = 0.01) -> dict:
    rng = np.random.default_rng(RANDOM_SEED + 2)
    totals = []
    prof = 0
    ruin = 0
    for _ in range(n):
        noise = rng.normal(0.0, noise_pct, size=len(trade_rets))
        noisy = trade_rets + noise
        m = _mc_metrics_from_rets(noisy)
        totals.append(m["total_return_pct"])
        prof += int(m["profitable"])
        ruin += int(m["ruin"])
    totals_arr = np.array(totals)
    return {
        "percentiles": {
            "p5": round(float(np.percentile(totals_arr, 5)), 2),
            "p50": round(float(np.percentile(totals_arr, 50)), 2),
            "p95": round(float(np.percentile(totals_arr, 95)), 2),
        },
        "pct_profitable_sims": round(100.0 * prof / n, 1),
        "pct_ruin": round(100.0 * ruin / n, 1),
    }


# ---------------------------------------------------------------------------
# Strategy loading & parameter bootstrap
# ---------------------------------------------------------------------------
def load_strategy(strategy_path: str):
    p = Path(strategy_path).resolve()
    if not p.exists():
        raise FileNotFoundError(f"Strategy file not found: {p}")
    spec = importlib.util.spec_from_file_location(p.stem, p)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {p}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[p.stem] = mod
    spec.loader.exec_module(mod)

    candidates = []
    for name in dir(mod):
        obj = getattr(mod, name)
        if isinstance(obj, type) and name.endswith("Strategy") and name != "Strategy":
            candidates.append(obj)
    if not candidates:
        raise ValueError(f"No strategy class found in {p}")
    return candidates[0]


def _get_numeric_params(strategy_instance: Any) -> dict:
    """Extract numeric tunable parameters from a strategy instance."""
    params: dict = {}
    # Direct attributes
    for k, v in strategy_instance.__dict__.items():
        if not k.startswith("_") and isinstance(v, (int, float)):
            params[k] = v
    # Nested params dict (e.g. AdaptiveBollingerMomentumStrategy)
    if hasattr(strategy_instance, "params") and isinstance(strategy_instance.params, dict):
        for k, v in strategy_instance.params.items():
            if isinstance(v, (int, float)):
                params[k] = v
    return params


def _build_strategy(strategy_class: Any, params: dict) -> Any:
    """Instantiate strategy with a parameter dict, trying kwargs then params=dict."""
    try:
        sig = inspect.signature(strategy_class.__init__)
        keys = list(sig.parameters.keys())
        if "params" in keys and len(keys) <= 3:
            return strategy_class(params=params)
        return strategy_class(**params)
    except Exception:
        try:
            return strategy_class(params=params)
        except Exception:
            inst = strategy_class()
            for k, v in params.items():
                if hasattr(inst, k):
                    setattr(inst, k, v)
                if hasattr(inst, "params") and isinstance(inst.params, dict):
                    inst.params[k] = v
            return inst


def parameter_bootstrap(
    strategy_class: Any,
    base_params: dict,
    df: pd.DataFrame,
    symbol: str,
    n: int = PARAM_BOOTSTRAP_N,
) -> dict:
    """Resample strategy hyper-parameters and measure stability."""
    rng = np.random.default_rng(RANDOM_SEED + 3)
    sharpe_vals: List[float] = []
    pf_vals: List[float] = []
    wr_vals: List[float] = []
    pass_count = 0

    for _ in range(n):
        perturbed = {}
        for k, v in base_params.items():
            if isinstance(v, float):
                perturbed[k] = v * rng.uniform(0.8, 1.2)
            elif isinstance(v, int):
                perturbed[k] = max(1, int(round(v * rng.uniform(0.8, 1.2))))
            else:
                perturbed[k] = v
        inst = _build_strategy(strategy_class, perturbed)
        signals = inst.generate_signals(df, symbol)
        m = backtest_strategy(df, signals)
        sharpe_vals.append(m["sharpe"])
        pf_vals.append(m["profit_factor"])
        wr_vals.append(m["win_rate"])
        if (
            m["sharpe"] >= MIN_SHARPE
            and m["profit_factor"] >= MIN_PF
            and m["max_drawdown_pct"] <= MAX_DD
            and m["win_rate"] >= MIN_WR_CI_LOWER
        ):
            pass_count += 1

    sharpe_arr = np.array(sharpe_vals)
    pf_arr = np.array(pf_vals)
    wr_arr = np.array(wr_vals)

    return {
        "n_resamples": n,
        "sharpe_mean": round(float(np.mean(sharpe_arr)), 3),
        "sharpe_std": round(float(np.std(sharpe_arr, ddof=1)), 3),
        "sharpe_p5": round(float(np.percentile(sharpe_arr, 5)), 3),
        "sharpe_p95": round(float(np.percentile(sharpe_arr, 95)), 3),
        "pf_mean": round(float(np.mean(pf_arr)), 2),
        "pf_std": round(float(np.std(pf_arr, ddof=1)), 2),
        "pf_p5": round(float(np.percentile(pf_arr, 5)), 2),
        "pf_p95": round(float(np.percentile(pf_arr, 95)), 2),
        "wr_mean": round(float(np.mean(wr_arr)), 2),
        "wr_std": round(float(np.std(wr_arr, ddof=1)), 2),
        "pct_pass": round(100.0 * pass_count / n, 1),
    }


# ---------------------------------------------------------------------------
# Walk-forward analysis
# ---------------------------------------------------------------------------
def walk_forward_analysis(
    strategy: Any, df: pd.DataFrame, symbol: str, n_folds: int = MIN_WFA_FOLDS
) -> dict:
    """
    Expanding-window WFA.  Data is split into (n_folds+1) chunks;
    each fold tests on one OOS chunk using all prior data for warmup.
    """
    n = len(df)
    fold_size = n // (n_folds + 1)
    if fold_size < MIN_WFA_DAYS_PER_FOLD:
        fold_size = max(MIN_WFA_DAYS_PER_FOLD, n // (n_folds + 1))

    folds: List[dict] = []
    oos_metrics: List[dict] = []

    for k in range(1, n_folds + 1):
        split = k * fold_size
        oos_start = split
        oos_end = min(split + fold_size, n)
        if oos_end - oos_start < 30:
            continue

        # Generate signals on full history (indicators need warmup)
        signals = strategy.generate_signals(df, symbol)
        signals = _signals_to_dicts(signals)
        if all("bar_index" in s for s in signals):
            indexed = [(int(s["bar_index"]), s) for s in signals]
        else:
            indexed = _infer_bar_index(df, signals)

        oos_signals = [sig for idx, sig in indexed if oos_start <= idx < oos_end]
        m = backtest_strategy(df, oos_signals)

        fold = {
            "fold": k,
            "oos_start_idx": oos_start,
            "oos_end_idx": oos_end,
            "oos_days": oos_end - oos_start,
            "trades": m["trades"],
            "win_rate": m["win_rate"],
            "sharpe": m["sharpe"],
            "profit_factor": m["profit_factor"],
            "max_drawdown_pct": m["max_drawdown_pct"],
            "total_return_pct": m["total_return_pct"],
        }
        folds.append(fold)
        if m["trades"] > 0:
            oos_metrics.append(m)

    if oos_metrics:
        agg_trades = sum(m["trades"] for m in oos_metrics)
        weights = [m["trades"] for m in oos_metrics]
        agg_wr = float(np.average([m["win_rate"] for m in oos_metrics], weights=weights))
        agg_pf = float(np.average([m["profit_factor"] for m in oos_metrics], weights=weights))
        agg_sharpe = float(np.average([m["sharpe"] for m in oos_metrics], weights=weights))
        agg_maxdd = float(np.mean([m["max_drawdown_pct"] for m in oos_metrics]))
        agg_tr = float(np.mean([m["total_return_pct"] for m in oos_metrics]))
    else:
        agg_trades = 0
        agg_wr = 0.0
        agg_pf = 0.0
        agg_sharpe = 0.0
        agg_maxdd = 0.0
        agg_tr = 0.0

    return {
        "folds": folds,
        "oos_aggregate": {
            "trades": int(agg_trades),
            "win_rate": round(agg_wr, 2),
            "sharpe": round(agg_sharpe, 3),
            "profit_factor": round(agg_pf, 2),
            "max_drawdown_pct": round(agg_maxdd, 2),
            "total_return_pct": round(agg_tr, 2),
        },
    }


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------
def run_validation(strategy_path: str, symbols: List[str]) -> dict:
    strategy_class = load_strategy(strategy_path)
    strategy_name = getattr(strategy_class, "NAME", strategy_class.__name__)

    all_symbol_metrics: List[dict] = []
    all_trade_rets: List[float] = []
    all_regimes: List[str] = []

    dfs: Dict[str, pd.DataFrame] = {}
    best_symbol_for_bootstrap = None
    best_bootstrap_trade_count = -1

    # ---- Base backtest per symbol ----
    for sym in symbols:
        print(f"[validator] Downloading {sym} ...", file=sys.stderr)
        df_raw = yf.download(sym, period="5y", interval="1d", auto_adjust=False, progress=False)
        if df_raw is None or len(df_raw) < 300:
            print(f"[validator]   skipping {sym} (insufficient data)", file=sys.stderr)
            continue
        df = _normalize_ohlcv(df_raw)
        if len(df) < 300:
            continue
        df = regime_detection(df)
        dfs[sym] = df

        strategy = strategy_class()
        signals = strategy.generate_signals(df, sym)
        if not signals:
            print(f"[validator]   {sym}: no signals", file=sys.stderr)
            continue

        m = backtest_strategy(df, signals)
        if m["trades"] == 0:
            continue

        all_symbol_metrics.append({
            "symbol": sym,
            **{k: v for k, v in m.items() if k not in ("trade_rets", "regimes")}
        })
        all_trade_rets.extend(m["trade_rets"])
        all_regimes.extend(m["regimes"])

        if m["trades"] > best_bootstrap_trade_count:
            best_bootstrap_trade_count = m["trades"]
            best_symbol_for_bootstrap = sym

    if not all_trade_rets:
        return {"error": "No trades generated across all symbols", "strategy": strategy_name}

    # ---- Aggregate base backtest ----
    rets_arr = np.array(all_trade_rets)
    wins = rets_arr[rets_arr > 0]
    losses = rets_arr[rets_arr <= 0]
    n = len(rets_arr)
    wr = 100.0 * len(wins) / n
    pf = float(np.sum(wins)) / abs(float(np.sum(losses))) if len(losses) > 0 else 999.0
    equity = np.cumprod(1.0 + rets_arr)
    total_return_pct = (equity[-1] - 1.0) * 100.0
    run_max = np.maximum.accumulate(equity)
    drawdown = (equity - run_max) / np.maximum(run_max, 1e-9)
    maxdd = abs(float(drawdown.min() * 100.0))
    # Approximate days: 5 years
    sharpe = _trade_level_sharpe(rets_arr, 5 * 252)

    base_backtest = {
        "trades": n,
        "win_rate": round(wr, 2),
        "sharpe": round(sharpe, 3),
        "profit_factor": round(pf, 2),
        "max_drawdown_pct": round(maxdd, 2),
        "total_return_pct": round(total_return_pct, 2),
    }

    # ---- Regime performance ----
    regime_perf: dict = {}
    for regime in ("TRENDING_BULL", "TRENDING_BEAR", "CHOPPY"):
        mask = np.array([r == regime for r in all_regimes])
        r_rets = rets_arr[mask]
        if len(r_rets) > 0:
            r_wins = r_rets[r_rets > 0]
            r_losses = r_rets[r_rets <= 0]
            r_wr = 100.0 * len(r_wins) / len(r_rets)
            r_pf = float(np.sum(r_wins)) / abs(float(np.sum(r_losses))) if len(r_losses) > 0 else 999.0
            r_eq = np.cumprod(1.0 + r_rets)
            r_tr = (r_eq[-1] - 1.0) * 100.0
        else:
            r_wr = 0.0
            r_pf = 0.0
            r_tr = 0.0
        regime_perf[regime] = {
            "trades": int(len(r_rets)),
            "win_rate": round(float(r_wr), 2),
            "profit_factor": round(float(r_pf), 2),
            "total_return_pct": round(float(r_tr), 2),
        }

    # ---- Walk-forward analysis ----
    wfa_all_folds: List[dict] = []
    wfa_all_agg: List[dict] = []
    for sym, df in dfs.items():
        strategy = strategy_class()
        wfa = walk_forward_analysis(strategy, df, sym)
        wfa_all_folds.extend(wfa["folds"])
        wfa_all_agg.append(wfa["oos_aggregate"])

    if wfa_all_agg:
        agg_trades = sum(a["trades"] for a in wfa_all_agg)
        weights = [a["trades"] for a in wfa_all_agg]
        if agg_trades > 0:
            agg_wr = float(np.average([a["win_rate"] for a in wfa_all_agg], weights=weights))
            agg_pf = float(np.average([a["profit_factor"] for a in wfa_all_agg], weights=weights))
            agg_sharpe = float(np.average([a["sharpe"] for a in wfa_all_agg], weights=weights))
        else:
            agg_wr = 0.0
            agg_pf = 0.0
            agg_sharpe = 0.0
        agg_maxdd = float(np.mean([a["max_drawdown_pct"] for a in wfa_all_agg]))
        agg_tr = float(np.mean([a["total_return_pct"] for a in wfa_all_agg]))
    else:
        agg_trades = 0
        agg_wr = 0.0
        agg_pf = 0.0
        agg_sharpe = 0.0
        agg_maxdd = 0.0
        agg_tr = 0.0

    walk_forward = {
        "folds": wfa_all_folds,
        "oos_aggregate": {
            "trades": int(agg_trades),
            "win_rate": round(agg_wr, 2),
            "sharpe": round(agg_sharpe, 3),
            "profit_factor": round(agg_pf, 2),
            "max_drawdown_pct": round(agg_maxdd, 2),
            "total_return_pct": round(agg_tr, 2),
        },
    }

    # ---- Monte Carlo ----
    monte_carlo = {
        "shuffle": monte_carlo_shuffle(rets_arr),
        "subset": monte_carlo_subset(rets_arr),
        "noise": monte_carlo_noise(rets_arr),
    }

    # ---- Transaction cost sensitivity ----
    transaction_cost_sensitivity: List[dict] = []
    for cost in COST_STEPS:
        cost_rets = rets_arr - cost
        c_wins = cost_rets[cost_rets > 0]
        c_losses = cost_rets[cost_rets <= 0]
        c_n = len(cost_rets)
        c_wr = 100.0 * len(c_wins) / c_n
        c_pf = float(np.sum(c_wins)) / abs(float(np.sum(c_losses))) if len(c_losses) > 0 else 999.0
        c_eq = np.cumprod(1.0 + cost_rets)
        c_tr = (c_eq[-1] - 1.0) * 100.0
        c_run_max = np.maximum.accumulate(c_eq)
        c_dd = (c_eq - c_run_max) / np.maximum(c_run_max, 1e-9)
        c_maxdd = abs(float(c_dd.min() * 100.0))
        c_sharpe = _trade_level_sharpe(cost_rets, 5 * 252)
        transaction_cost_sensitivity.append({
            "cost_pct": round(cost * 100, 1),
            "trades": c_n,
            "win_rate": round(float(c_wr), 2),
            "sharpe": round(float(c_sharpe), 3),
            "profit_factor": round(float(c_pf), 2),
            "max_drawdown_pct": round(float(c_maxdd), 2),
            "total_return_pct": round(float(c_tr), 2),
        })

    # ---- Parameter bootstrap ----
    if best_symbol_for_bootstrap and best_symbol_for_bootstrap in dfs:
        strategy_inst = strategy_class()
        base_params = _get_numeric_params(strategy_inst)
        param_boot = parameter_bootstrap(
            strategy_class, base_params, dfs[best_symbol_for_bootstrap], best_symbol_for_bootstrap
        )
    else:
        param_boot = {
            "n_resamples": PARAM_BOOTSTRAP_N,
            "error": "No suitable symbol for parameter bootstrap",
        }

    # ---- Final verdict ----
    wilson_lower, _ = wilson_ci(len(wins), n)
    regimes_profitable = sum(1 for r in regime_perf.values() if r["total_return_pct"] > 0)
    checklist = [
        {"check": f"Trades >= {MIN_TRADES}", "passed": n >= MIN_TRADES, "value": n},
        {"check": f"Sharpe >= {MIN_SHARPE}", "passed": sharpe >= MIN_SHARPE, "value": sharpe},
        {"check": f"Profit Factor >= {MIN_PF}", "passed": pf >= MIN_PF, "value": pf},
        {"check": f"Max Drawdown <= {MAX_DD}%", "passed": maxdd <= MAX_DD, "value": maxdd},
        {"check": f"WR 95% CI lower bound >= {MIN_WR_CI_LOWER}%", "passed": wilson_lower >= MIN_WR_CI_LOWER, "value": wilson_lower},
        {"check": "Edge holds in >= 2 regimes", "passed": regimes_profitable >= 2, "value": regimes_profitable},
    ]
    verdict = "PASS" if all(c["passed"] for c in checklist) else "FAIL"

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "strategy": strategy_name,
        "strategy_file": str(Path(strategy_path).resolve()),
        "symbols_tested": symbols,
        "per_symbol": all_symbol_metrics,
        "base_backtest": base_backtest,
        "walk_forward": walk_forward,
        "regime_performance": regime_perf,
        "monte_carlo": monte_carlo,
        "transaction_cost_sensitivity": transaction_cost_sensitivity,
        "parameter_bootstrap": param_boot,
        "final_verdict": verdict,
        "checklist": checklist,
    }

    return report


def main():
    ap = argparse.ArgumentParser(description="Backtest Monte Carlo Validator")
    ap.add_argument("--strategy", required=True, help="Path to strategy .py file (e.g. baby_strategies/my_strategy.py)")
    ap.add_argument(
        "--symbols",
        default="BTC-USD,ETH-USD,AAPL,MSFT,EURUSD=X",
        help="Comma-separated list of yfinance symbols",
    )
    args = ap.parse_args()

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    report = run_validation(args.strategy, symbols)

    # Print JSON to stdout
    print(json.dumps(report, indent=2))

    # Save to file
    strategy_name = report.get("strategy", "unknown")
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = Path(__file__).resolve().parent / f"backtest_mc_report_{strategy_name}_{ts}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n[validator] Report saved to: {out_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
