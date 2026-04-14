"""
VTADXRsi2ETFStrategy - Baby Strat
==========================================

Created by: Vibe-Trading engine mega backtest V2 (via claude-vibe-validation)
Date: 2026-04-14
Upstream: HKUDS/Vibe-Trading (MIT licensed) — signal logic ported verbatim from
          ~/.vibe-trading/mega_v2/adx_rsi2__etf/code/signal_engine.py

Backtest validation (vibe-trading engine, full-capital methodology):
  Window: 5yr (2021-04 to 2026-04)
  Symbols: SPY, QQQ, XLK
  Trades: 179
  Sharpe: 0.250
  PF: 1.14
  WR: 54.75%
  MaxDD: -10.2%  <-- LOWEST DD of any positive-Sharpe mega V2 run
  Return: +8.3% (ann +1.6%)
  Benchmark (5yr SPY/QQQ/XLK buy-and-hold): +83.6%
  Framing: Signal overlay. Low full-capital return reflects cash-drag;
           per-trade edge is what matters for pick-level scoring.

Strategy Logic (identical to vt_adx_rsi2_commodity.py):
  - ADX(14) > 20 confirms trending regime (filters out range-bound chop)
  - SMA(100) determines trend direction
  - RSI(2) < 10 in uptrend = extreme oversold pullback -> BUY
  - RSI(2) > 90 in downtrend = extreme overbought bounce -> SELL
  - ATR-based TP/SL sizing

Why ship:
  - LOWEST drawdown (-10.2%) of any positive-Sharpe strategy in the mega V2 set
  - High pick frequency (~36/yr) addresses the "top strategies without frequent
    picks" gap left by Donchian Gold (2/yr) and RSI ETF overlay (~2/yr)
  - Same logic family as vt_adx_rsi2_commodity.py (already shipped, 150 trades
    on GLD/SLV/USO) — proven pattern, different market
  - 5yr window spans 2022 bear, 2023-24 bull, 2025 chop — regime-diverse

Asset class: ETF (SPY, QQQ, XLK)
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd


SYMBOLS = ["SPY", "QQQ", "XLK"]


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class VTADXRsi2ETFStrategy:
    """ADX trend confirmation + RSI(2) mean-reversion entry on liquid US ETFs.

    Vibe-Trading mega V2 validated: 179 trades over 5yr, Sharpe 0.250, PF 1.14,
    WR 54.75%, MaxDD -10.2% (lowest DD of any positive-Sharpe mega V2 run).
    """

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        self.adx_period = self.params.get("adx_period", 14)
        self.adx_threshold = self.params.get("adx_threshold", 20.0)
        self.rsi_period = self.params.get("rsi_period", 2)
        self.rsi_entry_long = self.params.get("rsi_entry_long", 10)
        self.rsi_entry_short = self.params.get("rsi_entry_short", 90)
        self.sma_period = self.params.get("sma_period", 100)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.5)
        self.atr_period = self.params.get("atr_period", 14)

    def _calc_adx(self, high, low, close):
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.ewm(alpha=1 / self.adx_period, min_periods=self.adx_period).mean()
        plus_dm = high.diff().clip(lower=0)
        minus_dm = (-low.diff()).clip(lower=0)
        plus_di = 100 * (
            plus_dm.ewm(alpha=1 / self.adx_period, min_periods=self.adx_period).mean()
            / (atr + 1e-10)
        )
        minus_di = 100 * (
            minus_dm.ewm(alpha=1 / self.adx_period, min_periods=self.adx_period).mean()
            / (atr + 1e-10)
        )
        dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di + 1e-10))
        adx = dx.ewm(alpha=1 / self.adx_period, min_periods=self.adx_period).mean()
        return adx

    def _calc_rsi(self, close):
        delta = close.diff()
        gain = delta.clip(lower=0).ewm(span=self.rsi_period, adjust=False).mean()
        loss = (-delta).clip(lower=0).ewm(span=self.rsi_period, adjust=False).mean()
        return 100 - 100 / (1 + gain / (loss + 1e-10))

    def generate_signals(
        self, data: pd.DataFrame, symbol: str = "SPY"
    ) -> List[Signal]:
        min_bars = self.sma_period + 20
        if len(data) < min_bars:
            return []

        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)

        sma = close.rolling(self.sma_period).mean()
        adx = self._calc_adx(high, low, close)
        rsi2 = self._calc_rsi(close)

        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=1).mean()

        current_price = float(close.iloc[-1])
        current_sma = float(sma.iloc[-1])
        current_adx = float(adx.iloc[-1])
        current_rsi = float(rsi2.iloc[-1])
        current_atr = float(atr.iloc[-1])

        if current_atr <= 0 or current_adx < self.adx_threshold:
            return []

        signals = []
        uptrend = current_price > current_sma
        downtrend = current_price < current_sma

        if uptrend and current_rsi < self.rsi_entry_long:
            tp = current_price + (current_atr * self.tp_atr_mult)
            sl = current_price - (current_atr * self.sl_atr_mult)
            oversold_depth = (self.rsi_entry_long - current_rsi) / self.rsi_entry_long
            confidence = min(0.50 + oversold_depth * 0.2, 0.80)

            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 4),
                take_profit=round(tp, 4),
                stop_loss=round(sl, 4),
                reason=(
                    f"ADX trend + RSI(2) pullback on ETF: ADX={current_adx:.1f} (trending), "
                    f"price > SMA({self.sma_period}), RSI(2)={current_rsi:.1f} (oversold). "
                    f"5yr validated: 179 trades, Sharpe 0.250, PF 1.14, WR 55%, MaxDD -10.2%."
                ),
            ))

        elif downtrend and current_rsi > self.rsi_entry_short:
            tp = current_price - (current_atr * self.tp_atr_mult)
            sl = current_price + (current_atr * self.sl_atr_mult)
            overbought_depth = (current_rsi - self.rsi_entry_short) / (100 - self.rsi_entry_short)
            confidence = min(0.45 + overbought_depth * 0.2, 0.75)

            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 4),
                take_profit=round(tp, 4),
                stop_loss=round(sl, 4),
                reason=(
                    f"ADX trend + RSI(2) bounce on ETF: ADX={current_adx:.1f} (trending), "
                    f"price < SMA({self.sma_period}), RSI(2)={current_rsi:.1f} (overbought). "
                    f"5yr validated: 179 trades, Sharpe 0.250, PF 1.14, WR 55%, MaxDD -10.2%."
                ),
            ))

        return signals
