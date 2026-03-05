"""Mercury HMA Filtered - HMA trend gate + EMA crossover with volume confirmation."""
import math
from typing import List
from paper_trading.strategies.base_strategy import BaseStrategy
from paper_trading.models import NormalizedPick
from paper_trading.helpers import fetch_json, rate_limited

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
           "ADAUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT", "DOGEUSDT"]


class MercuryHMAFiltered(BaseStrategy):
    name = "mercury_hma_filtered"
    display_name = "Mercury HMA Filtered"
    source = "Binance"
    category = "crypto"
    portfolio_type = "technical"

    def fetch_data(self) -> dict:
        all_data = {}
        for sym in SYMBOLS:
            try:
                klines = self._fetch_klines(sym)
                all_data[sym] = klines
            except Exception:
                continue
        return all_data

    @rate_limited("binance", 0.2)
    def _fetch_klines(self, symbol: str) -> list:
        return fetch_json(
            "https://api.binance.com/api/v3/klines",
            params={"symbol": symbol, "interval": "1h", "limit": 250},
        )

    # --- Indicators ---

    @staticmethod
    def _ema(values: list, span: int) -> list:
        if not values:
            return []
        alpha = 2.0 / (span + 1)
        ema = [values[0]]
        for v in values[1:]:
            ema.append(alpha * v + (1 - alpha) * ema[-1])
        return ema

    @staticmethod
    def _wma(values: list, length: int) -> list:
        """Weighted Moving Average: heavier weight on recent bars."""
        if len(values) < length:
            return [float('nan')] * len(values)
        weights = list(range(1, length + 1))
        weight_sum = sum(weights)
        result = [float('nan')] * (length - 1)
        for i in range(length - 1, len(values)):
            window = values[i - length + 1: i + 1]
            wma_val = sum(w * v for w, v in zip(weights, window)) / weight_sum
            result.append(wma_val)
        return result

    @staticmethod
    def _hma(values: list, length: int = 20) -> list:
        """Hull Moving Average = WMA(2*WMA(n/2) - WMA(n), sqrt(n))."""
        half_len = max(int(length / 2), 1)
        sqrt_len = max(int(math.sqrt(length)), 1)

        wma_half = MercuryHMAFiltered._wma(values, half_len)
        wma_full = MercuryHMAFiltered._wma(values, length)

        # 2*WMA(n/2) - WMA(n)
        diff = []
        for h, f in zip(wma_half, wma_full):
            if math.isnan(h) or math.isnan(f):
                diff.append(float('nan'))
            else:
                diff.append(2 * h - f)

        # Final WMA on the diff series (only non-nan values)
        return MercuryHMAFiltered._wma(
            [d if not math.isnan(d) else 0.0 for d in diff], sqrt_len
        )

    @staticmethod
    def _rsi(closes: list, period: int = 14) -> list:
        if len(closes) < period + 1:
            return [50.0] * len(closes)
        deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
        gains = [max(d, 0) for d in deltas]
        losses = [max(-d, 0) for d in deltas]
        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        rsi_values = [50.0] * (period + 1)
        rs = avg_gain / avg_loss if avg_loss > 0 else 100.0
        rsi_values[-1] = 100.0 - (100.0 / (1.0 + rs))
        for i in range(period, len(deltas)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            rs = avg_gain / avg_loss if avg_loss > 0 else 100.0
            rsi_values.append(100.0 - (100.0 / (1.0 + rs)))
        return rsi_values

    @staticmethod
    def _atr(highs: list, lows: list, closes: list, period: int = 14) -> list:
        if len(closes) < 2:
            return [0.0] * len(closes)
        tr_list = [highs[0] - lows[0]]
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
            tr_list.append(tr)
        if len(tr_list) < period:
            return tr_list
        atr_vals = [0.0] * (period - 1)
        atr_vals.append(sum(tr_list[:period]) / period)
        for i in range(period, len(tr_list)):
            atr_vals.append((atr_vals[-1] * (period - 1) + tr_list[i]) / period)
        return atr_vals

    # --- Signal Generation ---

    def generate_picks(self, data: dict) -> List[NormalizedPick]:
        picks: List[NormalizedPick] = []

        for symbol, klines in data.items():
            if len(klines) < 210:
                continue

            closes = [float(k[4]) for k in klines]
            highs = [float(k[2]) for k in klines]
            lows = [float(k[3]) for k in klines]
            volumes = [float(k[5]) for k in klines]

            ema9 = self._ema(closes, 9)
            ema21 = self._ema(closes, 21)
            ema200 = self._ema(closes, 200)
            hma_vals = self._hma(closes, 20)
            rsi_vals = self._rsi(closes, 14)
            atr_vals = self._atr(highs, lows, closes, 14)

            price = closes[-1]
            atr_now = atr_vals[-1] if atr_vals[-1] > 0 else 1e-8
            rsi_now = rsi_vals[-1]
            hma_now = hma_vals[-1] if hma_vals and not math.isnan(hma_vals[-1]) else None

            if hma_now is None or hma_now <= 0:
                continue

            # Volume filter: current > 1.2x 20-bar average
            if len(volumes) >= 20:
                vol_avg = sum(volumes[-20:]) / 20
                volume_ok = volumes[-1] > 1.2 * vol_avg if vol_avg > 0 else False
            else:
                volume_ok = False

            # Crossover detection
            cross_up = ema9[-1] > ema21[-1] and ema9[-2] <= ema21[-2]
            cross_down = ema9[-1] < ema21[-1] and ema9[-2] >= ema21[-2]

            # RSI 3-bar lookback: check if RSI was extreme in last 3 bars
            rsi_recent = rsi_vals[-3:]
            rsi_recent_low = min(rsi_recent) if len(rsi_recent) >= 3 else rsi_now
            rsi_recent_high = max(rsi_recent) if len(rsi_recent) >= 3 else rsi_now

            # HMA trend gate + EMA(200) macro trend + RSI (3-bar lookback) + volume
            direction = None
            if (cross_up and price > hma_now and price > ema200[-1]
                    and rsi_recent_low < 30 and volume_ok):
                direction = "LONG"
            elif (cross_down and price < hma_now and price < ema200[-1]
                    and rsi_recent_high > 70 and volume_ok):
                direction = "SHORT"

            if direction is None:
                continue

            if direction == "LONG":
                tp = round(price + 4 * atr_now, 6)
                sl = round(price - 2 * atr_now, 6)
            else:
                tp = round(price - 4 * atr_now, 6)
                sl = round(price + 2 * atr_now, 6)

            ema_gap = abs(ema9[-1] - ema21[-1]) / price
            hma_dist = abs(price - hma_now) / hma_now
            rsi_dist = abs(rsi_now - 50) / 50
            confidence = min(0.9, 0.5 + ema_gap * 10 + hma_dist * 5 + rsi_dist * 0.1)

            picks.append(NormalizedPick(
                symbol=symbol,
                direction=direction,
                entry_price=price,
                tp=tp,
                sl=sl,
                strategy=self.name,
                strategy_name=self.display_name,
                category=self.category,
                confidence=round(confidence, 3),
                reason=(
                    f"HMA(20) + EMA(9)xEMA(21) {direction} | "
                    f"price {'>' if direction == 'LONG' else '<'} HMA={hma_now:.2f} | "
                    f"EMA(200) trend | RSI={rsi_now:.1f} | vol confirmed"
                ),
                raw_signal={
                    "ema9": round(ema9[-1], 4),
                    "ema21": round(ema21[-1], 4),
                    "ema200": round(ema200[-1], 4),
                    "hma20": round(hma_now, 4),
                    "rsi": round(rsi_now, 2),
                    "atr": round(atr_now, 4),
                    "volume": volumes[-1],
                    "vol_avg_20": round(sum(volumes[-20:]) / 20, 4) if len(volumes) >= 20 else 0,
                    "price": price,
                },
            ))

        picks.sort(key=lambda p: p.confidence, reverse=True)
        return picks[:5]
