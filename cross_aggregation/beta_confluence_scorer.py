#!/usr/bin/env python3
"""
Beta Confluence Scorer - Multi-factor pick scoring (0-100)
==========================================================
Five-pillar scoring: Technical (25), On-Chain (20), Sentiment (15),
Risk-Reward (20), Market Structure (20).

All API calls use timeout=5 with safe fallback defaults.
"""

import os
import json
from typing import Dict, Any, Optional

try:
    import requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _safe_float(val, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _get_entry(pick: dict) -> float:
    return _safe_float(
        pick.get("entry") or pick.get("entry_price") or pick.get("entryPrice") or pick.get("price")
    )


def _get_tp(pick: dict) -> float:
    return _safe_float(
        pick.get("tp") or pick.get("take_profit") or pick.get("tp_price") or pick.get("targetPrice")
    )


def _get_sl(pick: dict) -> float:
    return _safe_float(
        pick.get("sl") or pick.get("stop_loss") or pick.get("sl_price") or pick.get("stopPrice")
    )


def _is_bullish(direction: str) -> bool:
    d = direction.upper()
    return d in ("LONG", "BUY")


class BetaConfluenceScorer:
    """Score picks on a 0-100 scale across 5 pillars."""

    # ── Market context builder ──────────────────────────────────────

    def build_market_context(self) -> dict:
        """Fetch live market data with safe fallbacks for every field."""
        ctx = {
            "fear_greed_index": 50,
            "btc_24h_pct": 0.0,
            "volatility_regime": "NORMAL",
            "regime": "RANGING",
            "exchange_flows_net": 0.0,
            "mvrv_zscore": 0.0,
            "lunarcrush_galaxy_score": None,
        }
        if not _HAS_REQUESTS:
            return ctx

        # Fear & Greed
        try:
            r = requests.get("https://api.alternative.me/fng/?limit=1", timeout=5)
            data = r.json()
            ctx["fear_greed_index"] = int(data["data"][0]["value"])
        except Exception:
            pass

        # BTC 24h change from CoinGecko
        try:
            r = requests.get(
                "https://api.coingecko.com/api/v3/simple/price",
                params={"ids": "bitcoin", "vs_currencies": "usd", "include_24hr_change": "true"},
                timeout=5,
            )
            data = r.json()
            ctx["btc_24h_pct"] = float(data["bitcoin"]["usd_24h_change"])
        except Exception:
            pass

        # Volatility regime from BTC 24h change magnitude
        btc_abs = abs(ctx["btc_24h_pct"])
        if btc_abs < 2:
            ctx["volatility_regime"] = "LOW"
        elif btc_abs < 5:
            ctx["volatility_regime"] = "NORMAL"
        elif btc_abs < 10:
            ctx["volatility_regime"] = "HIGH"
        else:
            ctx["volatility_regime"] = "EXTREME"

        # Regime inference
        if btc_abs > 5:
            ctx["regime"] = "VOLATILE"
        elif abs(ctx["btc_24h_pct"]) > 2:
            ctx["regime"] = "TRENDING"
        else:
            ctx["regime"] = "RANGING"

        # MVRV proxy: BTC price / 200d SMA approximation
        try:
            r = requests.get(
                "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart",
                params={"vs_currency": "usd", "days": "200", "interval": "daily"},
                timeout=5,
            )
            prices = r.json().get("prices", [])
            if len(prices) >= 50:
                closes = [p[1] for p in prices]
                sma_200 = sum(closes) / len(closes)
                current = closes[-1]
                if sma_200 > 0:
                    ctx["mvrv_zscore"] = round((current - sma_200) / sma_200, 4)
        except Exception:
            pass

        # LunarCrush Galaxy Score (optional)
        lc_key = os.environ.get("LUNARCRUSH_API")
        if lc_key:
            try:
                r = requests.get(
                    "https://lunarcrush.com/api4/public/coins/list/v2",
                    headers={"Authorization": f"Bearer {lc_key}"},
                    params={"sort": "galaxy_score", "limit": 1},
                    timeout=5,
                )
                data = r.json()
                items = data.get("data", [])
                if items:
                    ctx["lunarcrush_galaxy_score"] = float(items[0].get("galaxy_score", 0))
            except Exception:
                pass

        return ctx

    # ── Main scoring entry point ────────────────────────────────────

    def score_pick(self, pick: dict, market_context: dict) -> dict:
        """Score a single pick across 5 pillars. Returns total, breakdown, qualified."""
        direction = (pick.get("direction") or "").upper()
        bullish = _is_bullish(direction)

        tech = self._technical_confluence(pick, bullish)
        onchain = self._onchain_support(pick, market_context, bullish)
        sentiment = self._sentiment_alignment(pick, market_context, bullish)
        rr = self._risk_reward_quality(pick, bullish)
        structure = self._market_structure(pick, market_context, bullish)

        breakdown = {
            "technical": round(tech, 1),
            "onchain": round(onchain, 1),
            "sentiment": round(sentiment, 1),
            "risk_reward": round(rr, 1),
            "structure": round(structure, 1),
        }
        total = _clamp(round(tech + onchain + sentiment + rr + structure, 1), 0, 100)

        return {
            "total": total,
            "breakdown": breakdown,
            "qualified": total >= 70,
        }

    # ── Pillar 1: Technical Confluence (0-25) ───────────────────────

    def _technical_confluence(self, pick: dict, bullish: bool) -> float:
        score = 0.0

        # RSI alignment (0-5)
        rsi = _safe_float(pick.get("rsi") or pick.get("rsi_14"))
        if rsi > 0:
            if bullish:
                if rsi < 40:
                    score += 5
                elif rsi < 50:
                    score += 3
                elif rsi > 70:
                    score += 0
                else:
                    score += 1
            else:  # bearish
                if rsi > 60:
                    score += 5
                elif rsi > 50:
                    score += 3
                elif rsi < 30:
                    score += 0
                else:
                    score += 1

        # MACD histogram agreement (0-5)
        macd_hist = _safe_float(pick.get("macd_histogram") or pick.get("macd_hist"))
        if macd_hist != 0:
            if (bullish and macd_hist > 0) or (not bullish and macd_hist < 0):
                score += 5
            else:
                score += 0

        # Volume above 20-period average (0-5)
        vol_ratio = _safe_float(pick.get("volume_ratio") or pick.get("vol_ratio"))
        if vol_ratio > 0:
            if vol_ratio >= 2.0:
                score += 5
            elif vol_ratio >= 1.5:
                score += 3
            elif vol_ratio >= 1.0:
                score += 1

        # Trend alignment / EMA stack (0-5)
        ema_aligned = pick.get("ema_aligned") or pick.get("trend_aligned")
        if ema_aligned:
            score += 5

        # Multiple system agreement (0-5)
        systems = pick.get("source_systems") or []
        n_systems = len(systems) if isinstance(systems, list) else int(_safe_float(systems))
        agree = int(_safe_float(pick.get("agreement_count") or pick.get("agreement_count_raw") or n_systems))
        if agree >= 3:
            score += 5
        elif agree == 2:
            score += 3

        return _clamp(score, 0, 25)

    # ── Pillar 2: On-Chain Support (0-20) ───────────────────────────

    def _onchain_support(self, pick: dict, ctx: dict, bullish: bool) -> float:
        score = 0.0
        fg = ctx.get("fear_greed_index", 50)
        flows = ctx.get("exchange_flows_net", 0)
        mvrv = ctx.get("mvrv_zscore", 0)

        # Fear & Greed alignment (0-7)
        if bullish:
            if fg < 25:
                score += 7   # extreme fear = great BUY
            elif fg < 40:
                score += 4
            else:
                score += 2
        else:
            if fg > 75:
                score += 7   # extreme greed = great SHORT
            elif fg > 60:
                score += 4
            else:
                score += 2

        # Exchange flow direction (0-7)
        if bullish and flows < 0:
            score += 7   # outflows during BUY = bullish
        elif not bullish and flows > 0:
            score += 7   # inflows during SHORT = bearish
        elif flows == 0:
            score += 3   # neutral / unavailable

        # MVRV proxy (0-6)
        if bullish:
            if mvrv < -0.1:
                score += 6   # below realized = accumulation zone
            elif mvrv < 0.1:
                score += 4
            elif mvrv < 0.3:
                score += 2
        else:
            if mvrv > 0.5:
                score += 6   # far above realized = overextended
            elif mvrv > 0.3:
                score += 4
            elif mvrv > 0.1:
                score += 2

        return _clamp(score, 0, 20)

    # ── Pillar 3: Sentiment Alignment (0-15) ────────────────────────

    def _sentiment_alignment(self, pick: dict, ctx: dict, bullish: bool) -> float:
        score = 0.0
        fg = ctx.get("fear_greed_index", 50)
        galaxy = ctx.get("lunarcrush_galaxy_score")

        # Fear & Greed regime match (0-8)
        if bullish:
            if fg < 25:
                score += 8
            elif fg < 40:
                score += 5
            elif fg < 55:
                score += 3
            else:
                score += 1
        else:
            if fg > 75:
                score += 8
            elif fg > 60:
                score += 5
            elif fg > 45:
                score += 3
            else:
                score += 1

        # LunarCrush Galaxy Score (0-7) — fallback to F&G if unavailable
        if galaxy is not None:
            if bullish:
                if galaxy > 70:
                    score += 7
                elif galaxy > 50:
                    score += 4
                else:
                    score += 1
            else:
                if galaxy < 30:
                    score += 7
                elif galaxy < 50:
                    score += 4
                else:
                    score += 1
        else:
            # Fallback: derive from F&G (reduced weight)
            if bullish:
                if fg < 30:
                    score += 5
                elif fg < 50:
                    score += 3
                else:
                    score += 1
            else:
                if fg > 70:
                    score += 5
                elif fg > 50:
                    score += 3
                else:
                    score += 1

        return _clamp(score, 0, 15)

    # ── Pillar 4: Risk-Reward Quality (0-20) ────────────────────────

    def _risk_reward_quality(self, pick: dict, bullish: bool) -> float:
        score = 0.0
        entry = _get_entry(pick)
        tp = _get_tp(pick)
        sl = _get_sl(pick)

        if not (entry > 0 and tp > 0 and sl > 0):
            return 5.0  # minimal default when prices missing

        if bullish:
            reward = tp - entry
            risk = entry - sl
        else:
            reward = entry - tp
            risk = sl - entry

        if risk <= 0:
            return 0.0

        # R:R ratio (0-8)
        rr = reward / risk
        if rr > 3:
            score += 8
        elif rr > 2:
            score += 5
        elif rr > 1.5:
            score += 3

        # Entry room remaining (0-6)
        # How much of the entry-to-TP range is still available
        total_range = abs(tp - sl)
        if total_range > 0:
            if bullish:
                remaining = tp - entry
            else:
                remaining = entry - tp
            room_pct = (remaining / total_range) * 100 if total_range > 0 else 0
            if room_pct > 70:
                score += 6
            elif room_pct > 50:
                score += 4
            elif room_pct > 30:
                score += 2

        # ATR-based stop quality (0-6)
        atr = _safe_float(pick.get("atr") or pick.get("atr_14") or pick.get("atr_value"))
        if atr > 0:
            stop_distance = risk
            atr_mult = stop_distance / atr
            if atr_mult >= 1.5:
                score += 6
            elif atr_mult >= 1.0:
                score += 4
            elif atr_mult >= 0.5:
                score += 1
        else:
            # No ATR data — give moderate credit
            score += 3

        return _clamp(score, 0, 20)

    # ── Pillar 5: Market Structure (0-20) ───────────────────────────

    def _market_structure(self, pick: dict, ctx: dict, bullish: bool) -> float:
        score = 0.0
        regime = ctx.get("regime", "RANGING")
        btc_pct = ctx.get("btc_24h_pct", 0)
        vol_regime = ctx.get("volatility_regime", "NORMAL")
        strategy = (pick.get("strategy") or pick.get("strategy_name") or "").lower()

        # Regime alignment (0-8)
        is_momentum = any(k in strategy for k in ("momentum", "trend", "breakout", "ema", "macd"))
        is_mean_rev = any(k in strategy for k in ("mean_rev", "rsi", "bollinger", "revert", "range"))
        if regime == "TRENDING" and is_momentum:
            score += 8
        elif regime == "RANGING" and is_mean_rev:
            score += 8
        elif regime == "TRENDING" and not is_mean_rev:
            score += 4  # trending but unknown strategy type
        elif regime == "RANGING" and not is_momentum:
            score += 4
        elif regime == "VOLATILE":
            score += 2  # volatile is tricky for any strategy

        # BTC trend for crypto (0-6)
        symbol = (pick.get("symbol") or "").upper()
        is_crypto = any(t in symbol for t in ("USDT", "USD", "BTC", "ETH", "BNB"))
        if is_crypto:
            if bullish and btc_pct > 1:
                score += 6
            elif bullish and btc_pct > -1:
                score += 3
            elif not bullish and btc_pct < -1:
                score += 6
            elif not bullish and btc_pct < 1:
                score += 3
        else:
            score += 3  # non-crypto gets neutral credit

        # Volatility regime (0-6)
        if vol_regime == "NORMAL":
            score += 6
        elif vol_regime == "LOW":
            score += 5
        elif vol_regime == "HIGH":
            score += 3
        elif vol_regime == "EXTREME":
            score += 0

        return _clamp(score, 0, 20)
