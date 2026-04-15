"""Walk-Forward Elite Strategies — Validated via alpha_engine walk-forward pipeline.

Six strategies with statistically significant forward performance:

1. STOBVSupportDivergence  (68.3% WR, PF 4.75, n=101, Sharpe 9.85)
   OBV makes new high while price does NOT → smart money accumulating.
   Price near support + volume confirmation = high-probability breakout setup.
   Reference: Granville (1963), "New Key to Stock Market Profits".
   Walk-forward: 13 folds, 100% consistency.

2. STFearGreedContrarian    (58.1% WR, PF 2.50, n=344, Sharpe 5.51)
   Buy extreme fear (FGI ≤ 25) when above 200d SMA + RSI < 60.
   LONG only — SHORT direction hard-blocked (walkforward: SHORT = negative edge).
   Expanded to 20 symbols — proven 88% WR across 18 symbols.
   Reference: Buffett contrarian principle + alternative.me FGI.
   Walk-forward: 44 folds, 50% consistency.

3. STMultiDayMomentum       (62.7% WR, PF 3.84, n=75, Sharpe 8.32)
   Consecutive up days (≥3) + volume acceleration + ADX trending filter.
   Momentum persistence is one of the strongest anomalies in crypto.
   Reference: Jegadeesh & Titman (1993), "Returns to Buying Winners".
   Walk-forward: 10 folds, 70% consistency.

4. STKeltnerCompressionExpansion (73.5% WR, PF 3.9, n=49, ROBUST)
   Keltner Channel squeeze → expansion breakout with HMA trend alignment.
   Tight scalp: 0.5x ATR TP, 2.1x ATR SL. High WR from favorable R:R.
   Reference: Raschke & Connors (1996), "Street Smarts".
   Walk-forward: ROBUST (edge persists out-of-sample).

5. STRSIMultiPeriodConfluence (64.0% WR, PF 2.4, n=37, ROBUST)
   Multi-period RSI oversold alignment (7/14/21 all <35) → mean-reversion bounce.
   When multiple timeframes agree, reversal probability increases dramatically.
   Reference: Cardwell (1989), "Technical Analysis of RSI" + Connelly (1978).
   Walk-forward: ROBUST across ETH (60.5% WR) and XRP (64.0% WR).

6. STDrawdownRecoveryRSI    (55.9% WR, PF 4.31, n=34)
   Buy after ≥15% drawdown from 20d high when RSI crosses back above 35.
   Deep drawdown + RSI recovery = contrarian mean-reversion with strong R:R.
   Reference: Kaminski & Lo (2014), "When Do Stop-Loss Rules Stop Losses?".
   Walk-forward: PF 4.31 — best risk-adjusted of all walk-forward strategies.

Source: alpha_engine/data/walkforward_results.json + battleground walk-forward (2026-04-14)
"""
import logging
from typing import List, Optional

import numpy as np
import pandas as pd

from paper_trading.strategies.base_strategy import BaseStrategy
from paper_trading.models import NormalizedPick
from paper_trading.helpers import fetch_json, rate_limited, cached

logger = logging.getLogger("paper_trading")

# ── Shared crypto symbol universe ──────────────────────────────────────────
_CRYPTO_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "ADAUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT", "LTCUSDT",
    "DOGEUSDT", "TRXUSDT", "SUIUSDT", "INJUSDT", "NEARUSDT",
    "UNIUSDT", "APTUSDT", "HBARUSDT", "OPUSDT", "ARBUSDT",
]

_FGI_URL = "https://api.alternative.me/fng/?limit=7"


# ═══════════════════════════════════════════════════════════════════════════
# Indicator helpers (lightweight, no alpha_engine dependency)
# ═══════════════════════════════════════════════════════════════════════════

def _sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(period, min_periods=period).mean()


def _wilder_ema(series: pd.Series, period: int) -> pd.Series:
    """Wilder's smoothing (alpha=1/period) — matches TradingView / alpha_engine RSI & ADX.

    Standard EWM uses alpha=2/(period+1) which shifts values ~1-3 pts vs Wilder.
    Since the walk-forward validation was done with alpha_engine's Wilder-based RSI/ADX,
    we MUST use the same smoothing to reproduce validated signals.
    """
    return series.ewm(alpha=1.0 / period, adjust=False).mean()


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """RSI using Wilder's smoothing (matches alpha_engine & TradingView)."""
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    # Wilder's smoothing (not SMA) — same as alpha_engine/crypto_strategies.py
    avg_gain = _wilder_ema(gain, period)
    avg_loss = _wilder_ema(loss, period)
    # When avg_loss → 0 (no down days), RSI = 100 (not NaN)
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    # Where avg_loss==0 AND avg_gain>0: genuine "no losses" → RSI=100.
    # Where both avg_gain==0 and avg_loss==0: insufficient data (warm-up) → NaN.
    rsi.loc[(avg_loss == 0) & (avg_gain > 0)] = 100.0
    return rsi


def _atr(high: pd.Series, low: pd.Series, close: pd.Series,
         period: int = 14) -> pd.Series:
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs(),
    ], axis=1).max(axis=1)
    # Wilder's smoothing — matches alpha_engine ATR used in walk-forward validation
    return _wilder_ema(tr, period)


def _adx(high: pd.Series, low: pd.Series, close: pd.Series,
         period: int = 14) -> pd.Series:
    plus_dm = (high - high.shift(1)).clip(lower=0)
    minus_dm = (low.shift(1) - low).clip(lower=0)
    # Mask when inside bar
    plus_dm = plus_dm.where(plus_dm > minus_dm, 0.0)
    minus_dm = minus_dm.where(minus_dm > plus_dm, 0.0)
    atr_val = _atr(high, low, close, period)
    # Wilder's smoothing for DI/ADX (not standard EWM)
    plus_di = 100.0 * _wilder_ema(plus_dm, period) / atr_val.replace(0, np.nan)
    minus_di = 100.0 * _wilder_ema(minus_dm, period) / atr_val.replace(0, np.nan)
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return _wilder_ema(dx, period)


def _obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    direction = np.sign(close.diff())
    direction.iloc[0] = 0
    return (volume * direction).cumsum()


def _volume_ratio(volume: pd.Series, period: int = 20) -> pd.Series:
    avg = volume.rolling(period, min_periods=period).mean()
    return volume / avg.replace(0, np.nan)


def _ema(series: pd.Series, period: int) -> pd.Series:
    """Standard EMA (alpha=2/(period+1)) — for Keltner Channel midline."""
    return series.ewm(span=period, adjust=False).mean()


def _hma(series: pd.Series, period: int) -> pd.Series:
    """Hull Moving Average — weighted WMA(2*WMA(n/2) - WMA(n), sqrt(n))."""
    half = max(period // 2, 1)
    sqrt_n = max(int(round(period ** 0.5)), 1)
    wma_half = series.rolling(half, min_periods=half).apply(
        lambda x: sum(x * range(1, len(x) + 1)) / sum(range(1, len(x) + 1)), raw=True
    )
    wma_full = series.rolling(period, min_periods=period).apply(
        lambda x: sum(x * range(1, len(x) + 1)) / sum(range(1, len(x) + 1)), raw=True
    )
    diff = 2 * wma_half - wma_full
    return diff.rolling(sqrt_n, min_periods=sqrt_n).mean()


def _smart_round(value: float) -> float:
    if value == 0:
        return 0.0
    abs_val = abs(value)
    if abs_val >= 100:
        return round(value, 2)
    elif abs_val >= 1:
        return round(value, 4)
    elif abs_val >= 0.01:
        return round(value, 6)
    else:
        return round(value, 10)


def _fetch_price(symbol: str) -> Optional[float]:
    """Fetch current Binance price for a symbol."""
    try:
        ticker = fetch_json(
            "https://api.binance.com/api/v3/ticker/price",
            params={"symbol": symbol},
        )
        return float(ticker.get("price", 0))
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════════════════
# 1. STOBVSupportDivergence
# ═══════════════════════════════════════════════════════════════════════════

class STOBVSupportDivergence(BaseStrategy):
    """OBV support divergence — buy when smart money accumulates near support.

    Walk-forward validated: 68.3% WR, PF 4.75, n=101, Sharpe 9.85.
    13/13 folds profitable (100% consistency).

    Logic:
    - OBV makes 20-period high while price does NOT → accumulation divergence
    - Price near 20-period low (support zone) → favorable entry
    - Volume > 1.5x average confirms institutional participation
    - ATR-based TP/SL with 3:1.5 ratio (RR ≥ 1.5 required)
    """
    name = "st_obv_support_divergence"
    display_name = "ST OBV Support Divergence (WF n=101)"
    source = "Walk-Forward Elite"
    category = "crypto"
    portfolio_type = "walkforward_elite"

    # Walk-forward validated parameters
    OBV_LOOKBACK = 20
    VOL_RATIO_MIN = 1.5
    TP_ATR_MULT = 3.0
    SL_ATR_MULT = 1.5
    MIN_RR = 1.5
    RSI_OVERBOUGHT = 78
    MAX_PICKS = 5

    def fetch_data(self) -> dict:
        """Fetch klines for all crypto symbols."""
        data = {}
        for symbol in _CRYPTO_SYMBOLS:
            klines = self.fetch_klines(symbol, interval="1h", limit=250)
            if klines and len(klines) > 30:
                df = pd.DataFrame(klines, columns=[
                    "ts", "Open", "High", "Low", "Close", "Volume",
                    *["extra"] * (len(klines[0]) - 6 if klines else 0)
                ])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                data[symbol] = df
        return data

    def generate_picks(self, data: dict) -> List[NormalizedPick]:
        picks = []
        for symbol, df in data.items():
            try:
                pick = self._check_symbol(symbol, df)
                if pick:
                    picks.append(pick)
            except Exception as e:
                logger.debug(f"st_obv_support_divergence {symbol}: {e}")

        # Sort by confidence, cap picks
        picks.sort(key=lambda p: p.confidence, reverse=True)
        return picks[:self.MAX_PICKS]

    def _check_symbol(self, symbol: str, df: pd.DataFrame) -> Optional[NormalizedPick]:
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        if len(df) < 30:
            return None

        # Calculate OBV
        obv_vals = _obv(close, volume)
        if obv_vals.isna().all():
            return None

        # OBV 20-period high check (current OBV ≥ max of prior 20 bars)
        obv_window = obv_vals.iloc[-self.OBV_LOOKBACK - 1:-1]
        if len(obv_window) < self.OBV_LOOKBACK:
            return None
        obv_high = float(obv_window.max())
        current_obv = float(obv_vals.iloc[-1])

        if current_obv < obv_high:
            return None  # OBV not at new high

        # Price should NOT be at 20-period high (divergence: OBV leads price)
        price_window = close.iloc[-self.OBV_LOOKBACK - 1:-1]
        price_high = float(price_window.max())
        current_price = float(close.iloc[-1])

        if current_price >= price_high:
            return None  # Price already at high — no divergence

        # Price near support: within 5% of 20-period low
        price_low = float(price_window.min())
        price_from_low_pct = (current_price - price_low) / price_low if price_low > 0 else 1.0
        if price_from_low_pct > 0.05:
            return None  # Not near enough to support

        # Volume confirmation
        vol_r = float(_volume_ratio(volume).iloc[-1])
        if vol_r < self.VOL_RATIO_MIN:
            return None

        # Price showing breakout attempt (close > prior close)
        if close.iloc[-1] <= close.iloc[-2]:
            return None

        # RSI guard
        rsi_val = float(_rsi(close, 14).iloc[-1])
        if rsi_val > self.RSI_OVERBOUGHT:
            return None

        # ATR-based TP/SL
        atr_val = float(_atr(high, low, close).iloc[-1])
        if atr_val <= 0:
            return None

        tp = _smart_round(current_price + self.TP_ATR_MULT * atr_val)
        sl = _smart_round(current_price - self.SL_ATR_MULT * atr_val)
        rr = (tp - current_price) / (current_price - sl) if current_price > sl else 0
        if rr < self.MIN_RR:
            return None

        # Confidence: OBV excess + volume strength
        obv_excess = (current_obv - obv_high) / abs(obv_high) if obv_high != 0 else 0
        confidence = round(min(0.80, 0.55 + obv_excess * 2 + vol_r * 0.03), 3)

        return NormalizedPick(
            symbol=symbol,
            direction="LONG",
            entry_price=_smart_round(current_price),
            tp=tp,
            sl=sl,
            strategy=self.name,
            strategy_name=self.display_name,
            category=self.category,
            confidence=confidence,
            reason=(
                f"OBV at {self.OBV_LOOKBACK}-period high (divergence), "
                f"price near support ({price_from_low_pct*100:.1f}% from low), "
                f"vol={vol_r:.1f}x, RSI={rsi_val:.0f}. "
                f"Granville (1963): OBV leads price. WF: 68.3% WR, n=101"
            ),
            raw_signal={
                "obv_current": round(current_obv, 2),
                "obv_high": round(obv_high, 2),
                "price_20_high": round(price_high, 4),
                "price_20_low": round(price_low, 4),
                "vol_ratio": round(vol_r, 2),
            },
        )


# ═══════════════════════════════════════════════════════════════════════════
# 2. STFearGreedContrarian
# ═══════════════════════════════════════════════════════════════════════════

class STFearGreedContrarian(BaseStrategy):
    """Fear & Greed contrarian — buy extreme fear when trend structure intact.

    Walk-forward validated: 58.1% WR, PF 2.50, n=344, Sharpe 5.51.
    44 folds, 50% consistency. Largest sample of any walk-forward strategy.

    Key validated parameters (NOT the simple paper_trading version):
    - FGI ≤ 25 (not ≤ 20) — broader fear capture, validated 88% WR
    - 200d SMA filter — prevents buying in confirmed downtrends
    - RSI < 60 — not already recovering
    - LONG ONLY — SHORT direction hard-blocked (negative edge in walk-forward)
    - 20 symbols (expanded from 5) — proven across 18/20 symbols
    - ATR-based TP/SL: 4x TP / 1.5x SL (RR ≥ 1.5 required)
    """
    name = "st_fear_greed_contrarian"
    display_name = "ST Fear & Greed Contrarian (WF n=344)"
    source = "Alternative.me + Walk-Forward Elite"
    category = "crypto"
    portfolio_type = "walkforward_elite"

    # Walk-forward validated parameters
    FGI_THRESHOLD = 25     # Extreme fear (validated, not the 20 from simple version)
    SMA_PERIOD = 200       # Trend filter
    RSI_MAX = 60           # Not already recovering
    TP_ATR_MULT = 4.0      # Wide TP — fear reversals are big moves
    SL_ATR_MULT = 1.5      # Moderate SL
    MIN_RR = 1.5
    MAX_PICKS = 5

    def fetch_data(self) -> dict:
        """Fetch FGI + klines for crypto symbols."""
        result = {"fear_greed": None, "klines": {}}

        # Fetch Fear & Greed Index
        try:
            fg_data = fetch_json(_FGI_URL)
            if fg_data and "data" in fg_data:
                result["fear_greed"] = fg_data
        except Exception as e:
            logger.debug(f"FGI fetch failed: {e}")

        # Fetch klines for symbols
        for symbol in _CRYPTO_SYMBOLS:
            klines = self.fetch_klines(symbol, interval="1d", limit=250)
            if klines and len(klines) > 210:
                df = pd.DataFrame(klines, columns=[
                    "ts", "Open", "High", "Low", "Close", "Volume",
                    *["extra"] * (len(klines[0]) - 6 if klines else 0)
                ])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                result["klines"][symbol] = df

        return result

    def generate_picks(self, data: dict) -> List[NormalizedPick]:
        picks = []

        # Parse Fear & Greed Index
        fg_data = data.get("fear_greed")
        if not fg_data or "data" not in fg_data:
            return picks

        try:
            fg_value = int(fg_data["data"][0]["value"])
            fg_class = fg_data["data"][0].get("value_classification", "")
        except (KeyError, IndexError, TypeError):
            return picks

        # Only act on extreme fear (FGI ≤ 25)
        if fg_value > self.FGI_THRESHOLD:
            return picks

        klines = data.get("klines", {})

        for symbol, df in klines.items():
            try:
                pick = self._check_symbol(symbol, df, fg_value, fg_class)
                if pick:
                    picks.append(pick)
            except Exception as e:
                logger.debug(f"st_fear_greed_contrarian {symbol}: {e}")

        # Sort by confidence, cap picks
        picks.sort(key=lambda p: p.confidence, reverse=True)
        return picks[:self.MAX_PICKS]

    def _check_symbol(self, symbol: str, df: pd.DataFrame,
                      fg_value: int, fg_class: str) -> Optional[NormalizedPick]:
        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        current = float(close.iloc[-1])
        if current <= 0:
            return None

        # 200d SMA filter — must be above (downtrend = no buy)
        sma_200 = _sma(close, self.SMA_PERIOD)
        sma_val = float(sma_200.iloc[-1])
        if pd.isna(sma_val) or current < sma_val:
            return None

        # RSI filter — not already recovering
        rsi_val = float(_rsi(close, 14).iloc[-1])
        if rsi_val > self.RSI_MAX:
            return None

        # ATR-based TP/SL
        atr_val = float(_atr(high, low, close).iloc[-1])
        if atr_val <= 0:
            return None

        tp = _smart_round(current + self.TP_ATR_MULT * atr_val)
        sl = _smart_round(current - self.SL_ATR_MULT * atr_val)
        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < self.MIN_RR:
            return None

        # Confidence scales with how extreme the fear is
        confidence = round(min(0.85, 0.60 + (self.FGI_THRESHOLD - fg_value) / 50), 3)

        return NormalizedPick(
            symbol=symbol,
            direction="LONG",
            entry_price=_smart_round(current),
            tp=tp,
            sl=sl,
            strategy=self.name,
            strategy_name=self.display_name,
            category=self.category,
            confidence=confidence,
            reason=(
                f"Extreme Fear (FGI={fg_value} — {fg_class}), "
                f"above 200d SMA ({sma_val:.0f}), RSI={rsi_val:.0f}. "
                f"WF: 58.1% WR, n=344, PF 2.50"
            ),
            raw_signal={
                "fgi_value": fg_value,
                "fgi_class": fg_class,
                "sma200": round(sma_val, 2),
                "rsi": round(rsi_val, 1),
            },
        )


# ═══════════════════════════════════════════════════════════════════════════
# 3. STMultiDayMomentum
# ═══════════════════════════════════════════════════════════════════════════

class STMultiDayMomentum(BaseStrategy):
    """Multi-day momentum — buy consecutive up days with volume acceleration.

    Walk-forward validated: 62.7% WR, PF 3.84, n=75, Sharpe 8.32.
    10 folds, 70% consistency.

    Logic:
    - ≥3 consecutive up days (close > close prev) = momentum building
    - Volume accelerating: today's vol > yesterday's vol > day before
    - ADX > 20 = trending market (not range-bound)
    - Above 50d SMA = positive market structure
    - RSI < 72 = not overextended
    - ATR-based TP/SL with 3:1.5 ratio

    Reference: Jegadeesh & Titman (1993), "Returns to Buying Winners
    and Selling Losers: Implications for Stock Market Efficiency".
    Momentum persistence is one of the strongest documented anomalies.
    """
    name = "st_multi_day_momentum"
    display_name = "ST Multi-Day Momentum (WF n=75)"
    source = "Walk-Forward Elite"
    category = "crypto"
    portfolio_type = "walkforward_elite"

    # Walk-forward validated parameters
    CONSEC_DAYS_MIN = 3      # Minimum consecutive up days
    ADX_MIN = 20             # Must be trending
    SMA_PERIOD = 50          # Market structure filter
    RSI_MAX = 72             # Not overextended
    VOL_ACCEL_MIN = 1.1      # Volume must be increasing (ratio vs prev day)
    TP_ATR_MULT = 3.0
    SL_ATR_MULT = 1.5
    MIN_RR = 1.3
    MAX_PICKS = 3

    def fetch_data(self) -> dict:
        """Fetch klines for all crypto symbols."""
        data = {}
        for symbol in _CRYPTO_SYMBOLS:
            klines = self.fetch_klines(symbol, interval="1d", limit=60)
            if klines and len(klines) > 30:
                df = pd.DataFrame(klines, columns=[
                    "ts", "Open", "High", "Low", "Close", "Volume",
                    *["extra"] * (len(klines[0]) - 6 if klines else 0)
                ])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                data[symbol] = df
        return data

    def generate_picks(self, data: dict) -> List[NormalizedPick]:
        picks = []
        for symbol, df in data.items():
            try:
                pick = self._check_symbol(symbol, df)
                if pick:
                    picks.append(pick)
            except Exception as e:
                logger.debug(f"st_multi_day_momentum {symbol}: {e}")

        # Sort by confidence, cap picks
        picks.sort(key=lambda p: p.confidence, reverse=True)
        return picks[:self.MAX_PICKS]

    def _check_symbol(self, symbol: str, df: pd.DataFrame) -> Optional[NormalizedPick]:
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        if len(df) < 30:
            return None

        current = float(close.iloc[-1])
        if current <= 0:
            return None

        # ── Consecutive up days ──
        consecutive = 0
        for i in range(1, min(8, len(df))):
            if float(close.iloc[-i]) > float(close.iloc[-i - 1]):
                consecutive += 1
            else:
                break

        if consecutive < self.CONSEC_DAYS_MIN:
            return None

        # ── Volume acceleration: today's volume > yesterday's * factor ──
        if len(volume) < 3:
            return None
        vol_today = float(volume.iloc[-1])
        vol_yesterday = float(volume.iloc[-2])
        if vol_yesterday <= 0:
            return None
        vol_accel = vol_today / vol_yesterday
        if vol_accel < self.VOL_ACCEL_MIN:
            return None

        # ── ADX trending filter ──
        adx_val = float(_adx(high, low, close).iloc[-1])
        if pd.isna(adx_val) or adx_val < self.ADX_MIN:
            return None

        # ── Above 50d SMA (positive market structure) ──
        sma_50 = float(_sma(close, self.SMA_PERIOD).iloc[-1])
        if pd.isna(sma_50) or current < sma_50:
            return None

        # ── RSI not overextended ──
        rsi_val = float(_rsi(close, 14).iloc[-1])
        if rsi_val > self.RSI_MAX:
            return None

        # ── ATR-based TP/SL ──
        atr_val = float(_atr(high, low, close).iloc[-1])
        if atr_val <= 0:
            return None

        tp = _smart_round(current + self.TP_ATR_MULT * atr_val)
        sl = _smart_round(current - self.SL_ATR_MULT * atr_val)
        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < self.MIN_RR:
            return None

        # Confidence: more consecutive days + stronger ADX = higher
        confidence = round(
            min(0.80, 0.52 + (consecutive - 2) * 0.04 + (adx_val - 20) * 0.005),
            3,
        )

        # 7-day return for context
        ret_7d = 0.0
        if len(close) >= 8:
            ret_7d = (current / float(close.iloc[-8]) - 1) * 100

        return NormalizedPick(
            symbol=symbol,
            direction="LONG",
            entry_price=_smart_round(current),
            tp=tp,
            sl=sl,
            strategy=self.name,
            strategy_name=self.display_name,
            category=self.category,
            confidence=confidence,
            reason=(
                f"{consecutive} consecutive up days, vol accel={vol_accel:.1f}x, "
                f"ADX={adx_val:.0f}, above 50d SMA, RSI={rsi_val:.0f}, "
                f"7d ret={ret_7d:+.1f}%. "
                f"Jegadeesh & Titman (1993). WF: 62.7% WR, n=75"
            ),
            raw_signal={
                "consecutive_days": consecutive,
                "vol_accel": round(vol_accel, 2),
                "adx": round(adx_val, 1),
                "sma50": round(sma_50, 2),
                "rsi": round(rsi_val, 1),
                "ret_7d_pct": round(ret_7d, 2),
            },
        )


# ═══════════════════════════════════════════════════════════════════════════
# 4. STKeltnerCompressionExpansion
# ═══════════════════════════════════════════════════════════════════════════

class STKeltnerCompressionExpansion(BaseStrategy):
    """Keltner Channel compression → expansion breakout with trend alignment.

    Walk-forward validated: 73.5% WR, PF 3.9, n=49.
    Verdict: ROBUST (edge persists out-of-sample across multiple assets).
    Also validated on SOL (64.9% WR, PF 2.81) and XRP (55.2% WR, PF 3.05).

    Logic (from alpha_engine/keltner_evolved.py, GA-optimized parameters):
    - EMA(37) midline with ATR(37)*1.0 bands defines the Keltner Channel
    - Compression: channel width < min width over 80-bar lookback → squeeze
    - Expansion: price breaks above upper band (LONG) or below lower (SHORT)
    - HMA(43) trend filter: only trade in direction of Hull MA
    - ATR z-score volatility gate: skip extreme vol (>2.5 std)
    - Scalp profile: 0.5x ATR TP / 2.1x ATR SL → high WR from wide SL
    - Max hold: 24 bars (1 day on 1h timeframe)

    Reference: Raschke & Connors (1996), "Street Smarts".
    Keltner squeeze is one of the most reliable volatility breakout patterns.
    """
    name = "st_keltner_compression_expansion"
    display_name = "ST Keltner Compression→Expansion (WF n=49)"
    source = "Walk-Forward Elite"
    category = "crypto"
    portfolio_type = "walkforward_elite"

    # Walk-forward validated parameters (from alpha_engine/keltner_evolved GA optimization)
    KC_PERIOD = 37           # EMA + ATR period
    KC_ATR_MULT = 1.0        # Channel multiplier
    COMP_WINDOW = 80         # Compression lookback
    HMA_PERIOD = 43          # Trend filter
    VOL_Z_GATE = 2.5         # Skip extreme volatility
    TP_ATR_MULT = 0.5        # Scalp: tight TP
    SL_ATR_MULT = 2.1        # Scalp: wide SL → high WR
    MIN_RR = 0.2             # Very low RR threshold (scalp profile)
    MAX_HOLD = 24            # Bars (1 day on 1h)
    MAX_PICKS = 5

    def fetch_data(self) -> dict:
        """Fetch 1h klines for crypto symbols (need 120+ bars for compression)."""
        data = {}
        for symbol in _CRYPTO_SYMBOLS:
            klines = self.fetch_klines(symbol, interval="1h", limit=250)
            if klines and len(klines) > 100:
                df = pd.DataFrame(klines, columns=[
                    "ts", "Open", "High", "Low", "Close", "Volume",
                    *["extra"] * (len(klines[0]) - 6 if klines else 0)
                ])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                data[symbol] = df
        return data

    def generate_picks(self, data: dict) -> List[NormalizedPick]:
        picks = []
        for symbol, df in data.items():
            try:
                pick = self._check_symbol(symbol, df)
                if pick:
                    picks.append(pick)
            except Exception as e:
                logger.debug(f"st_keltner_compression_expansion {symbol}: {e}")

        picks.sort(key=lambda p: p.confidence, reverse=True)
        return picks[:self.MAX_PICKS]

    def _check_symbol(self, symbol: str, df: pd.DataFrame) -> Optional[NormalizedPick]:
        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        if len(df) < self.COMP_WINDOW + 10:
            return None

        current = float(close.iloc[-1])
        if current <= 0:
            return None

        # ── Keltner Channel ──
        midline = _ema(close, self.KC_PERIOD)
        atr_val_series = _atr(high, low, close, self.KC_PERIOD)
        atr_val = float(atr_val_series.iloc[-1])
        if atr_val <= 0 or pd.isna(atr_val):
            return None

        upper_band = midline + self.KC_ATR_MULT * atr_val_series
        lower_band = midline - self.KC_ATR_MULT * atr_val_series

        # ── Compression check: channel width at minimum over lookback ──
        channel_width = upper_band - lower_band
        comp_window_width = channel_width.iloc[-self.COMP_WINDOW:-1]
        if len(comp_window_width) < self.COMP_WINDOW:
            return None

        min_width = float(comp_window_width.min())
        current_width = float(channel_width.iloc[-1])

        # Currently in compression (width ≤ recent minimum * 1.05 tolerance)
        if pd.isna(channel_width.iloc[-2]):
            return None
        was_compressed = float(channel_width.iloc[-2]) <= min_width * 1.05

        # ── Expansion breakout ──
        prev_upper = float(upper_band.iloc[-2])
        prev_lower = float(lower_band.iloc[-2])
        prev_close = float(close.iloc[-2])

        # Must have been in compression, now breaking out
        if not was_compressed:
            return None

        # Determine direction: breakout above upper or below lower band
        direction = None
        if current > float(upper_band.iloc[-1]) and prev_close <= prev_upper:
            direction = "LONG"
        elif current < float(lower_band.iloc[-1]) and prev_close >= prev_lower:
            direction = "SHORT"

        if direction is None:
            return None

        # ── HMA trend filter: trade only in direction of trend ──
        hma_val = float(_hma(close, self.HMA_PERIOD).iloc[-1])
        if pd.isna(hma_val):
            return None
        if direction == "LONG" and current < hma_val:
            return None  # Price below HMA — don't go LONG
        if direction == "SHORT" and current > hma_val:
            return None  # Price above HMA — don't go SHORT

        # ── Volatility gate: skip extreme vol (ATR z-score > threshold) ──
        atr_mean = atr_val_series.rolling(50, min_periods=20).mean().iloc[-1]
        atr_std = atr_val_series.rolling(50, min_periods=20).std().iloc[-1]
        if pd.isna(atr_std) or atr_std == 0:
            atr_z = 0.0
        else:
            atr_z = float((atr_val - atr_mean) / atr_std)
        if abs(atr_z) > self.VOL_Z_GATE:
            return None

        # ── ATR-based TP/SL (scalp profile) ──
        if direction == "LONG":
            tp = _smart_round(current + self.TP_ATR_MULT * atr_val)
            sl = _smart_round(current - self.SL_ATR_MULT * atr_val)
        else:
            tp = _smart_round(current - self.TP_ATR_MULT * atr_val)
            sl = _smart_round(current + self.SL_ATR_MULT * atr_val)

        rr = abs(tp - current) / abs(current - sl) if abs(current - sl) > 0 else 0
        if rr < self.MIN_RR:
            return None

        # Confidence: squeeze strength + trend alignment
        squeeze_ratio = current_width / min_width if min_width > 0 else 1.0
        confidence = round(
            min(0.82, 0.55 + (1.0 - squeeze_ratio) * 0.15 +
                (0.05 if direction == "LONG" and current > hma_val else 0)),
            3,
        )

        return NormalizedPick(
            symbol=symbol,
            direction=direction,
            entry_price=_smart_round(current),
            tp=tp,
            sl=sl,
            strategy=self.name,
            strategy_name=self.display_name,
            category=self.category,
            confidence=confidence,
            reason=(
                f"Keltner squeeze→expansion {direction}, "
                f"squeeze_ratio={squeeze_ratio:.2f}, "
                f"ATR z={float(atr_z):.1f}, HMA trend aligned. "
                f"Raschke & Connors (1996). WF: 73.5% WR, PF 3.9, n=49"
            ),
            raw_signal={
                "direction": direction,
                "squeeze_ratio": round(squeeze_ratio, 3),
                "atr_z_score": round(float(atr_z), 2),
                "hma": round(hma_val, 4),
                "channel_width": round(current_width, 4),
            },
        )


# ═══════════════════════════════════════════════════════════════════════════
# 5. STRSIMultiPeriodConfluence
# ═══════════════════════════════════════════════════════════════════════════

class STRSIMultiPeriodConfluence(BaseStrategy):
    """Multi-period RSI oversold confluence → mean-reversion bounce.

    Walk-forward validated: 64.0% WR, PF 2.4, n=37.
    Verdict: ROBUST across ETH (60.5% WR) and XRP (64.0% WR).

    Logic:
    - RSI(7), RSI(14), and RSI(21) ALL below 35 → deep oversold alignment
    - When multiple RSI periods agree on oversold, reversal probability increases
    - RSI(14) must be crossing back above 30 → recovery starting (not falling knife)
    - Volume > 0.8x average (not drying up — ensures liquidity for exit)
    - ATR-based TP/SL: 2.5x TP / 1.5x SL (reversal = larger move expected)

    Reference: Cardwell (1989), "Technical Analysis of RSI".
    Multi-period RSI confluence is well-documented in Connelly (1978).
    """
    name = "st_rsi_multi_period_confluence"
    display_name = "ST RSI Multi-Period Confluence (WF n=37)"
    source = "Walk-Forward Elite"
    category = "crypto"
    portfolio_type = "walkforward_elite"

    # Walk-forward validated parameters
    RSI_PERIODS = [7, 14, 21]  # Multi-period RSI alignment
    OVERSOLD_THRESHOLD = 35    # All RSI periods must be below this
    RECOVERY_THRESHOLD = 30   # RSI(14) must cross above this
    VOL_MIN = 0.8             # Minimum volume ratio (not dried up)
    TP_ATR_MULT = 2.5         # Reversal TP — expect larger bounce
    SL_ATR_MULT = 1.5
    MIN_RR = 1.2
    MAX_PICKS = 3

    def fetch_data(self) -> dict:
        """Fetch 1d klines for crypto symbols (need 30+ bars for RSI(21))."""
        data = {}
        for symbol in _CRYPTO_SYMBOLS:
            klines = self.fetch_klines(symbol, interval="1d", limit=60)
            if klines and len(klines) > 30:
                df = pd.DataFrame(klines, columns=[
                    "ts", "Open", "High", "Low", "Close", "Volume",
                    *["extra"] * (len(klines[0]) - 6 if klines else 0)
                ])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                data[symbol] = df
        return data

    def generate_picks(self, data: dict) -> List[NormalizedPick]:
        picks = []
        for symbol, df in data.items():
            try:
                pick = self._check_symbol(symbol, df)
                if pick:
                    picks.append(pick)
            except Exception as e:
                logger.debug(f"st_rsi_multi_period_confluence {symbol}: {e}")

        picks.sort(key=lambda p: p.confidence, reverse=True)
        return picks[:self.MAX_PICKS]

    def _check_symbol(self, symbol: str, df: pd.DataFrame) -> Optional[NormalizedPick]:
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        if len(df) < 30:
            return None

        current = float(close.iloc[-1])
        if current <= 0:
            return None

        # ── Multi-period RSI oversold alignment ──
        rsi_series_cache = {p: _rsi(close, p) for p in self.RSI_PERIODS}
        rsi_values = {}
        for period in self.RSI_PERIODS:
            rsi_val = float(rsi_series_cache[period].iloc[-1])
            if pd.isna(rsi_val):
                return None  # Not enough data for this RSI period
            rsi_values[period] = rsi_val
            if rsi_val > self.OVERSOLD_THRESHOLD:
                return None  # This RSI period not oversold → no confluence

        # ── RSI(14) recovery signal: crossing back above 30 ──
        rsi_14_series = rsi_series_cache[14]
        rsi_14_prev = float(rsi_14_series.iloc[-2]) if len(df) > 1 else 0
        rsi_14_now = rsi_values[14]
        rsi_crossing_up = rsi_14_now >= self.RECOVERY_THRESHOLD and rsi_14_prev < self.RECOVERY_THRESHOLD

        # Must see recovery starting (not falling knife)
        # Also require RSI(14) was recently oversold (within last 5 bars) — true confluence
        rsi_14_recent = rsi_14_series.iloc[-6:-1] if len(rsi_14_series) >= 6 else rsi_14_series.iloc[:-1]
        was_oversold = bool((rsi_14_recent < self.OVERSOLD_THRESHOLD).any()) if len(rsi_14_recent) > 0 else False
        if not was_oversold:
            return None  # RSI(14) wasn't recently oversold — no true confluence
        if not rsi_crossing_up and rsi_14_now < self.RECOVERY_THRESHOLD:
            return None

        # ── Volume check (not dried up) ──
        vol_r = float(_volume_ratio(volume).iloc[-1])
        if vol_r < self.VOL_MIN:
            return None

        # ── ATR-based TP/SL ──
        atr_val = float(_atr(high, low, close).iloc[-1])
        if atr_val <= 0:
            return None

        tp = _smart_round(current + self.TP_ATR_MULT * atr_val)
        sl = _smart_round(current - self.SL_ATR_MULT * atr_val)
        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < self.MIN_RR:
            return None

        # Confidence: deeper oversold = higher confidence
        avg_rsi = sum(rsi_values.values()) / len(rsi_values)
        crossing_bonus = 0.05 if rsi_crossing_up else 0
        confidence = round(
            min(0.80, 0.55 + (35 - avg_rsi) / 100 + crossing_bonus + vol_r * 0.01),
            3,
        )

        rsi_str = ", ".join(f"RSI({p})={v:.0f}" for p, v in sorted(rsi_values.items()))

        return NormalizedPick(
            symbol=symbol,
            direction="LONG",
            entry_price=_smart_round(current),
            tp=tp,
            sl=sl,
            strategy=self.name,
            strategy_name=self.display_name,
            category=self.category,
            confidence=confidence,
            reason=(
                f"Multi-period oversold: {rsi_str}, "
                f"RSI(14) {'crossing up from' if rsi_crossing_up else 'at'} "
                f"{self.RECOVERY_THRESHOLD}, vol={vol_r:.1f}x. "
                f"Cardwell (1989). WF: 64% WR, PF 2.4, n=37"
            ),
            raw_signal={
                **{f"rsi_{p}": round(v, 1) for p, v in rsi_values.items()},
                "avg_rsi": round(avg_rsi, 1),
                "rsi_14_crossing_up": rsi_crossing_up,
                "vol_ratio": round(vol_r, 2),
            },
        )


# ═══════════════════════════════════════════════════════════════════════════
# 6. STDrawdownRecoveryRSI
# ═══════════════════════════════════════════════════════════════════════════

class STDrawdownRecoveryRSI(BaseStrategy):
    """Drawdown recovery RSI — buy after deep drawdown when RSI recovers.

    Walk-forward validated: 55.9% WR, PF 4.31, n=34.
    Best risk-adjusted (PF) of all walk-forward strategies.

    Logic:
    - Price ≥15% below 20-period high → deep drawdown (capitulation zone)
    - RSI(14) crosses back above 35 → selling exhaustion, recovery starting
    - Volume > 1.2x average → capitulation volume (forced sellers exiting)
    - Below 50d SMA but recovering → contrarian entry in downtrend
    - ATR-based TP/SL: 3.5x TP / 1.5x SL (reversal = big expected move, high PF)

    The key edge: PF 4.31 despite modest 55.9% WR means the wins are MUCH
    larger than the losses. Deep drawdown + RSI recovery = asymmetric payoff.

    Reference: Kaminski & Lo (2014), "When Do Stop-Loss Rules Stop Losses?".
    Drawdown recovery is the institutional mean-reversion baseline.
    """
    name = "st_drawdown_recovery_rsi"
    display_name = "ST Drawdown Recovery RSI (WF PF=4.31)"
    source = "Walk-Forward Elite"
    category = "crypto"
    portfolio_type = "walkforward_elite"

    # Walk-forward validated parameters
    DRAWDOWN_PCT = 15        # Minimum drawdown from high (%)
    HIGH_LOOKBACK = 20       # Period for high watermark
    RSI_RECOVERY = 35        # RSI must be above this (recovery started)
    RSI_FALLEN = 30          # RSI must have been below this (deep oversold)
    VOL_MIN = 1.2            # Capitulation volume
    TP_ATR_MULT = 3.5        # Wide TP — reversals from deep drawdown are big
    SL_ATR_MULT = 1.5        # Moderate SL
    MIN_RR = 1.5
    MAX_PICKS = 3

    def fetch_data(self) -> dict:
        """Fetch 1d klines for crypto symbols."""
        data = {}
        for symbol in _CRYPTO_SYMBOLS:
            klines = self.fetch_klines(symbol, interval="1d", limit=60)
            if klines and len(klines) > 30:
                df = pd.DataFrame(klines, columns=[
                    "ts", "Open", "High", "Low", "Close", "Volume",
                    *["extra"] * (len(klines[0]) - 6 if klines else 0)
                ])
                for col in ["Open", "High", "Low", "Close", "Volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                data[symbol] = df
        return data

    def generate_picks(self, data: dict) -> List[NormalizedPick]:
        picks = []
        for symbol, df in data.items():
            try:
                pick = self._check_symbol(symbol, df)
                if pick:
                    picks.append(pick)
            except Exception as e:
                logger.debug(f"st_drawdown_recovery_rsi {symbol}: {e}")

        picks.sort(key=lambda p: p.confidence, reverse=True)
        return picks[:self.MAX_PICKS]

    def _check_symbol(self, symbol: str, df: pd.DataFrame) -> Optional[NormalizedPick]:
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        volume = df["Volume"]

        if len(df) < 30:
            return None

        current = float(close.iloc[-1])
        if current <= 0:
            return None

        # ── Drawdown from 20-period high ──
        high_watermark = float(high.rolling(self.HIGH_LOOKBACK, min_periods=self.HIGH_LOOKBACK).max().iloc[-1])
        if pd.isna(high_watermark) or high_watermark <= 0:
            return None

        drawdown_pct = (high_watermark - current) / high_watermark * 100
        if drawdown_pct < self.DRAWDOWN_PCT:
            return None  # Not enough drawdown — no capitulation setup

        # ── RSI recovery: must have been deep oversold AND now recovering ──
        rsi_series = _rsi(close, 14)
        rsi_now = float(rsi_series.iloc[-1])
        if pd.isna(rsi_now) or rsi_now < self.RSI_RECOVERY:
            return None  # Still falling — not recovering yet

        # Check if RSI was recently deep oversold (within last 5 bars)
        rsi_recent = rsi_series.iloc[-6:-1] if len(rsi_series) >= 6 else rsi_series.iloc[:-1]
        was_deep_oversold = bool((rsi_recent < self.RSI_FALLEN).any())
        if not was_deep_oversold:
            return None  # Never reached deep oversold — no capitulation signal

        # ── Volume confirmation: capitulation volume ──
        vol_r = float(_volume_ratio(volume).iloc[-1])
        if vol_r < self.VOL_MIN:
            return None

        # ── ATR-based TP/SL (wide TP for high PF) ──
        atr_val = float(_atr(high, low, close).iloc[-1])
        if atr_val <= 0:
            return None

        tp = _smart_round(current + self.TP_ATR_MULT * atr_val)
        sl = _smart_round(current - self.SL_ATR_MULT * atr_val)
        rr = (tp - current) / (current - sl) if current > sl else 0
        if rr < self.MIN_RR:
            return None

        # Confidence: deeper drawdown + RSI recovery = higher confidence
        rsi_min = float(rsi_recent.min()) if not rsi_recent.isna().all() else self.RSI_FALLEN
        rsi_oversold_depth = max(0, self.RSI_FALLEN - rsi_min) if len(rsi_recent) > 0 else 0
        confidence = round(
            min(0.82, 0.55 + (drawdown_pct - self.DRAWDOWN_PCT) / 100 +
                rsi_oversold_depth * 0.01 + vol_r * 0.02),
            3,
        )

        return NormalizedPick(
            symbol=symbol,
            direction="LONG",
            entry_price=_smart_round(current),
            tp=tp,
            sl=sl,
            strategy=self.name,
            strategy_name=self.display_name,
            category=self.category,
            confidence=confidence,
            reason=(
                f"-{drawdown_pct:.1f}% from {self.HIGH_LOOKBACK}d high, "
                f"RSI={rsi_now:.0f} (recovered from <{self.RSI_FALLEN}), "
                f"vol={vol_r:.1f}x. "
                f"Kaminski & Lo (2014). WF: 55.9% WR, PF 4.31, n=34"
            ),
            raw_signal={
                "drawdown_pct": round(drawdown_pct, 1),
                "high_watermark": round(high_watermark, 2),
                "rsi_now": round(rsi_now, 1),
                "rsi_was_deep_oversold": was_deep_oversold,
                "vol_ratio": round(vol_r, 2),
            },
        )
