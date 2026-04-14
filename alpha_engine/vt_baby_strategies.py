#!/usr/bin/env python3
"""
VT baby strategy adapters (baby_strategies/vt_*.py) for scanner.run_strategies.

Each function matches the standard signature: (data, context=None) -> list[dict].
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

_repo = Path(__file__).resolve().parent.parent
if str(_repo) not in sys.path:
    sys.path.insert(0, str(_repo))

from antigravity_strategies import _signal_to_dict


def _lower_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize yfinance columns to lowercase open/high/low/close/volume."""
    if df is None or df.empty:
        return df
    rename = {
        c: str(c).lower()
        for c in df.columns
        if str(c).lower() in ("open", "high", "low", "close", "volume", "adj close")
    }
    out = df.rename(columns=rename) if rename else df
    return out


def _yf_forex_pair_key(plain6: str) -> str:
    """EURUSD -> EURUSD=X for yfinance keys in scanner data."""
    p = (plain6 or "").upper().replace("/", "")
    if len(p) == 6 and p.isalpha():
        return f"{p}=X"
    return p


def _last_close(data: dict, symbol_keys: list[str]) -> Optional[float]:
    for k in symbol_keys:
        if k not in data:
            continue
        df = data[k]
        if not isinstance(df, pd.DataFrame) or df.empty:
            continue
        if "Close" in df.columns:
            v = float(df["Close"].iloc[-1])
            if v > 0:
                return v
        if "close" in df.columns:
            v = float(df["close"].iloc[-1])
            if v > 0:
                return v
    return None


def vt_adx_rsi2_etf(data: dict, context: dict | None = None) -> list[dict]:
    try:
        from baby_strategies.vt_adx_rsi2_etf import SYMBOLS, VTADXRsi2ETFStrategy
    except ImportError:
        return []

    strat = VTADXRsi2ETFStrategy()
    out: list[dict] = []
    for sym in SYMBOLS:
        raw = data.get(sym)
        if raw is None or len(raw) < 80:
            continue
        df = _lower_ohlcv(raw)
        try:
            for sig in strat.generate_signals(df, symbol=sym):
                d = _signal_to_dict(sig, "vt_adx_rsi2_etf", "equity")
                if d:
                    out.append(d)
        except Exception:
            continue
    return out


def vt_adx_rsi2_equity(data: dict, context: dict | None = None) -> list[dict]:
    try:
        from baby_strategies.vt_adx_rsi2_equity import SYMBOLS, VTADXRsi2EquityStrategy
    except ImportError:
        return []

    strat = VTADXRsi2EquityStrategy()
    out: list[dict] = []
    for sym in SYMBOLS:
        raw = data.get(sym)
        if raw is None or len(raw) < 80:
            continue
        df = _lower_ohlcv(raw)
        try:
            for sig in strat.generate_signals(df, symbol=sym):
                d = _signal_to_dict(sig, "vt_adx_rsi2_equity", "equity")
                if d:
                    out.append(d)
        except Exception:
            continue
    return out


def vt_thematic_etf_momentum(data: dict, context: dict | None = None) -> list[dict]:
    try:
        from baby_strategies.vt_thematic_etf_momentum import UNIVERSE, VTThematicETFMomentumStrategy
    except ImportError:
        return []

    md: Dict[str, pd.DataFrame] = {}
    for sym in UNIVERSE:
        if sym not in data:
            continue
        md[sym] = _lower_ohlcv(data[sym])
    if len(md) < 3:
        return []

    strat = VTThematicETFMomentumStrategy()
    try:
        sigs = strat.generate_signals(md)
    except Exception:
        return []

    out: list[dict] = []
    for sig in sigs:
        d = _signal_to_dict(sig, "vt_thematic_etf_momentum", "etf")
        if d:
            d["source"] = "vt_baby"
            out.append(d)
    return out


def vt_restatement_short(data: dict, context: dict | None = None) -> list[dict]:
    try:
        from baby_strategies.vt_restatement_short import VTRestatementShortStrategy
    except ImportError:
        return []

    strat = VTRestatementShortStrategy()
    out: list[dict] = []
    for sym, raw in data.items():
        if not isinstance(raw, pd.DataFrame) or len(raw) < 30:
            continue
        s = str(sym).upper()
        if "=X" in s or "=F" in s or "-USD" in s or "USDT" in s:
            continue
        df = _lower_ohlcv(raw)
        try:
            for sig in strat.generate_signals(df, symbol=sym):
                d = _signal_to_dict(sig, "vt_restatement_short", "equity")
                if d:
                    d["source"] = "vt_baby"
                    out.append(d)
        except Exception:
            continue
    return out


def vt_stat_arb_gdx_slv(data: dict, context: dict | None = None) -> list[dict]:
    try:
        from baby_strategies.vt_stat_arb_gdx_slv import VTStatArbGDXSLVStrategy
    except ImportError:
        return []

    gdx = data.get("GDX")
    slv = data.get("SLV")
    if gdx is None or slv is None:
        return []
    if len(gdx) < 320 or len(slv) < 320:
        return []

    strat = VTStatArbGDXSLVStrategy()
    try:
        sigs = strat.generate_signals(_lower_ohlcv(gdx), _lower_ohlcv(slv))
    except Exception:
        return []

    out: list[dict] = []
    for sig in sigs:
        d = _signal_to_dict(sig, "vt_stat_arb_gdx_slv", "etf")
        if d:
            d["source"] = "vt_baby"
            out.append(d)
    return out


def vt_myfxbook_sentiment_forex(data: dict, context: dict | None = None) -> list[dict]:
    try:
        from baby_strategies.vt_myfxbook_sentiment_forex import VTMyfxbookSentimentForexStrategy
    except ImportError:
        return []

    strat = VTMyfxbookSentimentForexStrategy()
    try:
        sigs = strat.generate_signals(data)
    except Exception:
        return []

    out: list[dict] = []
    for sig in sigs:
        plain = getattr(sig, "symbol", "") or ""
        yk = _yf_forex_pair_key(plain)
        fb = _last_close(data, [yk, plain])
        d = _signal_to_dict(
            sig,
            "vt_myfxbook_sentiment_forex",
            "forex",
            fallback_price=fb,
        )
        if d:
            d["symbol"] = yk
            d["source"] = "vt_baby"
            meta = getattr(sig, "metadata", None)
            if meta and isinstance(meta, dict):
                d.setdefault("extra", {}).update(meta)
            out.append(d)
    return out


def vt_edgar_insider_cluster(data: dict, context: dict | None = None) -> list[dict]:
    """EDGAR Form-4 insider cluster buying (v3: director-only cohort).

    Event-driven — depends on a cluster cache JSON produced by the research
    harness, NOT on OHLCV data alone.  The strategy loads events from disk
    at init time, then matches against the current bar date.
    """
    try:
        from baby_strategies.vt_edgar_insider_cluster import VTEdgarInsiderClusterStrategy
    except ImportError:
        return []

    # Director-only mode (v3 default) — only clusters with >=1 director fire.
    strat = VTEdgarInsiderClusterStrategy(params={"director_only": True})
    out: list[dict] = []
    for sym, raw in data.items():
        if not isinstance(raw, pd.DataFrame) or len(raw) < 20:
            continue
        s = str(sym).upper()
        # Skip forex/futures/crypto keys
        if "=X" in s or "=F" in s or "-USD" in s or "USDT" in s:
            continue
        df = _lower_ohlcv(raw)
        try:
            for sig in strat.generate_signals(df, symbol=sym):
                d = _signal_to_dict(sig, "vt_edgar_insider_cluster", "equity")
                if d:
                    d["source"] = "vt_baby"
                    out.append(d)
        except Exception:
            continue
    return out


def vt_csv_edge_luxalgo_alts(data: dict, context: dict | None = None) -> list[dict]:
    """LuxAlgo probabilistic breakout filter on WIF/JUP/AVAX/SOL alt perps.

    Wraps baby_strategies/vt_csv_edge_luxalgo_alts.py which uses the
    LuxAlgo filter pipeline (BreakoutForecaster + StreakAnalyzer +
    VolatilityWaterfall) to filter low-quality breakout signals.
    +27pp WR improvement vs unfiltered on this universe.

    Symbol mapping: scanner data dict uses yfinance keys ("WIF-USD" etc)
    but the strategy outputs Binance-style keys ("WIFUSDT" etc).
    We look up both formats and emit signals with Binance keys (matching
    the production_scanner convention for crypto).
    """
    try:
        from baby_strategies.vt_csv_edge_luxalgo_alts import SYMBOLS, VTCsvEdgeLuxalgoAltsStrategy
    except ImportError:
        return []

    # Binance-style -> yfinance-style lookup map
    _binance_to_yf = {}
    for bsym in SYMBOLS:
        base = bsym.replace("USDT", "")
        _binance_to_yf[bsym] = f"{base}-USD"  # WIFUSDT -> WIF-USD

    strat = VTCsvEdgeLuxalgoAltsStrategy()
    out: list[dict] = []
    for bsym, yfkey in _binance_to_yf.items():
        raw = data.get(yfkey)
        if raw is None:
            raw = data.get(bsym)
        if raw is None or not isinstance(raw, pd.DataFrame) or len(raw) < 120:
            continue
        df = _lower_ohlcv(raw)
        try:
            for sig in strat.generate_signals(df, symbol=bsym):
                d = _signal_to_dict(sig, "vt_csv_edge_luxalgo_alts", "crypto")
                if d:
                    d["symbol"] = bsym  # Use Binance key (production convention)
                    d["source"] = "vt_baby"
                    d["extra"]["edge"] = "+27pp WR vs unfiltered"
                    d["extra"]["universe"] = ",".join(SYMBOLS)
                    out.append(d)
        except Exception:
            continue
    return out


def vt_sc13d_activist(data: dict, context: dict | None = None) -> list[dict]:
    """SEC Schedule 13D activist stake disclosures (v2: marquee whitelist).

    Event-driven — depends on a classified.json cache produced by the
    research harness.  Only fires for marquee activist filers (Elliott,
    Starboard, Icahn, etc.) when use_marquee_whitelist=True (default).
    """
    try:
        from baby_strategies.vt_sc13d_activist import VTSc13dActivistStrategy
    except ImportError:
        return []

    # Marquee-whitelist mode (v2 default) — only known activists fire.
    strat = VTSc13dActivistStrategy(params={"use_marquee_whitelist": True})
    out: list[dict] = []
    for sym, raw in data.items():
        if not isinstance(raw, pd.DataFrame) or len(raw) < 20:
            continue
        s = str(sym).upper()
        # Skip forex/futures/crypto keys
        if "=X" in s or "=F" in s or "-USD" in s or "USDT" in s:
            continue
        df = _lower_ohlcv(raw)
        try:
            for sig in strat.generate_signals(df, symbol=sym):
                d = _signal_to_dict(sig, "vt_sc13d_activist", "equity")
                if d:
                    d["source"] = "vt_baby"
                    out.append(d)
        except Exception:
            continue
    return out


VT_BABY_STRATEGIES: Dict[str, Any] = {
    "vt_adx_rsi2_etf": vt_adx_rsi2_etf,
    "vt_adx_rsi2_equity": vt_adx_rsi2_equity,
    "vt_thematic_etf_momentum": vt_thematic_etf_momentum,
    "vt_restatement_short": vt_restatement_short,
    "vt_stat_arb_gdx_slv": vt_stat_arb_gdx_slv,
    "vt_myfxbook_sentiment_forex": vt_myfxbook_sentiment_forex,
    "vt_edgar_insider_cluster": vt_edgar_insider_cluster,
    "vt_sc13d_activist": vt_sc13d_activist,
    "vt_csv_edge_luxalgo_alts": vt_csv_edge_luxalgo_alts,
}
