"""
VTEdgarInsiderClusterStrategy - Baby Strat
==========================================

Created by: Vibe-Trading EDGAR fundamental research pipeline
Date: 2026-04-13
Author: claude-vt-edgar

Signal source: SEC EDGAR Form 4 insider open-market purchases.

Event logic:
  - A "cluster buy" = 2+ DISTINCT insiders (C-suite / President / 10%-owner)
    each filing a Form 4 open-market PURCHASE (transaction code P, A=acquired)
    for the same issuer within a rolling 30-day window.
  - Each qualifying purchase must be >= $50k USD to filter token tax-loss buys.
  - 10b5-1 pre-scheduled plans are excluded (footnote detection).
  - Detection date = the day the SECOND qualifying insider files.

Entry: next US trading bar at/after detection_date (close of the detection day
       if intraday, or open of next session).
Exit:  ATR-based TP/SL on the daily chart (defer to baby-tier pipeline).

Asset class: US equities (S&P 500 universe)
Data dependency:
  - A cluster cache JSON file produced by `tools/research_edgar_insider_cluster.py`
    (list of {symbol, cluster_date, distinct_insiders, total_usd, insiders}).
  - OR a runtime-supplied list via params["cluster_events"].
  - OHLCV DataFrame with daily bars for TP/SL calc (same contract as other vt_* babies).

Backtest validation: see docs/VT_EDGAR_STRATEGY_RESEARCH.md for the most recent run.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


DEFAULT_CACHE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "tools",
    "research_edgar_insider_cluster_results.json",
)


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class VTEdgarInsiderClusterStrategy:
    """Event-driven baby strategy: SEC Form 4 insider cluster buying.

    Two ways to supply events:
      1. params["cluster_events"]: List[Dict] directly (runtime injection).
      2. params["cache_path"]: path to a JSON file produced by the research harness.
    """

    def __init__(self, params: Optional[Dict[str, Any]] = None):
        self.params = params or {}

        # Detection parameters (must match research harness)
        self.cluster_window_days = int(self.params.get("cluster_window_days", 30))
        self.min_distinct_insiders = int(self.params.get("min_distinct_insiders", 2))
        self.min_purchase_usd = float(self.params.get("min_purchase_usd", 50_000))

        # Signal-freshness window: fire on the detection bar and up to N bars after.
        self.signal_fresh_days = int(self.params.get("signal_fresh_days", 2))

        # ATR-based TP/SL (hold target ~30d → wider brackets than scalper)
        self.atr_period = int(self.params.get("atr_period", 14))
        self.tp_atr_mult = float(self.params.get("tp_atr_mult", 5.0))
        self.sl_atr_mult = float(self.params.get("sl_atr_mult", 2.5))

        # Load events
        raw_events = self.params.get("cluster_events")
        if raw_events is None:
            cache_path = self.params.get("cache_path", DEFAULT_CACHE_PATH)
            raw_events = self._load_cache(cache_path)
        self._events_by_symbol: Dict[str, List[Dict[str, Any]]] = {}
        for ev in (raw_events or []):
            sym = ev.get("symbol")
            if not sym:
                continue
            self._events_by_symbol.setdefault(sym.upper(), []).append(ev)

        # Validation stats from the most recent research run (for reason string).
        self.val_n = int(self.params.get("val_n", 0))
        self.val_wr = float(self.params.get("val_wr", 0.0))
        self.val_avg_ret = float(self.params.get("val_avg_ret", 0.0))

    @staticmethod
    def _load_cache(path: str) -> List[Dict[str, Any]]:
        try:
            with open(path, "r") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []
        return data.get("results") or data.get("clusters") or []

    def _calc_atr(self, data: pd.DataFrame) -> float:
        high = data["high"].astype(float)
        low = data["low"].astype(float)
        close = data["close"].astype(float)
        tr = pd.concat(
            [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
            axis=1,
        ).max(axis=1)
        atr = tr.rolling(self.atr_period, min_periods=1).mean()
        return float(atr.iloc[-1])

    def _current_bar_date(self, data: pd.DataFrame) -> Optional[datetime]:
        """Best-effort extraction of the latest bar's calendar date."""
        idx = data.index
        if isinstance(idx, pd.DatetimeIndex) and len(idx) > 0:
            return idx[-1].to_pydatetime()
        # fall back to a 'date' or 'timestamp' column
        for col in ("date", "timestamp", "time"):
            if col in data.columns and len(data) > 0:
                v = data[col].iloc[-1]
                try:
                    return pd.to_datetime(v).to_pydatetime()
                except Exception:
                    continue
        return None

    def generate_signals(self, data: pd.DataFrame, symbol: str) -> List[Signal]:
        if data is None or len(data) < max(self.atr_period + 5, 20):
            return []
        sym_key = (symbol or "").upper()
        events = self._events_by_symbol.get(sym_key, [])
        if not events:
            return []

        bar_dt = self._current_bar_date(data)
        if bar_dt is None:
            return []
        bar_date = bar_dt.date()

        # Find any cluster event whose detection date is within [bar - fresh, bar]
        fresh_lo = bar_date - timedelta(days=self.signal_fresh_days)
        matches: List[Dict[str, Any]] = []
        for ev in events:
            ed_str = ev.get("cluster_date") or ev.get("date")
            if not ed_str:
                continue
            try:
                ed = datetime.strptime(str(ed_str)[:10], "%Y-%m-%d").date()
            except ValueError:
                continue
            if fresh_lo <= ed <= bar_date:
                # Re-verify thresholds in case cache was looser than current params
                if int(ev.get("distinct_insiders", 0)) < self.min_distinct_insiders:
                    continue
                if float(ev.get("total_usd", 0)) < self.min_purchase_usd:
                    continue
                matches.append(ev)

        if not matches:
            return []

        # Strongest cluster wins (most distinct insiders, then $ value)
        matches.sort(key=lambda e: (int(e.get("distinct_insiders", 0)),
                                    float(e.get("total_usd", 0))), reverse=True)
        best = matches[0]

        close_price = float(data["close"].iloc[-1])
        atr = self._calc_atr(data)
        if atr <= 0:
            return []

        # Long-only event (insider buying is bullish; shorts on insider selling are
        # notoriously noisy because of tax planning & 10b5-1 plans and are excluded).
        tp = close_price + atr * self.tp_atr_mult
        sl = close_price - atr * self.sl_atr_mult

        n_insiders = int(best.get("distinct_insiders", 2))
        total_usd = float(best.get("total_usd", 0))
        # Confidence: base 0.55, +0.05 per extra insider above 2, +0.05 per $500k bucket, cap 0.80
        conf = 0.55 + 0.05 * max(0, n_insiders - 2) + 0.05 * min(5, total_usd / 500_000)
        conf = float(np.clip(conf, 0.55, 0.80))

        val_blurb = ""
        if self.val_n > 0:
            val_blurb = (f" Validated: n={self.val_n}, WR={self.val_wr*100:.1f}%, "
                         f"avg fwd30d={self.val_avg_ret*100:+.2f}%.")

        reason = (
            f"EDGAR Form-4 insider cluster buy detected {best.get('cluster_date','?')}: "
            f"{n_insiders} distinct C-suite/10pct insiders purchased "
            f"${total_usd:,.0f} open-market within {self.cluster_window_days}d "
            f"(no 10b5-1). ATR={atr:.2f}, TP={self.tp_atr_mult}xATR, "
            f"SL={self.sl_atr_mult}xATR.{val_blurb}"
        )

        return [Signal(
            symbol=symbol,
            direction="BUY",
            confidence=round(conf, 3),
            entry_price=round(close_price, 4),
            take_profit=round(tp, 4),
            stop_loss=round(sl, 4),
            reason=reason,
        )]
