
import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import yfinance as yf

# CONFIG
SYMBOLS = ["AAPL", "MSFT", "NVDA", "TSLA", "AMD", "META", "GOOGL"]
TIMEFRAMES = ["1d"]
LOOKBACK = 365
COMMISSION = 0.05 / 100
POSITION_SIZE = 0.20

def compute_indicators(df):
    c = df["Close"]
    h = df["High"]
    l = df["Low"]
    v = df["Volume"]

    # RVOL (Relative Volume) - 20 day avg
    df["vol_sma"] = v.rolling(20).mean()
    df["rvol"] = v / df["vol_sma"].replace(0, np.nan)
    
    # EMAs
    df["ema9"] = c.ewm(span=9, adjust=False).mean()
    df["ema20"] = c.ewm(span=20, adjust=False).mean()
    df["sma50"] = c.rolling(50).mean()

    # Pre-calculated ATR
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    df["atr"] = tr.rolling(14).mean()

    # Signal: RVOL > 1.5 AND Price > EMA 9 AND Price > EMA 20 AND Price > SMA 50
    df["sig"] = 0
    df.loc[(df["rvol"] > 1.5) & (c > df["ema9"]) & (c > df["ema20"]) & (c > df["sma50"]), "sig"] = 1
    # Short: RVOL > 1.5 AND Price < EMA 20 AND Price < SMA 50
    df.loc[(df["rvol"] > 1.5) & (c < df["ema9"]) & (c < df["ema20"]) & (c < df["sma50"]), "sig"] = -1

    return df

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
            # Exit rules: 2% SL or 5% TP
            if pnl_pct <= -2:
                pnl = equity * POSITION_SIZE * (-0.02) - (equity * POSITION_SIZE * COMMISSION * 2)
                equity += pnl
                trades.append({"pnl_pct": -2, "reason": "SL"})
                pos = 0
            elif pnl_pct >= 5:
                pnl = equity * POSITION_SIZE * (0.05) - (equity * POSITION_SIZE * COMMISSION * 2)
                equity += pnl
                trades.append({"pnl_pct": 5, "reason": "TP"})
                pos = 0

        if pos == 0 and sig != 0:
            pos = int(sig)
            entry_p = p
            equity -= (equity * POSITION_SIZE * COMMISSION)

        equity_curve.append(equity)

    return trades, equity_curve

def run():
    print("STOCK MOMENTUM RESEARCH")
    all_res = []
    for sym in SYMBOLS:
        for tf in TIMEFRAMES:
            df = yf.download(sym, start=(datetime.now() - timedelta(days=LOOKBACK)).strftime("%Y-%m-%d"), interval=tf, progress=False)
            if df.empty: continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = compute_indicators(df)
            trades, curve = backtest(df)
            wr = len([t for t in trades if t["pnl_pct"] > 0]) / len(trades) * 100 if trades else 0
            ret = (curve[-1] / 10000 - 1) * 100 if curve else 0
            print(f"{sym} {tf}: WR={wr:.1f}%, Return={ret:.1f}%, Trades={len(trades)}")
            all_res.append({"symbol": sym, "tf": tf, "wr": wr, "ret": ret, "trades": len(trades)})
    return all_res

if __name__ == "__main__":
    run()
