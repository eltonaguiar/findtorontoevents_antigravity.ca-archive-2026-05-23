"""
AUDIT_DASHBOARD -- HF Quant Scorer (Hedge-Fund-Grade Unified Scoring Engine)
============================================================================
Synthesizes concepts from:
  - AutoHedge     : multi-agent structured pipeline
  - Eiten         : Random Matrix Theory covariance filtering, Eigen portfolios,
                    Genetic Algorithm fitness, histogram Monte Carlo
  - HedgeFundData : dual-output vol forecasting, macro regime alignment,
                    day-of-week seasonality, attention-based time-series
  - HF-Replication: GA feature selection, hybrid fitness, volatility scaling,
                    correlation optimization, parsimony
  - ai-hedge-fund : hierarchical deterministic scorecards, multi-timeframe
                    confirmation, cross-agent conflict resolution

Goal: Improve win-rate, profit factor, and lower risk across ALL asset classes
      (crypto, equity, forex, commodity, futures) for audit/hyrotrader picks.

Usage:
    from audit_dashboard.hf_quant_scorer import HFQuantScorer
    scorer = HFQuantScorer()
    enhanced = scorer.score_pick(pick_dict)
    # enhanced['hf_score']          -> 0-100 composite
    # enhanced['hf_position_size']  -> vol-targeted size
    # enhanced['hf_confidence']     -> 0-1 overall confidence
    # enhanced['hf_reject_reason']  -> None or reason string
"""

from __future__ import annotations

import json
import logging
import math
import os
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
_DATA_DIR = Path(__file__).resolve().parent / "data"
_CLOSED_PICKS_PATH = Path("alpha_engine/data/closed_picks.json")
_CLOSED_PICKS_FALLBACK = Path(__file__).resolve().parents[1] / "alpha_engine" / "data" / "closed_picks.json"

# Target volatility for position sizing (annualized)
_TARGET_VOL_ANNUAL = 0.25  # 25% annualized target vol

# Seasonality: minimum samples per bucket for statistical validity
_MIN_SEASONALITY_SAMPLES = 10

# RMT: ratio of observations to variables (T/N)
_RMT_TN_RATIO = 5.0

# Hybrid fitness: metric weights (GA-optimized heuristics)
_HYBRID_WEIGHTS = {
    "sharpe": 0.25,
    "profit_factor": 0.20,
    "win_rate": 0.20,
    "sortino": 0.15,
    "calmar": 0.10,
    "max_drawdown": 0.10,  # inverted: lower DD = higher score
}

# Multi-timeframe: minimum score for each timeframe alignment
_MTF_MIN_SCORE = 0.55

# Asset class volatility anchors (used when live data unavailable)
_ASSET_VOL_ANCHOR = {
    "CRYPTO": 0.60,
    "EQUITY": 0.20,
    "FOREX": 0.08,
    "COMMODITY": 0.25,
    "FUTURES": 0.30,
}

# Day-of-week effect mapping (will be overridden by empirical data)
_DOW_DEFAULT = {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.0}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _f(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_closed_picks() -> list[dict]:
    """Load closed picks from disk with multiple fallback paths."""
    for path in (_CLOSED_PICKS_PATH, _CLOSED_PICKS_FALLBACK):
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data if isinstance(data, list) else []
            except (json.JSONDecodeError, OSError):
                continue
    return []


def _is_win(pick: dict) -> bool:
    pnl = pick.get("pnl_pct") or pick.get("pnl")
    if pnl is not None:
        try:
            return float(pnl) > 0
        except (TypeError, ValueError):
            pass
    w = pick.get("result") or pick.get("won")
    if w is not None:
        return str(w).lower() in ("win", "1", "true", "yes")
    return False


def _symbol_base(symbol: str) -> str:
    """Extract base symbol for correlation grouping."""
    s = str(symbol or "").upper().replace("USDT", "").replace("USD", "").replace("-", "").replace("/", "")
    return s


# ============================================================================
# 1. RMT DIVERSIFICATION SCORER (Eiten-inspired)
# ============================================================================

class RMTDiversificationScorer:
    """
    Random Matrix Theory covariance filtering + eigen-factor exposure scoring.

    Concepts from Eiten:
      - Marchenko-Pastur threshold to prune noise eigenvalues
      - Eigen portfolios as orthogonal factors
      - Penalize picks that cluster on the same dominant factor
    """

    def __init__(self, lookback: int = 60):
        self.lookback = lookback
        self._cov_cache: Optional[np.ndarray] = None
        self._eigvals_cache: Optional[np.ndarray] = None
        self._eigvecs_cache: Optional[np.ndarray] = None
        self._symbols_cache: Optional[list[str]] = None
        self._last_updated = 0.0
        self._cache_ttl = 3600  # 1 hour

    def _marchenko_pastur_threshold(self, q: float, sigma2: float = 1.0) -> float:
        """Compute MP upper bound for eigenvalues. q = T/N (obs/vars)."""
        if q <= 1:
            q = 1.0 / max(q, 0.01)
        lambda_plus = sigma2 * (1 + 1.0 / q + 2 * math.sqrt(1.0 / q))
        return lambda_plus

    def _build_return_matrix(self, picks: list[dict]) -> Tuple[np.ndarray, list[str]]:
        """
        Build a return matrix from closed pick history.
        Returns (returns_array shape [T, N], symbol_list).
        """
        # Group picks by symbol base and compute daily-ish returns
        by_sym: dict[str, list[float]] = defaultdict(list)
        for p in picks:
            sym = _symbol_base(p.get("symbol", ""))
            pnl = _f(p.get("pnl_pct"), 0.0)
            if sym and pnl != 0:
                by_sym[sym].append(pnl)

        # Require at least lookback observations
        valid = {sym: rets for sym, rets in by_sym.items() if len(rets) >= self.lookback}
        if len(valid) < 3:
            return np.array([]), []

        symbols = sorted(valid.keys())
        T = min(min(len(rets) for rets in valid.values()), self.lookback * 2)
        T = max(T, 10)

        R = np.zeros((T, len(symbols)))
        for j, sym in enumerate(symbols):
            rets = valid[sym][-T:]
            # Pad if needed
            if len(rets) < T:
                rets = [0.0] * (T - len(rets)) + rets
            R[:, j] = np.array(rets[:T])

        # Demean returns
        R = R - R.mean(axis=0)
        return R, symbols

    def fit(self, picks: list[dict]) -> None:
        """Compute filtered covariance and eigen decomposition."""
        now = datetime.now(timezone.utc).timestamp()
        if self._cov_cache is not None and (now - self._last_updated) < self._cache_ttl:
            return

        R, symbols = self._build_return_matrix(picks)
        if R.size == 0 or len(symbols) < 3:
            self._cov_cache = None
            return

        T, N = R.shape
        # Empirical correlation matrix
        cov = np.cov(R, rowvar=False, bias=True)
        # Ensure positive semi-definite
        cov = (cov + cov.T) / 2.0
        stds = np.sqrt(np.diag(cov))
        stds[stds == 0] = 1.0
        corr = cov / np.outer(stds, stds)

        # Eigen decomposition
        eigvals, eigvecs = np.linalg.eigh(corr)
        # Sort descending
        idx = np.argsort(eigvals)[::-1]
        eigvals = eigvals[idx]
        eigvecs = eigvecs[:, idx]

        # MP filtering
        q = max(T / N, 1.0)
        mp_threshold = self._marchenko_pastur_threshold(q)
        n_signal = int(np.sum(eigvals > mp_threshold))
        n_signal = max(1, min(n_signal, N))

        # Reconstruct filtered correlation
        signal_eigvals = eigvals[:n_signal]
        signal_eigvecs = eigvecs[:, :n_signal]
        noise_eigvals = eigvals[n_signal:]
        avg_noise = np.mean(noise_eigvals) if len(noise_eigvals) > 0 else 0.0

        filtered_corr = (
            signal_eigvecs @ np.diag(signal_eigvals) @ signal_eigvecs.T
            + avg_noise * np.eye(N)
        )
        # Rescale back to covariance
        filtered_cov = filtered_corr * np.outer(stds, stds)

        self._cov_cache = filtered_cov
        self._eigvals_cache = eigvals
        self._eigvecs_cache = eigvecs
        self._symbols_cache = symbols
        self._last_updated = now
        logger.info("RMT fit: N=%d, T=%d, signal_eigenvalues=%d, MP_threshold=%.3f", N, T, n_signal, mp_threshold)

    def get_factor_exposure(self, symbol: str) -> Dict[str, Any]:
        """
        Return factor exposure dict for a symbol.
        If symbol not in training set, return neutral exposure.
        """
        if self._symbols_cache is None or self._eigvecs_cache is None:
            return {"exposure": 0.0, "dominant_factor": 0, "diversification_score": 0.5}

        base = _symbol_base(symbol)
        if base not in self._symbols_cache:
            return {"exposure": 0.0, "dominant_factor": 0, "diversification_score": 0.5}

        idx = self._symbols_cache.index(base)
        loadings = self._eigvecs_cache[idx, :]
        # Dominant factor = index of max absolute loading
        dom_factor = int(np.argmax(np.abs(loadings)))
        exposure = float(loadings[dom_factor])
        # Diversification score = entropy of loadings (higher = more diversified)
        probs = np.abs(loadings)
        probs = probs / (probs.sum() + 1e-10)
        entropy = -np.sum(probs * np.log(probs + 1e-10))
        max_entropy = math.log(len(probs))
        div_score = entropy / max_entropy if max_entropy > 0 else 0.5

        return {
            "exposure": round(exposure, 3),
            "dominant_factor": dom_factor,
            "diversification_score": round(div_score, 3),
        }

    def compute_portfolio_penalty(self, picks: list[dict]) -> Dict[str, float]:
        """
        Compute a diversification penalty per pick when evaluated as a portfolio.
        Picks clustering on the same dominant factor get penalized.
        Returns dict mapping symbol -> penalty (0 = no penalty, 1 = max penalty).
        """
        if not picks or self._symbols_cache is None:
            return {}

        # Count picks per dominant factor
        factor_counts: dict[int, int] = defaultdict(int)
        sym_factor: dict[str, int] = {}
        for p in picks:
            sym = str(p.get("symbol", "")).upper()
            fe = self.get_factor_exposure(sym)
            dom = fe.get("dominant_factor", 0)
            factor_counts[dom] += 1
            sym_factor[sym] = dom

        max_count = max(factor_counts.values()) if factor_counts else 1
        penalties = {}
        for p in picks:
            sym = str(p.get("symbol", "")).upper()
            dom = sym_factor.get(sym, 0)
            count = factor_counts.get(dom, 0)
            # Penalty increases with concentration
            penalty = min(1.0, (count - 1) / max(1, max_count - 1)) * 0.3
            penalties[sym] = penalty
        return penalties


# ============================================================================
# 2. SEASONALITY ENGINE (HedgeFundData-inspired)
# ============================================================================

class SeasonalityEngine:
    """
    Computes day-of-week and month seasonality effects from closed trade history.
    Applies boost/penalty based on empirical win-rates.
    """

    def __init__(self):
        self._dow_stats: Dict[str, Dict[int, float]] = {}
        self._month_stats: Dict[str, Dict[int, float]] = {}
        self._last_fit = 0.0
        self._cache_ttl = 3600

    def fit(self, picks: list[dict]) -> None:
        now = datetime.now(timezone.utc).timestamp()
        if self._dow_stats and (now - self._last_fit) < self._cache_ttl:
            return

        # Group by asset class
        by_asset_dow: dict[str, dict[int, list[bool]]] = defaultdict(lambda: defaultdict(list))
        by_asset_month: dict[str, dict[int, list[bool]]] = defaultdict(lambda: defaultdict(list))

        for p in picks:
            asset = str(p.get("asset_class") or "CRYPTO").upper()
            ts = p.get("entry_time") or p.get("timestamp") or p.get("created_at")
            if not ts:
                continue
            dt = self._parse_ts(ts)
            if dt is None:
                continue

            won = _is_win(p)
            by_asset_dow[asset][dt.weekday()].append(won)
            by_asset_month[asset][dt.month].append(won)

        # Compute win-rate per bucket
        self._dow_stats = {}
        self._month_stats = {}
        for asset in by_asset_dow:
            self._dow_stats[asset] = {}
            for dow, results in by_asset_dow[asset].items():
                if len(results) >= _MIN_SEASONALITY_SAMPLES:
                    wr = sum(results) / len(results)
                    self._dow_stats[asset][dow] = round(wr, 3)

        for asset in by_asset_month:
            self._month_stats[asset] = {}
            for month, results in by_asset_month[asset].items():
                if len(results) >= _MIN_SEASONALITY_SAMPLES:
                    wr = sum(results) / len(results)
                    self._month_stats[asset][month] = round(wr, 3)

        self._last_fit = now
        logger.info("Seasonality fit: assets=%d", len(self._dow_stats))

    @staticmethod
    def _parse_ts(ts: Any) -> Optional[datetime]:
        s = str(ts).strip()
        for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z",
                    "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S",
                    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(s[:30], fmt)
            except ValueError:
                continue
        return None

    def get_seasonality_score(self, asset_class: str, reference_dt: Optional[datetime] = None) -> Dict[str, float]:
        """
        Return seasonality boost/penalty for current day-of-week and month.
        Output range: -0.15 to +0.15 (applied as additive to confidence).
        """
        asset = str(asset_class or "CRYPTO").upper()
        dt = reference_dt or datetime.now(timezone.utc)
        dow = dt.weekday()
        month = dt.month

        dow_wr = self._dow_stats.get(asset, {}).get(dow)
        month_wr = self._month_stats.get(asset, {}).get(month)

        # Convert WR to boost/penalty centered at 0.5
        dow_boost = 0.0
        if dow_wr is not None:
            dow_boost = (dow_wr - 0.5) * 0.3  # max +/- 0.15

        month_boost = 0.0
        if month_wr is not None:
            month_boost = (month_wr - 0.5) * 0.3

        # Combined (dampened)
        combined = (dow_boost + month_boost) / 2.0

        return {
            "dow_boost": round(dow_boost, 3),
            "month_boost": round(month_boost, 3),
            "combined_boost": round(combined, 3),
            "dow_wr": dow_wr,
            "month_wr": month_wr,
        }


# ============================================================================
# 3. HYBRID FITNESS SCORER (HF-Replication + Eiten-inspired)
# ============================================================================

class HybridFitnessScorer:
    """
    Combines multiple performance metrics into a single composite fitness score.

    Concepts:
      - GA-inspired weighting (Eiten)
      - Hybrid fitness = tracking-error + moment-matching (HF-Replication)
      - Parsimony penalty for overfit strategies (HF-Replication)
    """

    def __init__(self):
        self.weights = dict(_HYBRID_WEIGHTS)

    def compute_fitness(self, metrics: Dict[str, float]) -> Dict[str, Any]:
        """
        Compute hybrid fitness from strategy performance metrics.

        Required metrics (with defaults):
          - sharpe: Sharpe ratio
          - profit_factor: Gross profit / gross loss
          - win_rate: % of winning trades
          - sortino: Sortino ratio
          - calmar: CAGR / max drawdown
          - max_drawdown: as positive decimal (e.g., 0.15 = 15%)
          - trades: number of trades (for parsimony penalty)
        """
        sharpe = max(-2, min(5, _f(metrics.get("sharpe"), 0)))
        pf = max(0, min(10, _f(metrics.get("profit_factor"), 1)))
        wr = max(0, min(1, _f(metrics.get("win_rate"), 0.5)))
        sortino = max(-2, min(5, _f(metrics.get("sortino"), 0)))
        calmar = max(-2, min(5, _f(metrics.get("calmar"), 0)))
        dd = max(0, min(1, _f(metrics.get("max_drawdown"), 0.5)))
        trades = max(0, _f(metrics.get("trades"), 0))

        # Normalize each metric to 0-1
        sharpe_s = min(1.0, max(0.0, (sharpe + 2) / 5.0))
        pf_s = min(1.0, max(0.0, (pf - 0.5) / 3.0))
        wr_s = wr
        sortino_s = min(1.0, max(0.0, (sortino + 2) / 5.0))
        calmar_s = min(1.0, max(0.0, (calmar + 2) / 5.0))
        dd_s = min(1.0, max(0.0, 1.0 - dd / 0.5))  # lower DD = higher score

        # Parsimony penalty: strategies with < 20 trades are penalized
        parsimony_penalty = 0.0
        if trades < 20:
            parsimony_penalty = (20 - trades) / 20.0 * 0.15

        # Weighted composite
        composite = (
            self.weights["sharpe"] * sharpe_s
            + self.weights["profit_factor"] * pf_s
            + self.weights["win_rate"] * wr_s
            + self.weights["sortino"] * sortino_s
            + self.weights["calmar"] * calmar_s
            + self.weights["max_drawdown"] * dd_s
        )
        composite = max(0.0, min(1.0, composite - parsimony_penalty))

        return {
            "composite": round(composite, 3),
            "parsimony_penalty": round(parsimony_penalty, 3),
            "components": {
                "sharpe": round(sharpe_s, 3),
                "profit_factor": round(pf_s, 3),
                "win_rate": round(wr_s, 3),
                "sortino": round(sortino_s, 3),
                "calmar": round(calmar_s, 3),
                "max_drawdown": round(dd_s, 3),
            },
        }


# ============================================================================
# 4. TARGET-VOL POSITION SIZER (HF-Replication + Eiten-inspired)
# ============================================================================

class TargetVolSizer:
    """
    Volatility-targeted position sizing.
    Scales position inversely to observed/predicted volatility.
    """

    def __init__(self, target_vol_annual: float = _TARGET_VOL_ANNUAL):
        self.target_vol = target_vol_annual

    def size_position(
        self,
        base_size_pct: float,
        realized_vol_annual: Optional[float] = None,
        atr_pct: Optional[float] = None,
        asset_class: str = "CRYPTO",
    ) -> Dict[str, float]:
        """
        Compute vol-adjusted position size.

        Args:
            base_size_pct: base allocation (e.g., 0.02 = 2%)
            realized_vol_annual: observed annualized volatility
            atr_pct: ATR as % of price (daily)
            asset_class: for anchor fallback
        """
        # Estimate vol
        if realized_vol_annual is not None and realized_vol_annual > 0:
            vol = realized_vol_annual
        elif atr_pct is not None and atr_pct > 0:
            # ATR daily % -> annualized: multiply by sqrt(252)
            vol = atr_pct * math.sqrt(252)
        else:
            vol = _ASSET_VOL_ANCHOR.get(asset_class.upper(), 0.30)

        # Volatility scaling factor
        if vol > 0:
            scale = self.target_vol / vol
        else:
            scale = 1.0

        # Cap scaling (don't go beyond 2x or below 0.25x)
        scale = max(0.25, min(2.0, scale))

        adjusted = base_size_pct * scale
        # Hard caps
        adjusted = max(0.005, min(0.10, adjusted))

        return {
            "base_size_pct": round(base_size_pct, 4),
            "estimated_vol": round(vol, 4),
            "scale_factor": round(scale, 4),
            "adjusted_size_pct": round(adjusted, 4),
        }


# ============================================================================
# 5. MULTI-TIMEFRAME CONFIRMATION (ai-hedge-fund inspired)
# ============================================================================

class MultiTimeframeConfirmation:
    """
    Requires technical alignment across multiple timeframes.
    Uses existing klines data or simple heuristics.
    """

    def __init__(self):
        self._cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        self._cache_ttl = 600  # 10 min

    def _fetch_klines(self, symbol: str, interval: str, limit: int = 50) -> Optional[list]:
        """Minimal klines fetch with failover."""
        cache_key = f"{symbol}_{interval}"
        now = datetime.now(timezone.utc).timestamp()
        cached = self._cache.get(cache_key)
        if cached and (now - cached[0]) < self._cache_ttl:
            return cached[1]

        sym = symbol.upper().replace("-", "").replace("/", "")
        for base in ("https://data-api.binance.vision", "https://api.binance.com"):
            try:
                url = f"{base}/api/v3/klines?symbol={sym}&interval={interval}&limit={limit}"
                req = urllib.request.Request(url, headers={"User-Agent": "AlphaEngine/2.0"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode())
                if isinstance(data, list) and len(data) >= 20:
                    closes = [float(k[4]) for k in data]
                    self._cache[cache_key] = (now, closes)
                    return closes
            except Exception:
                continue
        return None

    def _sma(self, prices: list, period: int) -> float:
        if len(prices) < period:
            return prices[-1] if prices else 0.0
        return sum(prices[-period:]) / period

    def _ema(self, prices: list, period: int) -> float:
        if len(prices) < period:
            return prices[-1] if prices else 0.0
        k = 2.0 / (period + 1)
        ema = prices[0]
        for p in prices[1:]:
            ema = p * k + ema * (1 - k)
        return ema

    def score(self, symbol: str, direction: str) -> Dict[str, Any]:
        """
        Return multi-timeframe alignment score.
        Checks 1h and 4h timeframes for trend alignment.
        """
        direction = direction.upper()
        scores = {}

        for interval, label in (("1h", "hourly"), ("4h", "four_hour")):
            closes = self._fetch_klines(symbol, interval, limit=50)
            if closes is None or len(closes) < 30:
                scores[label] = {"aligned": False, "score": 0.5, "reason": "data_unavailable"}
                continue

            ema20 = self._ema(closes, 20)
            ema50 = self._ema(closes, 50) if len(closes) >= 50 else ema20
            current = closes[-1]

            if direction == "LONG":
                aligned = current > ema20 > ema50
                score = 0.7 if current > ema20 else 0.3
                if aligned:
                    score = 0.9
            else:
                aligned = current < ema20 < ema50
                score = 0.7 if current < ema20 else 0.3
                if aligned:
                    score = 0.9

            scores[label] = {
                "aligned": aligned,
                "score": round(score, 2),
                "reason": f"price={current:.2f} ema20={ema20:.2f} ema50={ema50:.2f}",
            }

        # Overall: average of timeframe scores
        avg_score = sum(s["score"] for s in scores.values()) / len(scores) if scores else 0.5
        all_aligned = all(s["aligned"] for s in scores.values())

        return {
            "overall_score": round(avg_score, 3),
            "all_aligned": all_aligned,
            "timeframes": scores,
        }


# ============================================================================
# 6. MACRO REGIME ALIGNMENT (HedgeFundData-inspired)
# ============================================================================

class MacroRegimeAlignment:
    """
    Checks if a pick's direction aligns with the current macro regime.
    Uses existing regime_detector.py or simple heuristics.
    """

    def __init__(self):
        self._regime_cache: Optional[Dict[str, Any]] = None
        self._cache_ts = 0.0
        self._cache_ttl = 1800  # 30 min

    def _fetch_btc_prices(self) -> list[float]:
        """Fetch recent BTC closes for regime detection."""
        for base in ("https://data-api.binance.vision", "https://api.binance.com"):
            try:
                url = f"{base}/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=90"
                req = urllib.request.Request(url, headers={"User-Agent": "AlphaEngine/2.0"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode())
                if isinstance(data, list):
                    return [float(k[4]) for k in data]
            except Exception:
                continue
        return []

    def _fetch_fear_greed(self) -> int:
        try:
            url = "https://api.alternative.me/fng/?limit=1"
            req = urllib.request.Request(url, headers={"User-Agent": "AlphaEngine/2.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode())
            return int(data["data"][0]["value"])
        except Exception:
            return 50

    def get_regime(self) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).timestamp()
        if self._regime_cache and (now - self._cache_ts) < self._cache_ttl:
            return self._regime_cache

        prices = self._fetch_btc_prices()
        fg = self._fetch_fear_greed()

        try:
            from alpha_engine.regime_detector import detect_regime
            regime = detect_regime(prices, fg)
        except Exception:
            # Fallback heuristic
            regime = self._fallback_regime(prices, fg)

        self._regime_cache = regime
        self._cache_ts = now
        return regime

    @staticmethod
    def _fallback_regime(prices: list[float], fg: int) -> Dict[str, Any]:
        if len(prices) < 20:
            return {"regime": "UNKNOWN", "confidence": 0.0}
        roc_20 = (prices[-1] - prices[-20]) / prices[-20] if prices[-20] else 0
        if roc_20 > 0.05 and fg > 60:
            return {"regime": "BULL", "confidence": 0.7}
        elif roc_20 < -0.05 and fg < 40:
            return {"regime": "BEAR", "confidence": 0.7}
        return {"regime": "CHOPPY", "confidence": 0.5}

    def score_alignment(self, direction: str, asset_class: str = "CRYPTO") -> Dict[str, Any]:
        """
        Score how well the pick direction aligns with macro regime.
        Returns score 0-1 and alignment boolean.
        """
        regime_info = self.get_regime()
        regime = str(regime_info.get("regime", "UNKNOWN")).upper()
        confidence = _f(regime_info.get("confidence"), 0.5)
        direction = direction.upper()
        asset = asset_class.upper()

        # Regime-direction mapping
        aligned = False
        if regime == "BULL":
            aligned = direction == "LONG"
        elif regime == "BEAR":
            aligned = direction == "SHORT"
        elif regime in ("CHOPPY", "MEAN_REVERTING", "CHOPPY_TIGHT", "CHOPPY_WIDE"):
            # In choppy regimes, either direction can work but lower confidence
            aligned = True
            confidence *= 0.7
        elif regime == "HIGH_VOLATILITY":
            # High vol favors shorts or reduces long conviction
            if direction == "SHORT":
                aligned = True
                confidence *= 1.1
            else:
                aligned = False
                confidence *= 0.6
        elif regime == "CRISIS":
            aligned = direction == "SHORT"
            confidence = min(1.0, confidence * 1.2)

        score = confidence if aligned else (1.0 - confidence) * 0.3
        score = max(0.0, min(1.0, score))

        return {
            "regime": regime,
            "aligned": aligned,
            "score": round(score, 3),
            "confidence": round(confidence, 3),
        }


# ============================================================================
# 7. MAIN ORCHESTRATOR
# ============================================================================

class HFQuantScorer:
    """
    Unified hedge-fund-grade scoring engine for audit/hyrotrader picks.

    Integrates all sub-scorers and produces a single enhanced output dict
    that can be consumed by ml_pick_scorer.py and the audit dashboard.
    """

    def __init__(self):
        self.rmt = RMTDiversificationScorer()
        self.seasonality = SeasonalityEngine()
        self.hybrid = HybridFitnessScorer()
        self.sizer = TargetVolSizer()
        self.mtf = MultiTimeframeConfirmation()
        self.macro = MacroRegimeAlignment()

        # Load closed picks once for calibration
        self._closed_picks = _load_closed_picks()
        self.rmt.fit(self._closed_picks)
        self.seasonality.fit(self._closed_picks)

    def _get_strategy_metrics(self, strategy_name: str) -> Dict[str, float]:
        """Compute empirical metrics for a strategy from closed picks."""
        trades = [p for p in self._closed_picks if str(p.get("strategy") or p.get("algorithm", "")).strip() == strategy_name]
        if not trades:
            return {}

        wins = sum(1 for p in trades if _is_win(p))
        n = len(trades)
        wr = wins / n if n > 0 else 0.5

        pnls = [_f(p.get("pnl_pct"), 0.0) for p in trades if p.get("pnl_pct") is not None]
        if not pnls:
            pnls = [_f(p.get("pnl"), 0.0) for p in trades]

        avg_pnl = sum(pnls) / len(pnls) if pnls else 0.0
        gross_profit = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(p for p in pnls if p < 0))
        pf = gross_profit / gross_loss if gross_loss > 0 else 999.0

        # Sharpe proxy
        if len(pnls) >= 2:
            mean_p = np.mean(pnls)
            std_p = np.std(pnls, ddof=1)
            sharpe = (mean_p / std_p * math.sqrt(n)) if std_p > 0 else 0.0
        else:
            sharpe = 0.0

        # Sortino proxy
        downside = [p ** 2 for p in pnls if p < 0]
        downside_std = math.sqrt(sum(downside) / len(downside)) if downside else 1e-6
        sortino = (avg_pnl / downside_std * math.sqrt(n)) if downside_std > 0 else 0.0

        # Max drawdown
        cumulative = 0.0
        peak = 0.0
        max_dd = 0.0
        for p in pnls:
            cumulative += p
            peak = max(peak, cumulative)
            dd = peak - cumulative
            max_dd = max(max_dd, dd)

        # Calmar proxy
        calmar = (avg_pnl * n / max_dd) if max_dd > 0 else 0.0

        return {
            "sharpe": sharpe,
            "profit_factor": pf,
            "win_rate": wr,
            "sortino": sortino,
            "calmar": calmar,
            "max_drawdown": max_dd,
            "trades": n,
        }

    def score_pick(self, pick: dict) -> dict:
        """
        Run full HF quant scoring on a single pick.

        Input pick dict should have keys like:
          symbol, direction, strategy, asset_class, score, entry_price,
          stop_loss, take_profit, confidence, etc.

        Returns the original dict with additional hf_* keys.
        """
        symbol = str(pick.get("symbol", "")).upper()
        direction = str(pick.get("direction", "LONG")).upper()
        strategy = str(pick.get("strategy") or pick.get("algorithm", "")).strip()
        asset_class = str(pick.get("asset_class") or "CRYPTO").upper()
        original_score = _f(pick.get("score"), 50.0)
        base_confidence = _f(pick.get("confidence"), 0.5)

        # 1. Hybrid Fitness (strategy-level quality)
        strat_metrics = self._get_strategy_metrics(strategy)
        fitness = self.hybrid.compute_fitness(strat_metrics) if strat_metrics else {"composite": 0.5, "parsimony_penalty": 0.0, "components": {}}
        fitness_score = fitness["composite"]

        # 2. RMT Factor Exposure (diversification)
        rmt_exp = self.rmt.get_factor_exposure(symbol)
        div_score = rmt_exp.get("diversification_score", 0.5)

        # 3. Seasonality
        season = self.seasonality.get_seasonality_score(asset_class)
        season_boost = season.get("combined_boost", 0.0)

        # 4. Multi-Timeframe Confirmation
        mtf = self.mtf.score(symbol, direction)
        mtf_score = mtf.get("overall_score", 0.5)
        mtf_aligned = mtf.get("all_aligned", False)

        # 5. Macro Regime Alignment
        macro = self.macro.score_alignment(direction, asset_class)
        macro_score = macro.get("score", 0.5)

        # 6. Compute composite HF score (0-100)
        # Weights: fitness 30%, MTF 20%, macro 15%, div 15%, seasonality 10%, base 10%
        composite = (
            0.30 * fitness_score
            + 0.20 * mtf_score
            + 0.15 * macro_score
            + 0.15 * div_score
            + 0.10 * (0.5 + season_boost)  # center at 0.5
            + 0.10 * base_confidence
        )
        hf_score = min(100.0, original_score * (0.8 + 0.4 * composite))

        # 7. Target-Vol Position Sizing
        atr = _f(pick.get("atr"), 0.0)
        atr_pct = (atr / _f(pick.get("entry_price"), 1.0)) if atr > 0 else None
        base_size = _f(pick.get("position_size_pct"), 0.02)
        sizing = self.sizer.size_position(base_size, atr_pct=atr_pct, asset_class=asset_class)

        # 8. Rejection logic (hard filters)
        reject_reason = None
        if fitness_score < 0.15 and strat_metrics.get("trades", 0) >= 10:
            reject_reason = f"low_fitness_score({fitness_score:.2f})"
        elif mtf_score < 0.3:
            reject_reason = f"mtf_misalignment({mtf_score:.2f})"
        elif macro.get("regime") == "CRISIS" and direction == "LONG":
            reject_reason = "crisis_regime_long_rejected"

        # 9. Confidence boost
        confidence_boost = 0.0
        if mtf_aligned:
            confidence_boost += 0.05
        if macro.get("aligned"):
            confidence_boost += 0.03
        if div_score > 0.7:
            confidence_boost += 0.02

        hf_confidence = min(0.95, base_confidence + confidence_boost + season_boost)

        pick["hf_score"] = round(hf_score, 1)
        pick["hf_confidence"] = round(hf_confidence, 3)
        pick["hf_position_size_pct"] = sizing["adjusted_size_pct"]
        pick["hf_fitness"] = fitness
        pick["hf_rmt_exposure"] = rmt_exp
        pick["hf_seasonality"] = season
        pick["hf_mtf"] = mtf
        pick["hf_macro"] = macro
        pick["hf_sizing"] = sizing
        pick["hf_reject_reason"] = reject_reason
        pick["hf_approved"] = reject_reason is None
        pick["hf_scored_at"] = _now_iso()

        return pick

    def score_batch(self, picks: list[dict]) -> list[dict]:
        """Score a batch of picks and compute portfolio-level diversification penalties."""
        # First pass: score individually
        scored = [self.score_pick(dict(p)) for p in picks]

        # Second pass: apply RMT portfolio penalty
        penalties = self.rmt.compute_portfolio_penalty(scored)
        for p in scored:
            sym = str(p.get("symbol", "")).upper()
            penalty = penalties.get(sym, 0.0)
            if penalty > 0:
                p["hf_score"] = round(p["hf_score"] * (1.0 - penalty), 1)
                p["hf_diversification_penalty"] = round(penalty, 3)
            else:
                p["hf_diversification_penalty"] = 0.0

        return scored

    def get_top_picks(self, picks: list[dict], n: int = 10, min_hf_score: float = 55.0) -> list[dict]:
        """Return top N approved picks sorted by HF score."""
        scored = self.score_batch(picks)
        approved = [p for p in scored if p.get("hf_approved") and p.get("hf_score", 0) >= min_hf_score]
        approved.sort(key=lambda x: x["hf_score"], reverse=True)
        return approved[:n]


# ---------------------------------------------------------------------------
# Convenience CLI
# ---------------------------------------------------------------------------

def main():
    """CLI smoke test."""
    import argparse

    parser = argparse.ArgumentParser(description="HF Quant Scorer")
    parser.add_argument("--input", default=str(_DATA_DIR / "hyrotrader_picks.json"))
    parser.add_argument("--output", default=str(_DATA_DIR / "hf_enhanced_picks.json"))
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()

    scorer = HFQuantScorer()

    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)
    picks = data if isinstance(data, list) else data.get("picks", [])

    enhanced = scorer.get_top_picks(picks, n=args.top, min_hf_score=55.0)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(enhanced, f, indent=2, default=str)

    print(f"Scored {len(picks)} picks → {len(enhanced)} approved top picks written to {args.output}")
    for i, p in enumerate(enhanced[:5], 1):
        print(f"  {i}. {p['symbol']} {p['direction']} | HF={p['hf_score']} | Conf={p['hf_confidence']} | Size={p['hf_position_size_pct']}%")


if __name__ == "__main__":
    main()
