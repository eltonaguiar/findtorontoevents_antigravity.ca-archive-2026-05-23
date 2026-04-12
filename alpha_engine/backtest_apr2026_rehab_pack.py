#!/usr/bin/env python3
"""
APR 2026 rehab/scarcity strategy pack.

Purpose:
  - Generate concrete replacement strategies for weak families and scarce winners.
  - Backtest them with TESTING_PROTOCOL-style time splits (70/15/15).
  - Run bootstrap Monte Carlo on aggregate trade PnLs.

Strategies:
  1. bear_rsi_exhaustion_short
     Rehab for `rsi_overbought`: only short overbought rallies inside confirmed downtrends.
  2. trend_filtered_macd_pullback
     Rehab for `macd_crossover`: only take MACD crosses that align with higher-timeframe trend.
  3. forex_rsi2_plus
     Scarcity amplifier for `forex_rsi2_mean_reversion`.
  4. equity_relative_strength_pullback
     Scarcity amplifier for sparse EQUITY winners like `Value + Quality` / `Bollinger MR`.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Iterable, List

import numpy as np
import pandas as pd
import yfinance as yf


OUT_JSON = Path("alpha_engine/data/apr2026_rehab_pack_results.json")
OUT_MD = Path("docs/APR2026_REHAB_PACK_RESULTS.md")
SEED = 42
BOOTSTRAP_SIMS = 5000

np.random.seed(SEED)


CRYPTO_SYMBOLS = ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD"]
FOREX_SYMBOLS = ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCAD=X"]
EQUITY_SYMBOLS = ["SPY", "QQQ", "IWM", "XLF", "XLK", "AAPL", "MSFT", "NVDA"]
MULTI_ASSET_SYMBOLS = ["BTC-USD", "ETH-USD", "EURUSD=X", "GBPUSD=X", "SPY", "QQQ"]


@dataclass
class Trade:
    symbol: str
    strategy: str
    entry_date: str
    exit_date: str
    direction: str
    pnl_pct: float
    bars_held: int
    exit_reason: str
    split: str


def fetch_data(symbol: str, period: str = "5y", interval: str = "1d") -> pd.DataFrame:
    df = yf.download(symbol, period=period, interval=interval, auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df.dropna().copy()


def ema(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(span=length, adjust=False).mean()


def rsi(series: pd.Series, length: int) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / length, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / length, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def atr(df: pd.DataFrame, length: int = 14) -> pd.Series:
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / length, adjust=False).mean()


def macd_hist(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.Series:
    line = ema(series, fast) - ema(series, slow)
    sig = ema(line, signal)
    return line - sig


def adx(df: pd.DataFrame, length: int = 14) -> pd.Series:
    up_move = df["High"].diff()
    down_move = -df["Low"].diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - df["Close"].shift(1)).abs(),
            (df["Low"] - df["Close"].shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr_rma = tr.ewm(alpha=1 / length, adjust=False).mean()
    plus_di = 100 * pd.Series(plus_dm, index=df.index).ewm(alpha=1 / length, adjust=False).mean() / atr_rma
    minus_di = 100 * pd.Series(minus_dm, index=df.index).ewm(alpha=1 / length, adjust=False).mean() / atr_rma
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1 / length, adjust=False).mean()


def bollinger(series: pd.Series, length: int = 20, std_mult: float = 2.0) -> tuple[pd.Series, pd.Series, pd.Series]:
    mid = series.rolling(length).mean()
    std = series.rolling(length).std(ddof=0)
    upper = mid + std_mult * std
    lower = mid - std_mult * std
    return mid, upper, lower


def profit_factor(pnls: Iterable[float]) -> float:
    gains = sum(max(x, 0.0) for x in pnls)
    losses = -sum(min(x, 0.0) for x in pnls)
    if losses == 0:
        return 999.0 if gains > 0 else 0.0
    return gains / losses


def sharpe(pnls: List[float]) -> float:
    if len(pnls) < 2:
        return 0.0
    arr = np.array(pnls, dtype=float)
    std = arr.std(ddof=1)
    if std == 0:
        return 0.0
    return float(arr.mean() / std * math.sqrt(252))


def max_drawdown_from_pnls(pnls: List[float], initial: float = 10000.0) -> float:
    equity = initial
    peak = initial
    max_dd = 0.0
    for pnl in pnls:
        equity *= 1.0 + pnl / 100.0
        peak = max(peak, equity)
        max_dd = max(max_dd, (peak - equity) / peak if peak else 0.0)
    return max_dd * 100.0


def bootstrap_monte_carlo(pnls: List[float], sims: int = BOOTSTRAP_SIMS) -> Dict[str, float]:
    if not pnls:
        return {
            "pct_profitable": 0.0,
            "ruin_prob_20dd": 0.0,
            "mean_return_p5": 0.0,
            "mean_return_p50": 0.0,
            "mean_return_p95": 0.0,
        }

    arr = np.array(pnls, dtype=float)
    finals = np.empty(sims)
    dds = np.empty(sims)
    for i in range(sims):
        boot = np.random.choice(arr, size=len(arr), replace=True)
        finals[i] = boot.sum()
        dds[i] = max_drawdown_from_pnls(boot.tolist())

    return {
        "pct_profitable": round(float(np.mean(finals > 0) * 100.0), 1),
        "ruin_prob_20dd": round(float(np.mean(dds >= 20.0) * 100.0), 1),
        "mean_return_p5": round(float(np.percentile(finals, 5)), 2),
        "mean_return_p50": round(float(np.percentile(finals, 50)), 2),
        "mean_return_p95": round(float(np.percentile(finals, 95)), 2),
    }


def summarize_trades(trades: List[Trade]) -> Dict[str, float | int]:
    pnls = [t.pnl_pct for t in trades]
    wins = sum(1 for x in pnls if x > 0)
    return {
        "trades": len(trades),
        "win_rate": round(wins / len(trades) * 100.0, 1) if trades else 0.0,
        "profit_factor": round(profit_factor(pnls), 3),
        "avg_pnl_pct": round(float(np.mean(pnls)), 3) if trades else 0.0,
        "total_pnl_pct": round(float(np.sum(pnls)), 2) if trades else 0.0,
        "sharpe": round(sharpe(pnls), 3) if trades else 0.0,
        "max_drawdown_pct": round(max_drawdown_from_pnls(pnls), 2) if trades else 0.0,
        "avg_bars_held": round(float(np.mean([t.bars_held for t in trades])), 1) if trades else 0.0,
    }


def split_ranges(df: pd.DataFrame) -> Dict[str, tuple[int, int]]:
    n = len(df)
    a = int(n * 0.70)
    b = int(n * 0.85)
    return {
        "is": (0, a),
        "oos": (a, b),
        "holdout": (b, n),
    }


def backtest_bear_rsi_exhaustion_short(df: pd.DataFrame, symbol: str, split: str) -> List[Trade]:
    data = df.copy()
    data["ema50"] = ema(data["Close"], 50)
    data["ema200"] = ema(data["Close"], 200)
    data["rsi2"] = rsi(data["Close"], 2)
    _, bb_upper, _ = bollinger(data["Close"], 20, 2.0)
    data["bb_upper"] = bb_upper
    data["atr14"] = atr(data, 14)
    data["adx14"] = adx(data, 14)

    trades: List[Trade] = []
    pos = 0
    entry_price = 0.0
    entry_idx = 0
    stop = 0.0
    target = 0.0

    for i in range(210, len(data)):
        close = float(data["Close"].iloc[i])
        if pos == -1:
            bars = i - entry_idx
            if close <= target or close >= stop or bars >= 6 or data["rsi2"].iloc[i] < 25:
                pnl = (entry_price - close) / entry_price * 100.0
                trades.append(
                    Trade(symbol, "bear_rsi_exhaustion_short", str(data.index[entry_idx].date()), str(data.index[i].date()), "short", round(pnl, 4), bars, "target_or_stop", split)
                )
                pos = 0
            continue

        bear_trend = close < float(data["ema200"].iloc[i]) and float(data["ema50"].iloc[i]) < float(data["ema200"].iloc[i])
        overbought = float(data["rsi2"].iloc[i]) > 92
        rejection = close < float(data["Close"].iloc[i - 1]) and float(data["High"].iloc[i]) >= float(data["bb_upper"].iloc[i])
        trend_ok = float(data["adx14"].iloc[i]) >= 18
        atr_val = float(data["atr14"].iloc[i])

        if bear_trend and overbought and rejection and trend_ok and atr_val > 0:
            pos = -1
            entry_price = close
            entry_idx = i
            stop = close + 1.25 * atr_val
            target = close - 1.75 * atr_val

    return trades


def backtest_trend_filtered_macd_pullback(df: pd.DataFrame, symbol: str, split: str) -> List[Trade]:
    data = df.copy()
    data["ema20"] = ema(data["Close"], 20)
    data["ema50"] = ema(data["Close"], 50)
    data["ema200"] = ema(data["Close"], 200)
    data["macd_hist"] = macd_hist(data["Close"])
    data["atr14"] = atr(data, 14)
    data["rsi14"] = rsi(data["Close"], 14)

    trades: List[Trade] = []
    pos = 0
    entry_price = 0.0
    entry_idx = 0
    stop = 0.0
    target = 0.0

    for i in range(210, len(data)):
        close = float(data["Close"].iloc[i])
        hist = float(data["macd_hist"].iloc[i])
        prev_hist = float(data["macd_hist"].iloc[i - 1])
        atr_val = float(data["atr14"].iloc[i])
        if atr_val <= 0:
            continue

        if pos != 0:
            bars = i - entry_idx
            if (pos == 1 and (close >= target or close <= stop or bars >= 12 or hist < 0)) or (
                pos == -1 and (close <= target or close >= stop or bars >= 12 or hist > 0)
            ):
                pnl = ((close - entry_price) / entry_price * 100.0) * pos
                trades.append(
                    Trade(symbol, "trend_filtered_macd_pullback", str(data.index[entry_idx].date()), str(data.index[i].date()), "long" if pos == 1 else "short", round(pnl, 4), bars, "target_or_stop", split)
                )
                pos = 0
            continue

        uptrend = close > float(data["ema200"].iloc[i]) and float(data["ema50"].iloc[i]) > float(data["ema200"].iloc[i])
        downtrend = close < float(data["ema200"].iloc[i]) and float(data["ema50"].iloc[i]) < float(data["ema200"].iloc[i])
        pullback_long = close <= float(data["ema20"].iloc[i]) * 1.01 and float(data["rsi14"].iloc[i]) < 58
        pullback_short = close >= float(data["ema20"].iloc[i]) * 0.99 and float(data["rsi14"].iloc[i]) > 42
        bull_cross = prev_hist <= 0 < hist
        bear_cross = prev_hist >= 0 > hist

        if uptrend and bull_cross and pullback_long:
            pos = 1
            entry_price = close
            entry_idx = i
            stop = close - 1.5 * atr_val
            target = close + 2.2 * atr_val
        elif downtrend and bear_cross and pullback_short:
            pos = -1
            entry_price = close
            entry_idx = i
            stop = close + 1.5 * atr_val
            target = close - 2.2 * atr_val

    return trades


def backtest_forex_rsi2_plus(df: pd.DataFrame, symbol: str, split: str) -> List[Trade]:
    data = df.copy()
    data["ema10"] = ema(data["Close"], 10)
    data["ema200"] = ema(data["Close"], 200)
    data["rsi2"] = rsi(data["Close"], 2)
    data["atr14"] = atr(data, 14)
    data["adx14"] = adx(data, 14)

    trades: List[Trade] = []
    pos = 0
    entry_price = 0.0
    entry_idx = 0
    stop = 0.0

    for i in range(210, len(data)):
        close = float(data["Close"].iloc[i])
        atr_val = float(data["atr14"].iloc[i])
        if atr_val <= 0:
            continue

        if pos != 0:
            bars = i - entry_idx
            ema10v = float(data["ema10"].iloc[i])
            rsi2v = float(data["rsi2"].iloc[i])
            exit_long = pos == 1 and (close >= ema10v or close <= stop or bars >= 5 or rsi2v > 65)
            exit_short = pos == -1 and (close <= ema10v or close >= stop or bars >= 5 or rsi2v < 35)
            if exit_long or exit_short:
                pnl = ((close - entry_price) / entry_price * 100.0) * pos
                trades.append(
                    Trade(symbol, "forex_rsi2_plus", str(data.index[entry_idx].date()), str(data.index[i].date()), "long" if pos == 1 else "short", round(pnl, 4), bars, "mean_reversion_exit", split)
                )
                pos = 0
            continue

        adx_ok = float(data["adx14"].iloc[i]) < 32
        ema200v = float(data["ema200"].iloc[i])
        rsi2v = float(data["rsi2"].iloc[i])
        if close > ema200v and rsi2v < 8 and adx_ok:
            pos = 1
            entry_price = close
            entry_idx = i
            stop = close - 1.1 * atr_val
        elif close < ema200v and rsi2v > 92 and adx_ok:
            pos = -1
            entry_price = close
            entry_idx = i
            stop = close + 1.1 * atr_val

    return trades


def backtest_equity_relative_strength_pullback(df: pd.DataFrame, symbol: str, split: str) -> List[Trade]:
    data = df.copy()
    data["ema20"] = ema(data["Close"], 20)
    data["ema50"] = ema(data["Close"], 50)
    data["ema200"] = ema(data["Close"], 200)
    data["rsi3"] = rsi(data["Close"], 3)
    data["atr14"] = atr(data, 14)
    momentum_63 = data["Close"].pct_change(63)
    data["mom63"] = momentum_63

    trades: List[Trade] = []
    in_trade = False
    entry_price = 0.0
    entry_idx = 0
    stop = 0.0
    target = 0.0

    for i in range(210, len(data)):
        close = float(data["Close"].iloc[i])
        atr_val = float(data["atr14"].iloc[i])
        if atr_val <= 0:
            continue

        if in_trade:
            bars = i - entry_idx
            if close >= target or close <= stop or bars >= 10 or close > float(data["ema20"].iloc[i]):
                pnl = (close - entry_price) / entry_price * 100.0
                trades.append(
                    Trade(symbol, "equity_relative_strength_pullback", str(data.index[entry_idx].date()), str(data.index[i].date()), "long", round(pnl, 4), bars, "trend_pullback_exit", split)
                )
                in_trade = False
            continue

        strong_trend = close > float(data["ema200"].iloc[i]) and float(data["ema50"].iloc[i]) > float(data["ema200"].iloc[i])
        strong_momentum = float(data["mom63"].iloc[i]) > 0.05
        pullback = float(data["rsi3"].iloc[i]) < 18 and close < float(data["ema20"].iloc[i])
        if strong_trend and strong_momentum and pullback:
            in_trade = True
            entry_price = close
            entry_idx = i
            stop = close - 1.35 * atr_val
            target = close + 2.1 * atr_val

    return trades


STRATEGIES: Dict[str, Dict[str, object]] = {
    "bear_rsi_exhaustion_short": {
        "symbols": MULTI_ASSET_SYMBOLS,
        "runner": backtest_bear_rsi_exhaustion_short,
        "thesis": "Rehab `rsi_overbought` by only shorting overbought rallies inside confirmed downtrends.",
    },
    "trend_filtered_macd_pullback": {
        "symbols": MULTI_ASSET_SYMBOLS,
        "runner": backtest_trend_filtered_macd_pullback,
        "thesis": "Rehab `macd_crossover` by forcing higher-timeframe trend alignment and pullback entry.",
    },
    "forex_rsi2_plus": {
        "symbols": FOREX_SYMBOLS,
        "runner": backtest_forex_rsi2_plus,
        "thesis": "Scarcity amplifier for `forex_rsi2_mean_reversion` with regime and trend-side filters.",
    },
    "equity_relative_strength_pullback": {
        "symbols": EQUITY_SYMBOLS,
        "runner": backtest_equity_relative_strength_pullback,
        "thesis": "Scarcity amplifier for sparse equity winners by buying high-RS pullbacks in established trends.",
    },
}


def run_strategy(
    strategy_name: str,
    runner: Callable[[pd.DataFrame, str, str], List[Trade]],
    symbols: List[str],
) -> Dict[str, object]:
    per_symbol: Dict[str, object] = {}
    all_trades: List[Trade] = []
    split_rollup: Dict[str, List[Trade]] = {"is": [], "oos": [], "holdout": []}

    for symbol in symbols:
        df = fetch_data(symbol)
        if len(df) < 260:
            continue

        symbol_trades: List[Trade] = []
        for split_name, (start, end) in split_ranges(df).items():
            context_start = max(0, start - 260)
            split_df = df.iloc[context_start:end].copy()
            if len(split_df) < 220:
                continue
            split_start = str(df.index[start].date())
            split_end = str(df.index[end - 1].date())
            trades = [
                t for t in runner(split_df, symbol, split_name)
                if split_start <= t.entry_date <= split_end
            ]
            split_rollup[split_name].extend(trades)
            symbol_trades.extend(trades)
        all_trades.extend(symbol_trades)
        per_symbol[symbol] = summarize_trades(symbol_trades)

    result = {
        "per_symbol": per_symbol,
        "overall": summarize_trades(all_trades),
        "by_split": {k: summarize_trades(v) for k, v in split_rollup.items()},
        "monte_carlo": bootstrap_monte_carlo([t.pnl_pct for t in all_trades]),
        "sample_trades": [t.__dict__ for t in all_trades[-10:]],
    }
    return result


def render_markdown(results: Dict[str, object]) -> str:
    lines = [
        "# APR 2026 Rehab Pack Results",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "Protocol alignment:",
        "- 70/15/15 time split per symbol (`is` / `oos` / `holdout`).",
        f"- Bootstrap Monte Carlo: {BOOTSTRAP_SIMS} resamples per strategy.",
        "- Focused on rehab for weak families and scarcity expansion for sparse winners.",
        "",
    ]
    for name, payload in results.items():
        thesis = STRATEGIES[name]["thesis"]
        overall = payload["overall"]
        mc = payload["monte_carlo"]
        lines.extend(
            [
                f"## {name}",
                "",
                f"Thesis: {thesis}",
                "",
                f"- Trades: {overall['trades']}",
                f"- Win rate: {overall['win_rate']}%",
                f"- Profit factor: {overall['profit_factor']}",
                f"- Total PnL: {overall['total_pnl_pct']}%",
                f"- Sharpe: {overall['sharpe']}",
                f"- Max drawdown: {overall['max_drawdown_pct']}%",
                f"- Monte Carlo profitable: {mc['pct_profitable']}%",
                f"- Monte Carlo ruin >=20% DD: {mc['ruin_prob_20dd']}%",
                "",
                "| Split | Trades | WR | PF | Total PnL |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for split_name, split_stats in payload["by_split"].items():
            lines.append(
                f"| {split_name} | {split_stats['trades']} | {split_stats['win_rate']}% | {split_stats['profit_factor']} | {split_stats['total_pnl_pct']}% |"
            )
        lines.append("")
    return "\n".join(lines)


def main() -> Dict[str, object]:
    results: Dict[str, object] = {}
    for strategy_name, config in STRATEGIES.items():
        results[strategy_name] = run_strategy(
            strategy_name,
            config["runner"],  # type: ignore[arg-type]
            list(config["symbols"]),  # type: ignore[arg-type]
        )

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(render_markdown(results), encoding="utf-8")
    print(json.dumps(results, indent=2))
    print(f"\nSaved {OUT_JSON}")
    print(f"Saved {OUT_MD}")
    return results


if __name__ == "__main__":
    main()
