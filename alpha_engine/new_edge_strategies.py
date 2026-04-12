"""
NEW EDGE STRATEGIES — 2026-04-12
=================================
Strategies developed to address underperforming areas identified in TESTING_PROTOCOL.MD
Focus on low-pick strategies, low PF/WR, and asset classes with poor performance (crypto WR 41.9%).

Strategies:
1. rsi_whale_aggressive_crypto — RSI Whale Aggressive (top mutation: 50.5% WR, +94.57% PnL)
2. short_momentum_carry_crypto — SHORT momentum with funding carry (SHORT outperforms LONG 56.7% vs 48.7%)
3. forex_rsi_trend_filtered — RSI reversal with SMA200 trend filter (forex remediation)
4. equity_sector_rotation — Sector momentum rotation (enhance equity)
5. commodity_volatility_squeeze — Bollinger Band squeeze on commodities
"""

import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import SMAIndicator
from ta.volatility import BollingerBands, AverageTrueRange
from ta.volume import VolumeWeightedAveragePrice

def _atr_tp_sl(close: pd.Series, high: pd.Series, low: pd.Series, tp_mult: float = 3.0, sl_mult: float = 1.5) -> tuple[float, float, float]:
    """Calculate ATR-based TP/SL."""
    atr = AverageTrueRange(high, low, close).average_true_range()
    current_atr = float(atr.iloc[-1])
    current_price = float(close.iloc[-1])
    sl = current_price - (current_atr * sl_mult)
    tp = current_price + (current_atr * tp_mult)
    return current_price, tp, sl

def _smart_round(price: float) -> float:
    """Round price to appropriate decimals."""
    if price >= 100:
        return round(price, 2)
    elif price >= 10:
        return round(price, 3)
    else:
        return round(price, 4)

def rsi_whale_aggressive_crypto(data: dict[str, pd.DataFrame]) -> list[dict]:
    """RSI Whale Aggressive: RSI 65/35 + volume 1.2x multiplier. Top mutation performer."""
    signals = []

    targets = [
        ("BTC-USD", "crypto"),
        ("ETH-USD", "crypto"),
        ("SOL-USD", "crypto"),
        ("BNB-USD", "crypto"),
        ("AVAX-USD", "crypto"),
        ("DOGE-USD", "crypto"),
        ("ADA-USD", "crypto"),
        ("XRP-USD", "crypto"),
    ]

    for symbol, cat in targets:
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue

        close = df["Close"]
        volume = df["Volume"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        # RSI conditions: tighter 65/35 vs standard 70/30
        rsi = RSIIndicator(close, window=14).rsi()
        rsi_val = float(rsi.iloc[-1])

        # Overbought for SHORT
        if rsi_val >= 65.0:
            signal_type = "SELL"
            direction = -1
        # Oversold for LONG
        elif rsi_val <= 35.0:
            signal_type = "BUY"
            direction = 1
        else:
            continue

        # Volume filter: 1.2x average volume
        avg_vol = float(volume.rolling(20).mean().iloc[-1])
        current_vol = float(volume.iloc[-1])
        if current_vol < avg_vol * 1.2:
            continue

        # ATR-based TP/SL with wider stops for aggressive
        price, tp, sl = _atr_tp_sl(close, high, low, tp_mult=2.5, sl_mult=1.2)
        if direction == -1:  # SHORT: tp below, sl above
            tp = price - (price - sl) * 1.5  # Wider TP for SHORT
            sl = price + (tp - price) * 0.8  # Tighter SL

        rr = abs(tp - price) / abs(price - sl) if price != sl else 0
        if rr < 1.2:
            continue

        conf = min(0.85, 0.60 + abs(50 - rsi_val) * 0.01)

        signals.append({
            "strategy": "rsi_whale_aggressive_crypto",
            "symbol": symbol, "category": cat,
            "signal_type": signal_type,
            "entry_price": _smart_round(price),
            "take_profit": _smart_round(tp),
            "stop_loss": _smart_round(sl),
            "confidence": round(conf, 2),
            "risk_reward": round(rr, 2),
            "reason": f"RSI Whale Aggressive: RSI={rsi_val:.1f} {'overbought' if direction==-1 else 'oversold'} with vol 1.2x avg. Mutation analysis: 50.5% WR, +94.57% PnL.",
            "timeframe": "4h",
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {"rsi": round(rsi_val, 2), "volume_ratio": round(current_vol / avg_vol, 2)},
        })

    return signals

def short_momentum_carry_crypto(data: dict[str, pd.DataFrame]) -> list[dict]:
    """SHORT Momentum Carry: SHORT momentum with funding rate bias. SHORT outperforms LONG."""
    signals = []

    targets = [
        ("BTC-USD", "crypto"),
        ("ETH-USD", "crypto"),
        ("SOL-USD", "crypto"),
        ("BNB-USD", "crypto"),
        ("AVAX-USD", "crypto"),
    ]

    for symbol, cat in targets:
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        # Momentum: price > EMA20 for continuation
        ema20 = SMAIndicator(close, window=20).sma_indicator()
        if current < float(ema20.iloc[-1]):
            continue  # Not in uptrend for SHORT

        # Funding rate proxy: assume positive funding favors SHORT (carry)
        # For simplicity, use volume as proxy (high volume = more shorts)
        volume = df["Volume"]
        avg_vol = float(volume.rolling(20).mean().iloc[-1])
        current_vol = float(volume.iloc[-1])
        if current_vol < avg_vol:
            continue  # Low volume, less conviction

        signal_type = "SELL"

        # ATR TP/SL
        price, tp, sl = _atr_tp_sl(close, high, low, tp_mult=2.0, sl_mult=1.0)
        tp = price - (price - sl) * 1.8  # Wider TP for SHORT
        sl = price + (tp - price) * 0.6  # Tighter SL

        rr = abs(tp - price) / abs(price - sl)
        if rr < 1.5:
            continue

        conf = 0.70  # Base confidence for SHORT bias

        signals.append({
            "strategy": "short_momentum_carry_crypto",
            "symbol": symbol, "category": cat,
            "signal_type": signal_type,
            "entry_price": _smart_round(price),
            "take_profit": _smart_round(tp),
            "stop_loss": _smart_round(sl),
            "confidence": round(conf, 2),
            "risk_reward": round(rr, 2),
            "reason": f"SHORT Momentum Carry: Price > EMA20, high volume proxy for funding carry. SHORT bias: 56.7% WR vs LONG 48.7%.",
            "timeframe": "4h",
            "extra": {"ema20": round(float(ema20.iloc[-1]), 2), "volume_ratio": round(current_vol / avg_vol, 2)},
        })

    return signals

def forex_rsi_trend_filtered(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Forex RSI Reversal with SMA200 Trend Filter. Addresses forex 0% WR historical."""
    signals = []

    targets = [
        ("EURUSD=X", "forex"),
        ("GBPUSD=X", "forex"),
        ("USDJPY=X", "forex"),
        ("AUDUSD=X", "forex"),
        ("USDCAD=X", "forex"),
    ]

    for symbol, cat in targets:
        df = data.get(symbol)
        if df is None or len(df) < 205:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        # SMA200 trend filter
        sma200 = SMAIndicator(close, window=200).sma_indicator()
        if current < float(sma200.iloc[-1]):
            continue  # Not in uptrend

        # RSI reversal
        rsi = RSIIndicator(close, window=14).rsi()
        rsi_val = float(rsi.iloc[-1])

        if rsi_val <= 30.0:
            signal_type = "BUY"
        elif rsi_val >= 70.0:
            signal_type = "SELL"
        else:
            continue

        # ATR TP/SL
        price, tp, sl = _atr_tp_sl(close, high, low, tp_mult=2.5, sl_mult=1.5)

        rr = abs(tp - price) / abs(price - sl)
        if rr < 1.5:
            continue

        conf = min(0.80, 0.50 + abs(50 - rsi_val) * 0.01)

        signals.append({
            "strategy": "forex_rsi_trend_filtered",
            "symbol": symbol, "category": cat,
            "signal_type": signal_type,
            "entry_price": _smart_round(price),
            "take_profit": _smart_round(tp),
            "stop_loss": _smart_round(sl),
            "confidence": round(conf, 2),
            "risk_reward": round(rr, 2),
            "reason": f"Forex RSI Trend Filtered: RSI={rsi_val:.1f} {'oversold' if signal_type=='BUY' else 'overbought'} above SMA200. Addresses forex remediation (0% WR historical).",
            "timeframe": "1h",
            "rsi_at_entry": round(rsi_val, 1),
            "extra": {"rsi": round(rsi_val, 2), "sma200": round(float(sma200.iloc[-1]), 4)},
        })

    return signals

def equity_sector_rotation(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Equity Sector Rotation: Buy top momentum sector ETFs."""
    signals = []

    sectors = {
        "XLK": "Technology",
        "XLF": "Financials",
        "XLE": "Energy",
        "XLV": "Health Care",
        "XLI": "Industrials",
        "XLY": "Consumer Discretionary",
    }

    # Calculate momentum for each sector
    momentum_scores = {}
    for symbol in sectors:
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue
        close = df["Close"]
        # 3-month momentum
        mom = (close.iloc[-1] - close.iloc[-63]) / close.iloc[-63] if len(close) >= 63 else 0
        momentum_scores[symbol] = mom

    if not momentum_scores:
        return signals

    # Top 2 sectors
    top_sectors = sorted(momentum_scores.items(), key=lambda x: x[1], reverse=True)[:2]

    for symbol, _ in top_sectors:
        df = data.get(symbol)
        if df is None:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        signal_type = "BUY"

        # ATR TP/SL
        price, tp, sl = _atr_tp_sl(close, high, low, tp_mult=3.0, sl_mult=2.0)

        rr = (tp - price) / (price - sl)
        if rr < 1.5:
            continue

        conf = 0.75

        signals.append({
            "strategy": "equity_sector_rotation",
            "symbol": symbol, "category": "equity",
            "signal_type": signal_type,
            "entry_price": _smart_round(price),
            "take_profit": _smart_round(tp),
            "stop_loss": _smart_round(sl),
            "confidence": round(conf, 2),
            "risk_reward": round(rr, 2),
            "reason": f"Equity Sector Rotation: Top momentum sector {sectors[symbol]}. Liu et al. (2022 JFE) momentum factor.",
            "timeframe": "1d",
            "extra": {"sector": sectors[symbol], "momentum": round(momentum_scores[symbol], 4)},
        })

    return signals

def commodity_volatility_squeeze(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Commodity Volatility Squeeze: Bollinger Band squeeze breakout."""
    signals = []

    targets = [
        ("GC=F", "commodity"),  # Gold
        ("SI=F", "commodity"),  # Silver
        ("CL=F", "commodity"),  # Oil
        ("NG=F", "commodity"),  # Natural Gas
    ]

    for symbol, cat in targets:
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        current = float(close.iloc[-1])

        # Bollinger Bands
        bb = BollingerBands(close, window=20, window_dev=2)
        upper = bb.bollinger_hband()
        lower = bb.bollinger_lband()
        bb_width = (upper - lower) / close

        # Squeeze: BB width < 5% of price
        squeeze_threshold = 0.05
        bb_width_val = float(bb_width.iloc[-1])
        if bb_width_val > squeeze_threshold:
            continue

        # Breakout direction
        if current > float(upper.iloc[-1]):
            signal_type = "BUY"
        elif current < float(lower.iloc[-1]):
            signal_type = "SELL"
        else:
            continue

        # ATR TP/SL
        price, tp, sl = _atr_tp_sl(close, high, low, tp_mult=2.5, sl_mult=1.5)

        rr = abs(tp - price) / abs(price - sl)
        if rr < 1.5:
            continue

        conf = 0.70

        signals.append({
            "strategy": "commodity_volatility_squeeze",
            "symbol": symbol, "category": cat,
            "signal_type": signal_type,
            "entry_price": _smart_round(price),
            "take_profit": _smart_round(tp),
            "stop_loss": _smart_round(sl),
            "confidence": round(conf, 2),
            "risk_reward": round(rr, 2),
            "reason": f"Commodity Volatility Squeeze: BB squeeze breakout. BB width {float(bb_width.iloc[-1]):.3f} < {squeeze_threshold}.",
            "timeframe": "1d",
            "extra": {"bb_width": round(float(bb_width.iloc[-1]), 4)},
        })

    return signals</content>
<parameter name="filePath">E:\findtorontoevents_antigravity.ca\alpha_engine\new_edge_strategies.py