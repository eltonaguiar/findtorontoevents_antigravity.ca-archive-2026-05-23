#!/usr/bin/env python3
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import yfinance as yf
from scipy import stats
from datetime import datetime
import sys


def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1/period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def calc_stochastic(df, k_period=14, d_period=3, smooth_k=3):
    low_min = df["Low"].rolling(window=k_period).min()
    high_max = df["High"].rolling(window=k_period).max()
    raw_k = 100 * (df["Close"] - low_min) / (high_max - low_min + 1e-10)
    k = raw_k.rolling(window=smooth_k).mean()
    d = k.rolling(window=d_period).mean()
    return k, d


def calc_rolling_vwap(df, window=20):
    tp = (df["High"] + df["Low"] + df["Close"]) / 3
    cum_tpv = (tp * df["Volume"]).rolling(window=window).sum()
    cum_vol = df["Volume"].rolling(window=window).sum()
    vwap = cum_tpv / (cum_vol + 1e-10)
    deviation = df["Close"] - vwap
    sd = deviation.rolling(window=window).std()
    return vwap, sd


def calc_intraday_vwap(df):
    tp = (df["High"] + df["Low"] + df["Close"]) / 3
    tpv = tp * df["Volume"]
    dates = df.index.date
    day_change = pd.Series(dates, index=df.index) != pd.Series(dates, index=df.index).shift(1)
    cum_tpv = pd.Series(0.0, index=df.index, dtype=float)
    cum_vol = pd.Series(0.0, index=df.index, dtype=float)
    running_tpv = 0.0
    running_vol = 0.0
    for i in range(len(df)):
        if day_change.iloc[i]:
            running_tpv = 0.0
            running_vol = 0.0
        running_tpv += float(tpv.iloc[i])
        running_vol += float(df["Volume"].iloc[i])
        cum_tpv.iloc[i] = running_tpv
        cum_vol.iloc[i] = running_vol
    vwap = cum_tpv / (cum_vol + 1e-10)
    deviation = df["Close"] - vwap
    sd = deviation.rolling(window=20).std()
    return vwap, sd


def calc_bollinger(df, window=20, num_std=2):
    sma = df["Close"].rolling(window=window).mean()
    std = df["Close"].rolling(window=window).std()
    upper = sma + num_std * std
    lower = sma - num_std * std
    return sma, upper, lower

def backtest_vwap_sd(df, is_intraday=False):
    if is_intraday:
        vwap, sd = calc_intraday_vwap(df)
    else:
        vwap, sd = calc_rolling_vwap(df, window=20)
    rsi = calc_rsi(df["Close"], 14)
    trades = []
    position = 0
    entry_price = 0.0
    entry_idx = None
    for i in range(25, len(df)):
        price = float(df["Close"].iloc[i])
        v = float(vwap.iloc[i])
        s = float(sd.iloc[i])
        r = float(rsi.iloc[i])
        if np.isnan(v) or np.isnan(s) or np.isnan(r) or s < 1e-10:
            continue
        lower2 = v - 2 * s
        upper2 = v + 2 * s
        lower3 = v - 3 * s
        upper3 = v + 3 * s
        upper1 = v + 1 * s
        lower1 = v - 1 * s
        if position == 0:
            if price <= lower2 and r < 35:
                position = 1
                entry_price = price
                entry_idx = i
            elif price >= upper2 and r > 65:
                position = -1
                entry_price = price
                entry_idx = i
        elif position == 1:
            if price >= v or price >= upper1:
                pnl_pct = (price - entry_price) / entry_price * 100
                trades.append({"entry_date": df.index[entry_idx], "exit_date": df.index[i],
                    "side": "LONG", "entry": entry_price, "exit": price,
                    "pnl_pct": pnl_pct, "exit_reason": "TP"})
                position = 0
            elif price <= lower3:
                pnl_pct = (price - entry_price) / entry_price * 100
                trades.append({"entry_date": df.index[entry_idx], "exit_date": df.index[i],
                    "side": "LONG", "entry": entry_price, "exit": price,
                    "pnl_pct": pnl_pct, "exit_reason": "SL"})
                position = 0
        elif position == -1:
            if price <= v or price <= lower1:
                pnl_pct = (entry_price - price) / entry_price * 100
                trades.append({"entry_date": df.index[entry_idx], "exit_date": df.index[i],
                    "side": "SHORT", "entry": entry_price, "exit": price,
                    "pnl_pct": pnl_pct, "exit_reason": "TP"})
                position = 0
            elif price >= upper3:
                pnl_pct = (entry_price - price) / entry_price * 100
                trades.append({"entry_date": df.index[entry_idx], "exit_date": df.index[i],
                    "side": "SHORT", "entry": entry_price, "exit": price,
                    "pnl_pct": pnl_pct, "exit_reason": "SL"})
                position = 0
    return trades

def backtest_triple_filter(df):
    sma, bb_upper, bb_lower = calc_bollinger(df, 20, 2)
    rsi = calc_rsi(df["Close"], 14)
    stoch_k, stoch_d = calc_stochastic(df, 14, 3, 3)
    trades = []
    position = 0
    entry_price = 0.0
    entry_idx = None
    for i in range(25, len(df)):
        price = float(df["Close"].iloc[i])
        r = float(rsi.iloc[i])
        k = float(stoch_k.iloc[i])
        bbl = float(bb_lower.iloc[i])
        if np.isnan(r) or np.isnan(k) or np.isnan(bbl):
            continue
        if position == 0:
            if price < bbl and r < 30 and k < 20:
                position = 1
                entry_price = price
                entry_idx = i
        elif position == 1:
            if r > 50 and k > 50:
                pnl_pct = (price - entry_price) / entry_price * 100
                trades.append({"entry_date": df.index[entry_idx], "exit_date": df.index[i],
                    "side": "LONG", "entry": entry_price, "exit": price,
                    "pnl_pct": pnl_pct, "exit_reason": "RSI+Stoch recovery"})
                position = 0
    return trades

def calc_metrics(trades, label):
    if not trades:
        print()
        print("=" * 70)
        print(f"  {label}")
        print("=" * 70)
        print("  NO TRADES GENERATED")
        return None
    df_trades = pd.DataFrame(trades)
    n = len(df_trades)
    wins = df_trades[df_trades["pnl_pct"] > 0]
    losses = df_trades[df_trades["pnl_pct"] <= 0]
    win_rate = len(wins) / n * 100
    total_return = 1.0
    equity_curve = [1.0]
    for pnl in df_trades["pnl_pct"]:
        total_return *= (1 + pnl / 100)
        equity_curve.append(total_return)
    total_return_pct = (total_return - 1) * 100
    avg_trade = float(df_trades["pnl_pct"].mean())
    avg_win = float(wins["pnl_pct"].mean()) if len(wins) > 0 else 0
    avg_loss = float(abs(losses["pnl_pct"].mean())) if len(losses) > 0 else 0
    gross_profit = float(wins["pnl_pct"].sum()) if len(wins) > 0 else 0
    gross_loss = float(abs(losses["pnl_pct"].sum())) if len(losses) > 0 else 1e-10
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")
    eq = np.array(equity_curve)
    peak = np.maximum.accumulate(eq)
    drawdown = (eq - peak) / peak * 100
    max_dd = float(drawdown.min())
    returns = df_trades["pnl_pct"].values.astype(float)
    if len(returns) > 1 and np.std(returns) > 0:
        sharpe = (np.mean(returns) / np.std(returns)) * np.sqrt(min(n, 252))
    else:
        sharpe = 0.0
    if n >= 2:
        t_stat, p_value = stats.ttest_1samp(returns, 0)
    else:
        t_stat, p_value = 0.0, 1.0
    t_stat = float(t_stat)
    p_value = float(p_value)
    print()
    print("=" * 70)
    print(f"  {label}")
    print("=" * 70)
    print(f"  Total Trades:     {n}")
    print(f"  Wins / Losses:    {len(wins)} / {len(losses)}")
    print(f"  Win Rate:         {win_rate:.1f}%")
    print(f"  Total Return:     {total_return_pct:+.2f}%")
    print(f"  Avg Trade:        {avg_trade:+.3f}%")
    print(f"  Avg Win:          {avg_win:+.3f}%")
    print(f"  Avg Loss:         {avg_loss:.3f}%")
    print(f"  Profit Factor:    {profit_factor:.2f}")
    print(f"  Max Drawdown:     {max_dd:.2f}%")
    print(f"  Sharpe Ratio:     {sharpe:.2f}")
    print(f"  t-stat:           {t_stat:.3f}")
    sig_label = "***" if p_value < 0.01 else "**" if p_value < 0.05 else "*" if p_value < 0.1 else ""
    print(f"  p-value:          {p_value:.6f}  {sig_label}")
    if "exit_reason" in df_trades.columns:
        print()
        print("  Exit Reasons:")
        for reason, count in df_trades["exit_reason"].value_counts().items():
            subset = df_trades[df_trades["exit_reason"] == reason]
            avg_pnl = float(subset["pnl_pct"].mean())
            print(f"    {reason:25s}  {count:3d} trades  avg PnL: {avg_pnl:+.3f}%")
    if n <= 30:
        print()
        hdr = "  {:>3}  {:5}  {:19}  {:19}  {:>10}  {:>10}  {:>8}  {}"
        print(hdr.format("#", "Side", "Entry Date", "Exit Date", "Entry", "Exit", "PnL%", "Reason"))
        print("  ---  -----  -------------------  -------------------  ----------  ----------  --------  ------")
        for j, t in df_trades.iterrows():
            entry_dt = str(t["entry_date"])[:19]
            exit_dt = str(t["exit_date"])[:19]
            row = "  {:3d}  {:5}  {:19}  {:19}  {:10.2f}  {:10.2f}  {:+7.3f}%  {}"
            print(row.format(j+1, t["side"], entry_dt, exit_dt, t["entry"], t["exit"], t["pnl_pct"], t["exit_reason"]))
    return {"trades": n, "win_rate": win_rate, "total_return": total_return_pct,
        "avg_trade": avg_trade, "profit_factor": profit_factor,
        "max_drawdown": max_dd, "sharpe": sharpe, "p_value": p_value}

def fetch_data(ticker, period, interval):
    print(f"  Fetching {ticker} | period={period} | interval={interval} ...", end=" ", flush=True)
    try:
        df = yf.download(ticker, period=period, interval=interval, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        print(f"{len(df)} bars")
        return df
    except Exception as e:
        print(f"FAILED: {e}")
        return None


def main():
    print("=" * 70)
    print("  VWAP SD Band Mean Reversion + BB/RSI/Stoch Triple Filter Backtest")
    print("  Assets: BTC-USD, ETH-USD")
    print("  Timeframes: 1y daily, 3mo hourly")
    dtnow = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"  Run date: {dtnow}")
    print("=" * 70)
    configs = [
        ("BTC-USD", "1y",  "1d", False),
        ("BTC-USD", "3mo", "1h", True),
        ("ETH-USD", "1y",  "1d", False),
        ("ETH-USD", "3mo", "1h", True),
    ]
    all_results = []
    for ticker, period, interval, is_intraday in configs:
        tf_label = "Daily 1Y" if interval == "1d" else "Hourly 3M"
        print()
        print("_" * 70)
        print(f"  {ticker} | {tf_label}")
        print("_" * 70)
        df = fetch_data(ticker, period, interval)
        if df is None or len(df) < 30:
            print("  Insufficient data, skipping.")
            continue
        trades_vwap = backtest_vwap_sd(df, is_intraday=is_intraday)
        r1 = calc_metrics(trades_vwap, f"VWAP SD Band Mean Reversion | {ticker} {tf_label}")
        if r1:
            r1["strategy"] = "VWAP SD MR"
            r1["ticker"] = ticker
            r1["timeframe"] = tf_label
            all_results.append(r1)
        trades_triple = backtest_triple_filter(df)
        r2 = calc_metrics(trades_triple, f"BB+RSI+Stoch Triple Filter | {ticker} {tf_label}")
        if r2:
            r2["strategy"] = "BB+RSI+Stoch"
            r2["ticker"] = ticker
            r2["timeframe"] = tf_label
            all_results.append(r2)
    if all_results:
        print()
        print()
        print("=" * 115)
        print("  SUMMARY TABLE")
        print("=" * 115)
        hdr = "  {:<18} {:<8} {:<12} {:>6} {:>7} {:>9} {:>8} {:>6} {:>8} {:>7} {:>10}"
        print(hdr.format("Strategy", "Ticker", "TF", "Trades", "WinR%", "Return%", "AvgTrd%", "PF", "MaxDD%", "Sharpe", "p-val"))
        print("  " + "-" * 111)
        for r in all_results:
            sig = "***" if r["p_value"] < 0.01 else "**" if r["p_value"] < 0.05 else "*" if r["p_value"] < 0.1 else ""
            row = "  {:<18} {:<8} {:<12} {:6d} {:6.1f}% {:+8.2f}% {:+7.3f}% {:6.2f} {:7.2f}% {:7.2f} {:9.6f} {}"
            print(row.format(r["strategy"], r["ticker"], r["timeframe"], r["trades"], r["win_rate"], r["total_return"], r["avg_trade"], r["profit_factor"], r["max_drawdown"], r["sharpe"], r["p_value"], sig))
        print()
        print("  Significance: *** p<0.01  ** p<0.05  * p<0.1")
        print()
        print("=" * 70)
        print("  VERDICT")
        print("=" * 70)
        for r in all_results:
            if r["p_value"] < 0.05 and r["profit_factor"] > 1.0:
                verdict = "STATISTICALLY PROVEN"
                tag = "[PASS]"
            elif r["p_value"] < 0.1 and r["profit_factor"] > 1.0:
                verdict = "MARGINALLY SIGNIFICANT"
                tag = "[WARN]"
            elif r["trades"] < 10 and r["win_rate"] > 50:
                verdict = "PROMISING (needs more trades)"
                tag = "[WAIT]"
            else:
                verdict = "NOT SIGNIFICANT"
                tag = "[FAIL]"
            vline = "  {} {} on {} {}: {}"
            print(vline.format(tag, r["strategy"], r["ticker"], r["timeframe"], verdict))
            dline = "        WR={:.1f}%  PF={:.2f}  Sharpe={:.2f}  p={:.4f}"
            print(dline.format(r["win_rate"], r["profit_factor"], r["sharpe"], r["p_value"]))
    print()
    print("=" * 70)
    print("  Backtest complete.")
    print("=" * 70)


if __name__ == "__main__":
    main()
