#!/usr/bin/env python3
"""
KIMI Rise of the Claw - Live Market Scanner

Fetches real market data via yfinance and applies technical analysis to generate
entry signals for 10 algorithms. Updates live_competition.json, active_picks.json,
and audit_log.json. No fake data - if no signals trigger, picks stay empty.

Requires: yfinance, pandas, numpy (pip install yfinance pandas numpy)
Compatible: Python 3.11, GitHub Actions ubuntu-latest
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"
PERIOD = "3mo"  # ~63 trading days, ensures 20+ day lookback for indicators
MAX_PICKS_PER_ALGO = 3
ALLOCATION_PER_PICK = 2000
STARTING_CAPITAL = 10000

# Symbol groups
STOCKS_ETF = ["SPY", "QQQ", "VTI", "AAPL", "MSFT", "NVDA", "AMD", "TSLA", "META"]
CRYPTO = ["BTC-USD", "ETH-USD", "SOL-USD", "DOGE-USD", "XRP-USD", "SHIB-USD", "BNB-USD"]
FOREX = ["EURUSD=X", "GBPUSD=X", "USDJPY=X"]
PENNY = ["GME", "AMC", "PLTR", "SOFI", "HOOD"]

ALL_SYMBOLS = list(dict.fromkeys(STOCKS_ETF + CRYPTO + FOREX + PENNY))

# Algorithm ID -> symbols it scans
ALGO_SYMBOLS = {
    "etf-masters-live": ["SPY", "QQQ", "VTI"],
    "blue-chip-live": ["AAPL", "MSFT", "NVDA", "META"],
    "technical-momentum-live": ["AMD", "TSLA", "NVDA"],
    "crypto-winners-live": ["BTC-USD", "ETH-USD", "SOL-USD"],
    "meme-scanner-live": ["DOGE-USD", "SHIB-USD"],
    "penny-tracker-live": ["GME", "AMC", "PLTR", "SOFI", "HOOD"],
    "forex-scanner-live": ["EURUSD=X", "GBPUSD=X", "USDJPY=X"],
    "rsi-momentum-live": ["BTC-USD", "ETH-USD", "SOL-USD", "DOGE-USD", "XRP-USD"],
    "alpha-hunter-live": ["BTC-USD", "ETH-USD", "SOL-USD", "NVDA", "TSLA"],
    "pump-watch-live": ["BTC-USD", "ETH-USD", "SOL-USD", "DOGE-USD", "SHIB-USD"],
}


# -----------------------------------------------------------------------------
# Technical Indicators (numpy/pandas only, no TA library)
# -----------------------------------------------------------------------------


def calc_rsi(series: pd.Series, period: int = 14) -> float | None:
    """RSI(14). Returns last value or None if insufficient data."""
    if len(series) < period + 1:
        return None
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)
    avg_gain = gain.rolling(window=period, min_periods=period).mean().iloc[-1]
    avg_loss = loss.rolling(window=period, min_periods=period).mean().iloc[-1]
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return float(100 - (100 / (1 + rs)))


def calc_sma(series: pd.Series, period: int) -> float | None:
    """Simple moving average."""
    if len(series) < period:
        return None
    return float(series.rolling(window=period, min_periods=period).mean().iloc[-1])


def calc_bollinger(series: pd.Series, period: int = 20, std_dev: float = 2.0) -> tuple[float, float, float] | None:
    """Returns (middle, upper, lower) or None."""
    if len(series) < period:
        return None
    mid = series.rolling(window=period, min_periods=period).mean().iloc[-1]
    std = series.rolling(window=period, min_periods=period).std().iloc[-1]
    if pd.isna(std) or std == 0:
        return None
    upper = mid + std_dev * std
    lower = mid - std_dev * std
    return (float(mid), float(upper), float(lower))


def ma_crossover(sma_fast: float, sma_slow: float, sma_fast_prev: float, sma_slow_prev: float) -> bool:
    """True if fast crossed above slow (bullish)."""
    return sma_fast > sma_slow and sma_fast_prev <= sma_slow_prev


def ma_crossed_above(series: pd.Series, fast: int = 10, slow: int = 50) -> bool:
    """True if fast SMA just crossed above slow SMA."""
    if len(series) < slow + 1:
        return False
    sma_fast = calc_sma(series, fast)
    sma_slow = calc_sma(series, slow)
    sma_fast_prev = calc_sma(series.iloc[:-1], fast)
    sma_slow_prev = calc_sma(series.iloc[:-1], slow)
    if any(x is None for x in (sma_fast, sma_slow, sma_fast_prev, sma_slow_prev)):
        return False
    return ma_crossover(sma_fast, sma_slow, sma_fast_prev, sma_slow_prev)


def momentum_5d_pct(series: pd.Series) -> float | None:
    """5-day return as decimal (e.g. 0.02 = 2%)."""
    if len(series) < 6:
        return None
    return float((series.iloc[-1] - series.iloc[-6]) / series.iloc[-6])


def volume_spike(vol_series: pd.Series, mult: float = 1.5) -> bool:
    """True if latest volume > mult * 20-day average."""
    if len(vol_series) < 21:
        return False
    avg = vol_series.iloc[-21:-1].mean()
    if avg == 0:
        return False
    return float(vol_series.iloc[-1]) > mult * float(avg)


def at_lower_band(close: float, lower: float, tolerance: float = 0.005) -> bool:
    """True if price is at or below lower Bollinger band (within tolerance)."""
    return close <= lower * (1 + tolerance)


# -----------------------------------------------------------------------------
# Data Fetching
# -----------------------------------------------------------------------------


def fetch_symbol_data(symbol: str) -> pd.DataFrame | None:
    """Fetch OHLCV for symbol. Returns None on failure."""
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=PERIOD, auto_adjust=True)
        if df is None or df.empty or len(df) < 20:
            return None
        return df
    except Exception:
        return None




# -----------------------------------------------------------------------------
# Signal Generation (algorithm-specific)
# -----------------------------------------------------------------------------


def signal_etf_masters(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """MA crossover on SPY, QQQ, VTI."""
    close = df["Close"]
    if ma_crossed_above(close, 10, 50):
        return "BUY", "10/50 SMA bullish crossover"
    return None, ""


def signal_blue_chip(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """RSI + momentum on AAPL, MSFT, NVDA, META."""
    close = df["Close"]
    rsi = calc_rsi(close, 14)
    mom = momentum_5d_pct(close)
    if rsi is not None and rsi < 30:
        return "BUY", f"RSI oversold ({rsi:.1f})"
    if mom is not None and mom > 0.02:
        vol = df["Volume"] if "Volume" in df.columns else pd.Series(dtype=float)
        if len(vol) >= 21:
            avg_vol = vol.iloc[-21:-1].mean()
            if avg_vol and vol.iloc[-1] > avg_vol:
                return "BUY", f"5d momentum {mom*100:.2f}% with above-avg volume"
    return None, ""


def signal_technical_momentum(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """Bollinger + momentum on volatile stocks."""
    close = df["Close"]
    bb = calc_bollinger(close, 20, 2.0)
    mom = momentum_5d_pct(close)
    if bb and at_lower_band(float(close.iloc[-1]), bb[2]):
        return "BUY", "Price at lower Bollinger band"
    if mom is not None and mom > 0.02:
        return "BUY", f"5d momentum {mom*100:.2f}%"
    return None, ""


def signal_crypto_winners(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """RSI + momentum on BTC, ETH, SOL."""
    close = df["Close"]
    rsi = calc_rsi(close, 14)
    mom = momentum_5d_pct(close)
    if rsi is not None and rsi < 30:
        return "BUY", f"RSI oversold ({rsi:.1f})"
    if mom is not None and mom > 0.02:
        return "BUY", f"5d momentum {mom*100:.2f}%"
    return None, ""


def signal_meme_scanner(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """Momentum + volume spike on DOGE, SHIB."""
    close = df["Close"]
    vol = df["Volume"] if "Volume" in df.columns else pd.Series(dtype=float)
    mom = momentum_5d_pct(close)
    if mom is not None and mom > 0.02 and volume_spike(vol, 1.5):
        return "BUY", f"Momentum {mom*100:.2f}% + volume spike"
    return None, ""


def signal_penny_tracker(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """Volume breakout on GME, AMC, etc."""
    vol = df["Volume"] if "Volume" in df.columns else pd.Series(dtype=float)
    if volume_spike(vol, 2.0):
        return "BUY", "Volume breakout (2x 20d avg)"
    return None, ""


def signal_forex_scanner(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """MA crossover on major pairs."""
    close = df["Close"]
    if ma_crossed_above(close, 10, 50):
        return "BUY", "10/50 SMA bullish crossover"
    return None, ""


def signal_rsi_momentum(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """Pure RSI on crypto."""
    close = df["Close"]
    rsi = calc_rsi(close, 14)
    if rsi is not None and rsi < 30:
        return "BUY", f"RSI oversold ({rsi:.1f})"
    return None, ""


def signal_alpha_hunter(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """Multi-indicator confluence: RSI + Bollinger + momentum."""
    close = df["Close"]
    rsi = calc_rsi(close, 14)
    bb = calc_bollinger(close, 20, 2.0)
    mom = momentum_5d_pct(close)
    reasons = []
    if rsi is not None and rsi < 35:
        reasons.append(f"RSI {rsi:.1f}")
    if bb and at_lower_band(float(close.iloc[-1]), bb[2]):
        reasons.append("at lower BB")
    if mom is not None and mom > 0.01:
        reasons.append(f"mom {mom*100:.1f}%")
    if len(reasons) >= 2:
        return "BUY", "Confluence: " + ", ".join(reasons)
    return None, ""


def signal_pump_watch(symbol: str, df: pd.DataFrame) -> tuple[str | None, str]:
    """Volume spike detection on crypto."""
    vol = df["Volume"] if "Volume" in df.columns else pd.Series(dtype=float)
    if volume_spike(vol, 2.0):
        return "BUY", "Volume spike (2x 20d avg)"
    return None, ""


SIGNAL_FUNCS = {
    "etf-masters-live": signal_etf_masters,
    "blue-chip-live": signal_blue_chip,
    "technical-momentum-live": signal_technical_momentum,
    "crypto-winners-live": signal_crypto_winners,
    "meme-scanner-live": signal_meme_scanner,
    "penny-tracker-live": signal_penny_tracker,
    "forex-scanner-live": signal_forex_scanner,
    "rsi-momentum-live": signal_rsi_momentum,
    "alpha-hunter-live": signal_alpha_hunter,
    "pump-watch-live": signal_pump_watch,
}


# -----------------------------------------------------------------------------
# State & Persistence
# -----------------------------------------------------------------------------


def load_json(path: Path, default: dict | list) -> dict | list:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path: Path, data: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def append_audit(audit_path: Path, entry: dict) -> None:
    log = load_json(audit_path, [])
    if not isinstance(log, list):
        log = []
    log.append(entry)
    save_json(audit_path, log)


# -----------------------------------------------------------------------------
# Main Scanner Logic
# -----------------------------------------------------------------------------


def run_scanner() -> int:
    """Main entry. Returns 0 on success."""
    print("=" * 60)
    print("KIMI Rise of the Claw - Live Market Scanner")
    print("=" * 60)
    now = datetime.now(timezone.utc)
    print(f"Timestamp: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print()

    # Paths
    live_path = DATA_DIR / "live_competition.json"
    active_path = DATA_DIR / "active_picks.json"
    audit_path = DATA_DIR / "audit_log.json"

    # Load state
    live = load_json(live_path, {})
    if not live:
        live = {
            "competition": {
                "name": "KIMI Rise of the Claw - LIVE",
                "type": "Forward-Facing Paper Trading",
                "startDate": "2026-02-16",
                "startingCapital": STARTING_CAPITAL,
                "status": "ACTIVE",
                "lastUpdated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "updateFrequency": "Every 15 minutes",
            },
            "algorithms": [],
            "todaysPicks": [],
            "marketStatus": {
                "usMarkets": "OPEN",
                "cryptoMarkets": "24/7",
                "forexMarkets": "OPEN",
                "lastMarketCheck": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        }

    algos_by_id = {a["id"]: a for a in live.get("algorithms", [])}
    if not algos_by_id:
        # Initialize algorithms from spec
        algo_templates = [
            ("etf-masters-live", "ETF Masters", "stock"),
            ("blue-chip-live", "Blue Chip Growth", "stock"),
            ("technical-momentum-live", "Technical Momentum", "stock"),
            ("crypto-winners-live", "Crypto Winners Scanner", "crypto"),
            ("meme-scanner-live", "Meme Coin Scanner", "meme"),
            ("penny-tracker-live", "Penny Stock Tracker", "penny"),
            ("forex-scanner-live", "Forex Scanner", "forex"),
            ("rsi-momentum-live", "RSI Momentum 5", "crypto"),
            ("alpha-hunter-live", "Alpha Hunter", "crypto"),
            ("pump-watch-live", "Pump Watch", "crypto"),
        ]
        live["algorithms"] = [
            {
                "id": aid,
                "name": name,
                "category": cat,
                "startingValue": STARTING_CAPITAL,
                "currentValue": STARTING_CAPITAL,
                "cash": STARTING_CAPITAL,
                "totalReturn": 0,
                "activePicks": [],
                "closedPicks": [],
                "status": "READY",
                "nextAction": "Scan for signals",
            }
            for aid, name, cat in algo_templates
        ]
        algos_by_id = {a["id"]: a for a in live["algorithms"]}

    # Include symbols from existing picks so we can update their currentPrice
    extra_symbols = set()
    for algo in live.get("algorithms", []):
        for p in algo.get("activePicks", []):
            sym = p.get("symbol")
            if sym and sym not in ALL_SYMBOLS:
                extra_symbols.add(sym)
    fetch_symbols = ALL_SYMBOLS + list(extra_symbols)

    # Fetch market data
    print("Fetching market data...")
    result_data: dict[str, pd.DataFrame] = {}
    for sym in fetch_symbols:
        df = fetch_symbol_data(sym)
        if df is not None:
            result_data[sym] = df
        elif sym in ALL_SYMBOLS:
            print(f"  ⚠ Skipped {sym} (fetch failed or insufficient data)")
    data = result_data
    if not data:
        print("No market data available. Exiting without changes.")
        append_audit(
            audit_path,
            {
                "timestamp": now.isoformat(),
                "event": "SCAN_FAILED",
                "reason": "No symbols could be fetched",
            },
        )
        return 0

    print(f"  Fetched {len(data)} symbols")
    print()

    new_picks_flat: list[dict] = []
    signals_found = 0

    for algo_id, func in SIGNAL_FUNCS.items():
        algo = algos_by_id.get(algo_id)
        if not algo:
            continue

        symbols = ALGO_SYMBOLS.get(algo_id, [])
        cash = float(algo.get("cash", STARTING_CAPITAL))
        picks = algo.get("activePicks", [])
        held = {p["symbol"] for p in picks}

        for symbol in symbols:
            if symbol not in data:
                continue
            df = data[symbol]
            signal, reason = func(symbol, df)
            if signal != "BUY" or not reason:
                continue

            current_price = float(df["Close"].iloc[-1])
            if current_price <= 0:
                continue

            # Audit every signal
            append_audit(
                audit_path,
                {
                    "timestamp": now.isoformat(),
                    "algorithm": algo_id,
                    "symbol": symbol,
                    "signal": signal,
                    "reason": reason,
                    "price": current_price,
                },
            )
            signals_found += 1

            # Skip if already holding or no capacity
            if symbol in held:
                continue
            if len(picks) >= MAX_PICKS_PER_ALGO:
                continue
            if cash < 100:
                continue

            allocation = min(ALLOCATION_PER_PICK, cash)
            shares = allocation / current_price
            pick = {
                "symbol": symbol,
                "entryPrice": round(current_price, 6),
                "currentPrice": round(current_price, 6),
                "entryDate": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "signal": signal,
                "reason": reason,
                "shares": round(shares, 6),
                "allocation": round(allocation, 2),
            }
            picks.append(pick)
            new_picks_flat.append({**pick, "algorithm": algo_id, "algorithmName": algo.get("name", "")})
            cash -= allocation
            held.add(symbol)
            print(f"  {algo.get('name', algo_id)}: BUY {symbol} @ {current_price:.4f} - {reason}")

        algo["activePicks"] = picks
        algo["cash"] = round(cash, 2)

    # Update currentPrice for all existing picks and compute values
    for algo in live["algorithms"]:
        picks = algo.get("activePicks", [])
        cash = float(algo.get("cash", STARTING_CAPITAL))
        total_equity = 0.0
        for p in picks:
            sym = p["symbol"]
            if sym in data:
                curr = float(data[sym]["Close"].iloc[-1])
                p["currentPrice"] = round(curr, 6)
            entry = p.get("entryPrice") or 0
            curr_price = p.get("currentPrice") or entry
            allocation = p.get("allocation")
            shares = p.get("shares")
            if allocation and allocation > 0 and entry and entry > 0:
                total_equity += allocation * (curr_price / entry)
            elif shares and shares > 0:
                total_equity += shares * curr_price
            elif entry and entry > 0:
                # Legacy pick: infer allocation for valuation
                total_equity += ALLOCATION_PER_PICK * (curr_price / entry)
        algo["currentValue"] = round(cash + total_equity, 2)
        start = float(algo.get("startingValue", STARTING_CAPITAL))
        algo["totalReturn"] = round(((algo["currentValue"] - start) / start) * 100, 2)

    if signals_found == 0:
        print("  No new entry signals met threshold.")
        append_audit(
            audit_path,
            {"timestamp": now.isoformat(), "event": "SCAN_COMPLETE", "reason": "no signals met threshold", "newPicks": 0},
        )

    # Persist
    live["competition"]["lastUpdated"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    live["marketStatus"]["lastMarketCheck"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    live["todaysPicks"] = new_picks_flat

    save_json(live_path, live)

    # active_picks.json - flat format
    all_picks: list[dict] = []
    for algo in live["algorithms"]:
        for p in algo.get("activePicks", []):
            all_picks.append({
                **p,
                "algorithm": algo["id"],
                "algorithmName": algo.get("name", ""),
            })
    active_doc = {
        "dataType": "FORWARD_TEST",
        "disclaimer": "Only real, auditable trades appear here. Each entry has a timestamp, signal source, and verifiable entry price.",
        "activePicks": all_picks,
        "auditTrail": [],
        "lastUpdated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "Competition launched Feb 16, 2026. All 10 algorithms actively scanning markets.",
    }
    save_json(active_path, active_doc)

    print()
    print("Summary:")
    for algo in live["algorithms"]:
        n = len(algo.get("activePicks", []))
        val = algo.get("currentValue", 0)
        ret = algo.get("totalReturn", 0)
        print(f"  {algo.get('name', '?'):25} ${val:>8.2f} ({ret:+.2f}%)  {n} picks")
    print()
    print("Done. Exit 0.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run_scanner())
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
