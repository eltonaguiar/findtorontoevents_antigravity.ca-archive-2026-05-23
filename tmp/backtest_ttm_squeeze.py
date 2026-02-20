import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats


def sma(series, n):
    return series.rolling(n).mean()

def std_dev(series, n):
    return series.rolling(n).std(ddof=0)

def atr(high, low, close, n):
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(n).mean()

def highest(series, n):
    return series.rolling(n).max()

def lowest(series, n):
    return series.rolling(n).min()

def linreg_value(series, n):
    result = pd.Series(np.nan, index=series.index)
    vals = series.values
    for i in range(n - 1, len(vals)):
        window = vals[i - n + 1 : i + 1]
        if np.any(np.isnan(window)):
            continue
        x = np.arange(n)
        slope, intercept, _, _, _ = stats.linregress(x, window)
        result.iloc[i] = intercept + slope * (n - 1)
    return result


def compute_ttm_squeeze(df, bb_len=20, bb_mult=2.0, kc_len=20, kc_mult=1.5, mom_len=20, atr_len=14):
    df = df.copy()
    mid_bb = sma(df["Close"], bb_len)
    bb_std = std_dev(df["Close"], bb_len)
    df["BB_upper"] = mid_bb + bb_mult * bb_std
    df["BB_lower"] = mid_bb - bb_mult * bb_std
    mid_kc = sma(df["Close"], kc_len)
    kc_atr = atr(df["High"], df["Low"], df["Close"], kc_len)
    df["KC_upper"] = mid_kc + kc_mult * kc_atr
    df["KC_lower"] = mid_kc - kc_mult * kc_atr
    df["squeeze_on"] = (df["BB_lower"] > df["KC_lower"]) & (df["BB_upper"] < df["KC_upper"])
    df["squeeze_fire"] = df["squeeze_on"].shift(1).fillna(False) & ~df["squeeze_on"]
    hh = highest(df["High"], mom_len)
    ll = lowest(df["Low"], mom_len)
    s = sma(df["Close"], mom_len)
    delta = df["Close"] - (hh + ll + s) / 3.0
    df["momentum"] = linreg_value(delta, mom_len)
    df["mom_rising"] = df["momentum"] > df["momentum"].shift(1)
    df["mom_falling"] = df["momentum"] < df["momentum"].shift(1)
    df["ATR14"] = atr(df["High"], df["Low"], df["Close"], atr_len)
    return df


def backtest_ttm_squeeze(df, atr_sl_mult=2.0):
    trades = []
    position = 0
    entry_price = 0.0
    stop_loss = 0.0
    entry_idx = None
    equity = [1.0]
    prev_eq = 1.0

    for i in range(1, len(df)):
        row = df.iloc[i]
        close = row["Close"]
        mom = row["momentum"]

        if pd.isna(mom) or pd.isna(row["ATR14"]):
            equity.append(prev_eq)
            continue

        exit_reason = None
        pnl_pct = 0.0

        if position == 1:
            if close <= stop_loss:
                pnl_pct = (stop_loss - entry_price) / entry_price
                exit_reason = "SL"
            elif mom <= 0 or not row["mom_rising"]:
                pnl_pct = (close - entry_price) / entry_price
                exit_reason = "MOM_EXIT"
            if exit_reason:
                trades.append({"entry_idx": entry_idx, "exit_idx": i, "direction": "LONG",
                    "entry": entry_price, "exit": close if exit_reason != "SL" else stop_loss,
                    "pnl_pct": pnl_pct, "reason": exit_reason})
                prev_eq *= (1 + pnl_pct)
                position = 0

        elif position == -1:
            if close >= stop_loss:
                pnl_pct = (entry_price - stop_loss) / entry_price
                exit_reason = "SL"
            elif mom >= 0 or not row["mom_falling"]:
                pnl_pct = (entry_price - close) / entry_price
                exit_reason = "MOM_EXIT"
            if exit_reason:
                trades.append({"entry_idx": entry_idx, "exit_idx": i, "direction": "SHORT",
                    "entry": entry_price, "exit": close if exit_reason != "SL" else stop_loss,
                    "pnl_pct": pnl_pct, "reason": exit_reason})
                prev_eq *= (1 + pnl_pct)
                position = 0

        if position == 0:
            squeeze_fire = row["squeeze_fire"]
            if squeeze_fire and mom > 0 and row["mom_rising"]:
                position = 1
                entry_price = close
                stop_loss = close - atr_sl_mult * row["ATR14"]
                entry_idx = i
            elif squeeze_fire and mom < 0 and row["mom_falling"]:
                position = -1
                entry_price = close
                stop_loss = close + atr_sl_mult * row["ATR14"]
                entry_idx = i

        equity.append(prev_eq)

    if position != 0:
        close = df.iloc[-1]["Close"]
        if position == 1:
            pnl_pct = (close - entry_price) / entry_price
            direction = "LONG"
        else:
            pnl_pct = (entry_price - close) / entry_price
            direction = "SHORT"
        trades.append({"entry_idx": entry_idx, "exit_idx": len(df) - 1, "direction": direction,
            "entry": entry_price, "exit": close, "pnl_pct": pnl_pct, "reason": "END"})
        prev_eq *= (1 + pnl_pct)
        equity[-1] = prev_eq

    return trades, pd.Series(equity, index=df.index[:len(equity)])


def compute_metrics(trades, equity, periods_per_year):
    if not trades:
        return {"total_trades": 0, "wins": 0, "losses": 0, "win_rate": 0,
                "total_return_pct": 0, "avg_trade_pct": 0, "profit_factor": 0,
                "max_drawdown_pct": 0, "sharpe_ratio": 0, "p_value": 1.0}
    pnls = [t["pnl_pct"] for t in trades]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]
    total_return = float(equity.iloc[-1] / equity.iloc[0] - 1)
    win_rate = len(wins) / len(pnls) * 100 if pnls else 0
    avg_trade = np.mean(pnls) * 100
    gross_profit = sum(wins) if wins else 0
    gross_loss = abs(sum(losses)) if losses else 1e-9
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")
    cum_max = equity.cummax()
    drawdown = (equity - cum_max) / cum_max
    max_dd = float(drawdown.min()) * 100
    returns = equity.pct_change().dropna()
    returns = returns.replace([np.inf, -np.inf], 0).fillna(0)
    if returns.std() > 0:
        sharpe = float(returns.mean() / returns.std() * np.sqrt(periods_per_year))
    else:
        sharpe = 0.0
    if len(pnls) >= 2:
        _, p_val = stats.ttest_1samp(pnls, 0)
        p_val = float(p_val)
    else:
        p_val = 1.0
    return {"total_trades": len(pnls), "wins": len(wins), "losses": len(losses),
            "win_rate": round(win_rate, 1), "total_return_pct": round(total_return * 100, 2),
            "avg_trade_pct": round(avg_trade, 2), "profit_factor": round(profit_factor, 3),
            "max_drawdown_pct": round(max_dd, 2), "sharpe_ratio": round(sharpe, 3),
            "p_value": round(p_val, 6)}


def fetch_data(ticker, period, interval):
    print(f"  Fetching {ticker} | period={period} interval={interval} ...")
    df = yf.download(ticker, period=period, interval=interval, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.dropna(inplace=True)
    print(f"  -> {len(df)} bars loaded ({df.index[0]} to {df.index[-1]})")
    return df


def print_trade_log(trades):
    if not trades:
        return
    print()
    print("    #    Dir       Entry        Exit      PnL%  Reason")
    print("  ---  -----  ----------  ----------  --------  ----------")
    for j, t in enumerate(trades, 1):
        d = t["direction"][:5]
        pval = t["pnl_pct"] * 100
        e_price = t["entry"]
        x_price = t["exit"]
        reason = t["reason"]
        print(f"  {j:3d}  {d:>5}  {e_price:10.2f}  {x_price:10.2f}  {pval:+7.2f}%  {reason}")


def print_summary(all_results):
    if not all_results:
        return
    print(f"\n\n{'=' * 80}")
    print("  SUMMARY - TTM Squeeze Backtest Results")
    print(f"{'=' * 80}")
    print()
    print("  Test                         Trades   WR%   Return%   AvgTr%      PF   MaxDD%  Sharpe    p-val")
    print("  ____________________________ ______ ______ _________ ________ _______ ________ _______ ________")
    for r in all_results:
        sig = ""
        if r["p_value"] < 0.01:
            sig = " ***"
        elif r["p_value"] < 0.05:
            sig = " **"
        elif r["p_value"] < 0.10:
            sig = " *"
        rl = r["label"]
        tt = r["total_trades"]
        wr = r["win_rate"]
        tr = r["total_return_pct"]
        at = r["avg_trade_pct"]
        pf = r["profit_factor"]
        md = r["max_drawdown_pct"]
        sr = r["sharpe_ratio"]
        pv = r["p_value"]
        print(f"  {rl:<28} {tt:>6} {wr:>5.1f}% {tr:>+8.2f}% {at:>+7.2f}% {pf:>7.3f} {md:>+7.2f}% {sr:>7.3f} {pv:>7.4f}{sig}")
    print()
    print("  Significance: *** p<0.01 | ** p<0.05 | * p<0.10")
    print("  Strategy: BB(20,2.0) inside KC(20,1.5x ATR) | Momentum LinReg(20) | SL 2x ATR(14)")
    print("  Crypto trades 24/7 -> annualization: 365d (daily) / 8760h (hourly)")
    print()


def main():
    print("=" * 72)
    print("  TTM SQUEEZE BACKTEST - John Carter Volatility Compression")
    print("=" * 72)
    print()

    test_configs = [
        {"ticker": "BTC-USD", "period": "1y",  "interval": "1d", "label": "BTC Daily (1 Year)",    "ann": 365},
        {"ticker": "BTC-USD", "period": "3mo", "interval": "1h", "label": "BTC Hourly (3 Months)", "ann": 365 * 24},
        {"ticker": "ETH-USD", "period": "1y",  "interval": "1d", "label": "ETH Daily (1 Year)",    "ann": 365},
        {"ticker": "ETH-USD", "period": "3mo", "interval": "1h", "label": "ETH Hourly (3 Months)", "ann": 365 * 24},
    ]

    all_results = []

    for cfg in test_configs:
        lbl = cfg["label"]
        sep = "_" * 72
        print(f"\n{sep}")
        print(f"  {lbl}")
        print(f"{sep}")

        try:
            df = fetch_data(cfg["ticker"], cfg["period"], cfg["interval"])
        except Exception as e:
            print(f"  ERROR fetching data: {e}")
            continue

        if len(df) < 50:
            print(f"  Not enough data ({len(df)} bars). Skipping.")
            continue

        df = compute_ttm_squeeze(df)
        squeeze_fires = df["squeeze_fire"].sum()
        squeeze_on_bars = df["squeeze_on"].sum()
        print(f"  Squeeze ON bars: {squeeze_on_bars} | Squeeze fires: {squeeze_fires}")

        trades, equity = backtest_ttm_squeeze(df)
        metrics = compute_metrics(trades, equity, cfg["ann"])
        metrics["label"] = lbl
        all_results.append(metrics)

        tt = metrics["total_trades"]
        w = metrics["wins"]
        lo = metrics["losses"]
        wr = metrics["win_rate"]
        tr_ = metrics["total_return_pct"]
        at = metrics["avg_trade_pct"]
        pf = metrics["profit_factor"]
        md = metrics["max_drawdown_pct"]
        sr = metrics["sharpe_ratio"]
        pv = metrics["p_value"]

        print()
        print(f"  Total Trades:      {tt}  ({w}W / {lo}L)")
        print(f"  Win Rate:          {wr}%")
        print(f"  Total Return:      {tr_}%")
        print(f"  Avg Trade:         {at}%")
        print(f"  Profit Factor:     {pf}")
        print(f"  Max Drawdown:      {md}%")
        print(f"  Sharpe Ratio:      {sr}")
        print(f"  p-value:           {pv}")

        print_trade_log(trades)

    print_summary(all_results)


if __name__ == "__main__":
    main()
