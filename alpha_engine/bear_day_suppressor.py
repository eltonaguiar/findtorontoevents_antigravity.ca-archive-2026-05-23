"""Bear-day suppressor for LONG-only goldmine strategies.

Background
----------
Peer convergence (claude:peer-convergence-2026-04-11T18:15Z) confirmed the
"goldmine" strategies are real on aggregate:
  st_fear_greed_contrarian   PF 15.11  WR 86.1%  n=238
  st_obv_support_divergence  PF  4.44  WR 73.5%  n=68
  st_multi_day_momentum      PF 11.33  WR 76.5%  n=51

BUT they have acute single-day bear-day risk because they are LONG-only.
Per-day breakdown of st_fear_greed_contrarian WR shows the bimodal collapse:
  04-05: 92.2%
  04-06: 93.3%
  04-07: 11.1%   ← bear-day blowup
  04-08: 83.0%

The right deployment shape is PROVEN-with-bear-day-suppressor, NOT WATCH.
This module provides a single function `is_bear_day(market_ctx)` that the
HC filter / scanner can call to suppress new LONG entries on bear days.

A "bear day" is defined as ANY of these conditions:
  1. BTC daily change < -3.0% (capitulation candle)
  2. BTC 4h trend RED (last 4h close < 4h close 6 bars ago, i.e. last 24h)
     AND fear_greed > 60 (greed → bearish for contrarian strategies)
  3. crypto fear_greed_value <= 20 (extreme fear) — actually a CONTRARIAN
     buy zone, NOT bear-day; this is here to NOTE that the suppressor
     does NOT trigger in extreme fear
  4. BTC 1d change < -1.5% AND VIX > 30 (TradFi panic spillover)

Usage:
    from alpha_engine.bear_day_suppressor import is_bear_day, suppress_long_signals

    if is_bear_day(market_ctx):
        signals = suppress_long_signals(signals, market_ctx)

The output `signals` will have any LONG-direction signals tagged with
`_bear_day_suppressed: True` and `confidence` reduced to 0.0 so they fail
downstream confidence-floor gates.

Stdlib only. Designed to be called once per scanner run.
"""
from __future__ import annotations
import json
import os
from datetime import datetime, timezone
from typing import Any


def _safe_float(v, default: float = 0.0) -> float:
    try:
        f = float(v)
        if f != f:  # NaN check
            return default
        return f
    except (TypeError, ValueError):
        return default


def is_bear_day(market_ctx: dict[str, Any] | None = None) -> tuple[bool, str]:
    """Return (is_bear, reason) based on market context.

    market_ctx is the dict the scanner builds with at minimum:
      - btc_daily_change_pct (float, -3.5 means -3.5%)
      - btc_4h_change_pct    (float, last 24h trailing)
      - fear_greed_value     (int, 0-100)
      - vix_value            (float, optional)

    Returns False if market_ctx is missing required fields (fail-open).
    """
    if not market_ctx or not isinstance(market_ctx, dict):
        return False, "no market context (fail-open)"

    btc_d = _safe_float(market_ctx.get("btc_daily_change_pct"), 0.0)
    btc_4h = _safe_float(market_ctx.get("btc_4h_change_pct"), 0.0)
    fg = _safe_float(market_ctx.get("fear_greed_value"), 50.0)
    vix = _safe_float(market_ctx.get("vix_value"), 0.0)

    # Condition 1: BTC capitulation candle
    if btc_d < -3.0:
        return True, f"BTC daily {btc_d:.2f}% < -3.0% (capitulation)"

    # Condition 2: BTC 4h red AND market in greed (contrarian killer)
    if btc_4h < -1.0 and fg > 60:
        return True, f"BTC 4h {btc_4h:.2f}% red + fear_greed {fg:.0f} > 60 (greed-zone bearish)"

    # Condition 4: TradFi panic spillover
    if vix > 30 and btc_d < -1.5:
        return True, f"VIX {vix:.1f} > 30 + BTC daily {btc_d:.2f}% < -1.5% (panic spillover)"

    return False, "no bear-day conditions triggered"


def suppress_long_signals(
    signals: list[dict],
    market_ctx: dict | None = None,
    suppress_strategies: list[str] | None = None,
) -> list[dict]:
    """Tag LONG signals with _bear_day_suppressed and zero their confidence.

    If suppress_strategies is None, ALL LONG signals are suppressed.
    If a list, only signals from those strategies are suppressed (use to
    target only the goldmine LONG-only strategies and leave others alone).

    Returns the same list (mutated in place).
    """
    is_bear, reason = is_bear_day(market_ctx)
    if not is_bear:
        return signals

    target_strats = set(suppress_strategies) if suppress_strategies else None

    for sig in signals:
        direction = str(sig.get("direction") or sig.get("signal_type") or "").upper()
        if direction not in ("LONG", "BUY"):
            continue
        if target_strats:
            strat = str(sig.get("strategy", "")).lower()
            if not any(t in strat for t in (s.lower() for s in target_strats)):
                continue

        sig["_bear_day_suppressed"] = True
        sig["_bear_day_reason"] = reason
        sig["_pre_bear_confidence"] = sig.get("confidence", 0)
        sig["confidence"] = 0.0

    return signals


# Default goldmine strategies that are LONG-only and need bear-day protection
# Per opus-hc-audit / peer convergence 2026-04-11
GOLDMINE_LONG_ONLY_STRATEGIES = [
    "st_fear_greed_contrarian",
    "st_obv_support_divergence",
    "st_multi_day_momentum",
    "st_rsi_momentum_confluence",  # 96% -> 28.6% Q4 collapse, also LONG-only
    "strong consensus",  # 71% -> 27% Q4 collapse
]


def suppress_goldmine_longs(signals: list[dict], market_ctx: dict | None = None) -> list[dict]:
    """Convenience wrapper: suppress LONG signals from the known goldmine
    strategies on bear days. Use this from the scanner.
    """
    return suppress_long_signals(signals, market_ctx, GOLDMINE_LONG_ONLY_STRATEGIES)


# ---------------------------------------------------------------------------
# Cached market_ctx loader (for use at quality_gates.py publish boundary)
# ---------------------------------------------------------------------------
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_market_ctx_from_cache() -> dict:
    """Build market_ctx dict by reading cached JSON files.

    Used by audit_trail/quality_gates.py:passes_active_gate at the publish
    boundary so the bear-day check works without scanner.py plumbing.

    Reads (best-effort, fail-open):
      - alpha_engine/data/feargreed_cache.json -> fear_greed_value
      - alpha_engine/data/regime_report.json   -> btc_price (for change calc)
      - alpha_engine/data/fast_regime.json     -> regime label, fgi cross-check

    Missing fields are left out — is_bear_day handles missing fields
    fail-open (returns False so picks aren't suppressed).

    Note: btc_daily_change_pct and btc_4h_change_pct are NOT directly cached.
    The function returns what it can. Without those fields, is_bear_day will
    only fire on the VIX panic spillover path (also unlikely without VIX
    cached). This is a conservative initial wire-in — wider triggers require
    scanner-side market_ctx plumbing which is the next step after this.
    """
    ctx: dict = {}
    try:
        fp = os.path.join(_REPO_ROOT, "alpha_engine", "data", "feargreed_cache.json")
        if os.path.exists(fp):
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            cur = d.get("current")
            if cur is not None:
                ctx["fear_greed_value"] = float(cur)
    except Exception:
        pass

    try:
        fp = os.path.join(_REPO_ROOT, "alpha_engine", "data", "regime_report.json")
        if os.path.exists(fp):
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            # btc_price is here but no daily change. Skip for now.
            # btc_trend FLAT/UP/DOWN can be a coarse proxy.
            trend = d.get("btc_trend", "")
            if trend == "DOWN":
                # Coarse proxy: trend down → conservative -2% daily change estimate
                ctx.setdefault("btc_daily_change_pct", -2.0)
            elif trend == "UP":
                ctx.setdefault("btc_daily_change_pct", 1.0)
            else:
                ctx.setdefault("btc_daily_change_pct", 0.0)
    except Exception:
        pass

    try:
        fp = os.path.join(_REPO_ROOT, "alpha_engine", "data", "fast_regime.json")
        if os.path.exists(fp):
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            # If fast_regime explicitly says BEAR with high confidence, treat
            # btc_4h as bearish enough for the greed-bear divergence check
            if d.get("regime", "").upper() == "BEAR" and float(d.get("confidence", 0)) >= 0.6:
                ctx.setdefault("btc_4h_change_pct", -1.5)
            # Cross-check fgi from this file too
            if "fear_greed_value" not in ctx and d.get("fgi") is not None:
                ctx["fear_greed_value"] = float(d["fgi"])
    except Exception:
        pass

    return ctx


def is_dangerous_for_long_only_at_gate() -> tuple[bool, str]:
    """Convenience wrapper for quality_gates.py:passes_active_gate.

    Loads market_ctx from cache and runs is_bear_day. Designed to be called
    once per scanner run (gate is invoked many times, but loader is cheap).
    """
    ctx = load_market_ctx_from_cache()
    return is_bear_day(ctx)


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Test cases
    cases = [
        ({"btc_daily_change_pct": -3.5, "fear_greed_value": 50}, True),
        ({"btc_daily_change_pct": -2.0, "btc_4h_change_pct": -1.5, "fear_greed_value": 70}, True),
        ({"btc_daily_change_pct": -0.5, "btc_4h_change_pct": 0.5, "fear_greed_value": 50}, False),
        ({"btc_daily_change_pct": -2.0, "vix_value": 35}, True),
        ({}, False),
        (None, False),
    ]
    for ctx, expected in cases:
        result, reason = is_bear_day(ctx)
        status = "OK" if result == expected else "FAIL"
        print(f"[{status}] ctx={ctx}: bear={result} (expected {expected}) reason={reason}")

    # Suppression test
    sigs = [
        {"strategy": "st_fear_greed_contrarian", "direction": "LONG", "confidence": 0.85, "symbol": "BTCUSDT"},
        {"strategy": "st_short_strategy", "direction": "SHORT", "confidence": 0.80, "symbol": "BTCUSDT"},
        {"strategy": "other_long", "direction": "LONG", "confidence": 0.75, "symbol": "ETHUSDT"},
    ]
    bear_ctx = {"btc_daily_change_pct": -3.5, "fear_greed_value": 50}
    out = suppress_goldmine_longs(sigs, bear_ctx)
    print(f"\nSuppression test (bear day):")
    for s in out:
        print(f"  {s.get('strategy'):30s} dir={s.get('direction'):5s} conf={s.get('confidence')} suppressed={s.get('_bear_day_suppressed', False)}")
