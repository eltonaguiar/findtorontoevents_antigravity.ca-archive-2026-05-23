#!/usr/bin/env python3
"""
Ichimoku Sniper Backtest - TradeTactics Non-Standard vs Standard Periods
"""
import warnings; warnings.filterwarnings("ignore")
import yfinance as yf
import pandas as pd
import numpy as np
from dataclasses import dataclass
from tabulate import tabulate
import datetime as dt
import time


@dataclass
class IchimokuParams:
    name: str
    conversion: int
    base: int
    span_b: int
    displacement: int

STANDARD = IchimokuParams("Standard (9/26/52/26)", 9, 26, 52, 26)
TRADETACTICS = IchimokuParams("TradeTactics (4/4/46/20)", 4, 4, 46, 20)

SL_PCT = 0.04
TP_PCT = 0.0225

ASSETS = [
    ("BTC-USD", "1y", "1d", "BTC Daily 1Y"),
    ("BTC-USD", "3mo", "1h", "BTC Hourly 3M"),
    ("ETH-USD", "1y", "1d", "ETH Daily 1Y"),
    ("ETH-USD", "3mo", "1h", "ETH Hourly 3M"),
    ("BNB-USD", "1y", "1d", "BNB Daily 1Y"),
    ("INJ-USD", "1y", "1d", "INJ Daily 1Y"),
]


def calc_ichimoku(df, params):
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    conv_high = high.rolling(window=params.conversion).max()
    conv_low = low.rolling(window=params.conversion).min()
    df["conversion"] = (conv_high + conv_low) / 2
    base_high = high.rolling(window=params.base).max()
    base_low = low.rolling(window=params.base).min()
    df["base_line"] = (base_high + base_low) / 2
    df["span_a"] = ((df["conversion"] + df["base_line"]) / 2).shift(params.displacement)
    spanb_high = high.rolling(window=params.span_b).max()
    spanb_low = low.rolling(window=params.span_b).min()
    df["span_b_line"] = ((spanb_high + spanb_low) / 2).shift(params.displacement)
    df["lagging"] = close.shift(-params.displacement)
    df["cloud_top"] = df[["span_a", "span_b_line"]].max(axis=1)
    df["cloud_bottom"] = df[["span_a", "span_b_line"]].min(axis=1)
    return df


def generate_signals(df, params):
    df = calc_ichimoku(df.copy(), params)
    close = df["Close"]
    above_cloud = close > df["cloud_top"]
    below_cloud = close < df["cloud_bottom"]
    
    # When conversion == base periods, the lines are identical so crossover
    # never fires. Use price crossing above/below the tenkan/kijun line instead.
    if params.conversion == params.base:
        # Price crosses above the line (which is both tenkan and kijun)
        price_above_line = close > df["conversion"]
        price_above_line_prev = close.shift(1) <= df["conversion"].shift(1)
        conv_cross_up = price_above_line & price_above_line_prev
        price_below_line = close < df["conversion"]
        price_below_line_prev = close.shift(1) >= df["conversion"].shift(1)
        conv_cross_down = price_below_line & price_below_line_prev
    else:
        conv_above_base = df["conversion"] > df["base_line"]
        conv_above_base_prev = df["conversion"].shift(1) <= df["base_line"].shift(1)
        conv_cross_up = conv_above_base & conv_above_base_prev
        conv_below_base = df["conversion"] < df["base_line"]
        conv_below_base_prev = df["conversion"].shift(1) >= df["base_line"].shift(1)
        conv_cross_down = conv_below_base & conv_below_base_prev
    
    lagging_above_price = close > close.shift(params.displacement)
    lagging_below_price = close < close.shift(params.displacement)
    df["signal"] = 0
    df.loc[above_cloud & conv_cross_up & lagging_above_price, "signal"] = 1
    df.loc[below_cloud & conv_cross_down & lagging_below_price, "signal"] = -1
    return df


@dataclass
class Trade:
    direction: str
    entry_price: float
    entry_idx: int
    entry_date: object
    exit_price: float = 0.0
    exit_idx: int = 0
    exit_date: object = None
    exit_reason: str = ""
    pnl_pct: float = 0.0


def simulate_trades(df):
    trades = []
    in_trade = False
    current_trade = None
    close = df["Close"].values
    high = df["High"].values
    low = df["Low"].values
    signals = df["signal"].values
    dates = df.index

    for i in range(len(df)):
        if in_trade:
            entry = current_trade.entry_price
            if current_trade.direction == "LONG":
                tp_price = entry * (1 + TP_PCT)
                sl_price = entry * (1 - SL_PCT)
                if low[i] <= sl_price:
                    current_trade.exit_price = sl_price
                    current_trade.exit_idx = i
                    current_trade.exit_date = dates[i]
                    current_trade.exit_reason = "SL"
                    current_trade.pnl_pct = -SL_PCT
                    trades.append(current_trade)
                    in_trade = False
                    current_trade = None
                elif high[i] >= tp_price:
                    current_trade.exit_price = tp_price
                    current_trade.exit_idx = i
                    current_trade.exit_date = dates[i]
                    current_trade.exit_reason = "TP"
                    current_trade.pnl_pct = TP_PCT
                    trades.append(current_trade)
                    in_trade = False
                    current_trade = None
                elif signals[i] == -1:
                    current_trade.exit_price = close[i]
                    current_trade.exit_idx = i
                    current_trade.exit_date = dates[i]
                    current_trade.exit_reason = "SIGNAL"
                    current_trade.pnl_pct = (close[i] - entry) / entry
                    trades.append(current_trade)
                    in_trade = False
                    current_trade = None
            elif current_trade.direction == "SHORT":
                tp_price = entry * (1 - TP_PCT)
                sl_price = entry * (1 + SL_PCT)
                if high[i] >= sl_price:
                    current_trade.exit_price = sl_price
                    current_trade.exit_idx = i
                    current_trade.exit_date = dates[i]
                    current_trade.exit_reason = "SL"
                    current_trade.pnl_pct = -SL_PCT
                    trades.append(current_trade)
                    in_trade = False
                    current_trade = None
                elif low[i] <= tp_price:
                    current_trade.exit_price = tp_price
                    current_trade.exit_idx = i
                    current_trade.exit_date = dates[i]
                    current_trade.exit_reason = "TP"
                    current_trade.pnl_pct = TP_PCT
                    trades.append(current_trade)
                    in_trade = False
                    current_trade = None
                elif signals[i] == 1:
                    current_trade.exit_price = close[i]
                    current_trade.exit_idx = i
                    current_trade.exit_date = dates[i]
                    current_trade.exit_reason = "SIGNAL"
                    current_trade.pnl_pct = (entry - close[i]) / entry
                    trades.append(current_trade)
                    in_trade = False
                    current_trade = None

        if not in_trade and signals[i] != 0:
            direction = "LONG" if signals[i] == 1 else "SHORT"
            current_trade = Trade(
                direction=direction,
                entry_price=close[i],
                entry_idx=i,
                entry_date=dates[i],
            )
            in_trade = True

    if in_trade and current_trade is not None:
        i = len(df) - 1
        entry = current_trade.entry_price
        current_trade.exit_price = close[i]
        current_trade.exit_idx = i
        current_trade.exit_date = dates[i]
        current_trade.exit_reason = "EOD"
        if current_trade.direction == "LONG":
            current_trade.pnl_pct = (close[i] - entry) / entry
        else:
            current_trade.pnl_pct = (entry - close[i]) / entry
        trades.append(current_trade)

    return trades


@dataclass
class Metrics:
    asset: str
    params_name: str
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    win_rate: float = 0.0
    total_return_pct: float = 0.0
    avg_trade_pct: float = 0.0
    profit_factor: float = 0.0
    max_drawdown_pct: float = 0.0
    sharpe_ratio: float = 0.0
    avg_win_pct: float = 0.0
    avg_loss_pct: float = 0.0
    long_trades: int = 0
    short_trades: int = 0
    tp_exits: int = 0
    sl_exits: int = 0
    signal_exits: int = 0


def calc_metrics(trades, asset, params_name):
    m = Metrics(asset=asset, params_name=params_name)
    if not trades:
        return m
    m.total_trades = len(trades)
    pnls = [t.pnl_pct for t in trades]
    m.wins = sum(1 for p in pnls if p > 0)
    m.losses = sum(1 for p in pnls if p <= 0)
    m.win_rate = m.wins / m.total_trades * 100 if m.total_trades > 0 else 0
    equity_curve = [1.0]
    for p in pnls:
        equity_curve.append(equity_curve[-1] * (1 + p))
    m.total_return_pct = (equity_curve[-1] - 1) * 100
    m.avg_trade_pct = np.mean(pnls) * 100
    win_pnls = [p for p in pnls if p > 0]
    loss_pnls = [p for p in pnls if p <= 0]
    m.avg_win_pct = np.mean(win_pnls) * 100 if win_pnls else 0
    m.avg_loss_pct = np.mean(loss_pnls) * 100 if loss_pnls else 0
    gross_profit = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    m.profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")
    peak = equity_curve[0]
    max_dd = 0
    for val in equity_curve:
        if val > peak:
            peak = val
        dd = (peak - val) / peak
        if dd > max_dd:
            max_dd = dd
    m.max_drawdown_pct = max_dd * 100
    if len(pnls) > 1:
        avg_ret = np.mean(pnls)
        std_ret = np.std(pnls, ddof=1)
        if std_ret > 0:
            m.sharpe_ratio = (avg_ret / std_ret) * np.sqrt(min(len(pnls), 252))
        else:
            m.sharpe_ratio = 0.0
    m.long_trades = sum(1 for t in trades if t.direction == "LONG")
    m.short_trades = sum(1 for t in trades if t.direction == "SHORT")
    m.tp_exits = sum(1 for t in trades if t.exit_reason == "TP")
    m.sl_exits = sum(1 for t in trades if t.exit_reason == "SL")
    m.signal_exits = sum(1 for t in trades if t.exit_reason == "SIGNAL")
    return m


def fetch_data(ticker, period, interval):
    try:
        df = yf.download(ticker, period=period, interval=interval, progress=False)
        if df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except Exception as e:
        print(f"  [ERROR] Failed to fetch {ticker}: {e}")
        return None


def run_backtest(ticker, period, interval, label, params):
    df = fetch_data(ticker, period, interval)
    if df is None or len(df) < params.span_b + params.displacement + 10:
        bars = len(df) if df is not None else 0
        print(f"  [SKIP] {label} / {params.name}: insufficient data ({bars} bars)")
        return None
    df = generate_signals(df, params)
    trades = simulate_trades(df)
    metrics = calc_metrics(trades, label, params.name)
    return metrics


def print_detailed_results(all_metrics):
    print("\n" + "=" * 100)
    print("  ICHIMOKU SNIPER BACKTEST -- TradeTactics Non-Standard vs Standard Periods")
    print("  SL: 4.00% | TP: 2.25% | Entry: Cloud + Conversion x Base + Lagging Span")
    print("=" * 100)

    assets_seen = []
    for m in all_metrics:
        if m.asset not in assets_seen:
            assets_seen.append(m.asset)

    for asset in assets_seen:
        asset_metrics = [m for m in all_metrics if m.asset == asset]
        if not asset_metrics:
            continue
        print(f"\n{chr(95) * 80}")
        print(f"  {asset}")
        print(f"{chr(95) * 80}")
        for m in asset_metrics:
            has_trades = [x for x in asset_metrics if x.total_trades > 0]
            tag = ""
            if len(has_trades) > 1 and m.total_trades > 0:
                best = max(has_trades, key=lambda x: x.total_return_pct)
                if m is best:
                    tag = " ** WINNER **"
            print(f"\n  >> {m.params_name}{tag}")
            print(f"     Trades: {m.total_trades:>4}  (Long: {m.long_trades}, Short: {m.short_trades})")
            print(f"     Win Rate: {m.win_rate:>6.1f}%  ({m.wins}W / {m.losses}L)")
            print(f"     Total Return: {m.total_return_pct:>+8.2f}%")
            print(f"     Avg Trade: {m.avg_trade_pct:>+7.3f}%  (Win: {m.avg_win_pct:>+.3f}%, Loss: {m.avg_loss_pct:>+.3f}%)")
            print(f"     Profit Factor: {m.profit_factor:>6.2f}")
            print(f"     Max Drawdown: {m.max_drawdown_pct:>6.2f}%")
            print(f"     Sharpe Ratio: {m.sharpe_ratio:>+6.2f}")
            print(f"     Exits -- TP: {m.tp_exits}, SL: {m.sl_exits}, Signal: {m.signal_exits}")

    print("\n\n" + "=" * 100)
    print("  SUMMARY COMPARISON TABLE")
    print("=" * 100)

    headers = ["Asset", "Params", "Trades", "Win%", "Return%", "AvgTrade%", "PF", "MaxDD%", "Sharpe"]
    rows = []
    for m in all_metrics:
        rows.append([
            m.asset,
            m.params_name.split("(")[0].strip(),
            m.total_trades,
            f"{m.win_rate:.1f}",
            f"{m.total_return_pct:+.2f}",
            f"{m.avg_trade_pct:+.3f}",
            f"{m.profit_factor:.2f}",
            f"{m.max_drawdown_pct:.2f}",
            f"{m.sharpe_ratio:+.2f}",
        ])
    print(tabulate(rows, headers=headers, tablefmt="grid", stralign="right"))

    print("\n\n" + "=" * 100)
    print("  HEAD-TO-HEAD VERDICTS")
    print("=" * 100)
    std_wins = 0
    tt_wins = 0
    ties = 0

    for asset in assets_seen:
        std = [m for m in all_metrics if m.asset == asset and "Standard" in m.params_name]
        tt = [m for m in all_metrics if m.asset == asset and "TradeTactics" in m.params_name]
        if std and tt:
            s, t = std[0], tt[0]
            s_score = 0
            t_score = 0
            if s.total_trades == 0 and t.total_trades == 0:
                print(f"  {asset:>20s}: BOTH NO TRADES")
                ties += 1
                continue
            if s.win_rate > t.win_rate + 1: s_score += 30
            elif t.win_rate > s.win_rate + 1: t_score += 30
            else: s_score += 15; t_score += 15
            if s.total_return_pct > t.total_return_pct + 0.5: s_score += 30
            elif t.total_return_pct > s.total_return_pct + 0.5: t_score += 30
            else: s_score += 15; t_score += 15
            if s.profit_factor > t.profit_factor + 0.05: s_score += 20
            elif t.profit_factor > s.profit_factor + 0.05: t_score += 20
            else: s_score += 10; t_score += 10
            if s.sharpe_ratio > t.sharpe_ratio + 0.1: s_score += 20
            elif t.sharpe_ratio > s.sharpe_ratio + 0.1: t_score += 20
            else: s_score += 10; t_score += 10
            if s_score > t_score:
                winner = "STANDARD"; std_wins += 1
            elif t_score > s_score:
                winner = "TRADETACTICS"; tt_wins += 1
            else:
                winner = "TIE"; ties += 1
            print(f"  {asset:>20s}: {winner:<15s}  (Std={s_score} vs TT={t_score})  WR: {s.win_rate:.0f}% vs {t.win_rate:.0f}%  |  Ret: {s.total_return_pct:+.1f}% vs {t.total_return_pct:+.1f}%  |  PF: {s.profit_factor:.2f} vs {t.profit_factor:.2f}")

    print(f"\n  Overall: Standard={std_wins}  TradeTactics={tt_wins}  Ties={ties}")
    if tt_wins > std_wins:
        print("\n  >>> VERDICT: TradeTactics (4/4/46/20) OUTPERFORM standard Ichimoku <<<")
    elif std_wins > tt_wins:
        print("\n  >>> VERDICT: Standard Ichimoku (9/26/52/26) OUTPERFORMS TradeTactics <<<")
    else:
        print("\n  >>> VERDICT: Mixed results -- no clear winner across all assets <<<")
    print()


def main():
    print("=" * 70)
    print("  Ichimoku Sniper Backtester")
    print("  TradeTactics (4/4/46/20) vs Standard (9/26/52/26)")
    print("  Run date:", dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 70)
    print(f"\n  TP: {TP_PCT*100:.2f}%  |  SL: {SL_PCT*100:.2f}%")
    print("  Assets: BTC, ETH, BNB, INJ")
    print("  Timeframes: 1Y Daily, 3M Hourly\n")

    all_metrics = []

    for ticker, period, interval, label in ASSETS:
        print(f"\n[*] Fetching {label} ({ticker}, {period}, {interval})...")
        for params in [STANDARD, TRADETACTICS]:
            print(f"    Testing {params.name}...", end=" ", flush=True)
            m = run_backtest(ticker, period, interval, label, params)
            if m:
                all_metrics.append(m)
                print(f"OK -- {m.total_trades} trades, WR={m.win_rate:.1f}%, Ret={m.total_return_pct:+.2f}%")
            else:
                empty = Metrics(asset=label, params_name=params.name)
                all_metrics.append(empty)
                print("NO DATA/TRADES")
        time.sleep(0.5)

    print_detailed_results(all_metrics)


if __name__ == "__main__":
    main()
