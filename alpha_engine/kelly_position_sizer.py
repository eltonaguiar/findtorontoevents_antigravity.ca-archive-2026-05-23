#!/usr/bin/env python3
"""
Kelly Criterion Position Sizer with Volatility Scaling + Correlation Penalty
=============================================================================
Cross-AI consensus (Kimi + Grok + ChatGPT): Half-Kelly + vol scaling + correlation adjustment.

Computes optimal position size per pick based on:
  1. Half-Kelly fraction from per-strategy win rate and avg win/loss
  2. Inverse volatility scaling (target 15% annualized vol)
  3. Correlation penalty (reduce when holding 3+ BTC-correlated alts)

Wired into production_scanner.py after quality gates, before writing picks.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Data paths for strategy statistics
# ---------------------------------------------------------------------------
_DATA_DIR = Path(__file__).resolve().parent / "data"
_TRUST_ADJUSTMENTS_PATH = _DATA_DIR / "trust_adjustments.json"
_DASHBOARD_PAYLOAD_PATH = Path(__file__).resolve().parent.parent / "audit_trail" / "data" / "dashboard_payload.json"

# BTC-correlated altcoins (typical 0.6-0.8 correlation with BTC)
BTC_CORRELATED_SYMBOLS = {
    "ETHUSDT", "SOLUSDT", "BNBUSDT", "ADAUSDT", "DOTUSDT",
    "LINKUSDT", "AVAXUSDT", "MATICUSDT", "NEARUSDT", "ATOMUSDT",
    "APTUSDT", "ARBUSDT", "OPUSDT", "SUIUSDT", "INJUSDT",
}

# Default portfolio value (used when not specified)
DEFAULT_PORTFOLIO_VALUE = 10000


# ---------------------------------------------------------------------------
# 1. Kelly Fraction Calculator
# ---------------------------------------------------------------------------

def kelly_fraction(win_rate: float, avg_win_pct: float, avg_loss_pct: float) -> float:
    """Compute Half-Kelly fraction for position sizing.

    Full Kelly is too aggressive for crypto (fat tails, correlated drawdowns).
    Half-Kelly preserves ~75% of growth rate with ~50% less drawdown.

    Args:
        win_rate: Historical win rate (0.0 - 1.0)
        avg_win_pct: Average winning trade return as decimal (e.g., 0.05 = 5%)
        avg_loss_pct: Average losing trade loss as decimal (e.g., 0.03 = 3%)

    Returns:
        Half-Kelly fraction clamped to [0.5%, 2%] of portfolio
    """
    if avg_loss_pct == 0:
        return 0.02  # default 2% when no loss data

    b = avg_win_pct / abs(avg_loss_pct)  # win/loss ratio (reward-to-risk)
    p = win_rate
    q = 1 - p

    # Kelly formula: f* = (bp - q) / b
    kelly = (b * p - q) / b
    half_kelly = kelly / 2

    # Clamp: min 0.5% (always have skin in the game), max 2% (hard cap per IC audit)
    # Changed from 5% to 2% to prevent ENJ-style catastrophic allocation (2026-03-24)
    return max(0.005, min(0.02, half_kelly))


# ---------------------------------------------------------------------------
# 2. Volatility Scaling
# ---------------------------------------------------------------------------

def vol_adjusted_size(base_size: float, current_atr_pct: float,
                      target_vol: float = 0.15,
                      min_scale: float | None = None) -> float:
    """Scale position by inverse volatility to normalize risk across assets.

    High-vol assets get smaller positions, low-vol assets get larger.
    Target: 15% annualized volatility contribution per position.

    Args:
        base_size: Base position size in dollars
        current_atr_pct: Current ATR as percentage of price (e.g., 0.03 = 3%)
        target_vol: Target annualized volatility (default 15%)
        min_scale: Minimum scale floor. Default reads
            KELLY_VOL_MIN_SCALE env var (fallback 0.05). Was hard-coded
            0.25 before 2026-05-03 — that clamp prevented effective MDD
            reduction on high-vol crypto: a 162% realized vol asset
            needs ~0.092x scaling for 15% target, but old 0.25x floor
            left residual portfolio vol ~40% and MDD ~60% (vs projected
            9-25% per reports/audit_vol_targeting_clamp_2026_04_28.md).

    Returns:
        Volatility-adjusted position size (min_scale to 2.0x of base).

    Rollback: KELLY_VOL_MIN_SCALE=0.25 restores pre-2026-05-03 behavior.
    """
    # Annualize daily ATR% (crypto trades 365 days)
    realized_vol = current_atr_pct * math.sqrt(365)
    if realized_vol <= 0:
        return base_size

    if min_scale is None:
        try:
            min_scale = float(os.environ.get("KELLY_VOL_MIN_SCALE", "0.05"))
        except (TypeError, ValueError):
            min_scale = 0.05
    # Safety bounds on min_scale itself: never below 0.01 (1% of base — still
    # has skin in game) and never above 1.0 (no scaling = degenerate).
    min_scale = max(0.01, min(1.0, min_scale))

    vol_scale = target_vol / realized_vol
    # Clamp: never less than min_scale, never more than 2x (overleveraged).
    return base_size * max(min_scale, min(2.0, vol_scale))


# ---------------------------------------------------------------------------
# 3. Correlation Penalty
# ---------------------------------------------------------------------------

def correlation_adjusted_size(base_size: float, symbol: str,
                              active_picks: list[dict]) -> float:
    """Reduce position size when portfolio is concentrated in correlated assets.

    When holding 3+ BTC-correlated altcoins, halve new correlated position sizes.
    This prevents drawdown amplification during BTC selloffs.

    Args:
        base_size: Current position size in dollars
        symbol: Symbol being sized
        active_picks: List of currently active picks

    Returns:
        Correlation-adjusted position size
    """
    n_correlated = sum(
        1 for p in active_picks
        if p.get("symbol") in BTC_CORRELATED_SYMBOLS
    )
    if symbol in BTC_CORRELATED_SYMBOLS and n_correlated >= 3:
        return base_size * 0.5  # halve size when 3+ correlated positions active
    return base_size


def _dd_halt_enabled() -> bool:
    return str(os.getenv("KELLY_DD_HALT_ENABLED", "0")).strip().lower() in ("1", "true", "yes", "on")


def _dd_halt_threshold() -> float:
    raw = os.getenv("KELLY_DD_HALT_MAX", "0.30")
    try:
        v = float(raw)
    except (TypeError, ValueError):
        v = 0.30
    return max(0.01, min(0.95, v))


def _extract_rolling_dd_30d(pick: dict) -> float | None:
    extra = pick.get("extra")
    candidates = []
    if isinstance(extra, dict):
        candidates.extend([
            extra.get("rolling_dd_30d"),
            extra.get("drawdown_30d"),
            extra.get("dd_30d"),
        ])
    candidates.extend([pick.get("rolling_dd_30d"), pick.get("drawdown_30d"), pick.get("dd_30d")])
    for v in candidates:
        if v is None:
            continue
        try:
            f = abs(float(v))
        except (TypeError, ValueError):
            continue
        # Accept both decimal (0.32) and percent-point style (32.0)
        if f > 1.0:
            f = f / 100.0
        return f
    return None


def _hyro_overlay_enabled() -> bool:
    return str(os.getenv("HYRO_RISK_SIZER_ENABLED", "0")).strip().lower() in ("1", "true", "yes", "on")


def _apply_hyro_risk_sizer(pick: dict, sized_usd: float, portfolio_value: float) -> float:
    """Optional conservative cap from tools.hyrotrader_risk_sizer."""
    if not _hyro_overlay_enabled():
        return sized_usd
    repo_root = Path(__file__).resolve().parent.parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    import logging
    _logger = logging.getLogger(__name__)
    try:
        from tools.hyrotrader_risk_sizer import size_pick
    except Exception as e:
        _logger.warning(
            "Hyro overlay disabled, falling back to legacy Kelly sizing "
            "(import failed: %s: %s)",
            type(e).__name__, e,
        )
        return sized_usd

    direction = str(pick.get("direction") or pick.get("signal_type") or "LONG").upper()
    wr = float(pick.get("strat_fwd_wr") or 0.0)
    if wr > 1.0:
        wr = wr / 100.0
    try:
        hyro = size_pick(
            pick,
            account_balance=portfolio_value,
            target_risk_pct=float(os.getenv("HYRO_TARGET_RISK_PCT", "0.75") or 0.75),
            todays_realized_pnl_pct=float(os.getenv("HYRO_TODAY_PNL_PCT", "0.0") or 0.0),
            win_rate_est=max(0.0, min(1.0, wr)) if wr > 0 else None,
            avg_win_pct=float(pick.get("avg_win_pct") or 2.5),
            avg_loss_pct=float(pick.get("avg_loss_pct") or 1.0),
        )
        if not hyro.get("passed", True):
            pick["hyro_reject_reasons"] = hyro.get("reject_reasons", [])
            return 0.0
        hyro_size = float(hyro.get("size_usd") or sized_usd)
        pick["hyro_size_usd"] = round(hyro_size, 2)
        pick["hyro_rationale"] = hyro.get("rationale")
        return min(sized_usd, hyro_size)
    except Exception as e:
        _logger.warning(
            "Hyro overlay disabled, falling back to legacy Kelly sizing "
            "(size_pick failed: %s: %s)",
            type(e).__name__, e,
        )
        return sized_usd


# ---------------------------------------------------------------------------
# 4. Strategy Stats Loader
# ---------------------------------------------------------------------------

def _load_strategy_stats() -> dict:
    """Load per-strategy performance stats from trust_adjustments.json.

    Falls back to dashboard_payload.json if trust file unavailable.
    Returns dict keyed by strategy name with win_rate, avg_win_pct, avg_loss_pct.
    """
    stats = {}

    # Primary source: trust_adjustments.json (has wr_last10, avg_pnl per strategy)
    if _TRUST_ADJUSTMENTS_PATH.exists():
        try:
            with open(_TRUST_ADJUSTMENTS_PATH) as f:
                data = json.load(f)
            adjustments = data.get("strategy_adjustments", data)
            for strat_name, info in adjustments.items():
                wr = info.get("wr_last10") or info.get("wr_last20") or 0.5
                avg_pnl = info.get("avg_pnl", 0.0)
                # Estimate avg_win and avg_loss from avg_pnl and win_rate
                # If avg_pnl > 0, assume wins are larger; if < 0, losses dominate
                if wr > 0 and wr < 1:
                    # avg_pnl = wr * avg_win - (1-wr) * avg_loss
                    # Assume symmetric starting point, then adjust
                    avg_win = max(abs(avg_pnl) * 1.5, 0.03) if avg_pnl >= 0 else 0.02
                    avg_loss = max(abs(avg_pnl) * 0.8, 0.02) if avg_pnl >= 0 else max(abs(avg_pnl), 0.03)
                else:
                    avg_win = 0.05
                    avg_loss = 0.03

                stats[strat_name] = {
                    "win_rate": wr,
                    "avg_win_pct": avg_win,
                    "avg_loss_pct": avg_loss,
                    "total_trades": info.get("total_trades", 0),
                }
        except Exception as e:
            print(f"  [KELLY] Could not load trust_adjustments.json: {e}")

    # Secondary source: dashboard_payload.json
    if not stats and _DASHBOARD_PAYLOAD_PATH.exists():
        try:
            with open(_DASHBOARD_PAYLOAD_PATH) as f:
                data = json.load(f)
            for strat in data.get("strategies", []):
                name = strat.get("name", "")
                if name:
                    stats[name] = {
                        "win_rate": strat.get("win_rate", 0.5),
                        "avg_win_pct": strat.get("avg_win_pct", 0.05),
                        "avg_loss_pct": strat.get("avg_loss_pct", 0.03),
                        "total_trades": strat.get("total_trades", 0),
                    }
        except Exception as e:
            print(f"  [KELLY] Could not load dashboard_payload.json: {e}")

    return stats


# ---------------------------------------------------------------------------
# 5. Master Position Sizer
# ---------------------------------------------------------------------------

def compute_position_size(pick: dict, strategy_stats: dict,
                          active_picks: list[dict],
                          portfolio_value: float = DEFAULT_PORTFOLIO_VALUE) -> float:
    """Compute optimal position size using Kelly + volatility + correlation.

    Args:
        pick: The pick dict (must have 'symbol', 'strategy', 'extra.atr_pct')
        strategy_stats: Per-strategy stats dict {win_rate, avg_win_pct, avg_loss_pct}
        active_picks: All currently active picks (for correlation check)
        portfolio_value: Total portfolio value in USD

    Returns:
        Position size in USD, clamped to [50, 2% of portfolio]
    """
    wr = strategy_stats.get("win_rate", 0.50)
    avg_win = strategy_stats.get("avg_win_pct", 0.05)
    avg_loss = strategy_stats.get("avg_loss_pct", 0.03)

    # Step 1: Kelly fraction
    kf = kelly_fraction(wr, avg_win, avg_loss)
    base_size = portfolio_value * kf

    # Step 2: Volatility scaling
    atr_pct = pick.get("extra", {}).get("atr_pct") or pick.get("atr_pct") or 0.03
    sized = vol_adjusted_size(base_size, atr_pct)

    # Step 3: Correlation penalty
    symbol = pick.get("symbol", "")
    sized = correlation_adjusted_size(sized, symbol, active_picks)

    # Apply sizing_multiplier from soft gates (drawdown, volume, sector concentration)
    # These gates write sizing_multiplier instead of modifying confidence (C1 fix)
    _sizing_mult = float(pick.get("sizing_multiplier", 1.0) or 1.0)
    if _sizing_mult < 1.0:
        sized = sized * _sizing_mult

    # Optional hard-halt for severe 30d rolling drawdown. Kept behind env flag.
    dd30 = _extract_rolling_dd_30d(pick)
    if _dd_halt_enabled() and dd30 is not None and dd30 >= _dd_halt_threshold():
        pick["dd_halt_triggered"] = True
        pick["dd_halt_30d"] = round(dd30, 4)
        return 0.0

    # Hard limits: min $50 (meaningful trade), max 2% of portfolio (hard cap per IC audit)
    # Changed from 5% to 2% to prevent ENJ-style catastrophic allocation (2026-03-24)
    sized = round(max(50, min(portfolio_value * 0.02, sized)), 2)
    sized = _apply_hyro_risk_sizer(pick, sized, portfolio_value)
    return round(sized, 2)


# ---------------------------------------------------------------------------
# 6. Batch Sizer (called from production_scanner.py)
# ---------------------------------------------------------------------------

def apply_kelly_sizing(picks: list[dict],
                       portfolio_value: float = DEFAULT_PORTFOLIO_VALUE) -> list[dict]:
    """Apply Kelly position sizing to all active picks.

    Loads strategy stats, computes per-pick position size, and annotates each
    pick with 'position_size' and 'kelly_fraction' fields.

    Args:
        picks: List of active pick dicts
        portfolio_value: Total portfolio value in USD

    Returns:
        The same list with position_size and kelly_fraction added to each pick
    """
    strategy_stats_db = _load_strategy_stats()
    sized_count = 0

    for pick in picks:
        strategy_name = pick.get("strategy", "")

        # Look up strategy-specific stats, fall back to defaults
        strat_stats = strategy_stats_db.get(strategy_name, {
            "win_rate": 0.50,
            "avg_win_pct": 0.05,
            "avg_loss_pct": 0.03,
        })

        # Compute Kelly fraction for annotation
        wr = strat_stats.get("win_rate", 0.50)
        avg_win = strat_stats.get("avg_win_pct", 0.05)
        avg_loss = strat_stats.get("avg_loss_pct", 0.03)
        kf = kelly_fraction(wr, avg_win, avg_loss)

        # Compute full position size
        pos_size = compute_position_size(
            pick, strat_stats, picks, portfolio_value
        )

        pick["position_size"] = pos_size
        pick["kelly_fraction"] = round(kf, 4)

        # Confidence-adjusted sizing via model calibration (uncertainty penalty)
        # If model_calibration is available, reduce size by (1 - uncertainty)
        try:
            from model_calibration import get_calibrated_confidence
            cal_info = get_calibrated_confidence(pick)
            sizing_mult = cal_info.get("sizing_multiplier", 1.0)
            if sizing_mult < 1.0:
                pick["position_size"] = round(pos_size * sizing_mult, 2)
                pick["sizing_multiplier"] = round(sizing_mult, 4)
                pick["calibrated_probability"] = cal_info.get("calibrated_probability")
        except ImportError:
            pass
        except Exception:
            pass

        sized_count += 1

    total_allocated = sum(p.get("position_size", 0) for p in picks)
    print(f"  [KELLY] Sized {sized_count} picks | "
          f"Total allocated: ${total_allocated:,.0f} / ${portfolio_value:,.0f} "
          f"({total_allocated/portfolio_value*100:.1f}%)")

    # Warn if over-allocated
    if total_allocated > portfolio_value:
        print(f"  [KELLY] WARNING: Over-allocated by "
              f"${total_allocated - portfolio_value:,.0f} -- "
              f"consider reducing portfolio exposure")

    return picks
