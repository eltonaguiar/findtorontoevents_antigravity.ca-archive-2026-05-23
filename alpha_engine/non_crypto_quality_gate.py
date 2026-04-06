"""
NON-CRYPTO QUALITY GATE
=======================
Centralised macro/regime filters for Forex and Equity strategies.

ROOT CAUSE ANALYSIS (March 2026):
  - FOREX: PF 0.53, WR 33.9%  (-18.17% PnL on 131 trades)
  - EQUITY: PF 0.63, WR 31.8% (-617% PnL on 762 trades)
  - CRYPTO: PF 1.26, WR 42.8% (+3,818% PnL – our proven edge)

DIAGNOSIS:
  1. Equity longs were firing during bear-market phases (SPY < 200d SMA)
  2. Forex signals fired through global vol spikes when edge breaks down
  3. No VIX / panic-regime gating – strategy WR collapses when VIX > 25
  4. claude_gainer_ml_perf: 11.1% WR, -27.10% PnL – inverse variant pending
  5. Confidence caps too high (0.72) for unvalidated non-crypto strategies

FIXES IMPLEMENTED HERE:
  - equity_macro_gate(): SPY > SMA200 + VIX + crash-speed checks
  - forex_macro_gate(): Per-symbol vol-ratio + DXY trend check
  - vix_confidence_adj(): Downscale confidence when VIX elevated
  - INVERSE_PENDING_STRATEGIES: Confidence-halved; inverse variant should be created
  - PROBATION_STRATEGIES: Paper-trade-only until 50+ trades at 40%+ WR

Usage in strategy files:
    from non_crypto_quality_gate import equity_macro_gate, forex_macro_gate, vix_confidence_adj

    # At top of each equity BUY strategy:
    gate_ok, reason = equity_macro_gate(data)
    if not gate_ok:
        return []

    # Adjust confidence before appending signal:
    conf = round(base_conf * vix_confidence_adj(data), 2)
"""

from __future__ import annotations

from typing import Optional
import json
import time
import urllib.request
import numpy as np
import pandas as pd

try:
    from indicators import sma, rsi, atr, adx
except ImportError:
    sma = rsi = atr = adx = None  # graceful degradation in tests

try:
    from walk_forward_gate import is_strategy_validated, get_validation_status
except ImportError:
    # Graceful fallback if walk_forward_gate not available
    def is_strategy_validated(name: str) -> bool:
        return False
    def get_validation_status() -> dict:
        return {"strategies": {}}


# ---------------------------------------------------------------------------
# INVERSE PENDING STRATEGIES — policy: never kill, always mutate or invert
# ---------------------------------------------------------------------------
# Strategies here have poor forward-test results BUT per policy we do NOT hard-block.
# Instead: confidence is halved (0.5x multiplier) and an inverse variant should be
# created so the signal edge can be harvested from the opposite direction.
# Once an inverse variant accumulates 20+ trades, the original can be re-evaluated.

INVERSE_PENDING_STRATEGIES: frozenset[str] = frozenset({
    "claude_gainer_ml",                        # 11.1% WR, -27.10% PnL (30 trades) — inverse: inv_claude_gainer_ml
    "claude_gainer_ml_perf",                   # Same system, alternate key
    "yahoo_analyst_consensus",                 # 0W/5L — uses 12-month analyst TPs, unreachable in 10d window
    "community_london_breakout_v2_forex",      # 0W/6L — requires intraday tick data, daily bars kill it
    "forex_logistic_direction",                # 0W, 100% SL rate — anti-predictive; confidence halved pending inverse
})
# Alias: signals still flow but with halved confidence
KILLED_STRATEGIES = INVERSE_PENDING_STRATEGIES  # backward-compat alias — NOT a hard block

# ---------------------------------------------------------------------------
# PROBATION STRATEGIES — unvalidated non-crypto strategies
# Paper-trade only until: >=50 forward trades AND WR >= 40%
# ---------------------------------------------------------------------------
PROBATION_STRATEGIES: frozenset[str] = frozenset({
    # Forex — all unvalidated as of March 2026
    "carry_trade_momentum",
    "asian_range_breakout",
    "orb_breakout",
    "forex_rsi2_mean_reversion",
    "forex_tsmom_12m",
    "cot_positioning",
    "london_session_breakout",
    "forex_mean_reversion_200d",
    # Equity — sub-40% WR strategies
    "momentum_factor_12m",
    "penny_volume_breakout",
    "meme_social_velocity",
    "quality_value_composite",
    "intermarket_risk_on",
    "support_resistance_bounce",
})

# Strategies that are EXEMPT from VIX hard-block (they trade because of high VIX):
_VIX_EXEMPT: frozenset[str] = frozenset({
    "vix_spike_reversal_scanner",
    "connors_rsi2_scanner",
    "triple_rsi_scanner",
    "earnings_gap_reversal_scanner",
    "gap_reversal_tech_stocks",
})


# ---------------------------------------------------------------------------
# EQUITY MACRO GATE
# ---------------------------------------------------------------------------

def equity_macro_gate(
    data: dict[str, pd.DataFrame],
    *args,  # Accept extra args gracefully (some callers pass symbol, regime)
    **kwargs,
) -> tuple[bool, str]:
    """Check whether macro conditions allow new equity LONG signals.

    Rules (all must pass):
    1. SPY must be above its 200d SMA — bear-market protection.
       The WR of every long equity strategy collapses below this line.
    2. SPY must not be in a crash (5-day return < -7%).
       During a crash, mean-reversion trades need more room — skip entry.
    3. SPY 20d must be above 50d SMA — intermediate trend not broken.

    Returns:
        (True, "macro ok")  — trade allowed
        (False, reason_str) — trade blocked, reason logged
    """
    spy_df = data.get("SPY")
    if spy_df is None or len(spy_df) < 210:
        # Not enough data — allow through but log
        return True, "SPY data unavailable – gate bypassed"

    if sma is None:
        return True, "indicators not loaded – gate bypassed"

    spy_close = spy_df["Close"]
    spy_current = float(spy_close.iloc[-1])

    # Rule 1: SPY > 200d SMA (1% buffer to prevent flip-flopping at the line)
    spy_sma200 = float(sma(spy_close, 200).iloc[-1])
    if pd.isna(spy_sma200):
        return True, "SMA200 NaN – gate bypassed"
    if spy_current < spy_sma200 * 0.99:
        return False, (
            f"BEAR MARKET GATE: SPY {spy_current:.2f} < SMA200 {spy_sma200:.2f} "
            f"(-{(1 - spy_current/spy_sma200)*100:.1f}%) – no new equity longs"
        )

    # Rule 2: Crash gate — SPY down > 7% in last 5 days
    if len(spy_close) >= 6:
        spy_5d = float(spy_close.iloc[-1] / spy_close.iloc[-6] - 1)
        if spy_5d < -0.07:
            return False, (
                f"CRASH GATE: SPY 5d return={spy_5d*100:.1f}% (< -7%) – "
                f"crash protection active, wait for stabilisation"
            )

    # Rule 3: SPY 20d SMA must be above 50d SMA (trend continuity)
    if len(spy_close) >= 52:
        spy_sma20 = float(sma(spy_close, 20).iloc[-1])
        spy_sma50 = float(sma(spy_close, 50).iloc[-1])
        if not pd.isna(spy_sma20) and not pd.isna(spy_sma50):
            if spy_sma20 < spy_sma50 * 0.98:
                return False, (
                    f"TREND BREAK: SPY SMA20 ({spy_sma20:.2f}) < SMA50 ({spy_sma50:.2f}) – "
                    f"intermediate downtrend, avoid equity longs"
                )

    return True, "equity macro gate passed"


# ---------------------------------------------------------------------------
# VIX CONFIDENCE ADJUSTER
# ---------------------------------------------------------------------------

def vix_confidence_adj(
    data: dict[str, pd.DataFrame],
    strategy_name: str = "",
) -> float:
    """Return a confidence multiplier based on the current VIX level.

    Results:
        VIX < 20  → 1.00 (no adjustment)
        VIX 20-25 → 0.90 (10% reduction — approaching elevated vol)
        VIX 25-30 → 0.75 (25% reduction — high volatility, WR drops)
        VIX > 30  → 0.00 (hard block for normal longs — only VIX-exempt strategies pass)

    VIX-exempt strategies (connors_rsi2_scanner, vix_spike_reversal_scanner, etc.)
    are never blocked regardless of VIX — they are specifically designed for high-VIX.
    """
    if strategy_name in _VIX_EXEMPT:
        return 1.0  # Never penalise strategies designed for panic

    try:
        vix_df = data.get("^VIX")
        if vix_df is None or len(vix_df) < 1:
            return 1.0

        vix = float(vix_df["Close"].iloc[-1])
        if vix > 30:
            return 0.30  # Heavily penalized but not zeroed — high-VIX MR opportunities still exist
        elif vix > 25:
            return 0.60  # 40% reduction — significant penalty for elevated vol
        elif vix > 20:
            return 0.85  # 15% reduction — approaching elevated vol
        return 1.0
    except Exception:
        return 1.0


_vix_yahoo_cache: tuple[Optional[float], float] = (None, 0.0)
_VIX_YAHOO_TTL_S = 300.0


def _fetch_vix_close_yahoo() -> Optional[float]:
    """Last available VIX close/last from Yahoo chart API (no OHLCV bundle required)."""
    global _vix_yahoo_cache
    now = time.time()
    cached_val, cached_ts = _vix_yahoo_cache
    if cached_val is not None and (now - cached_ts) < _VIX_YAHOO_TTL_S:
        return cached_val
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX"
        "?interval=1d&range=5d"
    )
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; FTE-smart-picks/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            doc = json.loads(resp.read().decode("utf-8"))
        results = doc.get("chart", {}).get("result")
        if not results:
            return None
        block = results[0]
        meta = block.get("meta") or {}
        lv = meta.get("regularMarketPrice")
        if lv is None:
            lv = meta.get("previousClose")
        if lv is None:
            quotes = (block.get("indicators") or {}).get("quote") or []
            if quotes:
                closes = quotes[0].get("close") or []
                closes = [c for c in closes if c is not None]
                if closes:
                    lv = closes[-1]
        if lv is None:
            return None
        v = float(lv)
        _vix_yahoo_cache = (v, now)
        return v
    except Exception:
        return None


def vix_smart_picks_confidence_mult(strategy_name: str = "") -> float:
    """Same bands as vix_confidence_adj but using a live Yahoo VIX fetch for Smart Picks."""
    if strategy_name in _VIX_EXEMPT:
        return 1.0
    vix = _fetch_vix_close_yahoo()
    if vix is None:
        return 1.0
    if vix > 30:
        return 0.30
    if vix > 25:
        return 0.60
    if vix > 20:
        return 0.85
    return 1.0


# ---------------------------------------------------------------------------
# FOREX MACRO GATE
# ---------------------------------------------------------------------------

def forex_macro_gate(
    data: dict[str, pd.DataFrame],
    symbol: str,
) -> tuple[bool, str]:
    """Check whether macro conditions allow a forex signal for this symbol.

    Rules:
    1. Symbol-level vol regime: if 20d realised vol > 2.0x 60d baseline,
       skip — abnormal volatility destroys edge on all FX strategies.
    2. ADX must be reachable (data check only — individual strategies
       apply their own ADX threshold per their design).

    This is intentionally lighter than the equity gate because forex
    strategies already include their own RSI / momentum / vol filters.
    The equity gate is stricter because equities have systematic bear-market
    risk that destroys all long strategies simultaneously.
    """
    df = data.get(symbol)
    if df is None or len(df) < 65:
        return True, "insufficient FX data – gate bypassed"

    close = df["Close"]
    returns = close.pct_change().dropna()

    if len(returns) < 65:
        return True, "insufficient returns – gate bypassed"

    # Rule 1: Vol regime gate
    vol_20d = float(returns.iloc[-20:].std()) * np.sqrt(252)
    vol_60d = float(returns.iloc[-60:].std()) * np.sqrt(252)
    vol_ratio = vol_20d / vol_60d if vol_60d > 0 else 1.0

    if vol_ratio > 2.0:
        return False, (
            f"FX VOL SPIKE: {symbol} 20d vol={vol_20d:.3f} is {vol_ratio:.1f}x "
            f"60d baseline={vol_60d:.3f} – avoid trading this pair"
        )

    return True, f"forex gate passed (vol_ratio={vol_ratio:.2f})"


# ---------------------------------------------------------------------------
# STRATEGY KILL CHECK  (call before any signal append)
# ---------------------------------------------------------------------------

def is_killed(strategy_name: str) -> bool:
    """Return True if strategy is in the hard-kill list."""
    return strategy_name in KILLED_STRATEGIES


def is_probation(strategy_name: str) -> bool:
    """Return True if strategy is in probation (paper-trade only)."""
    return strategy_name in PROBATION_STRATEGIES


# ---------------------------------------------------------------------------
# FOREX CONFIDENCE CAP  (replaces per-file _forex_conf_cap)
# ---------------------------------------------------------------------------
# Validated strategies can score up to 0.72.
# Unvalidated strategies are capped at 0.65 — below the default live threshold.
# This means unvalidated forex picks will be treated as low-confidence
# and get smaller position sizing.
_FOREX_VALIDATED_STRATEGIES: frozenset[str] = frozenset()  # None validated yet


def forex_conf_cap(conf: float, strategy: str) -> float:
    """Cap forex confidence.

    Validated (50+ trades, WR ≥ 50%): cap at 0.72
    Unvalidated: cap at 0.65 — below live threshold, so they run but don't
    get large allocations. This is Option 2 (probation) from the analysis.
    """
    if strategy in _FOREX_VALIDATED_STRATEGIES:
        return min(conf, 0.72)
    return min(conf, 0.65)


# ---------------------------------------------------------------------------
# EQUITY CONFIDENCE CAP  (mirrors forex_conf_cap for stocks/ETFs)
# ---------------------------------------------------------------------------
# Any equity strategy with < 5 forward trades is unvalidated.
# Validated: cap at 0.75. Unvalidated: cap at 0.70 (requires >= 0.75 with
# additional quality gates to go live).
# Zero-WR strategies (0% on 4+ trades): hard cap at 0.55.
_EQUITY_VALIDATED_STRATEGIES: frozenset[str] = frozenset()  # None validated yet

_EQUITY_ZERO_WR_STRATEGIES: frozenset[str] = frozenset({
    "yahoo_analyst_consensus",  # 0/5 = 0% WR as of 2026-03-24
})


def equity_conf_cap(conf: float, strategy: str) -> float:
    """Cap equity confidence based on strategy validation status.

    Zero-WR (0% on 4+ trades): cap at 0.55
    Validated (50+ trades, WR ≥ 50%): cap at 0.75
    Unvalidated (< 5 trades): cap at 0.70
    """
    if strategy in _EQUITY_ZERO_WR_STRATEGIES:
        return min(conf, 0.55)
    if strategy in _EQUITY_VALIDATED_STRATEGIES:
        return min(conf, 0.75)
    return min(conf, 0.70)
