#!/usr/bin/env python3
"""
Micro Futures Scanner
=====================
Comprehensive futures signal generator for the audit dashboard.
Uses the expanded FUTURES_SYMBOLS from config.py (73 contracts, 30+ micro).

Supports:
- Micro equity indices: MES=F, MNQ=F, MYM=F, M2K=F, NQY=F (nano), YS=F (nano)
- Micro metals: MGC=F, MSI=F, QA=F (micro copper)
- Micro energy: QM=F, QG=F
- Micro treasury: MZT=F, MZN=F, MZF=F, MZB=F
- Micro forex: M6E=F, M6J=F, M6B=F, M6S=F, M6A=F, M6C=F, M6N=F
- Micro agriculture: MZC=F, MZS=F, MZW=F, MKE=F
- Micro livestock: MHE=F, MLE=F, MFC=F

Author: Cursor (Audit/Quant)
Date: 2026-04-09
"""

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUTPUT_FILE = DATA / "micro_futures_picks.json"

# Import futures config
try:
    from alpha_engine.config import FUTURES_SYMBOLS
except ImportError:
    from config import FUTURES_SYMBOLS


# =============================================================================
# Data Fetching (yfinance for futures)
# =============================================================================

def _fetch_futures_data(symbol: str, period: str = "60d", interval: str = "1d") -> list:
    """Fetch futures price data via yfinance."""
    try:
        import yfinance as yf
    except ImportError:
        return []
    
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period, interval=interval)
        if hist is None or hist.empty:
            return []
        # Return list of [open, high, low, close, volume] for compatibility
        return [
            [row['Open'], row['High'], row['Low'], row['Close'], row['Volume']]
            for _, row in hist.iterrows()
        ]
    except Exception:
        return []


def _smart_round(value: float) -> float:
    """Round price appropriately."""
    if value == 0:
        return 0.0
    av = abs(value)
    if av >= 1000:
        return round(value, 2)
    elif av >= 100:
        return round(value, 2)
    elif av >= 1:
        return round(value, 4)
    elif av >= 0.01:
        return round(value, 6)
    else:
        return round(value, 10)


# =============================================================================
# Technical Indicators
# =============================================================================

def _compute_rsi(closes: list, period: int = 14) -> float:
    """Compute RSI."""
    if len(closes) < period + 1:
        return 50.0
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0))
        losses.append(max(-d, 0))
    ag = sum(gains[-period:]) / period
    al = sum(losses[-period:]) / period
    if al == 0:
        return 100.0
    return 100 - (100 / (1 + ag / al))


def _compute_ema(closes: list, period: int) -> float:
    """Compute EMA."""
    if len(closes) < period:
        return sum(closes) / len(closes) if closes else 0
    alpha = 2.0 / (period + 1)
    ema = closes[0]
    for c in closes[1:]:
        ema = alpha * c + (1 - alpha) * ema
    return ema


def _compute_atr(klines: list, period: int = 14) -> float:
    """Compute ATR from klines."""
    if len(klines) < 2:
        return 0.0
    trs = []
    for i in range(1, len(klines)):
        high = float(klines[i][1])
        low = float(klines[i][2])
        prev_close = float(klines[i - 1][3])
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        trs.append(tr)
    return sum(trs[-period:]) / min(len(trs), period) if trs else 0.0


def _compute_bollinger(closes: list, period: int = 20, num_std: float = 2.0) -> tuple:
    """Compute Bollinger Bands."""
    if len(closes) < period:
        mid = sum(closes) / len(closes) if closes else 0
        return mid, mid, mid
    window = closes[-period:]
    mid = sum(window) / period
    variance = sum((c - mid) ** 2 for c in window) / period
    std = variance ** 0.5
    return mid, mid + num_std * std, mid - num_std * std


def _compute_vwap(klines: list) -> float:
    """Compute VWAP."""
    cum_tpv, cum_vol = 0.0, 0.0
    for k in klines:
        h, l, c, v = float(k[1]), float(k[2]), float(k[3]), float(k[4])
        cum_tpv += ((h + l + c) / 3) * v
        cum_vol += v
    return cum_tpv / cum_vol if cum_vol > 0 else 0.0


# =============================================================================
# Position Sizing (Volatility-scaled)
# =============================================================================

def _vol_scaled_size(symbol: str, entry_price: float, equity: float, atr: float) -> float:
    """Volatility-scaled position sizing. Floor 2%, ceiling 8%."""
    if atr > 0 and entry_price > 0:
        risk_amount = equity * 0.01  # 1% risk per trade
        position_value = risk_amount / (atr / entry_price)
    else:
        position_value = equity * 0.05  # Default 5%
    position_value = max(position_value, equity * 0.02)
    position_value = min(position_value, equity * 0.08)
    return round(position_value, 2)


# =============================================================================
# Pick Generation
# =============================================================================

def _make_pick(
    symbol: str,
    direction: str,
    price: float,
    tp_pct: float,
    sl_pct: float,
    confidence: float,
    strategy: str,
    reason: str,
    is_micro: bool = False,
) -> dict:
    """Create a pick dict."""
    if direction == "LONG":
        tp = _smart_round(price * (1 + tp_pct))
        sl = _smart_round(price * (1 - sl_pct))
    else:
        tp = _smart_round(price * (1 - tp_pct))
        sl = _smart_round(price * (1 + sl_pct))

    return {
        "symbol": symbol,
        "direction": direction,
        "entry_price": _smart_round(price),
        "take_profit": tp,
        "stop_loss": sl,
        "confidence": round(confidence, 3),
        "strategy": strategy,
        "rr": round(tp_pct / sl_pct, 2) if sl_pct > 0 else 0,
        "position_value": 0,  # Will be calculated
        "entered_at": datetime.now(timezone.utc).isoformat(),
        "reason": reason,
        "status": "OPEN",
        "is_micro": is_micro,
        "source_system": "micro_futures_scanner",
        "source_subsystem": strategy,
    }


def generate_micro_futures_picks() -> list:
    """Generate futures picks using expanded FUTURES_SYMBOLS from config."""
    picks = []
    
    # Filter to only micro futures for now (to keep picks focused)
    micro_symbols = [
        sym for sym, info in FUTURES_SYMBOLS.items() 
        if info.get("is_micro", False)
    ]
    
    # Also include major standard futures for diversity
    major_standard = ["ES=F", "NQ=F", "YM=F", "RTY=F", "GC=F", "CL=F", "NG=F"]
    
    # Combine: micro first, then major standard
    symbols_to_scan = micro_symbols[:20] + [s for s in major_standard if s not in micro_symbols]
    
    VIRTUAL_CAPITAL = 10000.0
    
    for symbol in symbols_to_scan:
        try:
            klines = _fetch_futures_data(symbol, period="60d", interval="1d")
            if len(klines) < 30:
                continue
            
            closes = [float(k[3]) for k in klines]
            price = closes[-1]
            if price <= 0:
                continue
            
            # Get contract info
            contract_info = FUTURES_SYMBOLS.get(symbol, {})
            is_micro = contract_info.get("is_micro", False)
            
            # Calculate indicators
            rsi = _compute_rsi(closes, 14)
            ema9 = _compute_ema(closes, 9)
            ema21 = _compute_ema(closes, 21)
            atr = _compute_atr(klines, 14)
            mid, upper, lower = _compute_bollinger(closes, 20, 2.0)
            vwap = _compute_vwap(klines[-20:])
            
            # Adjust TP/SL based on contract type
            # Micro contracts need tighter TP/SL due to smaller moves
            if is_micro:
                tp_pct = 0.020  # 2% for micro
                sl_pct = 0.012  # 1.2% for micro
            else:
                tp_pct = 0.025  # 2.5% for standard
                sl_pct = 0.015  # 1.5% for standard
            
            # Strategy 1: EMA Momentum (trend following)
            long_signals = 0
            short_signals = 0
            
            # EMA crossover
            if ema9 > ema21:
                long_signals += 1
            else:
                short_signals += 1
            
            # RSI conditions
            if rsi < 40:
                long_signals += 1
            elif rsi > 60:
                short_signals += 1
            
            # Price vs VWAP
            if price < vwap * 0.995:
                long_signals += 1
            elif price > vwap * 1.005:
                short_signals += 1
            
            # Bollinger breakouts
            if price > upper:
                long_signals += 1
            elif price < lower:
                short_signals += 1
            
            # Generate LONG signal
            if long_signals >= 3:
                confidence = min(0.85, 0.55 + long_signals * 0.08)
                position_value = _vol_scaled_size(symbol, price, VIRTUAL_CAPITAL, atr)
                reason = (
                    f"Futures momentum LONG: {symbol} EMA9>{ema21:.2f}, "
                    f"RSI={rsi:.0f}, price{'>' if price > vwap else '<'}VWAP, "
                    f"{long_signals}/4 signals, is_micro={is_micro}"
                )
                pick = _make_pick(
                    symbol, "LONG", price, tp_pct, sl_pct, confidence,
                    "micro_futures_ema_momentum", reason, is_micro
                )
                pick["position_value"] = position_value
                picks.append(pick)
            
            # Generate SHORT signal
            elif short_signals >= 3:
                confidence = min(0.85, 0.55 + short_signals * 0.08)
                position_value = _vol_scaled_size(symbol, price, VIRTUAL_CAPITAL, atr)
                reason = (
                    f"Futures momentum SHORT: {symbol} EMA9<{ema21:.2f}, "
                    f"RSI={rsi:.0f}, price{'<' if price < vwap else '>'}VWAP, "
                    f"{short_signals}/4 signals, is_micro={is_micro}"
                )
                pick = _make_pick(
                    symbol, "SHORT", price, tp_pct, sl_pct, confidence,
                    "micro_futures_ema_momentum", reason, is_micro
                )
                pick["position_value"] = position_value
                picks.append(pick)
                
        except Exception as e:
            continue
    
    # Sort by confidence descending
    picks.sort(key=lambda p: p["confidence"], reverse=True)
    return picks[:15]  # Limit to top 15 picks


def save_picks(picks: list, filepath: Path = None):
    """Save picks to JSON file."""
    if filepath is None:
        filepath = OUTPUT_FILE
    
    DATA.mkdir(parents=True, exist_ok=True)
    
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "picks": picks,
        "summary": {
            "total_picks": len(picks),
            "micro_picks": sum(1 for p in picks if p.get("is_micro", False)),
            "standard_picks": sum(1 for p in picks if not p.get("is_micro", True)),
            "long_picks": sum(1 for p in picks if p.get("direction") == "LONG"),
            "short_picks": sum(1 for p in picks if p.get("direction") == "SHORT"),
            "avg_confidence": round(sum(p.get("confidence", 0) for p in picks) / len(picks), 3) if picks else 0,
        },
    }
    
    filepath.write_text(json.dumps(output, indent=2, default=str), encoding="utf-8")
    print(f"  [micro_futures_scanner] Saved {len(picks)} picks to {filepath}")
    return output


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    print("=" * 60)
    print("Micro Futures Scanner")
    print("=" * 60)

    picks = generate_micro_futures_picks()

    if picks:
        print(f"\nGenerated {len(picks)} futures picks:")
        for p in picks[:10]:
            micro_tag = " [MICRO]" if p.get("is_micro") else ""
            print(f"  {p['symbol']} {p['direction']} @{p['entry_price']:.2f} "
                  f"conf={p['confidence']:.2f}{micro_tag}")
        output = save_picks(picks)
        print(f"\nSummary: {output['summary']}")
        print(f"MICRO_FUTURES scan: wrote {len(picks)} picks")
    else:
        print("MICRO_FUTURES scan: 0 picks produced (gate reject or no data)")