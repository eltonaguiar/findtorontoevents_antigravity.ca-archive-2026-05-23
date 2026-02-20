import warnings
warnings.filterwarnings("ignore")

import yfinance as yf
import pandas as pd
import numpy as np
from scipy import stats


def calc_sma(series, period):
    return series.rolling(period).mean()

def calc_std(series, period):
    return series.rolling(period).std()

def calc_zscore(close, period=50):
    sma = calc_sma(close, period)
    std = calc_std(close, period)
    return (close - sma) / std

def calc_rsi(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1/period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=period).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def calc_atr(high, low, close, period=14):
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.ewm(alpha=1/period, min_periods=period).mean()

def calc_adx(high, low, close, period=14):
    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)
    atr = calc_atr(high, low, close, period)
    plus_di = 100 * (plus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr)
    minus_di = 100 * (minus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr)
    dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di + 1e-10))
    adx = dx.ewm(alpha=1/period, min_periods=period).mean()
    return adx

def calc_bbw(close, period=20, mult=2.0):
    sma = calc_sma(close, period)
    std = calc_std(close, period)
    upper = sma + mult * std
    lower = sma - mult * std
    bbw = (upper - lower) / sma * 100
    return bbw

def backtest_zscore_mr(df, ticker, timeframe, allow_short=True):
    close = df["Close"].copy()
    high = df["High"].copy()
    low = df["Low"].copy()

    zscore = calc_zscore(close, 50)
    adx = calc_adx(high, low, close, 14)
    bbw = calc_bbw(close, 20, 2.0)
    bbw_sma = calc_sma(bbw, 100)
    atr = calc_atr(high, low, close, 14)
    atr_sma = calc_sma(atr, 100)
    rsi = calc_rsi(close, 14)

    start_idx = 100
    position = 0
    entry_price = 0.0
    stop_loss = 0.0
    trades = []
    equity = [1.0]
    current_equity = 1.0

    for i in range(start_idx, len(df)):
        z = zscore.iloc[i]
        adx_val = adx.iloc[i]
        bbw_val = bbw.iloc[i]
        bbw_sma_val = bbw_sma.iloc[i]
        atr_val = atr.iloc[i]
        atr_sma_val = atr_sma.iloc[i]
        rsi_val = rsi.iloc[i]
        rsi_prev = rsi.iloc[i - 1] if i > 0 else 50.0
        price = close.iloc[i]

        if pd.isna(z) or pd.isna(adx_val) or pd.isna(bbw_sma_val) or pd.isna(atr_sma_val):
            equity.append(current_equity)
            continue

        adx_ok = adx_val < 25
        bbw_ok = bbw_val < bbw_sma_val
        atr_ok = atr_val > 0.5 * atr_sma_val
        filters_pass = adx_ok and bbw_ok and atr_ok
        rsi_cross_50 = (rsi_prev < 50 and rsi_val >= 50) or (rsi_prev > 50 and rsi_val <= 50)

        # Exit logic - LONG
        if position == 1:
            if price <= stop_loss:
                pnl_pct = (stop_loss - entry_price) / entry_price
                trades.append({"direction": "LONG", "entry": entry_price, "exit": stop_loss, "pnl_pct": pnl_pct, "exit_reason": "SL"})
                current_equity *= (1 + pnl_pct)
                position = 0
            elif z >= 1.0:
                pnl_pct = (price - entry_price) / entry_price
                trades.append({"direction": "LONG", "entry": entry_price, "exit": price, "pnl_pct": pnl_pct, "exit_reason": "TP"})
                current_equity *= (1 + pnl_pct)
                position = 0
            elif (-0.5 <= z <= 0.5) or rsi_cross_50:
                pnl_pct = (price - entry_price) / entry_price
                reason = "Z-neutral" if (-0.5 <= z <= 0.5) else "RSI-cross"
                trades.append({"direction": "LONG", "entry": entry_price, "exit": price, "pnl_pct": pnl_pct, "exit_reason": reason})
                current_equity *= (1 + pnl_pct)
                position = 0

        # Exit logic - SHORT
        elif position == -1:
            if price >= stop_loss:
                pnl_pct = (entry_price - stop_loss) / entry_price
                trades.append({"direction": "SHORT", "entry": entry_price, "exit": stop_loss, "pnl_pct": pnl_pct, "exit_reason": "SL"})
                current_equity *= (1 + pnl_pct)
                position = 0
            elif z <= -1.0:
                pnl_pct = (entry_price - price) / entry_price
                trades.append({"direction": "SHORT", "entry": entry_price, "exit": price, "pnl_pct": pnl_pct, "exit_reason": "TP"})
                current_equity *= (1 + pnl_pct)
                position = 0
            elif (-0.5 <= z <= 0.5) or rsi_cross_50:
                pnl_pct = (entry_price - price) / entry_price
                reason = "Z-neutral" if (-0.5 <= z <= 0.5) else "RSI-cross"
                trades.append({"direction": "SHORT", "entry": entry_price, "exit": price, "pnl_pct": pnl_pct, "exit_reason": reason})
                current_equity *= (1 + pnl_pct)
                position = 0

        # Entry logic
        if position == 0 and filters_pass:
            if z < -2.0:
                position = 1
                entry_price = price
                stop_loss = price - 3 * atr_val
            elif z > 2.0 and allow_short:
                position = -1
                entry_price = price
                stop_loss = price + 3 * atr_val

        equity.append(current_equity)

    # Close open position at end
    if position != 0:
        price = close.iloc[-1]
        if position == 1:
            pnl_pct = (price - entry_price) / entry_price
            trades.append({"direction": "LONG", "entry": entry_price, "exit": price, "pnl_pct": pnl_pct, "exit_reason": "EOD"})
        else:
            pnl_pct = (entry_price - price) / entry_price
            trades.append({"direction": "SHORT", "entry": entry_price, "exit": price, "pnl_pct": pnl_pct, "exit_reason": "EOD"})
        current_equity *= (1 + pnl_pct)
        equity.append(current_equity)
    # Metrics
    if len(trades) == 0:
        return {
            "ticker": ticker, "timeframe": timeframe,
            "total_trades": 0, "win_rate": 0, "total_return_pct": 0,
            "avg_trade_pct": 0, "profit_factor": 0, "max_drawdown_pct": 0,
            "sharpe_ratio": 0, "p_value": 1.0, "exit_reasons": {},
            "wins": 0, "losses": 0, "best_trade_pct": 0, "worst_trade_pct": 0,
            "avg_win_pct": 0, "avg_loss_pct": 0, "note": "NO TRADES"
        }

    pnl_list = [t["pnl_pct"] for t in trades]
    wins = [p for p in pnl_list if p > 0]
    losses = [p for p in pnl_list if p <= 0]
    total_trades = len(trades)
    win_rate = len(wins) / total_trades * 100
    total_return = (current_equity - 1) * 100
    avg_trade = np.mean(pnl_list) * 100
    gross_profit = sum(wins) if wins else 0
    gross_loss = abs(sum(losses)) if losses else 1e-10
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

    eq = np.array(equity)
    peak = np.maximum.accumulate(eq)
    dd = (eq - peak) / peak
    max_dd = abs(dd.min()) * 100

    pnl_arr = np.array(pnl_list)
    if len(pnl_arr) > 1 and np.std(pnl_arr) > 0:
        if "hour" in timeframe.lower():
            trades_per_year = 365 * 24
        else:
            trades_per_year = 252
        sharpe = (np.mean(pnl_arr) / np.std(pnl_arr)) * np.sqrt(min(trades_per_year, max(total_trades, 1)))
    else:
        sharpe = 0.0

    if len(pnl_arr) >= 2:
        t_stat, p_val = stats.ttest_1samp(pnl_arr, 0)
    else:
        p_val = 1.0

    exit_reasons = {}
    for t in trades:
        r = t["exit_reason"]
        exit_reasons[r] = exit_reasons.get(r, 0) + 1

    return {
        "ticker": ticker, "timeframe": timeframe,
        "total_trades": total_trades,
        "win_rate": round(win_rate, 1),
        "total_return_pct": round(total_return, 2),
        "avg_trade_pct": round(avg_trade, 2),
        "profit_factor": round(profit_factor, 2),
        "max_drawdown_pct": round(max_dd, 2),
        "sharpe_ratio": round(sharpe, 2),
        "p_value": round(p_val, 4),
        "exit_reasons": exit_reasons,
        "wins": len(wins), "losses": len(losses),
        "best_trade_pct": round(max(pnl_list) * 100, 2),
        "worst_trade_pct": round(min(pnl_list) * 100, 2),
        "avg_win_pct": round(np.mean(wins) * 100, 2) if wins else 0,
        "avg_loss_pct": round(np.mean(losses) * 100, 2) if losses else 0,
    }

def print_results(res):
    sig_str = ""
    if res["p_value"] < 0.01: sig_str = "***"
    elif res["p_value"] < 0.05: sig_str = "**"
    elif res["p_value"] < 0.10: sig_str = "*"
    verdict = "NOT SIGNIFICANT"
    if res["p_value"] < 0.05: verdict = "STATISTICALLY SIGNIFICANT"
    elif res["p_value"] < 0.10: verdict = "MARGINAL"
    eq = "=" * 65
    print()
    print(eq)
    print("  {}  |  {}  |  Z-Score MR + Triple Filter".format(res["ticker"], res["timeframe"]))
    print(eq)
    print("  Total Trades:     {}".format(res["total_trades"]))
    print("  Win / Loss:       {}W / {}L".format(res["wins"], res["losses"]))
    print("  Win Rate:         {}%".format(res["win_rate"]))
    print("  Total Return:     {}%".format(res["total_return_pct"]))
    print("  Avg Trade:        {}%".format(res["avg_trade_pct"]))
    print("  Best Trade:       {}%".format(res["best_trade_pct"]))
    print("  Worst Trade:      {}%".format(res["worst_trade_pct"]))
    print("  Avg Win:          {}%".format(res["avg_win_pct"]))
    print("  Avg Loss:         {}%".format(res["avg_loss_pct"]))
    print("  Profit Factor:    {}".format(res["profit_factor"]))
    print("  Max Drawdown:     {}%".format(res["max_drawdown_pct"]))
    print("  Sharpe Ratio:     {}".format(res["sharpe_ratio"]))
    print("  p-value:          {} {}".format(res["p_value"], sig_str))
    print("  Verdict:          {}".format(verdict))
    if res.get("exit_reasons"):
        print("  Exit Breakdown:   {}".format(res["exit_reasons"]))
    if res.get("note"):
        print("  NOTE:             {}".format(res["note"]))
    print(eq)


def download_data(ticker, period, interval):
    print("  Downloading {} | period={} interval={} ...".format(ticker, period, interval), end=" ")
    df = yf.download(ticker, period=period, interval=interval, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    print("{} bars".format(len(df)))
    return df

def main():
    eq = "=" * 65
    print(eq)
    print("  Z-SCORE MEAN REVERSION BACKTEST")
    print("  Triple Filter: ADX(<25) + BBW(<SMA) + ATR(>0.5*SMA)")
    print("  Reference: Corbet & Katsiampa (2018)")
    print(eq)

    test_configs = [
        ("BTC-USD",  "1y",  "1d", "1Y Daily",    True),
        ("BTC-USD",  "3mo", "1h", "3MO Hourly",  True),
        ("ETH-USD",  "1y",  "1d", "1Y Daily",    True),
        ("ETH-USD",  "3mo", "1h", "3MO Hourly",  True),
        ("SPY",      "1y",  "1d", "1Y Daily",    True),
    ]

    all_results = []

    for ticker, period, interval, tf_label, allow_short in test_configs:
        print("" + chr(10) + "--- {} | {} ---".format(ticker, tf_label))
        try:
            df = download_data(ticker, period, interval)
            if len(df) < 110:
                print("  SKIP: Only {} bars (need 110+ for warmup)".format(len(df)))
                continue
            res = backtest_zscore_mr(df, ticker, tf_label, allow_short=allow_short)
            all_results.append(res)
            print_results(res)
        except Exception as e:
            print("  ERROR: {}".format(e))
            import traceback
            traceback.print_exc()

    # Summary table
    print(chr(10) + chr(10))
    eq2 = "=" * 100
    print(eq2)
    print("  SUMMARY TABLE")
    print(eq2)
    fmt_h = "{:<10} {:<12} {:>6} {:>6} {:>9} {:>8} {:>6} {:>8} {:>7} {:>8} {:>5}"
    print(fmt_h.format("Ticker", "TF", "Trades", "WR%", "Return%", "AvgTrd%", "PF", "MaxDD%", "Sharpe", "p-val", "Sig"))
    print("-" * 100)

    for r in all_results:
        sig = ""
        if r["p_value"] < 0.01: sig = "***"
        elif r["p_value"] < 0.05: sig = "**"
        elif r["p_value"] < 0.10: sig = "*"
        fmt_r = "{:<10} {:<12} {:>6} {:>5.1f}% {:>8.2f}% {:>7.2f}% {:>5.2f} {:>7.2f}% {:>6.2f} {:>7.4f} {:>5}"
        print(fmt_r.format(r["ticker"], r["timeframe"], r["total_trades"], r["win_rate"], r["total_return_pct"], r["avg_trade_pct"], r["profit_factor"], r["max_drawdown_pct"], r["sharpe_ratio"], r["p_value"], sig))

    print(eq2)
    print("  Significance: *** p<0.01  ** p<0.05  * p<0.10")
    print(eq2)

    print(chr(10) + "--- KEY TAKEAWAYS ---")
    if all_results:
        best = max(all_results, key=lambda x: x["total_return_pct"])
        print("  Best performer:    {} {} -> {}% return".format(best["ticker"], best["timeframe"], best["total_return_pct"]))
        sig_results = [r for r in all_results if r["p_value"] < 0.05]
        if sig_results:
            print("  Significant edges: {}/{} configs have p < 0.05".format(len(sig_results), len(all_results)))
            for s in sig_results:
                print("    - {} {}: WR={}%, PF={}, Sharpe={}".format(s["ticker"], s["timeframe"], s["win_rate"], s["profit_factor"], s["sharpe_ratio"]))
        else:
            print("  No statistically significant edges found at p < 0.05")
            marginal = [r for r in all_results if r["p_value"] < 0.10]
            if marginal:
                print("  Marginal edges (p < 0.10): {}".format(len(marginal)))
                for m in marginal:
                    print("    - {} {}: WR={}%, p={}".format(m["ticker"], m["timeframe"], m["win_rate"], m["p_value"]))


if __name__ == "__main__":
    main()
