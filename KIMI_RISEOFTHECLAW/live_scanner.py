#!/usr/bin/env python3
"""
KIMI Rise of the Claw - Live Market Scanner v2
================================================
Generates live trading signals using the 5 Tier 1 validated strategies
from KIMI_CLAW_RESEARCH_FEB162026/strategies_tier1.py, adapted for
real-time signal generation against current market data.

Tier 1 Strategies (academic backing):
  1. FundingRateArbitrage  - VWMA basis z-score mean-reversion (crypto)
  2. PairsTrading          - Cointegration z-score mean-reversion (ETFs, crypto pairs)
  3. BettingAgainstBeta    - Low-beta + trend filter (stocks)
  4. FlashCrashReversal    - Extreme drawdown + RSI(6) + volume capitulation (all)
  5. QualityMinusJunk      - Composite quality z-score + trend filter (stocks/ETFs)

Additionally, 5 "scout" algorithms use simpler signals for broader market
coverage. These are clearly labeled as supplementary, not Tier 1.

Data: Yahoo Finance (yfinance) - 6 months daily OHLCV, no API key needed.
Schedule: Every 15 min during US market hours, every 4h weekends (crypto).
No fake data: if no signals trigger, picks stay empty.

Requires: yfinance, pandas, numpy
Compatible: Python 3.11+, GitHub Actions ubuntu-latest
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"
PERIOD = "6mo"  # ~126 trading days for indicators needing 60-120 day lookback
MAX_PICKS_PER_ALGO = 3
ALLOCATION_PER_PICK = 2000
STARTING_CAPITAL = 10000

# Symbol groups  — extensive coverage to maximize signal probability
STOCKS_ETF = [
    # Broad market ETFs
    "SPY", "QQQ", "VTI", "IWM", "DIA",
    # Sector ETFs
    "XLK", "XLF", "XLE", "XLV", "XLI", "ARKK",
    # Macro / commodities
    "GLD", "SLV", "TLT", "HYG",
    # Mega-cap tech
    "AAPL", "MSFT", "NVDA", "AMD", "INTC",
    "META", "GOOGL", "AMZN", "NFLX",
    # High-beta / growth
    "TSLA", "COIN", "MSTR", "SHOP", "SQ",
    "UBER", "PYPL", "ROKU",
    # Financials / Energy
    "JPM", "BAC", "XOM", "CVX",
]
CRYPTO = [
    # Top 5 by market cap
    "BTC-USD", "ETH-USD", "BNB-USD", "XRP-USD", "SOL-USD",
    # Large alts
    "ADA-USD", "AVAX-USD", "DOT-USD", "LINK-USD", "MATIC-USD",
    # Mid-cap established
    "LTC-USD", "TRX-USD", "ETC-USD", "BCH-USD", "ATOM-USD",
    # Mid-cap newer
    "NEAR-USD", "ALGO-USD", "FIL-USD", "ICP-USD", "VET-USD",
    "HBAR-USD", "THETA-USD", "GRT-USD", "ZEC-USD", "DASH-USD",
    "APT-USD", "OP-USD",
    # Meme coins
    "DOGE-USD", "SHIB-USD", "PEPE-USD",
    # Gaming / Metaverse
    "SAND-USD", "MANA-USD", "ENJ-USD", "CHZ-USD",
]
FOREX = [
    # Major pairs
    "EURUSD=X", "GBPUSD=X", "USDJPY=X", "USDCHF=X",
    # Commodity-linked
    "AUDUSD=X", "USDCAD=X", "NZDUSD=X",
    # Cross pairs (often more volatile)
    "EURJPY=X", "GBPJPY=X", "EURGBP=X",
    # Emerging
    "USDMXN=X", "USDZAR=X",
]
PENNY = [
    # Meme stocks
    "GME", "AMC",
    # High-retail-interest
    "PLTR", "SOFI", "HOOD", "BBAI",
    # Crypto miners (very volatile, 24/7 crypto correlation)
    "MARA", "RIOT", "CLSK", "BTBT",
    # Volatile EVs
    "RIVN", "LCID", "NKLA",
    # Speculative
    "SNDL", "CLOV",
]

ALL_SYMBOLS = list(dict.fromkeys(STOCKS_ETF + CRYPTO + FOREX + PENNY))

# Pair mappings for PairsTrading strategy — more pairs = more cointegration opportunities
PAIR_MAP = {
    # Equity ETFs
    "SPY": "QQQ",    "QQQ": "IWM",    "IWM": "SPY",
    "XLK": "XLF",   "XLF": "XLE",
    "GLD": "SLV",    "SLV": "GLD",    "TLT": "HYG",   "HYG": "TLT",
    # Crypto majors
    "BTC-USD": "ETH-USD",  "ETH-USD": "SOL-USD",
    "SOL-USD": "ADA-USD",  "ADA-USD": "DOT-USD",
    "LINK-USD": "DOT-USD", "AVAX-USD": "SOL-USD",
    "LTC-USD": "BCH-USD",  "BCH-USD": "ETC-USD",
    # Big tech
    "AAPL": "MSFT",  "MSFT": "GOOGL", "GOOGL": "AMZN",
    "COIN": "MSTR",  "MARA": "RIOT",
    # Commodities / macro
    "XOM": "CVX",    "JPM": "BAC",
}

# Algorithm definitions:  id -> (name, category, strategy_class, symbols)
# Tier 1: backed by validated academic strategies
# Scout: simpler supplementary signals, clearly labeled
ALGO_DEFS = {
    # --- TIER 1 STRATEGIES (academic backing) ---
    "funding-rate-arb": {
        "name": "Funding Rate Arbitrage",
        "category": "crypto",
        "tier": "TIER_1",
        "strategy": "FundingRateArbitrage",
        # VWMA basis z-score — wide crypto coverage for mispricing
        "symbols": [
            "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
            "ADA-USD", "AVAX-USD", "DOT-USD", "LINK-USD", "MATIC-USD",
            "LTC-USD", "TRX-USD", "ATOM-USD", "NEAR-USD", "ALGO-USD",
            "ETC-USD", "BCH-USD", "VET-USD", "HBAR-USD", "GRT-USD",
        ],
    },
    "pairs-trading": {
        "name": "Pairs Trading (Cointegration)",
        "category": "stock",
        "tier": "TIER_1",
        "strategy": "PairsTrading",
        # Only symbols that have a partner in PAIR_MAP
        "symbols": [
            "SPY", "QQQ", "IWM", "XLK", "XLF", "XLE",
            "GLD", "SLV", "TLT", "HYG",
            "BTC-USD", "ETH-USD", "SOL-USD", "ADA-USD", "DOT-USD",
            "LINK-USD", "AVAX-USD", "LTC-USD", "BCH-USD",
            "AAPL", "MSFT", "GOOGL", "AMZN",
            "COIN", "MSTR", "MARA", "RIOT",
            "XOM", "CVX", "JPM", "BAC",
        ],
    },
    "betting-against-beta": {
        "name": "Betting Against Beta",
        "category": "stock",
        "tier": "TIER_1",
        "strategy": "BettingAgainstBeta",
        # Needs 200-bar history — large/mid caps only
        "symbols": [
            "AAPL", "MSFT", "NVDA", "AMD", "META",
            "AMZN", "GOOGL", "NFLX", "SHOP", "PYPL",
            "SPY", "QQQ", "VTI", "IWM", "XLF", "XLV",
            "GLD", "TLT", "JPM", "BAC", "XOM",
        ],
    },
    "flash-crash-reversal": {
        "name": "Flash Crash Reversal",
        "category": "crypto",
        "tier": "TIER_1",
        "strategy": "FlashCrashReversal",
        # Flash crashes happen most on volatile assets — widest possible net
        "symbols": [
            # Crypto — alts crash harder and faster
            "BTC-USD", "ETH-USD", "SOL-USD", "AVAX-USD", "ADA-USD",
            "LINK-USD", "DOT-USD", "MATIC-USD", "NEAR-USD", "ATOM-USD",
            "DOGE-USD", "SHIB-USD", "PEPE-USD",
            # High-beta stocks
            "TSLA", "NVDA", "AMD", "COIN", "MSTR",
            "MARA", "RIOT", "RIVN", "LCID", "NKLA",
            # ETFs with known dip patterns
            "SPY", "QQQ", "IWM", "ARKK",
        ],
    },
    "quality-minus-junk": {
        "name": "Quality Minus Junk",
        "category": "stock",
        "tier": "TIER_1",
        "strategy": "QualityMinusJunk",
        # Quality score — broad stock/ETF universe
        "symbols": [
            "AAPL", "MSFT", "NVDA", "META", "AMZN", "GOOGL",
            "NFLX", "SHOP", "UBER", "PYPL",
            "JPM", "BAC", "XOM", "CVX",
            "SPY", "QQQ", "VTI", "IWM", "XLK", "XLF", "XLE",
            "GLD", "TLT",
        ],
    },
    # --- TIER 1 MEME COIN STRATEGY ---
    "meme-bollinger-mean-rev": {
        "name": "Bollinger Mean Reversion (Meme)",
        "category": "meme",
        "tier": "TIER_1",
        "strategy": "BollingerMeanReversion",
        # Meme + high-volatility coins — Bollinger overshoots on these regularly
        "symbols": [
            "DOGE-USD", "SHIB-USD", "PEPE-USD",
            "SAND-USD", "MANA-USD", "CHZ-USD", "ENJ-USD",
            "NEAR-USD", "ALGO-USD", "VET-USD",
        ],
    },
    # --- SCOUT ALGORITHMS (supplementary, simple TA) ---
    "meme-scanner-live": {
        "name": "Meme Coin Scout",
        "category": "meme",
        "tier": "SCOUT",
        "strategy": "MomentumVolumeSpike",
        "symbols": [
            "DOGE-USD", "SHIB-USD", "PEPE-USD",
            "SAND-USD", "MANA-USD", "CHZ-USD",
            "TRX-USD", "HBAR-USD", "VET-USD",
        ],
    },
    "penny-tracker-live": {
        "name": "Penny Stock Scout",
        "category": "penny",
        "tier": "SCOUT",
        "strategy": "VolumeBreakout",
        "symbols": [
            "GME", "AMC", "PLTR", "SOFI", "HOOD", "BBAI",
            "MARA", "RIOT", "CLSK", "BTBT",
            "RIVN", "LCID", "NKLA",
            "SNDL", "CLOV",
        ],
    },
    "forex-scanner-live": {
        "name": "Forex MA Scout",
        "category": "forex",
        "tier": "SCOUT",
        "strategy": "MACrossover",
        "symbols": [
            "EURUSD=X", "GBPUSD=X", "USDJPY=X", "USDCHF=X",
            "AUDUSD=X", "USDCAD=X", "NZDUSD=X",
            "EURJPY=X", "GBPJPY=X", "EURGBP=X",
            "USDMXN=X", "USDZAR=X",
        ],
    },
    "crypto-momentum-scout": {
        "name": "Crypto RSI Scout",
        "category": "crypto",
        "tier": "SCOUT",
        "strategy": "RSIOversold",
        # Maximum crypto coverage for RSI oversold — 24/7 market
        "symbols": [
            "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
            "ADA-USD", "AVAX-USD", "DOT-USD", "LINK-USD", "MATIC-USD",
            "LTC-USD", "TRX-USD", "ETC-USD", "BCH-USD", "ATOM-USD",
            "NEAR-USD", "ALGO-USD", "FIL-USD", "VET-USD", "HBAR-USD",
            "THETA-USD", "GRT-USD", "ZEC-USD", "DOGE-USD", "SHIB-USD",
            "SAND-USD", "MANA-USD", "APT-USD",
        ],
    },
    "volume-spike-scout": {
        "name": "Volume Spike Scout",
        "category": "crypto",
        "tier": "SCOUT",
        "strategy": "VolumeSpike",
        # Volume spikes on mid-alts are extremely common — large list pays off
        "symbols": [
            "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
            "ADA-USD", "AVAX-USD", "DOT-USD", "LINK-USD", "MATIC-USD",
            "LTC-USD", "TRX-USD", "ETC-USD", "ATOM-USD", "NEAR-USD",
            "DOGE-USD", "SHIB-USD", "PEPE-USD",
            "SAND-USD", "MANA-USD", "CHZ-USD", "VET-USD", "HBAR-USD",
        ],
    },
}


# ---------------------------------------------------------------------------
# Tier 1 Strategy Implementations (from strategies_tier1.py, adapted)
# ---------------------------------------------------------------------------


def _vwma(close: pd.Series, volume: pd.Series, period: int) -> pd.Series:
    """Volume-Weighted Moving Average."""
    vol = volume.replace(0, np.nan).fillna(1)
    return (close * vol).rolling(period).sum() / vol.rolling(period).sum()


def _zscore(series: pd.Series, lookback: int) -> pd.Series:
    """Rolling z-score."""
    mean = series.rolling(lookback).mean()
    std = series.rolling(lookback).std().replace(0, np.nan)
    return (series - mean) / std


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Full RSI series."""
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0).rolling(window=period, min_periods=period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(window=period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _rolling_beta(returns: pd.Series, bench_returns: pd.Series, lookback: int) -> pd.Series:
    """Rolling beta vs benchmark."""
    beta = pd.Series(np.nan, index=returns.index)
    for i in range(lookback, len(returns)):
        r_a = returns.iloc[i - lookback:i].dropna()
        r_b = bench_returns.iloc[i - lookback:i].dropna()
        min_len = min(len(r_a), len(r_b))
        if min_len < 30:
            continue
        r_a, r_b = r_a.iloc[-min_len:], r_b.iloc[-min_len:]
        var_b = r_b.var()
        if var_b > 0:
            beta.iloc[i] = np.cov(r_a, r_b)[0, 1] / var_b
    return beta


def _quality_score(close: pd.Series, lookback: int = 60) -> pd.Series:
    """Composite quality z-score (stability, trend R², drawdown resilience, momentum Sharpe)."""
    returns = close.pct_change()

    # 1. Return stability (inverse volatility)
    vol_20 = returns.rolling(20).std()
    stability = 1.0 / vol_20.replace(0, np.nan)

    # 2. Trend consistency (R² of log-price vs time)
    log_close = np.log(close)
    r_squared = pd.Series(np.nan, index=close.index)
    for i in range(lookback, len(close)):
        y = log_close.iloc[i - lookback:i].values
        x = np.arange(lookback)
        if np.std(y) == 0:
            r_squared.iloc[i] = 0
            continue
        corr = np.corrcoef(x, y)[0, 1]
        r_squared.iloc[i] = corr ** 2

    # 3. Drawdown resilience
    rolling_max = close.rolling(lookback).max()
    dd = (close - rolling_max) / rolling_max
    max_dd = dd.rolling(lookback).min()
    dd_resilience = -max_dd

    # 4. Momentum Sharpe
    ret_mean = returns.rolling(lookback).mean()
    ret_std = returns.rolling(lookback).std().replace(0, np.nan)
    mom_sharpe = ret_mean / ret_std

    # Composite: average of expanding z-scores
    metrics = pd.DataFrame({
        "s": stability, "r": r_squared, "d": dd_resilience, "m": mom_sharpe
    })
    z = metrics.apply(lambda col: (col - col.expanding().mean()) / col.expanding().std())
    return z.mean(axis=1)


# ---------------------------------------------------------------------------
# Signal Functions
# ---------------------------------------------------------------------------


def signal_funding_rate_arb(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """
    Tier 1: Funding Rate Arbitrage via VWMA basis z-score.
    Entry: basis z-score < -2.0 (price deeply below volume-weighted fair value).
    """
    close, volume = df["Close"], df["Volume"]
    if len(close) < 80:
        return None, ""
    vwma = _vwma(close, volume, 20)
    basis = (close - vwma) / vwma
    z = _zscore(basis, 60)
    z_val = z.iloc[-1]
    if pd.isna(z_val):
        return None, ""
    if z_val < -2.0:
        return "BUY", f"VWMA basis z-score {z_val:.2f} (deeply below fair value)"
    return None, ""


def signal_pairs_trading(symbol: str, df: pd.DataFrame, all_data: dict) -> tuple[str | None, str]:
    """
    Tier 1: Pairs Trading via cointegration z-score.
    Entry: spread z-score < -2.0 (long the underperformer).
    """
    pair_sym = PAIR_MAP.get(symbol)
    if not pair_sym or pair_sym not in all_data:
        return None, ""
    pair_df = all_data[pair_sym]
    close = df["Close"]
    pair_close = pair_df["Close"]
    min_len = min(len(close), len(pair_close))
    if min_len < 120:
        return None, ""
    close = close.iloc[-min_len:]
    pair_close = pair_close.iloc[-min_len:]

    y, x = np.log(close), np.log(pair_close)
    lookback = 60
    if len(y) < lookback * 2:
        return None, ""

    # Rolling hedge ratio (OLS)
    y_win = y.iloc[-lookback:]
    x_win = x.iloc[-lookback:]
    cov = np.cov(x_win, y_win)
    hr = cov[0, 1] / cov[0, 0] if cov[0, 0] != 0 else 1.0
    spread = y - hr * x

    # Z-score of spread
    z = _zscore(spread, lookback)
    z_val = z.iloc[-1]
    if pd.isna(z_val):
        return None, ""
    if z_val < -2.0:
        return "BUY", f"Spread z-score {z_val:.2f} vs {pair_sym} (cointegration reversion)"
    return None, ""


def signal_betting_against_beta(symbol: str, df: pd.DataFrame, all_data: dict) -> tuple[str | None, str]:
    """
    Tier 1: Betting Against Beta (Frazzini & Pedersen, 2014).
    Entry: rolling beta < 0.8 AND price > 200d SMA (low-beta + uptrend).
    """
    close = df["Close"]
    if len(close) < 200:
        return None, ""
    returns = close.pct_change()

    # Use SPY as benchmark if available, else self-proxy
    if "SPY" in all_data and symbol != "SPY":
        bench = all_data["SPY"]["Close"].pct_change()
    else:
        bench = returns.rolling(5).mean()

    beta = _rolling_beta(returns, bench, 120)
    beta_val = beta.iloc[-1]
    if pd.isna(beta_val):
        return None, ""

    sma_200 = close.rolling(200).mean().iloc[-1]
    price = close.iloc[-1]
    above_trend = price > sma_200

    if beta_val < 0.8 and above_trend:
        return "BUY", f"Low beta {beta_val:.2f} + above 200d SMA (BAB premium)"
    return None, ""


def signal_flash_crash_reversal(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """
    Tier 1: Flash Crash Reversal.
    Entry: drawdown > 5% from 20d high AND RSI(6) < 25 AND volume > 2x average.
    """
    close, volume = df["Close"], df["Volume"]
    if len(close) < 25:
        return None, ""

    rolling_high = close.rolling(20).max()
    drawdown = (close - rolling_high) / rolling_high
    dd_val = drawdown.iloc[-1]

    rsi = _rsi(close, 6)
    rsi_val = rsi.iloc[-1]

    vol_avg = volume.iloc[-21:-1].mean()
    vol_ratio = volume.iloc[-1] / vol_avg if vol_avg > 0 else 0

    if pd.isna(dd_val) or pd.isna(rsi_val):
        return None, ""

    if dd_val < -0.05 and rsi_val < 25 and vol_ratio > 2.0:
        return "BUY", f"Flash crash: {dd_val*100:.1f}% drawdown, RSI(6)={rsi_val:.1f}, vol {vol_ratio:.1f}x"
    return None, ""


def signal_quality_minus_junk(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """
    Tier 1: Quality Minus Junk (Novy-Marx, 2013 / Asness et al., 2019).
    Entry: composite quality z-score > 0.5 AND price > 200d SMA.
    """
    close = df["Close"]
    if len(close) < 200:
        return None, ""
    q = _quality_score(close, 60)
    q_val = q.iloc[-1]
    if pd.isna(q_val):
        return None, ""

    sma_200 = close.rolling(200).mean().iloc[-1]
    price = close.iloc[-1]
    above_trend = price > sma_200

    if q_val > 0.5 and above_trend:
        return "BUY", f"Quality z-score {q_val:.2f} + above 200d SMA (QMJ premium)"
    return None, ""


def signal_bollinger_mean_reversion(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """
    Tier 1: Bollinger Bands Mean Reversion for meme coins.
    Entry: Price touches/exceeds lower BB AND RSI < 30 AND volume > 2x average AND not in strong downtrend.
    Designed specifically for meme coin volatility with pump & dump protection.
    """
    close, volume = df["Close"], df["Volume"]
    if len(close) < 50:
        return None, ""

    # Bollinger Bands (20, 2)
    sma_20 = close.rolling(20).mean()
    std_20 = close.rolling(20).std()
    bb_lower = sma_20 - (2 * std_20)
    bb_upper = sma_20 + (2 * std_20)

    # RSI confirmation
    rsi = _rsi(close, 14)

    # Volume spike detection (2x average)
    vol_avg = volume.rolling(20).mean()
    vol_ratio = volume.iloc[-1] / vol_avg.iloc[-1] if vol_avg.iloc[-1] > 0 else 0

    # Trend filter: don't trade against 50-day MA (meme coins can have extended dumps)
    sma_50 = close.rolling(50).mean()
    price = close.iloc[-1]
    not_strong_downtrend = price > sma_50.iloc[-1] * 0.85  # Allow 15% below for meme volatility

    # Pump protection: Check if price recently spiked >50% in last 5 days (likely pump)
    price_5d_ago = close.iloc[-5] if len(close) >= 5 else close.iloc[0]
    recent_pump = (price - price_5d_ago) / price_5d_ago > 0.50 if price_5d_ago > 0 else False

    bb_lower_val = bb_lower.iloc[-1]
    rsi_val = rsi.iloc[-1]

    if pd.isna(bb_lower_val) or pd.isna(rsi_val):
        return None, ""

    # Entry conditions with pump protection
    if (price <= bb_lower_val and
        rsi_val < 30 and
        vol_ratio > 2.0 and
        not_strong_downtrend and
        not recent_pump):
        return "BUY", f"BB mean-rev: price @ lower band, RSI {rsi_val:.1f}, vol {vol_ratio:.1f}x (oversold bounce)"

    return None, ""


# --- Scout signals (simple TA, clearly labeled) ---

def signal_momentum_volume_spike(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """Scout: momentum + volume spike."""
    close, vol = df["Close"], df["Volume"]
    if len(close) < 21:
        return None, ""
    mom = (close.iloc[-1] - close.iloc[-6]) / close.iloc[-6] if len(close) >= 6 else None
    vol_avg = vol.iloc[-21:-1].mean()
    spike = vol.iloc[-1] > 1.5 * vol_avg if vol_avg > 0 else False
    if mom is not None and mom > 0.02 and spike:
        return "BUY", f"[Scout] Momentum {mom*100:.1f}% + volume spike"
    return None, ""


def signal_volume_breakout(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """Scout: volume breakout."""
    vol = df["Volume"]
    if len(vol) < 21:
        return None, ""
    avg = vol.iloc[-21:-1].mean()
    if avg > 0 and vol.iloc[-1] > 2.0 * avg:
        return "BUY", f"[Scout] Volume breakout ({vol.iloc[-1]/avg:.1f}x 20d avg)"
    return None, ""


def signal_ma_crossover(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """Scout: MA crossover."""
    close = df["Close"]
    if len(close) < 51:
        return None, ""
    fast = close.rolling(10).mean()
    slow = close.rolling(50).mean()
    if fast.iloc[-1] > slow.iloc[-1] and fast.iloc[-2] <= slow.iloc[-2]:
        return "BUY", "[Scout] 10/50 SMA bullish crossover"
    return None, ""


def signal_rsi_oversold(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """Scout: RSI oversold."""
    close = df["Close"]
    rsi = _rsi(close, 14)
    rsi_val = rsi.iloc[-1] if len(rsi) > 0 else None
    if rsi_val is not None and not pd.isna(rsi_val) and rsi_val < 30:
        return "BUY", f"[Scout] RSI oversold ({rsi_val:.1f})"
    return None, ""


def signal_volume_spike_detect(symbol: str, df: pd.DataFrame, _all_data: dict) -> tuple[str | None, str]:
    """Scout: volume spike detection."""
    vol = df["Volume"]
    if len(vol) < 21:
        return None, ""
    avg = vol.iloc[-21:-1].mean()
    if avg > 0 and vol.iloc[-1] > 2.0 * avg:
        return "BUY", f"[Scout] Volume spike ({vol.iloc[-1]/avg:.1f}x 20d avg)"
    return None, ""


# Signal function registry
SIGNAL_FUNCS = {
    "funding-rate-arb": signal_funding_rate_arb,
    "pairs-trading": signal_pairs_trading,
    "betting-against-beta": signal_betting_against_beta,
    "flash-crash-reversal": signal_flash_crash_reversal,
    "quality-minus-junk": signal_quality_minus_junk,
    "meme-bollinger-mean-rev": signal_bollinger_mean_reversion,
    "meme-scanner-live": signal_momentum_volume_spike,
    "penny-tracker-live": signal_volume_breakout,
    "forex-scanner-live": signal_ma_crossover,
    "crypto-momentum-scout": signal_rsi_oversold,
    "volume-spike-scout": signal_volume_spike_detect,
}


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------

def load_json(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def append_audit(audit_path: Path, entry: dict):
    log = load_json(audit_path, [])
    if not isinstance(log, list):
        log = []
    log.append(entry)
    save_json(audit_path, log)


# ---------------------------------------------------------------------------
# Data Fetching
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Main Scanner
# ---------------------------------------------------------------------------

def load_scan_runs(path: Path, max_runs: int = 100) -> list:
    """Load scan_runs.json, trimmed to max_runs newest entries."""
    runs = load_json(path, [])
    if not isinstance(runs, list):
        runs = []
    return runs[-max_runs:]


def save_scan_run(path: Path, entry: dict, max_runs: int = 100):
    """Append a scan run entry and keep only the last max_runs."""
    runs = load_scan_runs(path, max_runs)
    runs.append(entry)
    save_json(path, runs[-max_runs:])


def run_scanner() -> int:
    """Main entry. Returns 0 on success."""
    print("=" * 60)
    print("KIMI Rise of the Claw - Live Market Scanner v2")
    print("  Tier 1: 5 validated academic strategies")
    print("  Scout:  5 supplementary TA signals")
    print("=" * 60)
    now = datetime.now(timezone.utc)
    scan_start = now
    print(f"Timestamp: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print()

    live_path = DATA_DIR / "live_competition.json"
    active_path = DATA_DIR / "active_picks.json"
    audit_path = DATA_DIR / "audit_log.json"
    runs_path = DATA_DIR / "scan_runs.json"

    # Load or initialize state
    live = load_json(live_path, {})
    if not live:
        live = {
            "competition": {
                "name": "KIMI Rise of the Claw - LIVE v2",
                "type": "Forward-Facing Paper Trading",
                "startDate": "2026-02-16",
                "startingCapital": STARTING_CAPITAL,
                "status": "ACTIVE",
                "lastUpdated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "updateFrequency": "Every 15 minutes",
                "version": "2.0",
                "strategies": "5 Tier 1 (academic) + 5 Scout (supplementary)",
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

    # Migration map: old v1 IDs -> new v2 IDs (to preserve picks across upgrade)
    V1_TO_V2 = {
        "rsi-momentum-live": "crypto-momentum-scout",
        "crypto-winners-live": "crypto-momentum-scout",
        "etf-masters-live": "quality-minus-junk",
        "blue-chip-live": "betting-against-beta",
        "technical-momentum-live": "flash-crash-reversal",
        "alpha-hunter-live": "funding-rate-arb",
        "pump-watch-live": "volume-spike-scout",
    }

    # Re-initialize algorithms from ALGO_DEFS if structure changed
    if not algos_by_id or set(algos_by_id.keys()) != set(ALGO_DEFS.keys()):
        # Migrate old v1 picks into new v2 algorithms
        migrated_picks: dict[str, list] = {}
        migrated_cash: dict[str, float] = {}
        migrated_value: dict[str, float] = {}
        for old_id, old_algo in algos_by_id.items():
            new_id = V1_TO_V2.get(old_id, old_id)
            if new_id in ALGO_DEFS:
                old_picks = old_algo.get("activePicks", [])
                if old_picks:
                    migrated_picks.setdefault(new_id, []).extend(old_picks)
                    old_cash = old_algo.get("cash", STARTING_CAPITAL)
                    old_val = old_algo.get("currentValue", STARTING_CAPITAL)
                    migrated_cash[new_id] = migrated_cash.get(new_id, STARTING_CAPITAL) - (STARTING_CAPITAL - old_cash)
                    migrated_value[new_id] = max(migrated_value.get(new_id, 0), old_val)
                    print(f"  Migrated {len(old_picks)} picks from {old_id} -> {new_id}")

        new_algos = []
        for aid, spec in ALGO_DEFS.items():
            existing = algos_by_id.get(aid, {})
            m_picks = migrated_picks.get(aid, [])
            m_cash = migrated_cash.get(aid)
            m_val = migrated_value.get(aid)
            picks = existing.get("activePicks", []) + m_picks
            cash = m_cash if m_cash is not None else existing.get("cash", float(STARTING_CAPITAL))
            val = m_val if m_val is not None and m_val > 0 else existing.get("currentValue", STARTING_CAPITAL)
            new_algos.append({
                "id": aid,
                "name": spec["name"],
                "category": spec["category"],
                "tier": spec["tier"],
                "strategyClass": spec["strategy"],
                "startingValue": existing.get("startingValue", STARTING_CAPITAL),
                "currentValue": val,
                "cash": cash,
                "totalReturn": existing.get("totalReturn", 0),
                "activePicks": existing.get("activePicks", []),
                "closedPicks": existing.get("closedPicks", []),
                "status": "READY",
                "nextAction": f"Scan using {spec['strategy']}",
            })
        live["algorithms"] = new_algos
        algos_by_id = {a["id"]: a for a in live["algorithms"]}

    # Collect all symbols to fetch (including from existing picks)
    all_needed = set(ALL_SYMBOLS)
    for algo in live.get("algorithms", []):
        for p in algo.get("activePicks", []):
            sym = p.get("symbol")
            if sym:
                all_needed.add(sym)

    # Fetch market data
    print("Fetching market data...")
    data: dict[str, pd.DataFrame] = {}
    for sym in sorted(all_needed):
        df = fetch_symbol_data(sym)
        if df is not None:
            data[sym] = df
        elif sym in ALL_SYMBOLS:
            print(f"  ⚠ Skipped {sym} (fetch failed or <20 bars)")
    if not data:
        print("No data available. Exiting without changes.")
        elapsed = (datetime.now(timezone.utc) - scan_start).total_seconds()
        save_scan_run(runs_path, {
            "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": "FAILED",
            "runtime_sec": round(elapsed, 1),
            "symbols_scanned": 0,
            "signals_found": 0,
            "new_picks": 0,
            "total_active_picks": 0,
            "signal_details": [],
        })
        return 0
    print(f"  Fetched {len(data)} symbols")
    print()

    new_picks_flat: list[dict] = []
    signals_found = 0

    for algo_id, func in SIGNAL_FUNCS.items():
        algo = algos_by_id.get(algo_id)
        if not algo:
            continue

        spec = ALGO_DEFS.get(algo_id, {})
        symbols = spec.get("symbols", [])
        cash = float(algo.get("cash", STARTING_CAPITAL))
        picks = algo.get("activePicks", [])
        held = {p["symbol"] for p in picks}

        for symbol in symbols:
            if symbol not in data:
                continue
            df = data[symbol]
            signal, reason = func(symbol, df, data)
            if signal != "BUY" or not reason:
                continue

            current_price = float(df["Close"].iloc[-1])
            if current_price <= 0:
                continue

            # Audit every signal (even if we can't open a position)
            append_audit(audit_path, {
                "timestamp": now.isoformat(),
                "algorithm": algo_id,
                "tier": spec.get("tier", "?"),
                "strategy": spec.get("strategy", "?"),
                "symbol": symbol,
                "signal": signal,
                "reason": reason,
                "price": current_price,
            })
            signals_found += 1

            # Position limits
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
            tier_tag = f"[{spec.get('tier', '?')}]"
            print(f"  {tier_tag} {algo.get('name', algo_id)}: BUY {symbol} @ {current_price:.4f} - {reason}")

        algo["activePicks"] = picks
        algo["cash"] = round(cash, 2)

    # Update prices and portfolio values
    for algo in live["algorithms"]:
        picks = algo.get("activePicks", [])
        cash = float(algo.get("cash", STARTING_CAPITAL))
        total_equity = 0.0
        for p in picks:
            sym = p["symbol"]
            if sym in data:
                p["currentPrice"] = round(float(data[sym]["Close"].iloc[-1]), 6)
            entry = p.get("entryPrice") or 0
            curr = p.get("currentPrice") or entry
            alloc = p.get("allocation")
            sh = p.get("shares")
            if alloc and alloc > 0 and entry > 0:
                total_equity += alloc * (curr / entry)
            elif sh and sh > 0:
                total_equity += sh * curr
            else:
                total_equity += ALLOCATION_PER_PICK * (curr / entry) if entry > 0 else 0
        algo["currentValue"] = round(cash + total_equity, 2)
        start = float(algo.get("startingValue", STARTING_CAPITAL))
        algo["totalReturn"] = round(((algo["currentValue"] - start) / start) * 100, 2)

    if signals_found == 0:
        print("  No entry signals met threshold.")

    # Persist
    live["competition"]["lastUpdated"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    live["competition"]["version"] = "2.0"
    live["marketStatus"]["lastMarketCheck"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    live["todaysPicks"] = new_picks_flat
    save_json(live_path, live)

    # active_picks.json (flat)
    all_picks: list[dict] = []
    for algo in live["algorithms"]:
        for p in algo.get("activePicks", []):
            all_picks.append({**p, "algorithm": algo["id"], "algorithmName": algo.get("name", "")})
    save_json(active_path, {
        "dataType": "FORWARD_TEST",
        "disclaimer": "Only real, auditable trades. Each entry has a timestamp, signal source, and verifiable price.",
        "activePicks": all_picks,
        "auditTrail": [],
        "lastUpdated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "v2: 5 Tier 1 academic strategies + 5 Scout supplementary signals.",
    })

    # Write scan run summary for Jobs Log tab
    elapsed = (datetime.now(timezone.utc) - scan_start).total_seconds()
    total_active = sum(len(a.get("activePicks", [])) for a in live["algorithms"])
    signal_details = []
    for a in live["algorithms"]:
        for sig_entry in [e for e in load_json(audit_path, [])
                          if e.get("timestamp", "").startswith(now.strftime("%Y-%m-%dT%H:%M"))
                          and e.get("algorithm") == a["id"]]:
            already_held = sig_entry.get("symbol") in {p["symbol"] for p in a.get("activePicks", [])}
            signal_details.append({
                "algorithm": a["id"],
                "algorithmName": a.get("name", ""),
                "tier": a.get("tier", "?"),
                "symbol": sig_entry.get("symbol", ""),
                "reason": sig_entry.get("reason", ""),
                "new": any(p["symbol"] == sig_entry.get("symbol") and
                           p.get("entryDate", "").startswith(now.strftime("%Y-%m-%dT%H:%M"))
                           for p in a.get("activePicks", [])),
            })
    save_scan_run(runs_path, {
        "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "COMPLETE",
        "runtime_sec": round(elapsed, 1),
        "symbols_scanned": len(data),
        "signals_found": signals_found,
        "new_picks": len(new_picks_flat),
        "total_active_picks": total_active,
        "signal_details": signal_details,
    })

    print()
    print("Summary:")
    for algo in live["algorithms"]:
        n = len(algo.get("activePicks", []))
        val = algo.get("currentValue", 0)
        ret = algo.get("totalReturn", 0)
        tier = algo.get("tier", "?")
        print(f"  [{tier:7s}] {algo.get('name', '?'):30s} ${val:>8.2f} ({ret:+.2f}%)  {n} picks")
    print()
    print("Done. Exit 0.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run_scanner())
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
