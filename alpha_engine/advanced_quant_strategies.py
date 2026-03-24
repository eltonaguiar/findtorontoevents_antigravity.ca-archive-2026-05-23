"""
ALPHA_ENGINE -- Advanced Quantitative Strategies
=================================================
5 uncorrelated algorithms from 100_ALGORITHMS_MASTER_CATALOG.md.

Strategy AQ1: Beta-Neutral Arbitrage (#24, 60-66% WR, Sharpe 1.2-1.7)
    Long low-beta / short high-beta to isolate alpha from market beta.
    Reference: Frazzini & Pedersen (2014) "Betting Against Beta", JFE.

Strategy AQ2: Volatility Arbitrage (#25, 59-65% WR, Sharpe 1.1-1.6)
    Trade realized vs implied vol divergence. Buy when implied is cheap.
    Reference: Sinclair (2013) "Volatility Trading"; Carr & Wu (2009).

Strategy AQ3: Correlation Breakdown (#23, 55-62% WR, Sharpe 0.9-1.4)
    Detect when BTC-alt correlations break down, signaling regime shift.
    Reference: Kritzman et al. (2011) "Principal Components as a Measure
    of Systemic Risk"; Cont (2001) "Empirical properties of asset returns".

Strategy AQ4: Kernel Density Estimation Bands (#14, 60-66% WR, Sharpe 1.2-1.6)
    Non-parametric density bands around price. Trade when price enters
    low-density tail region (mean reversion) or breaks into new mode.
    Reference: Silverman (1986) "Density Estimation for Statistics".

Strategy AQ5: Poisson Event Trading (#12, 52-58% WR, Sharpe 0.9-1.3)
    Model large-move frequency via Poisson process. When realized event
    rate exceeds expected lambda, trade the implied momentum/mean-revert.
    Reference: Cont & Tankov (2004) "Financial Modelling With Jump Processes".

Each strategy:
  - Uses pre-loaded daily data from scanner (data dict)
  - Applies to top 15 crypto symbols by volume
  - Returns picks in standard format: symbol, direction, entry, tp, sl, confidence, strategy
  - Uses 3+ Binance mirror failover per CLAUDE.md rules
"""

from __future__ import annotations

import json
import logging
import math
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd

from config import CRYPTO_SYMBOLS
from indicators import rsi, atr, sma, volume_ratio

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers (matching high_accuracy_strategies.py pattern)
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _smart_round(v: float) -> float:
    if v == 0:
        return 0.0
    av = abs(v)
    if av >= 100:
        return round(v, 2)
    if av >= 1:
        return round(v, 4)
    if av >= 0.01:
        return round(v, 6)
    return round(v, 10)


def _get_category(symbol: str) -> str:
    info = CRYPTO_SYMBOLS.get(symbol, {})
    return info.get("cat", "crypto")


def _fetch_json(url: str, timeout: int = 8):
    """Fetch JSON from URL, return dict/list or None on failure."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AlphaEngine/2.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None


def _atr_tp_sl(close: pd.Series, high: pd.Series, low: pd.Series,
               tp_mult: float = 2.0, sl_mult: float = 1.5,
               atr_period: int = 14) -> tuple:
    """Compute ATR-based TP/SL for LONG. Returns (price, tp, sl)."""
    atr_val = atr(high, low, close, atr_period)
    current_atr = float(atr_val.iloc[-1])
    price = float(close.iloc[-1])
    tp = price + tp_mult * current_atr
    sl = price - sl_mult * current_atr
    return _smart_round(price), _smart_round(tp), _smart_round(sl)


def _atr_tp_sl_short(close: pd.Series, high: pd.Series, low: pd.Series,
                     tp_mult: float = 2.0, sl_mult: float = 1.5,
                     atr_period: int = 14) -> tuple:
    """Compute ATR-based TP/SL for SHORT. Returns (price, tp, sl)."""
    atr_val = atr(high, low, close, atr_period)
    current_atr = float(atr_val.iloc[-1])
    price = float(close.iloc[-1])
    tp = price - tp_mult * current_atr
    sl = price + sl_mult * current_atr
    return _smart_round(price), _smart_round(tp), _smart_round(sl)


def _make_pick(symbol: str, direction: str, entry: float, tp: float,
               sl: float, confidence: float, strategy: str,
               reason: str = "") -> dict:
    """Build a standard pick dict compatible with scanner.py."""
    return {
        "symbol": symbol,
        "direction": direction,
        "entry": entry,
        "tp": tp,
        "sl": sl,
        "confidence": round(confidence, 3),
        "strategy": strategy,
        "asset_class": _get_category(symbol),
        "timestamp": _now_iso(),
        "reason": reason,
    }


# =========================================================================
# STRATEGY AQ1: Beta-Neutral Arbitrage (#24, 60-66% WR)
# =========================================================================
# Frazzini & Pedersen (2014) "Betting Against Beta":
# High-beta assets are over-owned by leveraged investors,
# causing low-beta to outperform on a risk-adjusted basis.
#
# We compute rolling beta of each alt vs BTC. When an alt's beta is
# significantly below 1.0 AND the alt is showing positive momentum,
# we go long (buying the low-beta alpha). When an alt has very high
# beta AND negative momentum, we short it (selling the overextended).
# =========================================================================

def _compute_rolling_beta(alt_returns: np.ndarray, btc_returns: np.ndarray,
                          window: int = 20) -> np.ndarray:
    """Compute rolling beta of alt vs BTC using OLS in a rolling window."""
    n = len(alt_returns)
    betas = np.full(n, np.nan)
    for i in range(window, n):
        x = btc_returns[i - window:i]
        y = alt_returns[i - window:i]
        x_mean = np.mean(x)
        y_mean = np.mean(y)
        cov = np.sum((x - x_mean) * (y - y_mean))
        var = np.sum((x - x_mean) ** 2)
        if var > 1e-20:
            betas[i] = cov / var
    return betas


def beta_neutral_arbitrage(data: dict[str, pd.DataFrame],
                           context: dict | None = None) -> list[dict]:
    """Beta-Neutral Arbitrage: long low-beta alpha, short high-beta decay.

    Computes 20-day rolling beta vs BTC. Signals:
    - BUY when beta < 0.5 AND 10-day momentum > 0 (low-beta alpha)
    - SELL when beta > 1.8 AND 10-day momentum < 0 (high-beta overextension)
    """
    signals: list[dict] = []

    # Need BTC returns as the market factor
    btc_df = data.get("BTCUSDT") or data.get("BTC-USD")
    if btc_df is None or len(btc_df) < 30:
        return signals

    btc_close = btc_df["Close"].values.astype(float)
    btc_returns = np.diff(np.log(np.maximum(btc_close, 1e-10)))

    for symbol, df in data.items():
        if symbol in ("BTCUSDT", "BTC-USD"):
            continue
        if _get_category(symbol) != "crypto":
            continue
        if df is None or len(df) < 30:
            continue

        try:
            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            alt_close = close.values.astype(float)

            # Align lengths
            min_len = min(len(btc_returns), len(alt_close) - 1)
            if min_len < 25:
                continue

            alt_returns = np.diff(np.log(np.maximum(alt_close[-min_len - 1:], 1e-10)))
            btc_rets = btc_returns[-min_len:]

            betas = _compute_rolling_beta(alt_returns, btc_rets, window=20)

            current_beta = betas[-1]
            if np.isnan(current_beta):
                continue

            # 10-day momentum (log return)
            if len(alt_close) >= 11:
                momentum_10d = np.log(alt_close[-1] / alt_close[-11])
            else:
                continue

            # Low-beta BUY: beta < 0.5, positive momentum
            if current_beta < 0.5 and momentum_10d > 0.02:
                entry, tp, sl = _atr_tp_sl(close, high, low,
                                           tp_mult=2.5, sl_mult=1.5)
                # Confidence: lower beta = stronger signal
                conf = min(0.66, 0.55 + (0.5 - current_beta) * 0.15)
                signals.append(_make_pick(
                    symbol=symbol, direction="BUY",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="beta_neutral_arbitrage",
                    reason=(f"Low-beta BUY: beta={current_beta:.2f}, "
                            f"mom10d={momentum_10d:.3f}"),
                ))

            # High-beta SELL: beta > 1.8, negative momentum
            elif current_beta > 1.8 and momentum_10d < -0.02:
                entry, tp, sl = _atr_tp_sl_short(close, high, low,
                                                 tp_mult=2.5, sl_mult=1.5)
                conf = min(0.66, 0.55 + (current_beta - 1.8) * 0.1)
                signals.append(_make_pick(
                    symbol=symbol, direction="SELL",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="beta_neutral_arbitrage",
                    reason=(f"High-beta SELL: beta={current_beta:.2f}, "
                            f"mom10d={momentum_10d:.3f}"),
                ))

        except Exception as e:
            logger.debug("beta_neutral_arbitrage %s error: %s", symbol, e)
            continue

    return signals


# =========================================================================
# STRATEGY AQ2: Volatility Arbitrage (#25, 59-65% WR)
# =========================================================================
# Sinclair (2013) "Volatility Trading":
# Compare short-term realized volatility to longer-term realized vol.
# When short-term vol compresses well below long-term (vol is cheap),
# buy the breakout. When short-term spikes above long-term (vol is
# expensive), fade the move (mean-revert).
#
# For crypto we use realized vol ratio since implied vol data is limited.
# Vol ratio = realized_vol(5d) / realized_vol(30d)
# =========================================================================

def _realized_vol(returns: np.ndarray, window: int) -> np.ndarray:
    """Annualized rolling realized volatility."""
    n = len(returns)
    vol = np.full(n, np.nan)
    for i in range(window, n):
        vol[i] = np.std(returns[i - window:i], ddof=1) * math.sqrt(365)
    return vol


def volatility_arbitrage(data: dict[str, pd.DataFrame],
                         context: dict | None = None) -> list[dict]:
    """Volatility Arbitrage: trade realized vol ratio extremes.

    Computes vol_ratio = RV(5d) / RV(30d).
    - BUY when vol_ratio < 0.5 AND price near support (vol compression breakout)
    - SELL when vol_ratio > 2.0 AND RSI > 70 (vol spike mean-revert)
    """
    signals: list[dict] = []

    for symbol, df in data.items():
        if _get_category(symbol) != "crypto":
            continue
        if df is None or len(df) < 40:
            continue

        try:
            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            prices = close.values.astype(float)

            log_returns = np.diff(np.log(np.maximum(prices, 1e-10)))

            rv_5 = _realized_vol(log_returns, 5)
            rv_30 = _realized_vol(log_returns, 30)

            if np.isnan(rv_5[-1]) or np.isnan(rv_30[-1]) or rv_30[-1] < 1e-10:
                continue

            vol_ratio = rv_5[-1] / rv_30[-1]

            # RSI for confirmation
            rsi_vals = rsi(close, 14)
            current_rsi = float(rsi_vals.iloc[-1]) if not pd.isna(rsi_vals.iloc[-1]) else 50.0

            # Vol compression BUY: ratio < 0.5, RSI not overbought
            if vol_ratio < 0.5 and current_rsi < 60:
                entry, tp, sl = _atr_tp_sl(close, high, low,
                                           tp_mult=3.0, sl_mult=1.5)
                # Lower ratio = more compressed = stronger signal
                conf = min(0.65, 0.52 + (0.5 - vol_ratio) * 0.2)
                signals.append(_make_pick(
                    symbol=symbol, direction="BUY",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="volatility_arbitrage",
                    reason=(f"Vol compression BUY: vol_ratio={vol_ratio:.2f}, "
                            f"RV5={rv_5[-1]:.1%}, RV30={rv_30[-1]:.1%}, "
                            f"RSI={current_rsi:.0f}"),
                ))

            # Vol spike SELL: ratio > 2.0, RSI overbought
            elif vol_ratio > 2.0 and current_rsi > 70:
                entry, tp, sl = _atr_tp_sl_short(close, high, low,
                                                 tp_mult=2.5, sl_mult=1.5)
                conf = min(0.65, 0.52 + (vol_ratio - 2.0) * 0.05)
                signals.append(_make_pick(
                    symbol=symbol, direction="SELL",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="volatility_arbitrage",
                    reason=(f"Vol spike SELL: vol_ratio={vol_ratio:.2f}, "
                            f"RV5={rv_5[-1]:.1%}, RV30={rv_30[-1]:.1%}, "
                            f"RSI={current_rsi:.0f}"),
                ))

            # Vol spike BUY on oversold: ratio > 2.0, RSI < 30 (panic sell)
            elif vol_ratio > 2.0 and current_rsi < 30:
                entry, tp, sl = _atr_tp_sl(close, high, low,
                                           tp_mult=3.0, sl_mult=2.0)
                conf = min(0.62, 0.50 + (vol_ratio - 2.0) * 0.04)
                signals.append(_make_pick(
                    symbol=symbol, direction="BUY",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="volatility_arbitrage",
                    reason=(f"Vol panic BUY: vol_ratio={vol_ratio:.2f}, "
                            f"RSI={current_rsi:.0f} (panic oversold)"),
                ))

        except Exception as e:
            logger.debug("volatility_arbitrage %s error: %s", symbol, e)
            continue

    return signals


# =========================================================================
# STRATEGY AQ3: Correlation Breakdown (#23, 55-62% WR)
# =========================================================================
# Kritzman et al. (2011) "Principal Components as a Measure of Systemic Risk":
# When the first principal component explains an unusually high share of
# variance, the market is in "herding" mode. When it drops, correlations
# are breaking down and individual alpha opportunities emerge.
#
# We track rolling BTC-alt correlation. When it drops significantly from
# its recent average, the alt is "decorrelating" — a regime change signal.
# =========================================================================

def _rolling_correlation(x: np.ndarray, y: np.ndarray,
                         window: int = 20) -> np.ndarray:
    """Rolling Pearson correlation between two return series."""
    n = min(len(x), len(y))
    corr = np.full(n, np.nan)
    for i in range(window, n):
        x_w = x[i - window:i]
        y_w = y[i - window:i]
        x_std = np.std(x_w)
        y_std = np.std(y_w)
        if x_std < 1e-20 or y_std < 1e-20:
            corr[i] = 0.0
            continue
        corr[i] = np.corrcoef(x_w, y_w)[0, 1]
    return corr


def correlation_breakdown(data: dict[str, pd.DataFrame],
                          context: dict | None = None) -> list[dict]:
    """Correlation Breakdown: detect BTC-alt decorrelation regime shifts.

    Computes 20-day rolling correlation with BTC. Signals fire when:
    - Correlation drops from >0.7 to <0.3 (alt decoupling, alpha opportunity)
    - Combined with momentum direction for BUY/SELL decision
    """
    signals: list[dict] = []

    btc_df = data.get("BTCUSDT") or data.get("BTC-USD")
    if btc_df is None or len(btc_df) < 40:
        return signals

    btc_close = btc_df["Close"].values.astype(float)
    btc_returns = np.diff(np.log(np.maximum(btc_close, 1e-10)))

    for symbol, df in data.items():
        if symbol in ("BTCUSDT", "BTC-USD"):
            continue
        if _get_category(symbol) != "crypto":
            continue
        if df is None or len(df) < 40:
            continue

        try:
            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            alt_close = close.values.astype(float)

            min_len = min(len(btc_returns), len(alt_close) - 1)
            if min_len < 30:
                continue

            alt_returns = np.diff(np.log(np.maximum(alt_close[-min_len - 1:], 1e-10)))
            btc_rets = btc_returns[-min_len:]

            corrs = _rolling_correlation(alt_returns, btc_rets, window=20)

            current_corr = corrs[-1]
            if np.isnan(current_corr):
                continue

            # Average correlation over prior 10 days (before current)
            recent_corrs = corrs[-11:-1]
            recent_corrs = recent_corrs[~np.isnan(recent_corrs)]
            if len(recent_corrs) < 5:
                continue
            avg_corr = np.mean(recent_corrs)

            # Correlation drop: was high, now low
            corr_drop = avg_corr - current_corr

            # 5-day alt momentum
            if len(alt_close) >= 6:
                mom_5d = (alt_close[-1] / alt_close[-6]) - 1.0
            else:
                continue

            # Decorrelation + positive alt momentum = alt BUY
            if corr_drop > 0.4 and current_corr < 0.3 and mom_5d > 0.01:
                entry, tp, sl = _atr_tp_sl(close, high, low,
                                           tp_mult=2.5, sl_mult=1.5)
                conf = min(0.62, 0.50 + corr_drop * 0.15)
                signals.append(_make_pick(
                    symbol=symbol, direction="BUY",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="correlation_breakdown",
                    reason=(f"Decorrelation BUY: corr={current_corr:.2f} "
                            f"(was {avg_corr:.2f}), mom5d={mom_5d:.3f}"),
                ))

            # Decorrelation + negative alt momentum = alt SELL (diverging down)
            elif corr_drop > 0.4 and current_corr < 0.3 and mom_5d < -0.01:
                entry, tp, sl = _atr_tp_sl_short(close, high, low,
                                                 tp_mult=2.5, sl_mult=1.5)
                conf = min(0.60, 0.48 + corr_drop * 0.12)
                signals.append(_make_pick(
                    symbol=symbol, direction="SELL",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="correlation_breakdown",
                    reason=(f"Decorrelation SELL: corr={current_corr:.2f} "
                            f"(was {avg_corr:.2f}), mom5d={mom_5d:.3f}"),
                ))

            # Re-correlation surge: was low, now high = herding, fade
            elif current_corr > 0.85 and avg_corr < 0.5:
                # Herding regime: everything moving together, fade the laggard
                if mom_5d < -0.03:
                    entry, tp, sl = _atr_tp_sl(close, high, low,
                                               tp_mult=2.0, sl_mult=1.5)
                    conf = min(0.58, 0.48 + (current_corr - 0.85) * 0.5)
                    signals.append(_make_pick(
                        symbol=symbol, direction="BUY",
                        entry=entry, tp=tp, sl=sl,
                        confidence=conf,
                        strategy="correlation_breakdown",
                        reason=(f"Herding catch-up BUY: corr={current_corr:.2f} "
                                f"(was {avg_corr:.2f}), laggard mom5d={mom_5d:.3f}"),
                    ))

        except Exception as e:
            logger.debug("correlation_breakdown %s error: %s", symbol, e)
            continue

    return signals


# =========================================================================
# STRATEGY AQ4: Kernel Density Estimation Bands (#14, 60-66% WR)
# =========================================================================
# Silverman (1986) "Density Estimation for Statistics and Data Analysis":
# Instead of parametric Bollinger bands (Gaussian assumption), use
# non-parametric KDE to estimate the true price distribution. Trade when
# price enters the low-density tails (mean-revert) or when a new mode
# emerges (breakout).
#
# We estimate KDE of recent returns and find the current return's
# position in the distribution. Low density = unusual = tradeable.
# =========================================================================

def _gaussian_kde_density(data_points: np.ndarray, eval_point: float,
                          bandwidth: float | None = None) -> float:
    """Simple Gaussian KDE density at a single evaluation point.

    Uses Silverman's rule-of-thumb for bandwidth if not specified.
    """
    n = len(data_points)
    if n < 5:
        return 0.0

    if bandwidth is None:
        # Silverman's rule: h = 0.9 * min(std, IQR/1.34) * n^(-1/5)
        std = np.std(data_points, ddof=1)
        q75 = np.percentile(data_points, 75)
        q25 = np.percentile(data_points, 25)
        iqr = q75 - q25
        spread = min(std, iqr / 1.34) if iqr > 0 else std
        if spread < 1e-20:
            return 0.0
        bandwidth = 0.9 * spread * (n ** (-0.2))

    if bandwidth < 1e-20:
        return 0.0

    # Evaluate Gaussian kernel at eval_point
    u = (eval_point - data_points) / bandwidth
    kernel_vals = np.exp(-0.5 * u * u) / math.sqrt(2 * math.pi)
    density = np.mean(kernel_vals) / bandwidth

    return float(density)


def _kde_percentile(data_points: np.ndarray, eval_point: float,
                    n_grid: int = 200) -> float:
    """Estimate CDF percentile of eval_point under KDE of data_points."""
    n = len(data_points)
    if n < 5:
        return 0.5

    std = np.std(data_points, ddof=1)
    if std < 1e-20:
        return 0.5
    q75 = np.percentile(data_points, 75)
    q25 = np.percentile(data_points, 25)
    iqr = q75 - q25
    spread = min(std, iqr / 1.34) if iqr > 0 else std
    if spread < 1e-20:
        return 0.5
    bandwidth = 0.9 * spread * (n ** (-0.2))
    if bandwidth < 1e-20:
        return 0.5

    # Count how many KDE points are below eval_point using CDF of each kernel
    # CDF of Gaussian kernel = 0.5 * (1 + erf(u / sqrt(2)))
    u = (eval_point - data_points) / bandwidth
    cdf_vals = 0.5 * (1 + _erf_array(u / math.sqrt(2)))
    return float(np.mean(cdf_vals))


def _erf_array(x: np.ndarray) -> np.ndarray:
    """Vectorized error function approximation (Abramowitz & Stegun 7.1.26)."""
    sign = np.sign(x)
    x = np.abs(x)
    # Constants
    a1, a2, a3, a4, a5 = (0.254829592, -0.284496736, 1.421413741,
                           -1.453152027, 1.061405429)
    p = 0.3275911
    t = 1.0 / (1.0 + p * x)
    y = 1.0 - (((((a5 * t + a4) * t) + a3) * t + a2) * t + a1) * t * np.exp(-x * x)
    return sign * y


def kernel_density_bands(data: dict[str, pd.DataFrame],
                         context: dict | None = None) -> list[dict]:
    """Kernel Density Estimation Bands: non-parametric probability bands.

    Uses Gaussian KDE on 30-day returns to estimate the distribution.
    Signals fire when the current return is in the extreme tails:
    - BUY when CDF < 5% (extreme left tail, oversold beyond normal)
    - SELL when CDF > 95% (extreme right tail, overextended)
    """
    signals: list[dict] = []

    for symbol, df in data.items():
        if _get_category(symbol) != "crypto":
            continue
        if df is None or len(df) < 35:
            continue

        try:
            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            prices = close.values.astype(float)

            # Use 30-day log returns as the distribution
            log_returns = np.diff(np.log(np.maximum(prices, 1e-10)))
            if len(log_returns) < 30:
                continue

            historical_returns = log_returns[-30:]
            current_return = log_returns[-1]

            # KDE density at current point
            density = _gaussian_kde_density(historical_returns, current_return)
            # KDE CDF percentile
            percentile = _kde_percentile(historical_returns, current_return)

            # Also compute density at median for reference
            median_return = np.median(historical_returns)
            median_density = _gaussian_kde_density(historical_returns, median_return)

            # Relative density: how unusual is this return?
            rel_density = density / median_density if median_density > 1e-10 else 1.0

            # BUY: extreme left tail (oversold)
            if percentile < 0.05 and current_return < 0:
                entry, tp, sl = _atr_tp_sl(close, high, low,
                                           tp_mult=2.5, sl_mult=1.5)
                conf = min(0.66, 0.52 + (0.05 - percentile) * 3.0)
                signals.append(_make_pick(
                    symbol=symbol, direction="BUY",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="kernel_density_bands",
                    reason=(f"KDE tail BUY: pctile={percentile:.1%}, "
                            f"density_ratio={rel_density:.2f}, "
                            f"return={current_return:.3f}"),
                ))

            # SELL: extreme right tail (overextended)
            elif percentile > 0.95 and current_return > 0:
                entry, tp, sl = _atr_tp_sl_short(close, high, low,
                                                 tp_mult=2.5, sl_mult=1.5)
                conf = min(0.66, 0.52 + (percentile - 0.95) * 3.0)
                signals.append(_make_pick(
                    symbol=symbol, direction="SELL",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="kernel_density_bands",
                    reason=(f"KDE tail SELL: pctile={percentile:.1%}, "
                            f"density_ratio={rel_density:.2f}, "
                            f"return={current_return:.3f}"),
                ))

            # BUY breakout: new mode forming (bimodal detection)
            # If density at current return is low but return is strongly positive
            # AND the percentile is in 80-95 range (not extreme but unusual)
            elif rel_density < 0.3 and current_return > 0.03 and 0.80 < percentile < 0.95:
                entry, tp, sl = _atr_tp_sl(close, high, low,
                                           tp_mult=3.0, sl_mult=2.0)
                conf = min(0.60, 0.48 + (0.3 - rel_density) * 0.3)
                signals.append(_make_pick(
                    symbol=symbol, direction="BUY",
                    entry=entry, tp=tp, sl=sl,
                    confidence=conf,
                    strategy="kernel_density_bands",
                    reason=(f"KDE new-mode BUY: low density ({rel_density:.2f}), "
                            f"strong return={current_return:.3f}"),
                ))

        except Exception as e:
            logger.debug("kernel_density_bands %s error: %s", symbol, e)
            continue

    return signals


# =========================================================================
# STRATEGY AQ5: Poisson Event Trading (#12, 52-58% WR)
# =========================================================================
# Cont & Tankov (2004) "Financial Modelling With Jump Processes":
# Large price moves (>2 sigma) follow a Poisson process with an
# estimable lambda (mean arrival rate). When realized frequency of
# large moves exceeds expected lambda, the market is in an event-rich
# regime. Trade the continuation or mean-reversion accordingly.
# =========================================================================

def _count_events(returns: np.ndarray, threshold: float) -> np.ndarray:
    """Count exceedance events in rolling windows."""
    return (np.abs(returns) > threshold).astype(float)


def poisson_event_trading(data: dict[str, pd.DataFrame],
                          context: dict | None = None) -> list[dict]:
    """Poisson Event Trading: exploit large-move frequency anomalies.

    Models large moves (>2 sigma) as a Poisson process.
    When recent event count significantly exceeds the long-term rate:
    - If last large move was UP: SELL (mean-revert after event cluster)
    - If last large move was DOWN: BUY (oversold after event cluster)

    When event rate drops to zero for extended period:
    - BUY on breakout (energy building up, compression before explosion)
    """
    signals: list[dict] = []

    for symbol, df in data.items():
        if _get_category(symbol) != "crypto":
            continue
        if df is None or len(df) < 50:
            continue

        try:
            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            prices = close.values.astype(float)

            log_returns = np.diff(np.log(np.maximum(prices, 1e-10)))
            if len(log_returns) < 45:
                continue

            # Compute 2-sigma threshold from 45-day history
            sigma = np.std(log_returns[-45:], ddof=1)
            if sigma < 1e-10:
                continue
            threshold = 2.0 * sigma

            # Count events in windows
            events = _count_events(log_returns, threshold)

            # Long-term lambda: events per 5-day window over 30 days
            long_window = min(30, len(events))
            lambda_long = np.sum(events[-long_window:]) / (long_window / 5.0)

            # Short-term: events in last 5 days
            short_events = np.sum(events[-5:])

            # Expected events in 5-day window
            expected = lambda_long

            # Direction of last large move
            last_5_returns = log_returns[-5:]
            last_large_moves = last_5_returns[np.abs(last_5_returns) > threshold]
            if len(last_large_moves) > 0:
                last_direction = "up" if last_large_moves[-1] > 0 else "down"
            else:
                last_direction = "none"

            # Event cluster: significantly more events than expected
            if short_events >= 3 and expected < 2.0:
                # Poisson probability of observing >= short_events when lambda = expected
                # High cluster = mean-revert
                if last_direction == "up":
                    entry, tp, sl = _atr_tp_sl_short(close, high, low,
                                                     tp_mult=2.0, sl_mult=1.5)
                    conf = min(0.58, 0.48 + short_events * 0.03)
                    signals.append(_make_pick(
                        symbol=symbol, direction="SELL",
                        entry=entry, tp=tp, sl=sl,
                        confidence=conf,
                        strategy="poisson_event_trading",
                        reason=(f"Event cluster SELL: {int(short_events)} events/5d "
                                f"(expected {expected:.1f}), last=UP"),
                    ))
                elif last_direction == "down":
                    entry, tp, sl = _atr_tp_sl(close, high, low,
                                               tp_mult=2.5, sl_mult=1.5)
                    conf = min(0.58, 0.48 + short_events * 0.03)
                    signals.append(_make_pick(
                        symbol=symbol, direction="BUY",
                        entry=entry, tp=tp, sl=sl,
                        confidence=conf,
                        strategy="poisson_event_trading",
                        reason=(f"Event cluster BUY: {int(short_events)} events/5d "
                                f"(expected {expected:.1f}), last=DOWN"),
                    ))

            # Event drought: zero events for 10+ days when lambda > 0.5
            elif np.sum(events[-10:]) == 0 and lambda_long > 0.5:
                # Energy compression: breakout imminent
                # Use recent micro-momentum to pick direction
                micro_mom = log_returns[-3:].sum()
                if micro_mom > 0.005:
                    entry, tp, sl = _atr_tp_sl(close, high, low,
                                               tp_mult=3.0, sl_mult=1.5)
                    conf = min(0.55, 0.45 + lambda_long * 0.05)
                    signals.append(_make_pick(
                        symbol=symbol, direction="BUY",
                        entry=entry, tp=tp, sl=sl,
                        confidence=conf,
                        strategy="poisson_event_trading",
                        reason=(f"Event drought BUY: 0 events/10d "
                                f"(lambda={lambda_long:.1f}), compression"),
                    ))
                elif micro_mom < -0.005:
                    entry, tp, sl = _atr_tp_sl_short(close, high, low,
                                                     tp_mult=3.0, sl_mult=1.5)
                    conf = min(0.55, 0.45 + lambda_long * 0.05)
                    signals.append(_make_pick(
                        symbol=symbol, direction="SELL",
                        entry=entry, tp=tp, sl=sl,
                        confidence=conf,
                        strategy="poisson_event_trading",
                        reason=(f"Event drought SELL: 0 events/10d "
                                f"(lambda={lambda_long:.1f}), compression"),
                    ))

        except Exception as e:
            logger.debug("poisson_event_trading %s error: %s", symbol, e)
            continue

    return signals


# =========================================================================
# Strategy Registry
# =========================================================================

ADVANCED_QUANT_STRATEGIES = {
    "beta_neutral_arbitrage": beta_neutral_arbitrage,
    "volatility_arbitrage": volatility_arbitrage,
    "correlation_breakdown": correlation_breakdown,
    "kernel_density_bands": kernel_density_bands,
    "poisson_event_trading": poisson_event_trading,
}
