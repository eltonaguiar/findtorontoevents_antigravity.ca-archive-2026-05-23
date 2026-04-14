#!/usr/bin/env python3
"""
ANTIGRAVITY STRATEGIES -- Scanner Adapters
==========================================
Wraps Google Antigravity (Gemini) baby_strategies into the alpha_engine
scanner calling convention: fn(data, context) -> list[dict].

Strategies from baby_strategies/:
  - vwap_rsi_institutional (65-72% WR)
  - liquidation_cascade_contrarian (58-65% WR)
  - regime_sentinel_composite (meta-filter, +10-15% WR boost)
  - rsi_pairs_arbitrage (70-78% WR)
"""

from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path

# Ensure baby_strategies is importable
_repo = Path(__file__).resolve().parent.parent
if str(_repo) not in sys.path:
    sys.path.insert(0, str(_repo))

import pandas as pd

# ---------------------------------------------------------------------------
# Symbols to scan per strategy
# ---------------------------------------------------------------------------
CRYPTO_SYMBOLS = [
    "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
    "DOGE-USD", "ADA-USD", "AVAX-USD", "TRX-USD", "DOT-USD",
    "LINK-USD", "LTC-USD", "BCH-USD", "SHIB-USD", "SUI-USD",
    "INJ-USD", "NEAR-USD", "HBAR-USD", "ARB11841-USD", "OP-USD",
    "FET-USD", "TIA-USD", "SEI-USD", "AAVE-USD", "ETC-USD",
]

# Pairs for RSI pairs arbitrage (correlated pairs)
PAIRS = [
    ("BTC-USD", "ETH-USD"),
    ("BTC-USD", "SOL-USD"),
    ("ETH-USD", "SOL-USD"),
    ("LINK-USD", "AVAX-USD"),
    ("ADA-USD", "DOT-USD"),
]


def _signal_to_dict(sig, strategy_name: str, category: str = "crypto") -> dict:
    """Convert baby_strategy Signal dataclass OR plain dict to scanner dict format.

    2026-04-14: Some baby_strategies (keltner_channel_reversion,
    williams_percent_r_extreme — see issue #197) return plain dicts with
    different field names than the canonical Signal dataclass:
        dict shape:      {symbol, side,      entry_price, take_profit, stop_loss, strength,    reason, strategy}
        dataclass shape: Signal(symbol, direction, entry_price, take_profit, stop_loss, confidence, reason, ...)

    Normalize both to a common namespace before the rest of the conversion.
    Existing dataclass-based strategies (vwap_rsi, liquidation_cascade, etc.)
    are unaffected — the isinstance check is False for them.
    """
    if isinstance(sig, dict):
        from types import SimpleNamespace

        sig = SimpleNamespace(
            direction=sig.get("direction") or sig.get("side") or "",
            entry_price=sig.get("entry_price", 0),
            take_profit=sig.get("take_profit", 0),
            stop_loss=sig.get("stop_loss", 0),
            confidence=sig.get("confidence") if sig.get("confidence") is not None else sig.get("strength", 0.5),
            symbol=sig.get("symbol", ""),
            reason=sig.get("reason", ""),
        )

    direction = str(sig.direction).upper()
    if direction in ("BUY", "LONG"):
        signal_type = "BUY"
    elif direction in ("SELL", "SHORT"):
        signal_type = "SELL"
    else:
        return {}

    entry = float(sig.entry_price)
    tp = float(sig.take_profit)
    sl = float(sig.stop_loss)
    rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0

    return {
        "symbol": sig.symbol,
        "signal": signal_type,
        "strategy": strategy_name,
        "confidence": float(sig.confidence),
        "entry_price": entry,
        "take_profit": tp,
        "stop_loss": sl,
        "risk_reward": round(rr, 2),
        "category": category,
        "timeframe": "1h",
        "source": "antigravity",
        "extra": {"reason": sig.reason},
    }


# ---------------------------------------------------------------------------
# 1. VWAP-RSI Institutional
# ---------------------------------------------------------------------------
def ag_vwap_rsi_institutional(data: dict, context: dict = None) -> list[dict]:
    """Antigravity: VWAP + Triple RSI(14/21/50) institutional confluence."""
    try:
        from baby_strategies.vwap_rsi_institutional import VWAPRSIInstitutionalStrategy
    except ImportError:
        return []

    strategy = VWAPRSIInstitutionalStrategy()
    results = []

    for sym, df in data.items():
        if not isinstance(df, pd.DataFrame) or len(df) < 60:
            continue
        # Only process crypto symbols
        sym_upper = sym.upper()
        if not any(c in sym_upper for c in ["BTC", "ETH", "SOL", "BNB", "XRP",
                                              "ADA", "AVAX", "LINK", "DOT", "DOGE"]):
            continue

        try:
            signals = strategy.generate_signals(df, symbol=sym)
            for sig in signals:
                d = _signal_to_dict(sig, "ag_vwap_rsi_institutional", "crypto")
                if d:
                    d["symbol"] = sym  # preserve original symbol format
                    results.append(d)
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# 2. Liquidation Cascade Contrarian
# ---------------------------------------------------------------------------
def ag_liquidation_cascade_contrarian(data: dict, context: dict = None) -> list[dict]:
    """Antigravity: Post-cascade wick recovery bounce."""
    try:
        from baby_strategies.liquidation_cascade_contrarian import LiquidationCascadeContrarianStrategy
    except ImportError:
        return []

    strategy = LiquidationCascadeContrarianStrategy()
    results = []

    for sym, df in data.items():
        if not isinstance(df, pd.DataFrame) or len(df) < 60:
            continue
        sym_upper = sym.upper()
        if not any(c in sym_upper for c in ["BTC", "ETH", "SOL", "BNB", "XRP",
                                              "ADA", "AVAX", "LINK", "DOT", "DOGE"]):
            continue

        try:
            signals = strategy.generate_signals(df, symbol=sym)
            for sig in signals:
                d = _signal_to_dict(sig, "ag_liquidation_cascade_contrarian", "crypto")
                if d:
                    d["symbol"] = sym
                    results.append(d)
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# 3. Regime Sentinel Composite (meta-filter)
# ---------------------------------------------------------------------------
def ag_regime_sentinel_composite(data: dict, context: dict = None) -> list[dict]:
    """Antigravity: 4-state regime classifier + directional signal."""
    try:
        from baby_strategies.regime_sentinel_composite import RegimeSentinelCompositeStrategy
    except ImportError:
        return []

    strategy = RegimeSentinelCompositeStrategy()
    results = []

    for sym, df in data.items():
        if not isinstance(df, pd.DataFrame) or len(df) < 100:
            continue
        sym_upper = sym.upper()
        if not any(c in sym_upper for c in ["BTC", "ETH", "SOL", "BNB", "XRP",
                                              "ADA", "AVAX", "LINK", "DOT", "DOGE"]):
            continue

        try:
            signals = strategy.generate_signals(df, symbol=sym)
            for sig in signals:
                d = _signal_to_dict(sig, "ag_regime_sentinel_composite", "crypto")
                if d:
                    d["symbol"] = sym
                    results.append(d)
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# 4. RSI Pairs Arbitrage
# ---------------------------------------------------------------------------
def ag_rsi_pairs_arbitrage(data: dict, context: dict = None) -> list[dict]:
    """Antigravity: Market-neutral RSI spread reversion on correlated pairs."""
    try:
        from baby_strategies.rsi_pairs_arbitrage import RSIPairsArbitrageStrategy
    except ImportError:
        return []

    strategy = RSIPairsArbitrageStrategy()
    results = []

    for sym_a, sym_b in PAIRS:
        df_a = data.get(sym_a)
        df_b = data.get(sym_b)
        if df_a is None or df_b is None:
            continue
        if not isinstance(df_a, pd.DataFrame) or len(df_a) < 60:
            continue

        try:
            # RSI pairs strategy may use the primary symbol's data
            # and look for the pair internally
            signals = strategy.generate_signals(df_a, symbol=sym_a)
            for sig in signals:
                d = _signal_to_dict(sig, "ag_rsi_pairs_arbitrage", "crypto")
                if d:
                    d["symbol"] = sym_a
                    d["extra"]["pair"] = sym_b
                    results.append(d)
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# 5. Moving Average Slope Momentum (Fibonacci EMA slopes 5/13/34)
# ---------------------------------------------------------------------------
def ag_moving_average_slope_momentum(data: dict, context: dict = None) -> list[dict]:
    """Antigravity: Triple EMA slope with Fibonacci periods (5, 13, 34).

    Promoted 2026-04-14 from baby_strategies (PR #194 meta status update).
    Entry: all slopes same direction + hierarchy + acceleration.
    Direction: LONG and SHORT.
    """
    try:
        from baby_strategies.moving_average_slope_momentum import (
            MovingAverageSlopeMomentumStrategy,
        )
    except ImportError:
        return []

    strategy = MovingAverageSlopeMomentumStrategy()
    results = []

    for sym, df in data.items():
        if not isinstance(df, pd.DataFrame) or len(df) < 60:
            continue
        sym_upper = sym.upper()
        if not any(
            c in sym_upper
            for c in ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "AVAX", "LINK", "DOT", "DOGE"]
        ):
            continue

        try:
            signals = strategy.generate_signals(df, symbol=sym)
            for sig in signals:
                d = _signal_to_dict(sig, "ag_moving_average_slope_momentum", "crypto")
                if d:
                    d["symbol"] = sym
                    results.append(d)
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# 6. Multi-Timeframe EMA Cloud (4-layer cloud + HTF alignment)
# ---------------------------------------------------------------------------
def ag_multi_timeframe_ema_cloud(data: dict, context: dict = None) -> list[dict]:
    """Antigravity: 4-layer EMA cloud with MTF trend alignment.

    Promoted 2026-04-14 from baby_strategies (PR #194 meta status update).
    Entry: price above all EMAs + cloud expanding + HTF trend aligned.
    Direction: LONG and SHORT.
    """
    try:
        from baby_strategies.multi_timeframe_ema_cloud import (
            MultiTimeframeEMACloudStrategy,
        )
    except ImportError:
        return []

    strategy = MultiTimeframeEMACloudStrategy()
    results = []

    for sym, df in data.items():
        if not isinstance(df, pd.DataFrame) or len(df) < 60:
            continue
        sym_upper = sym.upper()
        if not any(
            c in sym_upper
            for c in ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "AVAX", "LINK", "DOT", "DOGE"]
        ):
            continue

        try:
            signals = strategy.generate_signals(df, symbol=sym)
            for sig in signals:
                d = _signal_to_dict(sig, "ag_multi_timeframe_ema_cloud", "crypto")
                if d:
                    d["symbol"] = sym
                    results.append(d)
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# 7. Vol-Scaled Keltner (Keltner breakout + volume percentile + trend filter)
# ---------------------------------------------------------------------------
def ag_vol_scaled_keltner(data: dict, context: dict = None) -> list[dict]:
    """Antigravity: Keltner upper-band break with volume percentile + EMA trend filter.

    Promoted 2026-04-14 from baby_strategies (PR #194 meta status update).
    Entry: price breaks upper Keltner + EMA50>EMA200 + volume > 70th percentile.
    Needs 210+ bars (EMA200 warmup); min-bar check matches strategy body.
    Direction: LONG only.
    """
    try:
        from baby_strategies.vol_scaled_keltner import VolScaledKeltnerStrategy
    except ImportError:
        return []

    strategy = VolScaledKeltnerStrategy()
    results = []

    for sym, df in data.items():
        if not isinstance(df, pd.DataFrame) or len(df) < 210:
            continue
        sym_upper = sym.upper()
        if not any(
            c in sym_upper
            for c in ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "AVAX", "LINK", "DOT", "DOGE"]
        ):
            continue

        try:
            signals = strategy.generate_signals(df, symbol=sym)
            for sig in signals:
                d = _signal_to_dict(sig, "ag_vol_scaled_keltner", "crypto")
                if d:
                    d["symbol"] = sym
                    results.append(d)
        except Exception:
            continue

    return results


# ---------------------------------------------------------------------------
# Export dict for scanner registration
# ---------------------------------------------------------------------------
ANTIGRAVITY_STRATEGIES = {
    "ag_vwap_rsi_institutional": ag_vwap_rsi_institutional,
    "ag_liquidation_cascade_contrarian": ag_liquidation_cascade_contrarian,
    "ag_regime_sentinel_composite": ag_regime_sentinel_composite,
    "ag_rsi_pairs_arbitrage": ag_rsi_pairs_arbitrage,
    # 2026-04-14 promotion (PR #194 meta status → this PR wires the adapters):
    "ag_moving_average_slope_momentum": ag_moving_average_slope_momentum,
    "ag_multi_timeframe_ema_cloud": ag_multi_timeframe_ema_cloud,
    "ag_vol_scaled_keltner": ag_vol_scaled_keltner,
    # regime_sentinel_composite already wired above (line ~226), no duplicate.
}
