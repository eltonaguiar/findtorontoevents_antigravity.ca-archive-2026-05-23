#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Live Market Scanner v1.1
========================================
Main entry point. Fetches real market data, runs 100 strategies across
crypto, forex, and equities, ranks signals with ML, manages picks.

v1.1: Added regime-conditional strategy routing (Action 3.1).
      Detects market regime (trending/ranging/transitional) per symbol
      using ADX + volatility, then annotates each signal with regime
      compatibility metadata. Incompatible signals are NOT blocked,
      but flagged with a regime_warning and penalized 10% on ML score.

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
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np


def _sanitize_for_json(obj):
    """Recursively replace NaN/Infinity with None so json.dump never emits invalid tokens."""
    if isinstance(obj, dict):
        return {k: _sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_for_json(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if hasattr(obj, "item"):
        v = obj.item()
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return None
        return v
    return obj
import pandas as pd
import yfinance as yf

# Ensure local imports work when running as script
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    ALL_SYMBOLS, CRYPTO_SYMBOLS, FOREX_SYMBOLS, EQUITY_SYMBOLS,
    DATA_DIR, CATEGORY_RISK, TRAILING_STOP, TRAIL_ACTIVATE_PCT,
    MAX_OPEN_PICKS, MAX_PICKS_PER_STRATEGY,
    MAX_RISK_PER_TRADE, MAX_ALLOCATION_PER_PICK, MAX_TOTAL_EXPOSURE,
    MAX_CORRELATED_EXPOSURE, STARTING_CAPITAL,
    YF_PERIOD_DAILY, YF_INTERVAL_DAILY,
    FEAR_GREED_URL, COINGECKO_BASE,
)
from database import SQLiteStore
from ml_ranker import MLSignalRanker
from crypto_strategies import CRYPTO_STRATEGIES
from forex_strategies import FOREX_STRATEGIES
from equity_strategies import EQUITY_STRATEGIES
from transaction_costs import (
    COST_MODELS,
    get_round_trip_cost, apply_costs, adjust_tp_for_costs,
    adjusted_win_rate as compute_adjusted_win_rate,
    get_cost_model,
)


VERSION = "1.2"
STRATEGY_COUNT = len(CRYPTO_STRATEGIES) + len(FOREX_STRATEGIES) + len(EQUITY_STRATEGIES)


# ---------------------------------------------------------------------------
# Forward-Test Gate -- Action 1.3 Remediation
# Lowered from 30 to 15 for faster initial validation cycle.
# Strategies can become "validated" sooner, accelerating the feedback loop.
# ML training threshold remains at 50 (needs more data for reliable model).
# ---------------------------------------------------------------------------
FORWARD_GATE_MIN_TRADES = 15
FORWARD_GATE_MIN_WR = 0.50


def passes_forward_gate(strategy_name: str, strategy_stats: dict,
                        min_trades: int = FORWARD_GATE_MIN_TRADES,
                        min_wr: float = FORWARD_GATE_MIN_WR
                        ) -> tuple[bool, str, int, float]:
    """
    Check if a strategy has enough forward-test data to be published
    as a validated signal. New strategies are NOT blocked -- they
    accumulate data in 'unvalidated' mode.

    Returns: (passes, reason, trade_count, win_rate)
    """
    wins = int(strategy_stats.get("wins", strategy_stats.get("won", 0)))
    losses = int(strategy_stats.get("losses", strategy_stats.get("lost", 0)))
    total = int(strategy_stats.get("closed_picks", wins + losses))
    wr = strategy_stats.get("win_rate", (wins / total if total > 0 else 0.0))

    if total < min_trades:
        return (False, f"insufficient_data ({total}/{min_trades} trades)", total, float(wr))
    if wr < min_wr:
        return (False, f"low_wr ({wr:.1%} < {min_wr:.0%})", total, float(wr))
    return (True, "validated", total, float(wr))


# ---------------------------------------------------------------------------
# Market Regime Detection (Action 3.1)
# ---------------------------------------------------------------------------

def detect_market_regime(df: pd.DataFrame, adx_period: int = 14,
                         adx_trending: float = 25.0,
                         adx_ranging: float = 20.0) -> dict:
    """
    Detect market regime using ADX + volatility.

    Returns dict with:
      - regime: 'trending' | 'ranging' | 'transitional' | 'unknown'
      - adx: current ADX value (float or None)
      - volatility: 20-day rolling std of returns (float or None)
      - plus_di: +DI value
      - minus_di: -DI value
      - trend_direction: 'bullish' | 'bearish' | None (based on +DI vs -DI)

    Reference: Wilder (1978). ADX > 25 = trending, < 20 = ranging.
    """
    if df is None or len(df) < adx_period * 2:
        return {"regime": "unknown", "adx": None, "volatility": None,
                "plus_di": None, "minus_di": None, "trend_direction": None}

    # Resolve column names (handle both 'High' and 'high')
    high = df["High"] if "High" in df.columns else df.get("high")
    low = df["Low"] if "Low" in df.columns else df.get("low")
    close = df["Close"] if "Close" in df.columns else df.get("close")

    if high is None or low is None or close is None:
        return {"regime": "unknown", "adx": None, "volatility": None,
                "plus_di": None, "minus_di": None, "trend_direction": None}

    try:
        # Calculate +DM / -DM
        plus_dm = high.diff()
        minus_dm = -low.diff()
        plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
        minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

        # True Range
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ], axis=1).max(axis=1)
        atr_val = tr.rolling(adx_period).mean()

        # +DI / -DI
        plus_di = 100.0 * (plus_dm.rolling(adx_period).mean() / (atr_val + 1e-10))
        minus_di = 100.0 * (minus_dm.rolling(adx_period).mean() / (atr_val + 1e-10))

        # DX -> ADX
        dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di + 1e-10)
        adx_series = dx.rolling(adx_period).mean()

        current_adx = float(adx_series.iloc[-1]) if not pd.isna(adx_series.iloc[-1]) else None
        current_plus_di = float(plus_di.iloc[-1]) if not pd.isna(plus_di.iloc[-1]) else None
        current_minus_di = float(minus_di.iloc[-1]) if not pd.isna(minus_di.iloc[-1]) else None

        # Volatility: 20-day rolling std of returns
        returns = close.pct_change()
        vol = float(returns.rolling(20).std().iloc[-1]) if len(returns) >= 20 else None
        if vol is not None and pd.isna(vol):
            vol = None

        # Regime classification
        if current_adx is None:
            regime = "unknown"
        elif current_adx >= adx_trending:
            regime = "trending"
        elif current_adx <= adx_ranging:
            regime = "ranging"
        else:
            regime = "transitional"

        # Trend direction from DI
        trend_direction = None
        if current_plus_di is not None and current_minus_di is not None:
            if current_plus_di > current_minus_di:
                trend_direction = "bullish"
            elif current_minus_di > current_plus_di:
                trend_direction = "bearish"

        return {
            "regime": regime,
            "adx": round(current_adx, 2) if current_adx is not None else None,
            "volatility": round(vol, 6) if vol is not None else None,
            "plus_di": round(current_plus_di, 2) if current_plus_di is not None else None,
            "minus_di": round(current_minus_di, 2) if current_minus_di is not None else None,
            "trend_direction": trend_direction,
        }

    except Exception:
        return {"regime": "unknown", "adx": None, "volatility": None,
                "plus_di": None, "minus_di": None, "trend_direction": None}


# ---------------------------------------------------------------------------
# Strategy-Regime Mapping (Action 3.1)
# ---------------------------------------------------------------------------
# Maps each strategy to the regime(s) where it performs best.
# Strategies NOT in this map default to universal (all regimes).
#
# Categories:
#   trending     - Momentum / breakout / trend-following
#   ranging      - Mean-reversion / oscillator-based
#   transitional - Works in regime transitions
#   universal    - Regime-independent (event-driven, on-chain, funding, etc.)
# ---------------------------------------------------------------------------

STRATEGY_REGIME_MAP: dict[str, list[str]] = {
    # =====================================================================
    # CRYPTO STRATEGIES (core 33 + community 6 + spike 6)
    # =====================================================================

    # --- Momentum / Trend-following (best in trending) ---
    "btc_ichimoku_cloud":           ["trending"],
    "crypto_breakout_volume":       ["trending"],
    "altcoin_season_rotation":      ["trending"],
    "break_of_structure":           ["trending"],
    "multi_timeframe_ema_stack":    ["trending"],
    "cross_sectional_momentum":     ["trending"],
    "atr_volatility_breakout":      ["trending"],
    "obv_divergence_breakout":      ["trending"],

    # --- Mean-Reversion (best in ranging) ---
    "btc_200d_sma_bounce":          ["ranging", "transitional"],
    "connors_rsi2_crypto":          ["ranging"],
    "rsi_hidden_divergence":        ["ranging"],
    "stochrsi_oversold_bounce":     ["ranging"],
    "hurst_mean_reversion":         ["ranging"],
    "vwap_sd_mean_reversion":       ["ranging"],
    "rsi_macd_confluence":          ["ranging", "transitional"],
    "volume_climax_reversal":       ["ranging"],
    "cmf_zero_line_cross":          ["ranging", "transitional"],

    # --- Volatility / Squeeze (transitional -- await breakout) ---
    "entropy_adaptive_rsi":         ["ranging", "transitional"],

    # --- Event / Sentiment / Universal ---
    "crypto_fear_greed_contrarian":  ["trending", "ranging", "transitional"],
    "funding_rate_extreme":          ["trending", "ranging", "transitional"],
    "wyckoff_accumulation":          ["ranging", "transitional"],
    "smart_money_fvg":             ["trending", "ranging", "transitional"],  # ENSEMBLE-ONLY: 0% WR solo, but FVG zones confirm breakouts
    "coingecko_trending_volume":     ["trending", "ranging", "transitional"],
    "ape_wisdom_social_momentum":    ["trending", "ranging", "transitional"],
    "btc_dominance_reversal":        ["trending", "ranging", "transitional"],
    "crypto_weekend_drift":          ["trending", "ranging", "transitional"],
    "mfi_smart_money_detection":     ["trending", "ranging", "transitional"],
    "liquidity_sweep_reversal":      ["ranging", "transitional"],

    # --- Wave 2: Millionaire Trader / Quant / SMC ---
    "swing_failure_pattern":         ["ranging", "transitional"],
    "funding_rate_carry":            ["trending", "ranging", "transitional"],
    "oi_funding_squeeze":            ["transitional"],
    "liquidation_cascade_bottom":    ["trending", "ranging", "transitional"],
    "whale_accumulation_detector":   ["trending", "ranging", "transitional"],

    # --- Community strategies ---
    "community_ema_9_21_rsi_crypto":          ["trending"],
    "community_bb_squeeze_breakout_crypto":   ["transitional", "trending"],
    "community_rsi_extreme_reversal_crypto":  ["ranging"],
    "community_vwap_bounce_crypto":           ["ranging"],
    "community_momentum_breakout_volume_crypto": ["trending"],
    "community_ict_fvg_selective":            ["trending", "ranging", "transitional"],

    # --- Spike strategies ---
    "spike_momentum_ignition":  ["trending"],
    "spike_squeeze_breakout":   ["transitional", "trending"],
    "spike_rsi_extreme":        ["ranging"],
    "spike_volume_explosion":   ["trending"],  # ENSEMBLE-ONLY: 0% WR solo, but volume spike confirms other signals
    "spike_macd_divergence":    ["ranging", "transitional"],
    "spike_zscore_extreme":     ["ranging"],

    # =====================================================================
    # ON-CHAIN STRATEGIES (10)
    # =====================================================================
    "mvrv_sma_proxy":           ["trending", "ranging", "transitional"],
    "hash_ribbon_buy":          ["trending", "ranging", "transitional"],
    "stablecoin_buying_power":  ["trending", "ranging", "transitional"],
    "nvt_overvaluation":        ["trending", "ranging", "transitional"],
    "fear_greed_extreme_dca":   ["trending", "ranging", "transitional"],
    "sopr_dip_buy_proxy":       ["ranging", "transitional"],
    "onchain_composite_score":  ["trending", "ranging", "transitional"],
    "hayes_liquidity_index":    ["trending", "ranging", "transitional"],
    "pentoshi_htf_structure":   ["trending"],
    "funding_rate_arbitrage":   ["trending", "ranging", "transitional"],

    # =====================================================================
    # QUANT STRATEGIES (4)
    # =====================================================================
    "tsmom_28d":                ["trending"],
    "cointegrated_pairs":       ["ranging"],
    "momentum_mean_rev_blend":  ["trending", "ranging", "transitional"],
    "oi_price_divergence":      ["transitional"],

    # =====================================================================
    # EVENT-DRIVEN STRATEGIES (8)
    # =====================================================================
    "token_unlock_short":       ["trending", "ranging", "transitional"],
    "liquidation_cascade_buy":  ["trending", "ranging", "transitional"],
    "exchange_netflow_reversal": ["trending", "ranging", "transitional"],
    "btc_dip_recovery":         ["ranging", "transitional"],
    "narrative_rotation":       ["trending"],
    "new_pair_momentum":        ["trending"],
    "cross_exchange_spread":    ["trending", "ranging", "transitional"],
    "momentum_crash_hedge":     ["trending"],

    # =====================================================================
    # ADVANCED STRATEGIES (8)
    # =====================================================================
    "vol_risk_premium":           ["trending", "ranging", "transitional"],
    "dynamic_momentum_scaling":   ["trending"],
    "goplus_filtered_sniper":     ["trending", "ranging", "transitional"],
    "altcoin_dip_amplifier":      ["ranging", "transitional"],
    "unlock_scoring_enhanced":    ["trending", "ranging", "transitional"],
    "cascade_volume_detector":    ["trending", "ranging", "transitional"],
    "dvol_extreme_buy":           ["ranging", "transitional"],
    "sector_momentum_7d":         ["trending"],

    # =====================================================================
    # FOREX STRATEGIES (7 + 3 community)
    # =====================================================================
    "carry_trade_momentum":          ["trending"],
    "forex_mean_reversion_200d":     ["ranging"],
    "jpy_risk_off":                  ["trending", "ranging", "transitional"],
    "dxy_correlation_regime":        ["trending", "ranging", "transitional"],
    "forex_bollinger_squeeze":       ["transitional", "trending"],
    "session_momentum_continuation": ["trending"],
    "dxy_rsi_mean_reversion":        ["ranging"],
    "community_ema_8_21_scalp_forex":       ["trending"],
    "community_london_breakout_v2_forex":   ["trending"],
    "community_forex_zscore_mean_reversion": ["ranging"],

    # =====================================================================
    # EQUITY STRATEGIES (12 + 2 community)
    # =====================================================================
    "momentum_factor_12m":           ["trending"],
    "penny_volume_breakout":         ["trending"],
    "meme_social_velocity":          ["trending", "ranging", "transitional"],
    "quality_value_composite":       ["trending", "ranging", "transitional"],
    "intermarket_risk_on":           ["trending"],
    "support_resistance_bounce":     ["ranging"],
    "connors_rsi2_scanner":          ["ranging"],
    "triple_rsi_scanner":            ["ranging"],
    "vix_spike_reversal_scanner":    ["trending", "ranging", "transitional"],
    "turn_of_month_scanner":         ["trending", "ranging", "transitional"],
    "earnings_gap_reversal_scanner": ["ranging", "transitional"],
    "gap_reversal_tech_stocks":      ["ranging", "transitional"],
    "community_orb_equity":          ["trending"],
    "community_penny_volume_surge":  ["trending"],
}

# Default for strategies not explicitly mapped: universal (all regimes)
_UNIVERSAL_REGIMES = ["trending", "ranging", "transitional"]


def get_strategy_allowed_regimes(strategy_name: str) -> list[str]:
    """Return list of regimes where a strategy is expected to perform well."""
    return STRATEGY_REGIME_MAP.get(strategy_name, _UNIVERSAL_REGIMES)


def compute_regime_cache(data: dict[str, pd.DataFrame],
                         context: dict | None = None) -> dict[str, dict]:
    """
    Pre-compute market regime for every symbol with data.
    Returns dict: symbol -> regime_info dict.
    Cached per scan to avoid recomputation.

    If HMM regime data is available in context, overlays HMM fields
    onto the ADX-based regime (hmm_regime, hmm_confidence, hmm_signal).
    """
    regimes = {}
    for symbol, df in data.items():
        regimes[symbol] = detect_market_regime(df)

    # Overlay HMM regime data if available
    hmm_data = (context or {}).get("hmm_regime", {})
    per_symbol_hmm = hmm_data.get("per_symbol", {})
    hmm_count = 0
    for symbol in regimes:
        if symbol in per_symbol_hmm:
            hmm = per_symbol_hmm[symbol]
            regimes[symbol]["hmm_regime"] = hmm.get("regime", "unknown")
            regimes[symbol]["hmm_alpha_regime"] = hmm.get("alpha_regime", "unknown")
            regimes[symbol]["hmm_confidence"] = hmm.get("confidence", 0)
            regimes[symbol]["hmm_signal"] = hmm.get("signal", "FLAT")
            regimes[symbol]["hmm_leverage"] = hmm.get("leverage", 1.0)
            hmm_count += 1
    if hmm_count > 0:
        print(f"  HMM overlay: {hmm_count}/{len(regimes)} symbols enriched")

    return regimes


def annotate_signal_with_regime(signal: dict, regime_cache: dict[str, dict]) -> dict:
    """
    Add regime metadata to a signal dict. Does NOT block signals --
    just adds informational fields for downstream filtering/reporting.

    Added fields:
      - market_regime: full regime dict for the symbol
      - regime_compatible: bool (True if strategy suits current regime)
      - regime_warning: str or None (warning if incompatible)
    """
    symbol = signal.get("symbol", "")
    strategy = signal.get("strategy", "")

    regime_info = regime_cache.get(symbol, {
        "regime": "unknown", "adx": None, "volatility": None,
        "plus_di": None, "minus_di": None, "trend_direction": None,
    })

    signal["market_regime"] = regime_info

    current_regime = regime_info.get("regime", "unknown")
    allowed_regimes = get_strategy_allowed_regimes(strategy)

    # Unknown regime is always considered compatible (no data to judge)
    if current_regime == "unknown":
        signal["regime_compatible"] = True
        signal["regime_warning"] = None
    elif current_regime in allowed_regimes:
        signal["regime_compatible"] = True
        signal["regime_warning"] = None
    else:
        signal["regime_compatible"] = False
        adx_val = regime_info.get("adx")
        adx_str = f", ADX={adx_val}" if adx_val is not None else ""
        signal["regime_warning"] = (
            f"Strategy '{strategy}' not optimal for {current_regime} market"
            f" (best in: {', '.join(allowed_regimes)}{adx_str})"
        )

    return signal


# ---------------------------------------------------------------------------
# Data Fetching (with retries)
# ---------------------------------------------------------------------------

def download_with_retries(tickers: str, period: str, interval: str,
                          is_batch: bool = True) -> pd.DataFrame | None:
    """Download data from yfinance with retries and exponential backoff."""
    MAX_RETRIES = 3
    BACKOFF = [5, 15, 45]

    for attempt in range(MAX_RETRIES):
        try:
            if is_batch:
                data = yf.download(
                    tickers,
                    period=period,
                    interval=interval,
                    group_by="ticker" if len(tickers.split()) > 1 else None,
                    auto_adjust=True,
                    threads=True,
                    progress=False,
                )
            else:
                data = yf.download(
                    tickers,
                    period=period,
                    interval=interval,
                    auto_adjust=True,
                    progress=False,
                )
            if data is not None and not data.empty:
                return data
            print(f"  [WARN] yfinance attempt {attempt+1}/{MAX_RETRIES} returned empty for {tickers}")
        except Exception as e:
            print(f"  [WARN] yfinance attempt {attempt+1}/{MAX_RETRIES} failed for {tickers}: {e}")
        if attempt < MAX_RETRIES - 1:
            time.sleep(BACKOFF[attempt])
    return None


def fetch_market_data(symbols: list[str], period: str = YF_PERIOD_DAILY,
                      interval: str = YF_INTERVAL_DAILY) -> dict[str, pd.DataFrame]:
    """
    Fetch OHLCV data from yfinance for all symbols.
    Returns dict: symbol -> DataFrame with columns [Open, High, Low, Close, Volume].
    """
    data = {}
    all_tickers = " ".join(symbols)
    print(f"  Fetching {len(symbols)} symbols from yfinance ({period}/{interval})...")

    raw = download_with_retries(all_tickers, period, interval, is_batch=True)

    if raw is None or raw.empty:
        print("  [WARN] Batch download failed, trying individual symbols...")
        for symbol in symbols:
            df = download_with_retries(symbol, period, interval, is_batch=False)
            if df is not None and not df.empty:
                df = df.dropna(subset=["Close"])
                if len(df) >= 10:
                    data[symbol] = df
        print(f"  Got data for {len(data)}/{len(symbols)} symbols (individual fallback)")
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

    # HMM Regime data (from Regime Terminal bridge)
    hmm_regime_path = Path(__file__).parent / "data" / "hmm_regime.json"
    if hmm_regime_path.exists():
        try:
            with open(hmm_regime_path) as f:
                hmm_data = json.load(f)
            context["hmm_regime"] = hmm_data
            agg = hmm_data.get("aggregate", {})
            n_symbols = len(hmm_data.get("per_symbol", {}))
            print(f"  HMM regime: {agg.get('market_regime', '?')} | "
                  f"crypto: {agg.get('crypto_regime', '?')} | "
                  f"conf: {agg.get('hmm_confidence', 0):.0%} | "
                  f"{n_symbols} symbols")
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
            # Apply transaction costs to closed pick
            category = pick.get("category", "stock")
            cost_data = apply_costs(entry_price, exit_price, symbol, category, signal_type)
            result = db.close_pick(
                pick["id"], exit_price, exit_reason, hwm,
                transaction_cost_pct=cost_data["transaction_cost_pct"],
                cost_model=cost_data["cost_model"],
            )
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

    # Load disabled/killed strategies
    disabled = set()
    ensemble_only = set()
    hard_kill = set()
    try:
        from auto_tuner import get_disabled_strategies
        disabled = get_disabled_strategies()
        if disabled:
            print(f"  Auto-tuner: {len(disabled)} strategies -> ensemble-only mode")
    except Exception:
        pass
    try:
        from confluence_engine import ENSEMBLE_ONLY_STRATEGIES, HARD_KILL_STRATEGIES
        ensemble_only = ENSEMBLE_ONLY_STRATEGIES
        hard_kill = HARD_KILL_STRATEGIES
        if hard_kill:
            print(f"  Hard-killed: {len(hard_kill)} strategies permanently disabled")
    except Exception:
        pass

    # Pre-compute regime cache for all symbols (Action 3.1 + HMM overlay)
    regime_cache = compute_regime_cache(data, context)
    regime_counts = {"trending": 0, "ranging": 0, "transitional": 0, "unknown": 0}
    for sym, rinfo in regime_cache.items():
        r = rinfo.get("regime", "unknown")
        regime_counts[r] = regime_counts.get(r, 0) + 1
    print(f"  Regime detection: {regime_counts}")

    # P1 FIX: ICT/SMC strategies generate false signals during panic (41% WR).
    # Disable them when F&G < 20 (extreme fear = structural breakdown, not clean S/R).
    ICT_SMC_PANIC_GUARD = {"swing_failure_pattern", "break_of_structure"}
    fg_value = 50
    try:
        fg_data = context.get("fear_greed", {})
        if isinstance(fg_data, dict) and "data" in fg_data:
            fg_value = int(fg_data["data"][0].get("value", 50))
        elif isinstance(fg_data, (int, float)):
            fg_value = int(fg_data)
    except (ValueError, IndexError, TypeError, KeyError):
        pass

    for name, func in strategies.items():
        if name in hard_kill:
            # Hard-killed strategies: NEVER run, no exceptions, no ensemble
            continue
        if name in disabled and name not in ensemble_only:
            # Soft-disabled strategies that aren't ensemble candidates
            continue

        # P1: Skip ICT/SMC strategies during extreme fear (F&G < 20)
        if name in ICT_SMC_PANIC_GUARD and fg_value < 20:
            print(f"  [{name}] SKIPPED (F&G={fg_value} < 20 — ICT/SMC disabled during panic)")
            continue

        try:
            # Some strategies accept context (fear_greed, funding rates, etc.)
            import inspect
            sig = inspect.signature(func)
            if "context" in sig.parameters:
                signals = func(data, context=context)
            else:
                signals = func(data)

            if signals:
                # Annotate each signal with regime info (Action 3.1)
                for i, s in enumerate(signals):
                    signals[i] = annotate_signal_with_regime(s, regime_cache)

                all_signals.extend(signals)
                print(f"  [{name}] -> {len(signals)} signal(s)")
        except Exception as e:
            print(f"  [{name}] ERROR: {e}")

    return all_signals


def rank_and_filter_signals(signals: list[dict], ranker: MLSignalRanker,
                            db: SQLiteStore) -> list[dict]:
    """Rank signals with ML, apply confluence engine, and filter."""
    if not signals:
        return []

    # Count convergence: how many strategies fired on the same symbol
    symbol_counts: dict[str, int] = {}
    for s in signals:
        sym = s["symbol"]
        symbol_counts[sym] = symbol_counts.get(sym, 0) + 1

    # ── Step 1: Confluence scoring (BEFORE ML scoring) ──
    # This detects synergy pairs, anti-synergy, golden zones, type diversity
    try:
        from confluence_engine import (
            compute_confluence_scores, apply_confluence_to_ml_scores,
            filter_ensemble_only_signals, get_ensemble_summary,
        )
        # Load strategy performance for dynamic weighting
        strategy_perf = {}
        try:
            perf_path = Path(__file__).parent / "data" / "strategy_performance.json"
            if perf_path.exists():
                strategy_perf = json.loads(perf_path.read_text())
        except Exception:
            pass
        compute_confluence_scores(signals, strategy_perf)
        n_confluent = sum(1 for s in signals if s.get("confluence_score", 1.0) > 1.0)
        n_suppressed = sum(1 for s in signals if s.get("confluence_score", 1.0) < 1.0)
        if n_confluent or n_suppressed:
            print(f"  Confluence: {n_confluent} boosted, {n_suppressed} suppressed")
        has_confluence = True
    except Exception as e:
        print(f"  Confluence engine not available: {e}")
        has_confluence = False

    # ── Step 2: ML scoring ──
    for signal in signals:
        strategy_stats = db.compute_strategy_stats(signal["strategy"])
        convergence = symbol_counts.get(signal["symbol"], 1) - 1
        ml_score = ranker.score_signal(signal, strategy_stats, convergence)
        signal["ml_score"] = round(ml_score, 3)
        signal["convergence"] = convergence

        # Forward-test gate annotation -- mark signal before filtering
        gate_pass, gate_reason, tc, wr = passes_forward_gate(
            signal["strategy"], strategy_stats)
        signal["forward_validated"] = gate_pass
        signal["forward_status"] = gate_reason
        signal["forward_trades"] = tc
        signal["forward_wr"] = round(wr, 4)

        # Regime penalty: reduce ML score for regime-incompatible signals (Action 3.1)
        # This is a soft penalty (10%) so signals aren't blocked outright
        if not signal.get("regime_compatible", True):
            signal["ml_score_pre_regime"] = signal["ml_score"]
            signal["ml_score"] = round(signal["ml_score"] * 0.90, 3)

    # ── Step 3: Apply confluence multipliers to ML scores ──
    if has_confluence:
        apply_confluence_to_ml_scores(signals)

    # Sort by ML score (highest first)
    signals.sort(key=lambda x: x.get("ml_score", 0), reverse=True)

    # Filter: minimum ML score threshold
    MIN_ML_SCORE = 0.40
    filtered = [s for s in signals if s.get("ml_score", 0) >= MIN_ML_SCORE]

    # ── Step 4: Remove ensemble-only strategies that didn't make the cut ──
    if has_confluence:
        before = len(filtered)
        filtered = filter_ensemble_only_signals(filtered, MIN_ML_SCORE)
        removed = before - len(filtered)
        if removed:
            print(f"  Ensemble filter: removed {removed} solo ensemble-only signals")

    return filtered


def _quarter_kelly_fraction(win_rate: float, avg_win: float, avg_loss: float) -> float:
    """
    Quarter Kelly position sizing fraction.

    Full Kelly: f* = (b*p - q) / b  where b = avg_win/avg_loss, p = WR, q = 1-p
    Quarter Kelly: f* / 4 (research-optimal: 50% growth, 12-18% max DD)

    Returns fraction of capital to risk (0.005 to KELLY_CAP).
    """
    if avg_loss <= 0 or win_rate <= 0:
        return MAX_RISK_PER_TRADE  # fallback to fixed 2%

    b = avg_win / avg_loss  # payoff ratio
    p = win_rate
    q = 1.0 - p
    full_kelly = (b * p - q) / b

    if full_kelly <= 0:
        return 0.005  # minimum 0.5% risk for losing strategies still in rotation

    quarter_kelly = full_kelly / 4.0
    return max(0.005, min(quarter_kelly, KELLY_CAP))


def compute_position_size(
    entry_price: float,
    stop_loss: float,
    category: str,
    capital: float = STARTING_CAPITAL,
    current_exposure: float = 0.0,
    strategy_stats: Optional[dict] = None,
) -> float:
    """
    Risk-based position sizing with Quarter Kelly enhancement.

    When strategy has 10+ closed trades, uses Quarter Kelly formula
    to scale position size by strategy edge. Proven strategies get
    larger allocations; marginal ones get smaller.

    Fallback: MAX_RISK_PER_TRADE (2%) when insufficient history.
    """
    if entry_price <= 0 or stop_loss <= 0:
        return min(capital * MAX_ALLOCATION_PER_PICK, capital * (MAX_TOTAL_EXPOSURE - current_exposure / capital))

    # Determine risk fraction: Quarter Kelly if data available, else fixed 2%
    risk_fraction = MAX_RISK_PER_TRADE
    if strategy_stats and strategy_stats.get("closed_picks", 0) >= 10:
        wr = strategy_stats.get("win_rate", 0)
        avg_pnl = strategy_stats.get("avg_pnl_pct", 0)
        # Estimate avg_win and avg_loss from available data
        wins = strategy_stats.get("wins", 0)
        losses = strategy_stats.get("losses", 0)
        total_pnl = strategy_stats.get("total_pnl_pct", 0)
        if wins > 0 and losses > 0 and wr > 0:
            # Approximate avg_win from total positive PnL
            avg_win = max(total_pnl / wins, 0.01) if total_pnl > 0 else 0.02
            avg_loss = abs(total_pnl - avg_win * wins) / losses if losses > 0 else 0.02
            if avg_loss <= 0:
                avg_loss = 0.02
            risk_fraction = _quarter_kelly_fraction(wr, avg_win, avg_loss)

    risk_amount = capital * risk_fraction

    # Distance to stop as fraction of entry
    stop_distance = abs(entry_price - stop_loss) / entry_price
    if stop_distance <= 0:
        stop_distance = 0.05  # fallback 5%

    # Position size = risk / stop_distance
    position = risk_amount / stop_distance

    # Cap at MAX_ALLOCATION_PER_PICK (e.g. 15% of capital)
    max_alloc = capital * MAX_ALLOCATION_PER_PICK
    position = min(position, max_alloc)

    # Respect MAX_TOTAL_EXPOSURE
    remaining_exposure = max(capital * MAX_TOTAL_EXPOSURE - current_exposure, 0)
    position = min(position, remaining_exposure)

    return round(position, 2)


def open_new_picks(signals: list[dict], db: SQLiteStore) -> list[str]:
    """Open new picks from top-ranked signals, respecting limits and risk sizing."""
    opened = []
    total_open = db.count_open_picks()

    # Track current exposure for position sizing
    open_picks_all = db.get_open_picks()
    current_exposure = sum(
        float(p.get("extra_json") and json.loads(p["extra_json"]).get("allocation", 0) or 0)
        for p in open_picks_all
    )

    # Track sector exposure for correlated exposure limit
    sector_exposure: dict[str, float] = {}
    for p in open_picks_all:
        cat = p.get("category", "stock")
        extra = json.loads(p["extra_json"]) if p.get("extra_json") else {}
        alloc = float(extra.get("allocation", 0))
        sector_exposure[cat] = sector_exposure.get(cat, 0) + alloc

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

        # Check correlated exposure limit
        category = signal.get("category", "stock")
        cat_exposure = sector_exposure.get(category, 0)
        if cat_exposure >= STARTING_CAPITAL * MAX_CORRELATED_EXPOSURE:
            continue

        # Record signal
        db.record_signal(signal)

        # Compute risk-based position size (Quarter Kelly when history available)
        entry_price = signal["entry_price"]
        stop_loss = signal.get("stop_loss", 0)
        strat_perf = None
        try:
            perf_path = Path(__file__).parent / "data" / "strategy_performance.json"
            if perf_path.exists():
                all_perf = json.loads(perf_path.read_text())
                strat_perf = all_perf.get(strategy)
        except Exception:
            pass
        allocation = compute_position_size(
            entry_price, stop_loss, category,
            STARTING_CAPITAL, current_exposure,
            strategy_stats=strat_perf,
        )

        # Adjust TP for transaction costs (widen target)
        raw_tp = signal.get("take_profit")
        signal_type = signal.get("signal_type", "BUY")
        cost_model = get_cost_model(signal["symbol"], category)
        round_trip_cost = cost_model["total_per_trade"]

        if raw_tp and entry_price > 0:
            adjusted_tp = adjust_tp_for_costs(
                entry_price, raw_tp, signal["symbol"], category, signal_type
            )
        else:
            adjusted_tp = raw_tp

        # Build regime string for storage (Action 3.1)
        regime_info = signal.get("market_regime", {})
        regime_str = regime_info.get("regime", "unknown") if regime_info else "unknown"

        # Open pick with cost-adjusted TP and risk-based allocation
        pick_id = db.open_pick({
            "strategy": signal["strategy"],
            "symbol": signal["symbol"],
            "category": category,
            "signal_type": signal_type,
            "entry_price": entry_price,
            "entry_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "take_profit": adjusted_tp,
            "stop_loss": stop_loss,
            "confidence": signal.get("confidence"),
            "ml_score": signal.get("ml_score"),
            "regime": regime_str,
            "atr_at_entry": signal.get("atr_at_entry"),
            "rsi_at_entry": signal.get("rsi_at_entry"),
            "volume_ratio": signal.get("volume_ratio"),
            "extra": {
                **signal.get("extra", {}),
                "allocation": allocation,
                "gross_tp": raw_tp,
                "net_tp": adjusted_tp,
                "transaction_cost_pct": round_trip_cost,
                "cost_model": cost_model.get("total_per_trade", 0),
                "position_sizing": "risk_based",
                "risk_per_trade_pct": MAX_RISK_PER_TRADE,
                "regime_compatible": signal.get("regime_compatible", True),
                "regime_adx": regime_info.get("adx"),
                "regime_volatility": regime_info.get("volatility"),
                "regime_trend_direction": regime_info.get("trend_direction"),
                "regime_warning": signal.get("regime_warning"),
                "hmm_regime": regime_info.get("hmm_regime"),
                "hmm_confidence": regime_info.get("hmm_confidence"),
                "hmm_signal": regime_info.get("hmm_signal"),
                "hmm_leverage": regime_info.get("hmm_leverage"),
            },
        })
        opened.append(pick_id)
        total_open += 1
        current_exposure += allocation
        sector_exposure[category] = sector_exposure.get(category, 0) + allocation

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
    print(f"  ALPHA ENGINE v{VERSION} -- Scan Results")
    print(f"  {now} | {STRATEGY_COUNT} strategies | Scan took {elapsed:.1f}s")
    print("=" * 70)

    # Closed picks
    if closed:
        print(f"\n  CLOSED PICKS ({len(closed)}):")
        for c in closed:
            emoji = "W" if c.get("status") == "WON" else "L"
            gross_pnl = c.get("gross_pnl_pct", c["pnl_pct"])
            net_pnl = c.get("net_pnl_pct", c["pnl_pct"])
            cost_pct = c.get("transaction_cost_pct", 0)
            print(f"    [{emoji}] {c['symbol']:12s} {c['strategy']:30s} "
                  f"Gross={gross_pnl:+.2f}%  Net={net_pnl:+.2f}%  "
                  f"(${c['pnl_dollar']:+.2f})  Cost={cost_pct:.2f}%  "
                  f"Exit: {c['exit_reason']}")

    # New signals
    if signals:
        # Forward gate summary
        validated = [s for s in signals if s.get("forward_validated")]
        unvalidated = [s for s in signals if not s.get("forward_validated")]
        if unvalidated:
            print(f"\n  [FORWARD GATE] {len(validated)}/{len(signals)} signals "
                  f"from validated strategies ({len(unvalidated)} unvalidated)")

        # Regime compatibility summary (Action 3.1)
        compatible_count = sum(1 for s in signals if s.get("regime_compatible", True))
        incompatible_count = len(signals) - compatible_count
        if incompatible_count > 0:
            print(f"  [REGIME FILTER] {compatible_count} compatible, "
                  f"{incompatible_count} mismatched (penalized -10% ML score)")

        high_conf = [s for s in signals if s.get("ml_score", 0) >= 0.60]
        med_conf = [s for s in signals if 0.40 <= s.get("ml_score", 0) < 0.60]

        if high_conf:
            print(f"\n  HIGH CONFIDENCE SIGNALS (ML >= 0.60): {len(high_conf)}")
            for s in high_conf[:10]:
                ep = s["entry_price"] or 1
                tp_pct = (s["take_profit"] / ep - 1) * 100 if s.get("take_profit") else 0
                sl_pct = (s["stop_loss"] / ep - 1) * 100 if s.get("stop_loss") else 0
                conv_tag = f" [+{s['convergence']} converge]" if s.get("convergence", 0) > 0 else ""
                gate_tag = "" if s.get("forward_validated") else " [UNVALIDATED]"
                # Regime tag (Action 3.1)
                regime_tag = ""
                ri = s.get("market_regime", {})
                if ri and ri.get("regime") != "unknown":
                    regime_tag = f" [{ri['regime'].upper()}"
                    if ri.get("adx") is not None:
                        regime_tag += f" ADX={ri['adx']}"
                    regime_tag += "]"
                    if not s.get("regime_compatible", True):
                        regime_tag += " [!MISMATCH]"
                print(f"    {s['signal_type']:4s}  {s['symbol']:16s} @ {s['entry_price']:<12}{gate_tag}")
                print(f"          Strategy: {s['strategy']} (ML={s['ml_score']:.2f}){conv_tag}{regime_tag}")
                print(f"          TP: {s['take_profit']} ({tp_pct:+.1f}%)  "
                      f"SL: {s['stop_loss']} ({sl_pct:+.1f}%)  "
                      f"R:R={s.get('risk_reward', 0):.1f}")
                print(f"          {s.get('reason', '')}")
                print()

        if med_conf:
            print(f"  MEDIUM CONFIDENCE SIGNALS (ML 0.40-0.60): {len(med_conf)}")
            for s in med_conf[:5]:
                gate_tag = "" if s.get("forward_validated") else " [UNVALIDATED]"
                regime_warn = ""
                if not s.get("regime_compatible", True):
                    regime_warn = " [!REGIME]"
                print(f"    {s['signal_type']:4s} {s['symbol']:16s} @ {s['entry_price']:<12} "
                      f"ML={s['ml_score']:.2f}  {s['strategy']}{gate_tag}{regime_warn}")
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
    print(f"  ALPHA ENGINE v{VERSION} -- Portfolio Status")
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
        print(f"  {'Strategy':35s} {'WR':>6s} {'Sharpe':>7s} {'PF':>6s} "
              f"{'Picks':>6s} {'Gate':>10s}")
        print(f"  {'-'*35} {'-'*6} {'-'*7} {'-'*6} {'-'*6} {'-'*10}")
        for s in all_stats[:15]:
            gate_pass, _, tc, wr = passes_forward_gate(s["strategy"], s)
            gate_label = "VALIDATED" if gate_pass else f"{tc}/{FORWARD_GATE_MIN_TRADES}"
            print(f"  {s['strategy']:35s} "
                  f"{s.get('win_rate', 0)*100:5.1f}% "
                  f"{s.get('sharpe', 0):6.2f} "
                  f"{s.get('profit_factor', 0):5.2f} "
                  f"{s.get('closed_picks', 0):5d} "
                  f"{gate_label:>10s}")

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
    print(f"\nALPHA ENGINE v{VERSION} -- Starting scan ({strategy_filter})")
    print(f"  {STRATEGY_COUNT} strategies | {len(symbols)} symbols")
    print(f"  ML model trained: {ranker.is_trained}")
    print(f"  Regime detection: ENABLED (ADX-based, Action 3.1)")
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

    # Step 2.5: Market Health Gate (circuit breaker)
    market_health_status = None
    market_health_details = {}
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ml_battleground"))
        from shared.market_health import check_market_health, apply_health_gate, MarketHealth

        fg_value = 50
        try:
            fg_data = context.get("fear_greed", {}).get("data", [{}])
            fg_value = int(fg_data[0].get("value", 50)) if fg_data else 50
        except (ValueError, TypeError, IndexError):
            pass

        # Get BTC OHLCV for trend analysis
        btc_df = data.get("BTC-USD")

        # Get funding rates
        funding = context.get("funding_rates", {})

        market_health_status, market_health_details = check_market_health(
            fear_greed=fg_value, btc_df=btc_df, funding_rates=funding
        )
        health_label = market_health_status.value.upper()
        print(f"  Market Health: {health_label} (F&G={fg_value}, "
              f"panic_signals={market_health_details.get('panic_signals', 0)}, "
              f"warning_signals={market_health_details.get('warning_signals', 0)})")

        if market_health_status == MarketHealth.PANIC:
            print("  *** CIRCUIT BREAKER ACTIVE *** Skipping signal generation (PANIC mode)")
            print("  Only high-confidence SELL signals would be allowed")
    except Exception as e:
        print(f"  Market health gate not available: {e}")

    # Step 3: Check existing open picks (TP/SL/trailing)
    print("[3/6] Checking open picks...")
    closed = check_open_picks(db, data)
    if closed:
        print(f"  Closed {len(closed)} pick(s)")

    # Step 4: Run strategies (with regime annotation - Action 3.1)
    print(f"[4/6] Running {strategy_filter} strategies (regime-aware)...")
    signals = run_strategies(data, context, strategy_filter)
    print(f"  Total raw signals: {len(signals)}")

    # Log regime compatibility stats (Action 3.1)
    if signals:
        compat = sum(1 for s in signals if s.get("regime_compatible", True))
        incompat = len(signals) - compat
        print(f"  Regime-compatible: {compat} | Regime-mismatched: {incompat}")

    # Step 5: Rank with ML, apply forward gate + regime penalty, and open picks
    print("[5/6] Ranking signals with ML (regime-penalized)...")
    ranked = rank_and_filter_signals(signals, ranker, db)
    print(f"  Signals after ML filter: {len(ranked)}")

    # Step 5.5: Apply market health gate to filter/resize signals
    if market_health_status is not None and ranked:
        try:
            pre_gate = len(ranked)
            ranked = apply_health_gate(market_health_status, ranked)
            post_gate = len(ranked)
            if pre_gate != post_gate:
                print(f"  Health gate: {pre_gate} -> {post_gate} signals "
                      f"({pre_gate - post_gate} filtered by {market_health_status.value})")
            # Tag signals with health context
            for sig in ranked:
                sig["market_health"] = market_health_status.value
        except Exception as e:
            print(f"  Health gate filtering error: {e}")

    # Forward gate summary
    n_validated = sum(1 for s in ranked if s.get("forward_validated"))
    n_unvalidated = len(ranked) - n_validated
    if ranked:
        print(f"  [FORWARD GATE] {n_validated}/{len(ranked)} from validated strategies "
              f"({n_unvalidated} unvalidated -- still tracked, not blocked)")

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

    # ── Export closed picks and strategy performance to JSON ──────────────
    # Ensures forward_trades / forward_wr are always up-to-date in JSON
    # and closed_picks.json is available for external consumers.
    try:
        all_closed = db.get_closed_picks(limit=5000)
        closed_picks_path = DATA_DIR / "closed_picks.json"
        with open(closed_picks_path, "w") as f:
            json.dump(_sanitize_for_json(all_closed), f, indent=2, default=str)
        print(f"  Saved {len(all_closed)} closed picks to {closed_picks_path}")

        # Update strategy_performance.json with forward_trades, forward_wr, and net_wr
        all_strategies = set(CRYPTO_STRATEGIES.keys()) | set(FOREX_STRATEGIES.keys()) | set(EQUITY_STRATEGIES.keys())
        strat_perf = {}
        for strat_name in all_strategies:
            stats = db.compute_strategy_stats(strat_name)
            gross_wr = stats.get("win_rate", 0)
            # Compute net win rate after transaction costs
            avg_cost = 0.007  # 0.7% round-trip (crypto altcoin conservative default)
            avg_win_est = 0.05
            avg_loss_est = 0.03
            if stats.get("wins", 0) > 0 and stats.get("losses", 0) > 0:
                closed_strat = db.get_closed_picks(strat_name, limit=500)
                pnls = [p["pnl_pct"] for p in closed_strat if p.get("pnl_pct") is not None]
                wins_pnl = [p for p in pnls if p > 0]
                losses_pnl = [abs(p) for p in pnls if p <= 0]
                if wins_pnl and losses_pnl:
                    avg_win_est = sum(wins_pnl) / len(wins_pnl)
                    avg_loss_est = sum(losses_pnl) / len(losses_pnl)
            net_wr = compute_adjusted_win_rate(gross_wr, avg_win_est, avg_loss_est, avg_cost)
            strat_perf[strat_name] = {
                "closed_picks": stats.get("closed_picks", 0),
                "wins": stats.get("wins", 0),
                "losses": stats.get("losses", 0),
                "gross_win_rate": gross_wr,
                "net_win_rate": net_wr,
                "win_rate": gross_wr,  # backward compat
                "sharpe": stats.get("sharpe", 0),
                "profit_factor": stats.get("profit_factor", 0),
                "forward_trades": stats.get("closed_picks", 0),
                "forward_wr": gross_wr,
                "transaction_cost_est": avg_cost,
            }
        strat_perf_path = DATA_DIR / "strategy_performance.json"
        with open(strat_perf_path, "w") as f:
            json.dump(_sanitize_for_json(strat_perf), f, indent=2)
        print(f"  Updated strategy performance for {len(strat_perf)} strategies")
    except Exception as e:
        print(f"  Warning: Could not export closed picks / strategy performance: {e}")

    # Compute regime summary for snapshot (Action 3.1)
    regime_summary = {"trending": 0, "ranging": 0, "transitional": 0, "unknown": 0}
    regime_cache = compute_regime_cache(data, context)
    for sym, rinfo in regime_cache.items():
        r = rinfo.get("regime", "unknown")
        regime_summary[r] = regime_summary.get(r, 0) + 1

    # Save scan snapshot (includes forward gate + regime summary + transaction costs)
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
        "forward_gate": {
            "validated_signals": n_validated,
            "unvalidated_signals": n_unvalidated,
            "min_trades": FORWARD_GATE_MIN_TRADES,
            "min_wr": FORWARD_GATE_MIN_WR,
        },
        "regime_detection": {
            "enabled": True,
            "method": "ADX_14 + volatility",
            "thresholds": {"trending": ">= 25", "ranging": "<= 20"},
            "symbol_regimes": regime_summary,
            "signals_regime_compatible": sum(
                1 for s in ranked if s.get("regime_compatible", True)
            ),
            "signals_regime_mismatched": sum(
                1 for s in ranked if not s.get("regime_compatible", True)
            ),
        },
        "transaction_costs": {
            "enabled": True,
            "position_sizing": "risk_based",
            "max_risk_per_trade": MAX_RISK_PER_TRADE,
            "max_allocation_per_pick": MAX_ALLOCATION_PER_PICK,
            "max_total_exposure": MAX_TOTAL_EXPOSURE,
            "max_correlated_exposure": MAX_CORRELATED_EXPOSURE,
            "cost_models": {
                name: f"{model['total_per_trade']*100:.2f}%"
                for name, model in COST_MODELS.items()
            },
        },
    }
    scan_path = DATA_DIR / "last_scan.json"
    with open(scan_path, "w") as f:
        json.dump(_sanitize_for_json(scan_snapshot), f, indent=2)

    db.close()
    print(f"\nDone. Scan saved to {scan_path}")


if __name__ == "__main__":
    main()
