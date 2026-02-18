#!/usr/bin/env python3
"""
ALPHA_ENGINE — Live Market Scanner v1.0
========================================
Main entry point. Fetches real market data, runs 52 strategies across
crypto, forex, and equities, ranks signals with ML, manages picks.

Usage:
  python scanner.py                   # Full scan, all strategies
  python scanner.py --crypto-only     # Crypto strategies only
  python scanner.py --forex-only      # Forex strategies only
  python scanner.py --dry-run         # Show signals without opening picks
  python scanner.py --train-ml        # Train ML model on historical picks
  python scanner.py --status          # Show current portfolio status

No fake data. No placeholder signals. If no strategy fires, output is empty.
All signals stored in SQLite for forward-looking validation.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

# Ensure local imports work when running as script
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    ALL_SYMBOLS, CRYPTO_SYMBOLS, FOREX_SYMBOLS, EQUITY_SYMBOLS,
    DATA_DIR, CATEGORY_RISK, TRAILING_STOP, TRAIL_ACTIVATE_PCT,
    MAX_OPEN_PICKS, MAX_PICKS_PER_STRATEGY, ALLOCATION_PER_PICK,
    YF_PERIOD_DAILY, YF_INTERVAL_DAILY,
    FEAR_GREED_URL, COINGECKO_BASE,
)
from database import SQLiteStore
from ml_ranker import MLSignalRanker
from crypto_strategies import CRYPTO_STRATEGIES
from forex_strategies import FOREX_STRATEGIES
from equity_strategies import EQUITY_STRATEGIES


VERSION = "1.0"
STRATEGY_COUNT = len(CRYPTO_STRATEGIES) + len(FOREX_STRATEGIES) + len(EQUITY_STRATEGIES)


# ---------------------------------------------------------------------------
# Data Fetching
# ---------------------------------------------------------------------------

def fetch_market_data(symbols: list[str], period: str = YF_PERIOD_DAILY,
                      interval: str = YF_INTERVAL_DAILY) -> dict[str, pd.DataFrame]:
    """
    Fetch OHLCV data from yfinance for all symbols.
    Returns dict: symbol -> DataFrame with columns [Open, High, Low, Close, Volume].
    """
    data = {}
    # Batch fetch for efficiency (yfinance supports multi-ticker)
    all_tickers = " ".join(symbols)
    print(f"  Fetching {len(symbols)} symbols from yfinance ({period}/{interval})...")

    try:
        raw = yf.download(
            all_tickers,
            period=period,
            interval=interval,
            group_by="ticker",
            auto_adjust=True,
            threads=True,
            progress=False,
        )
    except Exception as e:
        print(f"  [WARN] yfinance batch download failed: {e}")
        return data

    for symbol in symbols:
        try:
            if len(symbols) == 1:
                df = raw
            else:
                df = raw[symbol] if symbol in raw.columns.get_level_values(0) else None

            if df is None or df.empty:
                continue

            # Drop rows where Close is NaN
            df = df.dropna(subset=["Close"])
            if len(df) < 10:
                continue

            data[symbol] = df
        except Exception:
            continue

    print(f"  Got data for {len(data)}/{len(symbols)} symbols")
    return data


def fetch_context_data() -> dict:
    """Fetch supplementary data: Fear & Greed, CoinGecko trending, etc."""
    import urllib.request
    import urllib.error

    context = {}

    # Fear & Greed Index
    try:
        req = urllib.request.Request(FEAR_GREED_URL,
                                    headers={"User-Agent": "ALPHA_ENGINE/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            context["fear_greed"] = json.loads(resp.read())
    except Exception:
        pass

    # CoinGecko trending
    try:
        url = f"{COINGECKO_BASE}/search/trending"
        req = urllib.request.Request(url, headers={"User-Agent": "ALPHA_ENGINE/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            context["coingecko_trending"] = json.loads(resp.read())
    except Exception:
        pass

    # Binance funding rates (for top crypto)
    try:
        from config import BINANCE_FUTURES_BASE
        funding = {}
        for symbol, info in list(CRYPTO_SYMBOLS.items())[:10]:
            binance_sym = info.get("binance")
            if not binance_sym:
                continue
            url = f"{BINANCE_FUTURES_BASE}/fapi/v1/fundingRate?symbol={binance_sym}&limit=1"
            req = urllib.request.Request(url, headers={"User-Agent": "ALPHA_ENGINE/1.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp_data = json.loads(resp.read())
                if resp_data:
                    funding[symbol] = float(resp_data[0]["fundingRate"])
        context["funding_rates"] = funding
    except Exception:
        pass

    return context


# ---------------------------------------------------------------------------
# Pick Management
# ---------------------------------------------------------------------------

def check_open_picks(db: SQLiteStore, data: dict[str, pd.DataFrame]) -> list[dict]:
    """
    Check all open picks against current prices.
    Close picks that hit TP, SL, trailing stop, or max hold time.
    Returns list of closed pick summaries.
    """
    closed = []
    open_picks = db.get_open_picks()

    for pick in open_picks:
        symbol = pick["symbol"]
        df = data.get(symbol)
        if df is None:
            continue

        current_price = float(df["Close"].iloc[-1])
        entry_price = pick["entry_price"]
        tp = pick["take_profit"]
        sl = pick["stop_loss"]
        category = pick.get("category", "stock")
        signal_type = pick.get("signal_type", "BUY")

        # Track high water mark
        high_price = float(df["High"].iloc[-1])
        hwm = pick.get("high_water_mark") or entry_price
        hwm = max(hwm, high_price)

        # Hold duration
        try:
            entry_dt = datetime.strptime(pick["entry_date"], "%Y-%m-%d")
            now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
            hold_days = (now_dt - entry_dt).days
        except (ValueError, TypeError):
            hold_days = 0

        exit_reason = None
        exit_price = current_price

        if signal_type == "BUY":
            # Take profit hit
            if tp and current_price >= tp:
                exit_reason = "TP_HIT"
                exit_price = tp
            # Stop loss hit
            elif sl and current_price <= sl:
                exit_reason = "SL_HIT"
                exit_price = sl
            # Trailing stop
            elif TRAILING_STOP.get(category):
                profit_pct = (hwm - entry_price) / entry_price
                if profit_pct > TRAIL_ACTIVATE_PCT:
                    trail_pct = TRAILING_STOP[category]
                    trail_level = hwm * (1 - trail_pct)
                    if current_price <= trail_level:
                        exit_reason = "TRAILING"
                        exit_price = current_price
        elif signal_type == "SELL":
            if tp and current_price <= tp:
                exit_reason = "TP_HIT"
                exit_price = tp
            elif sl and current_price >= sl:
                exit_reason = "SL_HIT"
                exit_price = sl

        # Max hold time
        _, _, max_hold = CATEGORY_RISK.get(category, (-0.08, 0.15, 10))
        if hold_days >= max_hold and exit_reason is None:
            exit_reason = "TIME_EXIT"

        if exit_reason:
            result = db.close_pick(pick["id"], exit_price, exit_reason, hwm)
            closed.append(result)

    return closed


# ---------------------------------------------------------------------------
# Signal Processing
# ---------------------------------------------------------------------------

def run_strategies(data: dict[str, pd.DataFrame], context: dict,
                   strategy_filter: str = "all") -> list[dict]:
    """Run all strategies and collect signals. Skips disabled strategies."""
    all_signals = []
    strategies = {}

    if strategy_filter in ("all", "crypto"):
        strategies.update(CRYPTO_STRATEGIES)
    if strategy_filter in ("all", "forex"):
        strategies.update(FOREX_STRATEGIES)
    if strategy_filter in ("all", "equity"):
        strategies.update(EQUITY_STRATEGIES)

    # Load disabled strategies from auto-tuner
    disabled = set()
    try:
        from auto_tuner import get_disabled_strategies
        disabled = get_disabled_strategies()
        if disabled:
            print(f"  Auto-tuner: {len(disabled)} strategies disabled")
    except Exception:
        pass

    for name, func in strategies.items():
        if name in disabled:
            continue  # Skip disabled strategy

        try:
            # Some strategies accept context (fear_greed, funding rates, etc.)
            import inspect
            sig = inspect.signature(func)
            if "context" in sig.parameters:
                signals = func(data, context=context)
            else:
                signals = func(data)

            if signals:
                all_signals.extend(signals)
                print(f"  [{name}] -> {len(signals)} signal(s)")
        except Exception as e:
            print(f"  [{name}] ERROR: {e}")

    return all_signals


def rank_and_filter_signals(signals: list[dict], ranker: MLSignalRanker,
                            db: SQLiteStore) -> list[dict]:
    """Rank signals with ML and apply filters."""
    if not signals:
        return []

    # Count convergence: how many strategies fired on the same symbol
    symbol_counts: dict[str, int] = {}
    for s in signals:
        sym = s["symbol"]
        symbol_counts[sym] = symbol_counts.get(sym, 0) + 1

    # Score each signal
    for signal in signals:
        strategy_stats = db.compute_strategy_stats(signal["strategy"])
        convergence = symbol_counts.get(signal["symbol"], 1) - 1
        ml_score = ranker.score_signal(signal, strategy_stats, convergence)
        signal["ml_score"] = round(ml_score, 3)
        signal["convergence"] = convergence

    # Sort by ML score (highest first)
    signals.sort(key=lambda x: x.get("ml_score", 0), reverse=True)

    # Filter: minimum ML score threshold
    MIN_ML_SCORE = 0.40
    filtered = [s for s in signals if s.get("ml_score", 0) >= MIN_ML_SCORE]

    return filtered


def open_new_picks(signals: list[dict], db: SQLiteStore) -> list[str]:
    """Open new picks from top-ranked signals, respecting limits."""
    opened = []
    total_open = db.count_open_picks()

    for signal in signals:
        if total_open >= MAX_OPEN_PICKS:
            break

        strategy = signal["strategy"]
        strategy_open = db.count_open_picks(strategy)
        if strategy_open >= MAX_PICKS_PER_STRATEGY:
            continue

        # Check if we already have this symbol open from this strategy
        existing = db.get_open_picks(strategy)
        existing_symbols = {p["symbol"] for p in existing}
        if signal["symbol"] in existing_symbols:
            continue

        # Record signal
        db.record_signal(signal)

        # Open pick
        pick_id = db.open_pick({
            "strategy": signal["strategy"],
            "symbol": signal["symbol"],
            "category": signal.get("category", ""),
            "signal_type": signal.get("signal_type", "BUY"),
            "entry_price": signal["entry_price"],
            "entry_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "take_profit": signal.get("take_profit"),
            "stop_loss": signal.get("stop_loss"),
            "confidence": signal.get("confidence"),
            "ml_score": signal.get("ml_score"),
            "regime": signal.get("regime"),
            "atr_at_entry": signal.get("atr_at_entry"),
            "rsi_at_entry": signal.get("rsi_at_entry"),
            "volume_ratio": signal.get("volume_ratio"),
            "extra": signal.get("extra", {}),
        })
        opened.append(pick_id)
        total_open += 1

    return opened


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def print_report(signals: list[dict], closed: list[dict],
                 opened: list[str], db: SQLiteStore, elapsed: float):
    """Print formatted scan report."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    summary = db.get_summary()

    print()
    print("=" * 70)
    print(f"  ALPHA ENGINE v{VERSION} — Scan Results")
    print(f"  {now} | {STRATEGY_COUNT} strategies | Scan took {elapsed:.1f}s")
    print("=" * 70)

    # Closed picks
    if closed:
        print(f"\n  CLOSED PICKS ({len(closed)}):")
        for c in closed:
            emoji = "W" if c.get("status") == "WON" else "L"
            print(f"    [{emoji}] {c['symbol']:12s} {c['strategy']:30s} "
                  f"PnL={c['pnl_pct']:+.2f}%  (${c['pnl_dollar']:+.2f})  "
                  f"Exit: {c['exit_reason']}")

    # New signals
    if signals:
        high_conf = [s for s in signals if s.get("ml_score", 0) >= 0.60]
        med_conf = [s for s in signals if 0.40 <= s.get("ml_score", 0) < 0.60]

        if high_conf:
            print(f"\n  HIGH CONFIDENCE SIGNALS (ML >= 0.60): {len(high_conf)}")
            for s in high_conf[:10]:
                ep = s["entry_price"] or 1
                tp_pct = (s["take_profit"] / ep - 1) * 100 if s.get("take_profit") else 0
                sl_pct = (s["stop_loss"] / ep - 1) * 100 if s.get("stop_loss") else 0
                conv_tag = f" [+{s['convergence']} converge]" if s.get("convergence", 0) > 0 else ""
                print(f"    {s['signal_type']:4s}  {s['symbol']:16s} @ {s['entry_price']:<12}")
                print(f"          Strategy: {s['strategy']} (ML={s['ml_score']:.2f}){conv_tag}")
                print(f"          TP: {s['take_profit']} ({tp_pct:+.1f}%)  "
                      f"SL: {s['stop_loss']} ({sl_pct:+.1f}%)  "
                      f"R:R={s.get('risk_reward', 0):.1f}")
                print(f"          {s.get('reason', '')}")
                print()

        if med_conf:
            print(f"  MEDIUM CONFIDENCE SIGNALS (ML 0.40-0.60): {len(med_conf)}")
            for s in med_conf[:5]:
                print(f"    {s['signal_type']:4s} {s['symbol']:16s} @ {s['entry_price']:<12} "
                      f"ML={s['ml_score']:.2f}  {s['strategy']}")
    else:
        print("\n  No signals generated this scan.")

    # Opened picks
    if opened:
        print(f"\n  NEW PICKS OPENED: {len(opened)}")
        for pid in opened:
            print(f"    -> {pid}")

    # Portfolio summary
    print(f"\n  PORTFOLIO: {summary['open_picks']} open | "
          f"{summary['closed_picks']} closed | "
          f"W/L: {summary['won']}/{summary['lost']} | "
          f"Win rate: {summary['win_rate']*100:.1f}%")
    print("=" * 70)


def print_status(db: SQLiteStore):
    """Print current portfolio status."""
    summary = db.get_summary()
    open_picks = db.get_open_picks()

    print("=" * 70)
    print(f"  ALPHA ENGINE v{VERSION} — Portfolio Status")
    print("=" * 70)
    print(f"  Total signals generated: {summary['total_signals']}")
    print(f"  Open picks: {summary['open_picks']}")
    print(f"  Closed picks: {summary['closed_picks']}")
    print(f"  Won: {summary['won']} | Lost: {summary['lost']}")
    print(f"  Win rate: {summary['win_rate']*100:.1f}%")

    if open_picks:
        print(f"\n  OPEN POSITIONS:")
        for p in open_picks:
            print(f"    {p['signal_type']:4s} {p['symbol']:16s} "
                  f"entry={p['entry_price']}  "
                  f"TP={p.get('take_profit', '?')}  "
                  f"SL={p.get('stop_loss', '?')}  "
                  f"ML={p.get('ml_score', '?')}  "
                  f"[{p['strategy']}]")

    # Strategy leaderboard
    all_stats = db.get_all_strategy_stats()
    if all_stats:
        print(f"\n  STRATEGY LEADERBOARD:")
        print(f"  {'Strategy':35s} {'WR':>6s} {'Sharpe':>7s} {'PF':>6s} {'Picks':>6s}")
        print(f"  {'-'*35} {'-'*6} {'-'*7} {'-'*6} {'-'*6}")
        for s in all_stats[:15]:
            print(f"  {s['strategy']:35s} "
                  f"{s.get('win_rate', 0)*100:5.1f}% "
                  f"{s.get('sharpe', 0):6.2f} "
                  f"{s.get('profit_factor', 0):5.2f} "
                  f"{s.get('closed_picks', 0):5d}")

    print("=" * 70)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="ALPHA_ENGINE Live Scanner")
    parser.add_argument("--crypto-only", action="store_true", help="Run crypto strategies only")
    parser.add_argument("--forex-only", action="store_true", help="Run forex strategies only")
    parser.add_argument("--equity-only", action="store_true", help="Run equity strategies only")
    parser.add_argument("--dry-run", action="store_true", help="Show signals without opening picks")
    parser.add_argument("--train-ml", action="store_true", help="Train ML model")
    parser.add_argument("--status", action="store_true", help="Show portfolio status")
    args = parser.parse_args()

    # Initialize
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = SQLiteStore()
    ranker = MLSignalRanker()

    if args.status:
        print_status(db)
        db.close()
        return

    if args.train_ml:
        print("Training ML model...")
        metrics = ranker.train(db)
        print(json.dumps(metrics, indent=2))
        db.close()
        return

    # Determine which symbols to fetch
    strategy_filter = "all"
    symbols = list(ALL_SYMBOLS.keys())
    if args.crypto_only:
        strategy_filter = "crypto"
        symbols = list(CRYPTO_SYMBOLS.keys())
    elif args.forex_only:
        strategy_filter = "forex"
        symbols = list(FOREX_SYMBOLS.keys())
    elif args.equity_only:
        strategy_filter = "equity"
        symbols = list(EQUITY_SYMBOLS.keys())

    start_time = time.time()
    print(f"\nALPHA ENGINE v{VERSION} — Starting scan ({strategy_filter})")
    print(f"  {STRATEGY_COUNT} strategies | {len(symbols)} symbols")
    print(f"  ML model trained: {ranker.is_trained}")
    print()

    # Step 1: Fetch market data
    print("[1/5] Fetching market data...")
    data = fetch_market_data(symbols)
    if not data:
        print("  FATAL: No market data received. Aborting.")
        db.close()
        sys.exit(1)

    # Step 2: Fetch context (Fear & Greed, funding rates, etc.)
    print("[2/5] Fetching context data (sentiment, funding rates)...")
    context = fetch_context_data()
    fg = context.get("fear_greed", {}).get("data", [{}])
    fg_val = fg[0].get("value", "?") if fg else "?"
    print(f"  Fear & Greed: {fg_val}")
    if "funding_rates" in context:
        print(f"  Funding rates: {len(context['funding_rates'])} symbols")

    # Step 3: Check existing open picks (TP/SL/trailing)
    print("[3/5] Checking open picks...")
    closed = check_open_picks(db, data)
    if closed:
        print(f"  Closed {len(closed)} pick(s)")

    # Step 4: Run strategies
    print(f"[4/5] Running {strategy_filter} strategies...")
    signals = run_strategies(data, context, strategy_filter)
    print(f"  Total raw signals: {len(signals)}")

    # Step 5: Rank with ML and open picks
    print("[5/5] Ranking signals with ML...")
    ranked = rank_and_filter_signals(signals, ranker, db)
    print(f"  Signals after ML filter: {len(ranked)}")

    opened = []
    if not args.dry_run and ranked:
        opened = open_new_picks(ranked, db)

    # Auto-train ML if we have enough data
    if not ranker.is_trained:
        closed_count = db.get_summary()["closed_picks"]
        if closed_count >= ranker.MIN_SAMPLES_TO_TRAIN:
            print("\n  Auto-training ML model...")
            metrics = ranker.train(db)
            print(f"  ML training: {metrics.get('status', 'unknown')}")

    # Report
    elapsed = time.time() - start_time
    print_report(ranked, closed, opened, db, elapsed)

    # Save scan snapshot
    scan_snapshot = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": VERSION,
        "strategy_count": STRATEGY_COUNT,
        "symbols_fetched": len(data),
        "raw_signals": len(signals),
        "filtered_signals": len(ranked),
        "picks_opened": len(opened),
        "picks_closed": len(closed),
        "ml_trained": ranker.is_trained,
        "elapsed_seconds": round(elapsed, 1),
    }
    scan_path = DATA_DIR / "last_scan.json"
    with open(scan_path, "w") as f:
        json.dump(scan_snapshot, f, indent=2)

    db.close()
    print(f"\nDone. Scan saved to {scan_path}")


if __name__ == "__main__":
    main()

