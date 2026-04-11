"""
Futures event-driven backtester with realistic execution assumptions.

Key properties:
- No look-ahead: entries use next-bar open from prior-bar signal
- Contract-aware economics (tick size, multiplier, commissions)
- Adverse slippage on both entry and exit
- Volatility-scaled TP/SL from ATR
- Conservative intrabar resolution (if TP and SL both touched: SL first)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf


MICRO_FUTURES_TO_STANDARD = {
    "MES=F": "ES=F",
    "MNQ=F": "NQ=F",
    "MYM=F": "YM=F",
    "M2K=F": "RTY=F",
    "MES": "ES=F",
    "MNQ": "NQ=F",
    "MYM": "YM=F",
    "M2K": "RTY=F",
}


@dataclass(frozen=True)
class FuturesContractSpec:
    symbol: str
    multiplier: float
    tick_size: float
    tick_value: float
    exchange: str


CONTRACT_SPECS: dict[str, FuturesContractSpec] = {
    "ES=F": FuturesContractSpec("ES=F", multiplier=50.0, tick_size=0.25, tick_value=12.5, exchange="CME"),
    "MES=F": FuturesContractSpec("MES=F", multiplier=5.0, tick_size=0.25, tick_value=1.25, exchange="CME"),
    "NQ=F": FuturesContractSpec("NQ=F", multiplier=20.0, tick_size=0.25, tick_value=5.0, exchange="CME"),
    "MNQ=F": FuturesContractSpec("MNQ=F", multiplier=2.0, tick_size=0.25, tick_value=0.5, exchange="CME"),
    "YM=F": FuturesContractSpec("YM=F", multiplier=5.0, tick_size=1.0, tick_value=5.0, exchange="CBOT"),
    "MYM=F": FuturesContractSpec("MYM=F", multiplier=0.5, tick_size=1.0, tick_value=0.5, exchange="CBOT"),
    "RTY=F": FuturesContractSpec("RTY=F", multiplier=50.0, tick_size=0.10, tick_value=5.0, exchange="CME"),
    "M2K=F": FuturesContractSpec("M2K=F", multiplier=5.0, tick_size=0.10, tick_value=0.5, exchange="CME"),
}


@dataclass
class FuturesBacktestConfig:
    initial_equity: float = 100_000.0
    risk_pct: float = 0.01
    atr_window: int = 14
    tp_atr_mult: float = 2.0
    sl_atr_mult: float = 1.0
    slippage_ticks: float = 1.0
    commission_per_side: float = 0.85
    max_holding_bars: int = 20
    signal_short_window: int = 20
    signal_long_window: int = 50


def _canonical_symbol(symbol: str) -> str:
    sym = str(symbol or "").upper().strip()
    return MICRO_FUTURES_TO_STANDARD.get(sym, sym)


def _contract_spec(symbol: str) -> FuturesContractSpec:
    sym = str(symbol or "").upper().strip()
    if sym in CONTRACT_SPECS:
        return CONTRACT_SPECS[sym]
    canonical = _canonical_symbol(sym)
    if canonical in CONTRACT_SPECS:
        return CONTRACT_SPECS[canonical]
    return FuturesContractSpec(canonical, multiplier=50.0, tick_size=0.25, tick_value=12.5, exchange="CME")


def download_futures_ohlcv(
    symbol: str,
    start: str = "2015-01-01",
    end: str = "2024-12-31",
    interval: str = "1d",
) -> pd.DataFrame:
    requested = str(symbol or "").upper().strip()
    canonical = _canonical_symbol(requested)
    raw = yf.download(canonical, start=start, end=end, interval=interval, auto_adjust=False, progress=False)
    if raw is None or len(raw) == 0:
        return pd.DataFrame()
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    out = raw.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
    needed = ["open", "high", "low", "close", "volume"]
    out = out[[c for c in needed if c in out.columns]].copy()
    out = out.dropna()
    out["requested_symbol"] = requested
    out["canonical_symbol"] = canonical
    return out


def _true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    hl = df["high"] - df["low"]
    hc = (df["high"] - prev_close).abs()
    lc = (df["low"] - prev_close).abs()
    return pd.concat([hl, hc, lc], axis=1).max(axis=1)


def _build_signal(df: pd.DataFrame, short_window: int, long_window: int) -> pd.Series:
    ma_s = df["close"].rolling(short_window).mean()
    ma_l = df["close"].rolling(long_window).mean()
    sig = pd.Series(0, index=df.index, dtype=int)
    sig = sig.where(~(ma_s > ma_l), 1)
    sig = sig.where(~(ma_s < ma_l), -1)
    return sig


def _adverse_fill(price: float, direction: int, tick: float, ticks: float, is_entry: bool) -> float:
    slip = tick * ticks
    if is_entry:
        return price + slip if direction > 0 else price - slip
    return price - slip if direction > 0 else price + slip


def backtest_on_ohlcv(
    df: pd.DataFrame,
    symbol: str,
    cfg: FuturesBacktestConfig | None = None,
    short_window: int | None = None,
    long_window: int | None = None,
) -> dict[str, Any]:
    cfg = cfg or FuturesBacktestConfig()
    if df is None or len(df) < max(cfg.signal_long_window, cfg.atr_window) + 5:
        return {"error": "insufficient_data"}

    short_w = int(short_window or cfg.signal_short_window)
    long_w = int(long_window or cfg.signal_long_window)
    if short_w >= long_w:
        return {"error": "invalid_ma_windows"}

    spec = _contract_spec(symbol)
    work = df.copy()
    work["tr"] = _true_range(work)
    work["atr"] = work["tr"].rolling(cfg.atr_window).mean()
    work["signal"] = _build_signal(work, short_w, long_w)
    work["position_signal"] = work["signal"].shift(1).fillna(0).astype(int)
    work = work.dropna(subset=["open", "high", "low", "close", "atr"])
    if len(work) < long_w + 3:
        return {"error": "insufficient_post_feature_rows"}

    equity = float(cfg.initial_equity)
    realized_pnl = 0.0
    open_pos: dict[str, Any] | None = None
    equity_rows: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []

    for idx, row in work.iterrows():
        current_open = float(row["open"])
        current_high = float(row["high"])
        current_low = float(row["low"])
        current_close = float(row["close"])
        current_atr = float(row["atr"])
        next_dir = int(row["position_signal"])

        if open_pos is not None:
            direction = int(open_pos["direction"])
            tp = float(open_pos["tp"])
            sl = float(open_pos["sl"])
            hit_tp = (current_high >= tp) if direction > 0 else (current_low <= tp)
            hit_sl = (current_low <= sl) if direction > 0 else (current_high >= sl)

            exit_reason = None
            raw_exit = None
            if hit_tp and hit_sl:
                raw_exit = sl
                exit_reason = "sl_first_same_bar"
            elif hit_sl:
                raw_exit = sl
                exit_reason = "stop_loss"
            elif hit_tp:
                raw_exit = tp
                exit_reason = "take_profit"
            elif int(open_pos["bars_held"]) >= int(cfg.max_holding_bars):
                raw_exit = current_close
                exit_reason = "max_hold"
            elif next_dir != 0 and next_dir != direction:
                raw_exit = current_close
                exit_reason = "signal_flip"

            if raw_exit is not None:
                fill_exit = _adverse_fill(raw_exit, direction, spec.tick_size, cfg.slippage_ticks, is_entry=False)
                qty = int(open_pos["qty"])
                entry = float(open_pos["entry_fill"])
                points = (fill_exit - entry) * direction
                gross = points * spec.multiplier * qty
                commission = 2.0 * cfg.commission_per_side * qty
                pnl = gross - commission
                realized_pnl += pnl
                equity = cfg.initial_equity + realized_pnl
                notion = max(abs(entry * spec.multiplier * qty), 1e-9)
                trades.append(
                    {
                        "symbol": symbol,
                        "entry_date": str(open_pos["entry_time"]),
                        "exit_date": str(idx),
                        "direction": direction,
                        "qty": qty,
                        "entry_price": round(entry, 6),
                        "exit_price": round(fill_exit, 6),
                        "pnl_dollar": round(pnl, 2),
                        "pnl_pct": round((pnl / notion) * 100.0, 6),
                        "exit_reason": exit_reason,
                        "tp": round(tp, 6),
                        "sl": round(sl, 6),
                        "risk_reward": round(float(open_pos["rr"]), 4),
                        "bars_held": int(open_pos["bars_held"]),
                    }
                )
                open_pos = None
            else:
                open_pos["bars_held"] = int(open_pos["bars_held"]) + 1

        if open_pos is None and next_dir in (-1, 1):
            entry_fill = _adverse_fill(current_open, next_dir, spec.tick_size, cfg.slippage_ticks, is_entry=True)
            tp_dist = cfg.tp_atr_mult * current_atr
            sl_dist = cfg.sl_atr_mult * current_atr
            if sl_dist <= 0:
                continue
            tp = entry_fill + tp_dist if next_dir > 0 else entry_fill - tp_dist
            sl = entry_fill - sl_dist if next_dir > 0 else entry_fill + sl_dist
            rr = tp_dist / sl_dist if sl_dist > 0 else 0.0
            if rr < 1.0:
                continue
            risk_dollar = max(equity * cfg.risk_pct, 0.0)
            risk_per_contract = sl_dist * spec.multiplier
            if risk_per_contract <= 0:
                continue
            qty = int(np.floor(risk_dollar / risk_per_contract))
            if qty < 1:
                continue
            open_pos = {
                "direction": next_dir,
                "qty": qty,
                "entry_fill": entry_fill,
                "entry_time": idx,
                "tp": tp,
                "sl": sl,
                "bars_held": 0,
                "rr": rr,
            }

        if open_pos is None:
            mark_equity = cfg.initial_equity + realized_pnl
        else:
            direction = int(open_pos["direction"])
            qty = int(open_pos["qty"])
            entry = float(open_pos["entry_fill"])
            unreal_points = (current_close - entry) * direction
            unreal = unreal_points * spec.multiplier * qty
            mark_equity = cfg.initial_equity + realized_pnl + unreal
        equity_rows.append({"timestamp": idx, "equity": mark_equity})

    if open_pos is not None:
        last_idx = work.index[-1]
        last_close = float(work.iloc[-1]["close"])
        direction = int(open_pos["direction"])
        fill_exit = _adverse_fill(last_close, direction, spec.tick_size, cfg.slippage_ticks, is_entry=False)
        qty = int(open_pos["qty"])
        entry = float(open_pos["entry_fill"])
        points = (fill_exit - entry) * direction
        gross = points * spec.multiplier * qty
        commission = 2.0 * cfg.commission_per_side * qty
        pnl = gross - commission
        realized_pnl += pnl
        equity = cfg.initial_equity + realized_pnl
        notion = max(abs(entry * spec.multiplier * qty), 1e-9)
        trades.append(
            {
                "symbol": symbol,
                "entry_date": str(open_pos["entry_time"]),
                "exit_date": str(last_idx),
                "direction": direction,
                "qty": qty,
                "entry_price": round(entry, 6),
                "exit_price": round(fill_exit, 6),
                "pnl_dollar": round(pnl, 2),
                "pnl_pct": round((pnl / notion) * 100.0, 6),
                "exit_reason": "end_of_backtest",
                "tp": round(float(open_pos["tp"]), 6),
                "sl": round(float(open_pos["sl"]), 6),
                "risk_reward": round(float(open_pos["rr"]), 4),
                "bars_held": int(open_pos["bars_held"]),
            }
        )

    eq_df = pd.DataFrame(equity_rows).drop_duplicates(subset=["timestamp"]).set_index("timestamp").sort_index()
    if eq_df.empty:
        return {"error": "no_equity_series"}
    daily_returns = eq_df["equity"].pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    trade_df = pd.DataFrame(trades)

    total_return = float((eq_df["equity"].iloc[-1] / eq_df["equity"].iloc[0]) - 1.0)
    sharpe = 0.0
    if len(daily_returns) > 1 and float(daily_returns.std()) > 0:
        sharpe = float((daily_returns.mean() / daily_returns.std()) * np.sqrt(252))
    max_dd = 0.0
    peak = eq_df["equity"].cummax()
    dd = (eq_df["equity"] - peak) / peak
    if len(dd) > 0:
        max_dd = float(abs(dd.min()))

    wins = 0
    profit_factor = 0.0
    if not trade_df.empty:
        wins = int((trade_df["pnl_dollar"] > 0).sum())
        gross_profit = float(trade_df.loc[trade_df["pnl_dollar"] > 0, "pnl_dollar"].sum())
        gross_loss = float(abs(trade_df.loc[trade_df["pnl_dollar"] <= 0, "pnl_dollar"].sum()))
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float("inf")

    return {
        "symbol_requested": str(symbol).upper(),
        "symbol_canonical": _canonical_symbol(symbol),
        "contract_spec": {
            "symbol": spec.symbol,
            "multiplier": spec.multiplier,
            "tick_size": spec.tick_size,
            "tick_value": spec.tick_value,
            "exchange": spec.exchange,
        },
        "config": {
            "initial_equity": cfg.initial_equity,
            "risk_pct": cfg.risk_pct,
            "atr_window": cfg.atr_window,
            "tp_atr_mult": cfg.tp_atr_mult,
            "sl_atr_mult": cfg.sl_atr_mult,
            "slippage_ticks": cfg.slippage_ticks,
            "commission_per_side": cfg.commission_per_side,
            "max_holding_bars": cfg.max_holding_bars,
            "signal_short_window": short_w,
            "signal_long_window": long_w,
        },
        "summary": {
            "n_bars": int(len(work)),
            "n_trades": int(len(trades)),
            "win_rate": float((wins / len(trades)) if trades else 0.0),
            "profit_factor": float(profit_factor if np.isfinite(profit_factor) else 999.0),
            "total_return_pct": float(total_return * 100.0),
            "sharpe": sharpe,
            "max_drawdown_pct": float(max_dd * 100.0),
            "final_equity": float(eq_df["equity"].iloc[-1]),
        },
        "trades": trades,
        "equity_curve": eq_df["equity"],
        "daily_returns": daily_returns,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def backtest_ma_crossover_futures(
    symbol: str = "ES=F",
    start: str = "2015-01-01",
    end: str = "2024-12-31",
    interval: str = "1d",
    cfg: FuturesBacktestConfig | None = None,
    short_window: int | None = None,
    long_window: int | None = None,
) -> dict[str, Any]:
    data = download_futures_ohlcv(symbol=symbol, start=start, end=end, interval=interval)
    if data is None or data.empty:
        return {"error": f"no_data_for_symbol:{symbol}"}
    return backtest_on_ohlcv(
        data,
        symbol=symbol,
        cfg=cfg,
        short_window=short_window,
        long_window=long_window,
    )
