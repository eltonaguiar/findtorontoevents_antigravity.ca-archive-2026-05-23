
import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import yfinance as yf

# CONFIG
PAIRS = ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "LINK-USD"]
TIMEFRAMES = ["4h", "1d"]
LOOKBACK = 365 * 2
COMMISSION = 0.1 / 100
POSITION_SIZE = 0.20

def compute_indicators(df):
    c = df["Close"]
    h = df["High"]
    l = df["Low"]
    v = df["Volume"]

    # Bollinger Bands
    df["bb_mid"] = c.rolling(20).mean()
    df["bb_std"] = c.rolling(20).std()
    df["bb_upper"] = df["bb_mid"] + 2 * df["bb_std"]
    df["bb_lower"] = df["bb_mid"] - 2 * df["bb_std"]
    df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / df["bb_mid"]

    # Keltner Channels
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(20).mean()
    df["kc_upper"] = df["bb_mid"] + 1.5 * df["atr"]
    df["kc_lower"] = df["bb_mid"] - 1.5 * df["atr"]

    # Squeeze: BB inside KC
    df["squeeze"] = (df["bb_lower"] > df["kc_lower"]) & (df["bb_upper"] < df["kc_upper"])

    # Direction: RSI + Momentum
    df["rsi"] = rsi(c, 14)
    df["mom"] = c.diff(10)

    # Signal: Squeeze Fired + Directional Momentum
    df["sig"] = 0
    # Squeeze fired: BB was inside but now outside or width increasing
    sqz_fired = (~df["squeeze"]) & df["squeeze"].shift(1)
    df.loc[sqz_fired & (df["mom"] > 0) & (df["rsi"] > 50), "sig"] = 1
    df.loc[sqz_fired & (df["mom"] < 0) & (df["rsi"] < 50), "sig"] = -1

    return df

def rsi(series, period):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1/period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)

def backtest(df):
    equity = 10000
    pos = 0
    entry_p = 0
    trades = []
    equity_curve = []

    for i in range(len(df)):
        row = df.iloc[i]
        p = row["Close"]
        sig = row["sig"]

        if pos != 0:
            pnl_pct = (p / entry_p - 1) * pos * 100
            # Exit rules: 2% SL or 4% TP
            if pnl_pct <= -2:
                pnl = equity * POSITION_SIZE * (-0.02) - (equity * POSITION_SIZE * COMMISSION * 2)
                equity += pnl
                trades.append({"pnl_pct": -2, "reason": "SL"})
                pos = 0
            elif pnl_pct >= 6:
                pnl = equity * POSITION_SIZE * (0.06) - (equity * POSITION_SIZE * COMMISSION * 2)
                equity += pnl
                trades.append({"pnl_pct": 6, "reason": "TP"})
                pos = 0

        if pos == 0 and sig != 0:
            pos = int(sig)
            entry_p = p
            equity -= (equity * POSITION_SIZE * COMMISSION)

        equity_curve.append(equity)

    return trades, equity_curve

def run():
    print("CRYPTO SQUEEZE RESEARCH")
    all_res = []
    for pair in PAIRS:
        for tf in TIMEFRAMES:
            df = yf.download(pair, start=(datetime.now() - timedelta(days=LOOKBACK)).strftime("%Y-%m-%d"), interval=tf, progress=False)
            if df.empty: continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = compute_indicators(df)
            trades, curve = backtest(df)
            wr = len([t for t in trades if t["pnl_pct"] > 0]) / len(trades) * 100 if trades else 0
            ret = (curve[-1] / 10000 - 1) * 100 if curve else 0
            print(f"{pair} {tf}: WR={wr:.1f}%, Return={ret:.1f}%, Trades={len(trades)}")
            all_res.append({"pair": pair, "tf": tf, "wr": wr, "ret": ret, "trades": len(trades)})
    return all_res

if __name__ == "__main__":
    run()
