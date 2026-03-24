#!/usr/bin/env python3
"""
ALPHA_ENGINE -- Elite Scorer
==============================
Computes a composite quality score for each pick that combines:
  - ML replacement score (0-18 pts) -- rule-based, halved from 35 per Method 4 backtest
  - Forward-validated win rate (0-30 pts)
  - Source system tier (0-20 pts)
  - Confluence PENALTY (-3 to 0 pts) -- ANTI-PREDICTIVE per audit (34% WR, herding)
  - Position performance (0-10 pts)
  - Risk:Reward ratio (0-5 pts)
  - Monte Carlo: DISABLED (always 0) -- ANTI-PREDICTIVE per audit (10% WR)
  - Leverage Safety (0-10 pts) -- BEST PREDICTOR (67% WR, +1.21% P/L), capped at 10
  - Volume confirmation (0-5 pts) -- enhanced thresholds
  - Signal quality (0-10 pts)
  - Regime bonus (0-5 pts) -- direction-aware (LONG in bull, SHORT in bear)
  - Regime+misalignment cap: adverse regime + misaligned = max 65
  - Directional concentration penalty (-5 pts if ALL picks same direction)
  - Meta-label (-5 to +3 pts)
  - Hindsight winner bonus (0-3 pts) -- from winner_patterns.json
  - Skyrocket potential bonus (0-5 pts) -- from skyrocket_detector alerts
  - Proven strategy bonus (0-10 pts) -- academically backed OOS strategies
  - Strategy track record (-5 to +20 pts) -- actual closed-pick WR, doubled per Method 4 backtest
  - Super signal cap: unproven "super" strategies capped at 70

Top picks (95+) should be genuinely elite: proven strategy, strong leverage
safety profile, good forward win rate.

Usage:
  from elite_scorer import compute_elite_score, enrich_picks_with_elite_score
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Risk-warning symbol lookup (built once from config.CRYPTO_SYMBOLS)
# Symbols with risk_warning in config get a scoring penalty.
# ---------------------------------------------------------------------------
_RISK_WARNING_SYMBOLS: dict[str, str] = {}
try:
    from config import CRYPTO_SYMBOLS
    for _key, _meta in CRYPTO_SYMBOLS.items():
        _rw = _meta.get("risk_warning", "")
        if _rw:
            _binance = (_meta.get("binance") or "").upper()
            _yf = _key.upper().replace("-USD", "USDT")
            if _binance:
                _RISK_WARNING_SYMBOLS[_binance] = _rw
            _RISK_WARNING_SYMBOLS[_yf] = _rw
except ImportError:
    pass


# ---------------------------------------------------------------------------
# Indicator predictive power cache (loaded once, refreshed every hour)
# ---------------------------------------------------------------------------
_indicator_pp_cache: dict = {}
_indicator_pp_cache_time: float = 0.0


def load_indicator_predictive_power(data_dir: Optional[str | Path] = None) -> dict:
    """
    Load indicator_predictive_power.json with 1-hour in-memory cache.

    Returns the full JSON dict with keys: indicators, recommendations, etc.
    Returns empty dict if file is missing or unreadable.
    """
    global _indicator_pp_cache, _indicator_pp_cache_time

    now = time.time()
    if _indicator_pp_cache and (now - _indicator_pp_cache_time) < 3600:
        return _indicator_pp_cache

    if data_dir is None:
        data_dir = Path(__file__).resolve().parent / "data"
    else:
        data_dir = Path(data_dir)

    try:
        pp_path = data_dir / "indicator_predictive_power.json"
        if pp_path.exists():
            with open(pp_path, encoding="utf-8") as f:
                _indicator_pp_cache = json.load(f)
            _indicator_pp_cache_time = now
        else:
            _indicator_pp_cache = {}
    except Exception as e:
        print(f"  [ELITE] indicator_predictive_power.json load warning: {e}")
        _indicator_pp_cache = {}

    return _indicator_pp_cache


def compute_technical_confirmation_score(pick: dict, pp_data: Optional[dict] = None) -> tuple[int, dict]:
    """
    Compute technical confirmation score from indicator correlation findings.

    Uses indicator_predictive_power.json to:
      1. Apply fixed rules for key indicators (vwap, candles, atr, stoch, rsi2)
      2. Apply dynamic self-tuning rules from recommendations

    Returns (score, breakdown_detail) where:
      - score is clamped to [-5, +9] for fixed rules
      - dynamic mode adds up to +2 per boost, -3 per block (medium/strong only)
      - total clamped to [-5, +9]
    """
    detail: dict = {}
    extra = pick.get("extra", {}) or {}
    # Also check top-level keys (some enrichers write directly to pick)
    direction = str(pick.get("direction", "") or pick.get("signal_type", "") or "").upper()

    fixed_pts = 0

    # --- 1. VWAP deviation: above median = +3 pts ---
    vwap_dev = extra.get("vwap_deviation_pct", pick.get("vwap_deviation_pct"))
    if vwap_dev is not None:
        try:
            vwap_dev = float(vwap_dev)
            median_vwap = -3.9571  # default
            if pp_data and "indicators" in pp_data:
                ind = pp_data["indicators"].get("vwap_deviation_pct", {})
                median_vwap = float(ind.get("median_value", median_vwap))
            if vwap_dev >= median_vwap:
                fixed_pts += 3
                detail["vwap_deviation_boost"] = 3
        except (ValueError, TypeError):
            pass

    # --- 2. Consecutive candles aligned with direction: +2 pts ---
    consec = extra.get("consecutive_candles", pick.get("consecutive_candles"))
    if consec is not None:
        try:
            consec = float(consec)
            aligned = False
            if direction in ("LONG", "BUY") and consec > 0:
                aligned = True
            elif direction in ("SHORT", "SELL") and consec < 0:
                aligned = True
            if aligned:
                fixed_pts += 2
                detail["consecutive_candles_boost"] = 2
        except (ValueError, TypeError):
            pass

    # --- 3. ATR% high = volatile = penalty: -5 pts ---
    atr_pct = extra.get("atr_pct", pick.get("atr_pct"))
    if atr_pct is not None:
        try:
            atr_pct = float(atr_pct)
            atr_threshold = 0.9428  # default from JSON
            if pp_data and "indicators" in pp_data:
                ind = pp_data["indicators"].get("atr_pct", {})
                atr_threshold = float(ind.get("median_value", atr_threshold))
            if atr_pct > atr_threshold:
                fixed_pts -= 5
                detail["atr_pct_penalty"] = -5
        except (ValueError, TypeError):
            pass

    # --- 4. Stochastic oversold/overbought confirmation: +2 pts ---
    stoch_k = extra.get("stoch_k", pick.get("stoch_k"))
    stoch_d = extra.get("stoch_d", pick.get("stoch_d"))
    if stoch_k is not None:
        try:
            stoch_k_val = float(stoch_k)
            stoch_confirmed = False
            if direction in ("SHORT", "SELL") and stoch_k_val > 80:
                stoch_confirmed = True  # Overbought confirmation for short
            elif direction in ("LONG", "BUY") and stoch_k_val < 20:
                stoch_confirmed = True  # Oversold confirmation for long
            if stoch_confirmed:
                fixed_pts += 2
                detail["stoch_confirmation_boost"] = 2
        except (ValueError, TypeError):
            pass

    # --- 5. RSI(2) extreme oversold/overbought: +2 pts ---
    rsi_2 = extra.get("rsi_2", pick.get("rsi_2"))
    if rsi_2 is not None:
        try:
            rsi_2_val = float(rsi_2)
            rsi2_confirmed = False
            if direction in ("LONG", "BUY") and rsi_2_val < 10:
                rsi2_confirmed = True  # Extreme oversold for long
            elif direction in ("SHORT", "SELL") and rsi_2_val > 90:
                rsi2_confirmed = True  # Extreme overbought for short
            if rsi2_confirmed:
                fixed_pts += 2
                detail["rsi2_extreme_boost"] = 2
        except (ValueError, TypeError):
            pass

    # Clamp fixed component: max bonus +9, max penalty -5
    fixed_pts = max(-5, min(9, fixed_pts))

    # --- 6. DYNAMIC self-tuning from recommendations ---
    dynamic_pts = 0
    if pp_data and "recommendations" in pp_data:
        for rec in pp_data["recommendations"]:
            confidence = str(rec.get("confidence", "")).lower()
            if confidence not in ("medium", "strong"):
                continue  # Skip low-confidence recommendations

            indicator_name = rec.get("indicator", "")
            action = str(rec.get("action", "")).lower()
            threshold = rec.get("threshold")
            if threshold is None or not indicator_name:
                continue

            # Get indicator value from pick's extra dict or top-level
            ind_val = extra.get(indicator_name, pick.get(indicator_name))
            if ind_val is None:
                continue

            try:
                ind_val = float(ind_val)
                threshold = float(threshold)
            except (ValueError, TypeError):
                continue

            if action == "boost" and ind_val >= threshold:
                dynamic_pts += 2
                detail[f"dynamic_boost_{indicator_name}"] = 2
            elif action == "block" and ind_val >= threshold:
                dynamic_pts -= 3
                detail[f"dynamic_block_{indicator_name}"] = -3

    total = fixed_pts + dynamic_pts
    # Final clamp: keep within [-5, +9] overall
    total = max(-5, min(9, total))
    detail["_fixed_pts"] = fixed_pts
    detail["_dynamic_pts"] = dynamic_pts
    detail["_total"] = total

    return total, detail


def _flatten_extra_json(pick: dict) -> dict:
    """
    Return a merged view of pick + extra_json fields.

    Many closed picks store important fields (kelly_fraction, risk_reward,
    forward_wr, forward_trades, convergence, etc.) inside the extra_json
    dict rather than at the top level.  This helper merges them so scoring
    functions can access all fields uniformly.
    """
    merged = dict(pick)
    ej = pick.get("extra_json")
    if isinstance(ej, str):
        try:
            ej = json.loads(ej)
        except (json.JSONDecodeError, TypeError):
            ej = None
    if isinstance(ej, dict):
        for k, v in ej.items():
            if k not in merged or merged[k] is None:
                merged[k] = v
    # Normalize direction: closed picks use signal_type, active use direction
    if not merged.get("direction") and not merged.get("side"):
        st = merged.get("signal_type", "")
        if st:
            merged["direction"] = st.upper()
    return merged


def compute_ml_replacement_score(pick: dict) -> int:
    """
    Rule-based replacement for the ML score component (0-18 pts).

    Halved from 35 to 18 per Method 4 backtest (2026-03-22):
    ML heuristic was over-weighted vs actual track record data.
    Confidence/Kelly/reputation are useful but should not dominate.

    Calibrated from 788 closed picks audit (2026-03-19):
      - Confidence >= 0.70: 80% WR (THE strongest predictor) -- up to 8 pts
      - Kelly fraction: winners avg 0.367 vs losers 0.086 -- up to 5 pts
      - Strategy reputation (win rate) -- up to 5 pts
    """
    score = 0

    # --- Confidence (strongest predictor: >=0.70 = 80% WR) ---
    conf = float(pick.get("confidence", 0) or 0)
    if conf >= 0.80:
        score += 8    # Very high confidence = highest tier (halved from 15)
    elif conf >= 0.70:
        score += 6    # 80% WR bracket (halved from 12)
    elif conf >= 0.60:
        score += 3    # Moderate (halved from 6)
    elif conf >= 0.50:
        score += 2    # Below sweet spot (halved from 3)
    # conf < 0.50 => 0 pts (10.2% WR -- nearly worthless)

    # --- Kelly fraction (winners avg 0.367 vs losers 0.086) ---
    kelly = float(pick.get("kelly_fraction", 0) or 0)
    if kelly >= 0.35:
        score += 5    # Strong Kelly = high edge (halved from 10)
    elif kelly >= 0.20:
        score += 3    # (halved from 6)
    elif kelly >= 0.10:
        score += 2    # (halved from 3)

    # --- Strategy reputation (forward win rate) ---
    strat_wr = float(pick.get("strategy_win_rate", 0) or 0)
    if strat_wr >= 0.65:
        score += 5    # (halved from 10)
    elif strat_wr >= 0.55:
        score += 3    # (halved from 6)
    elif strat_wr >= 0.45:
        score += 2    # (halved from 3)

    return min(score, 18)  # Cap at 18 (halved from 35, Method 4 backtest)


def load_monte_carlo_results(data_dir: Optional[str | Path] = None) -> dict:
    """
    Load Monte Carlo results and build a strategy -> results lookup.

    Returns dict mapping strategy_name -> {verdict, p_value, n_trades, ...}
    """
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent / "data"
    else:
        data_dir = Path(data_dir)

    mc_results = {}
    try:
        mc_path = data_dir / "monte_carlo_results.json"
        if mc_path.exists():
            with open(mc_path) as f:
                mc_data = json.load(f)
            # Primary: strategies dict (keyed by name)
            strategies = mc_data.get("strategies", {})
            for name, info in strategies.items():
                mc_results[name] = info
            # Also check strategy_rankings list (some entries may only be here)
            for r in mc_data.get("strategy_rankings", []):
                name = r.get("strategy", "")
                if name and name not in mc_results:
                    mc_results[name] = r
    except Exception as e:
        print(f"  [ELITE] Monte Carlo load warning: {e}")

    return mc_results


def load_strategy_performance(data_dir: Optional[str | Path] = None) -> dict:
    """Load strategy_performance.json for forward-test stats."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent / "data"
    else:
        data_dir = Path(data_dir)

    try:
        perf_path = data_dir / "strategy_performance.json"
        if perf_path.exists():
            with open(perf_path) as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def rebuild_strategy_performance(closed_picks_path: Optional[str | Path] = None) -> dict:
    """
    Build strategy_performance.json from closed_picks.json.

    Groups closed picks by strategy name, and for each strategy with 3+
    trades computes: closed_picks count, win_rate, avg_pnl, profit_factor.
    Saves the result to strategy_performance.json and returns it.
    """
    if closed_picks_path is None:
        closed_picks_path = Path(__file__).resolve().parent / "data" / "closed_picks.json"
    else:
        closed_picks_path = Path(closed_picks_path)

    perf_path = closed_picks_path.parent / "strategy_performance.json"

    if not closed_picks_path.exists():
        return {}

    try:
        with open(closed_picks_path, encoding="utf-8") as f:
            closed_picks = json.load(f)
    except Exception:
        return {}

    if not isinstance(closed_picks, list):
        return {}

    # Group PnLs by strategy
    strategy_pnls: dict[str, list[float]] = {}
    for pick in closed_picks:
        strat = pick.get("strategy") or ""
        if not strat:
            continue
        try:
            pnl = float(pick.get("pnl_pct", pick.get("final_pnl", pick.get("current_pnl", 0))) or 0)
        except (ValueError, TypeError):
            continue
        strategy_pnls.setdefault(strat, []).append(pnl)

    # Compute stats for strategies with 3+ trades
    performance: dict[str, dict] = {}
    for strat, pnls in strategy_pnls.items():
        if len(pnls) < 3:
            continue
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        gross_profit = sum(wins) if wins else 0.0
        gross_loss = abs(sum(losses)) if losses else 0.0
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (10.0 if gross_profit > 0 else 0.0)
        performance[strat] = {
            "closed_picks": len(pnls),
            "win_rate": round(len(wins) / len(pnls), 4),
            "avg_pnl": round(sum(pnls) / len(pnls), 4),
            "profit_factor": round(profit_factor, 4),
        }

    # Save
    try:
        with open(perf_path, "w", encoding="utf-8") as f:
            json.dump(performance, f, indent=2)
    except Exception as e:
        print(f"  [ELITE] Failed to save strategy_performance.json: {e}")

    return performance


def _normalize_copytrader_key(value: object) -> str:
    """Normalize copy trader strategy and trader labels for stable lookups."""
    return " ".join(str(value or "").strip().lower().split())


def _extract_copytrader_label(strategy_name: str) -> str:
    strategy_name = str(strategy_name or "")
    lower = strategy_name.lower()
    for prefix in ("clone_hl_copy_", "copy_hl_", "hs_"):
        if lower.startswith(prefix):
            return strategy_name[len(prefix):]
    return strategy_name


def _summarize_pnls(pnls: list[float]) -> dict:
    wins = sum(1 for pnl in pnls if pnl > 0)
    return {
        "trades": len(pnls),
        "wins": wins,
        "losses": len(pnls) - wins,
        "win_rate": wins / len(pnls) if pnls else 0.0,
        "avg_pnl": sum(pnls) / len(pnls) if pnls else 0.0,
    }


def load_copy_trader_scorebook(root_dir: Optional[str | Path] = None) -> dict:
    """Load tracked copy trader outcomes to calibrate clones/highscores/consensus."""
    if root_dir is None:
        root_dir = Path(__file__).resolve().parent.parent
    else:
        root_dir = Path(root_dir)

    ct_dir = root_dir / "copy_trader_intel" / "data"
    scorebook = {
        "by_strategy": {},
        "by_trader": {},
        "by_type": {},
        "variation": {},
    }

    try:
        history_path = ct_dir / "highscore_pick_history.json"
        if history_path.exists():
            with open(history_path, encoding="utf-8") as f:
                history_rows = json.load(f)

            strategy_pnls: dict[str, list[float]] = {}
            trader_pnls: dict[str, list[float]] = {}
            type_pnls: dict[str, list[float]] = {}

            for row in history_rows:
                try:
                    pnl = float(row.get("final_pnl", row.get("current_pnl", 0)) or 0)
                except (ValueError, TypeError):
                    continue

                strategy_key = _normalize_copytrader_key(row.get("strategy"))
                trader_key = _normalize_copytrader_key(
                    row.get("trader_label")
                    or _extract_copytrader_label(str(row.get("strategy", "")))
                )
                type_key = _normalize_copytrader_key(row.get("type_label"))

                if strategy_key:
                    strategy_pnls.setdefault(strategy_key, []).append(pnl)
                if trader_key:
                    trader_pnls.setdefault(trader_key, []).append(pnl)
                if type_key:
                    type_pnls.setdefault(type_key, []).append(pnl)

            scorebook["by_strategy"] = {
                key: _summarize_pnls(pnls) for key, pnls in strategy_pnls.items() if pnls
            }
            scorebook["by_trader"] = {
                key: _summarize_pnls(pnls) for key, pnls in trader_pnls.items() if pnls
            }
            scorebook["by_type"] = {
                key: _summarize_pnls(pnls) for key, pnls in type_pnls.items() if pnls
            }
    except Exception as e:
        print(f"  [ELITE] Copy trader history load warning: {e}")

    try:
        variation_path = ct_dir / "variation_forward_test.json"
        if variation_path.exists():
            with open(variation_path, encoding="utf-8") as f:
                variation_data = json.load(f)

            for var_id, state in variation_data.get("variations", {}).items():
                stats = state.get("stats", {})
                trades = int(stats.get("trades", 0) or 0)
                if trades <= 0:
                    continue
                scorebook["variation"][_normalize_copytrader_key(var_id)] = {
                    "trades": trades,
                    "win_rate": float(stats.get("wr", 0) or 0),
                    "avg_pnl": float(stats.get("avg_pnl_pct", 0) or 0),
                    "pnl_pct": float(stats.get("pnl_pct", 0) or 0),
                    "status": state.get("status", "ACTIVE"),
                }
    except Exception as e:
        print(f"  [ELITE] Variation score load warning: {e}")

    return scorebook


def _lookup_copy_trader_history(pick: dict, scorebook: dict) -> tuple[Optional[dict], Optional[str]]:
    """Prefer exact strategy history, then trader, then family history."""
    if not scorebook:
        return None, None

    strategy_name = str(pick.get("strategy", "") or "")
    source_sys = str(pick.get("source_system", "") or "").lower()
    strategy_key = _normalize_copytrader_key(strategy_name)
    trader_key = _normalize_copytrader_key(
        pick.get("trader_label")
        or _extract_copytrader_label(strategy_name)
    )

    type_label = _normalize_copytrader_key(pick.get("type_label"))
    if not type_label:
        if "copy_trader_clones" in source_sys or strategy_name.lower().startswith("clone_"):
            type_label = "our clone"
        else:
            type_label = "their pick"

    if strategy_key and strategy_key in scorebook["by_strategy"]:
        return scorebook["by_strategy"][strategy_key], "strategy"
    if trader_key and trader_key in scorebook["by_trader"]:
        return scorebook["by_trader"][trader_key], "trader"
    if type_label and type_label in scorebook["by_type"]:
        return scorebook["by_type"][type_label], "type"
    return None, None


def _copy_trader_history_bonus(stats: Optional[dict]) -> float:
    """Translate tracked copy trader performance into a bounded score bonus."""
    if not stats:
        return 0.0

    trades = int(stats.get("trades", 0) or 0)
    win_rate = float(stats.get("win_rate", 0) or 0)
    avg_pnl = float(stats.get("avg_pnl", 0) or 0)

    bonus = 0.0
    if trades >= 20:
        if win_rate >= 0.62 and avg_pnl > 0:
            bonus += 8
        elif win_rate >= 0.55 and avg_pnl > 0:
            bonus += 6
        elif win_rate >= 0.50 and avg_pnl > 0:
            bonus += 4
        elif win_rate < 0.35:
            bonus -= 5
    elif trades >= 5:
        if win_rate >= 0.65 and avg_pnl >= 0:
            bonus += 6
        elif win_rate >= 0.55 and avg_pnl > 0:
            bonus += 4
        elif win_rate >= 0.50 and avg_pnl > 0:
            bonus += 2
        elif win_rate < 0.30:
            bonus -= 4
    elif trades >= 3:
        if win_rate >= 0.67 and avg_pnl >= 0:
            bonus += 3
        elif win_rate < 0.25:
            bonus -= 3

    if avg_pnl >= 2:
        bonus += 2
    elif avg_pnl >= 1:
        bonus += 1
    elif avg_pnl <= -1:
        bonus -= 2

    return max(-6.0, min(10.0, bonus))


def compute_elite_score(
    pick: dict,
    monte_carlo_results: Optional[dict] = None,
    strategy_perf: Optional[dict] = None,
    copy_trader_scorebook: Optional[dict] = None,
    indicator_pp: Optional[dict] = None,
) -> dict:
    """
    Compute elite quality score for a pick.

    Weights calibrated from score-vs-PnL audit (2026-03-19):
      - leverage_safety is the strongest forward predictor (67% WR, +1.21% P/L)
      - confluence is ANTI-PREDICTIVE (34% WR, -0.69% P/L) -- now a penalty
      - monte_carlo is ANTI-PREDICTIVE (10% WR, -1.95% P/L) -- now disabled

    Component weights (recalibrated Method 4 backtest 2026-03-22):
      ML Replace:      18 pts (confidence + kelly_fraction + strategy reputation, halved from 35)
      Forward WR:      30 pts (strategy win rate on 10+ trades)
      Source System:   20 pts (system-level WR tier)
      Confluence:      -3 to 0 pts (ANTI-PREDICTIVE: 34% WR = herding penalty)
      Position:        10 pts (current unrealized PnL + TP progress)
      Leverage Safety: 10 pts (BEST PREDICTOR: 67% WR, +1.21% P/L, capped)
      Risk:Reward:      5 pts (R:R <1.0 best per verified data)
      Monte Carlo:      0 pts (DISABLED: anti-predictive)
      Signal Quality:  10 pts (pattern + entry zone + net edge)
      Meta Label:       5 pts (P(profitable) from meta-labeler)
      Volume:       -20 to 5 pts (penalize vol_ratio > 5.0, reward normal 1.5-3.0)
      Regime:       -30 to 15 pts (ranging=+15, SELL in bull=-30, direction-aware)

      Proven Strat:    10 pts (academically-backed OOS strategies)
      Track Record: MERGED into Forward WR (was -5 to 20 pts, now part of 30 pt cap)
      Tech Confirm: -5 to 9 pts (indicator correlation findings, self-tuning)
      Super Cap:      cap at 70 for unproven "super" strategies

    Returns dict with:
      - elite_score: int (0-183)
      - elite_breakdown: dict with component scores
      - elite_grade: str (S/A/B/C/D/F)
    """
    # --- Auto-rebuild strategy_performance.json if missing or stale (>1 hour) ---
    if strategy_perf is None:
        data_dir = Path(__file__).resolve().parent / "data"
        perf_path = data_dir / "strategy_performance.json"
        needs_rebuild = True
        if perf_path.exists():
            age_seconds = time.time() - perf_path.stat().st_mtime
            if age_seconds < 3600:
                needs_rebuild = False
        if needs_rebuild:
            closed_path = data_dir / "closed_picks.json"
            if closed_path.exists():
                strategy_perf = rebuild_strategy_performance(closed_path)
            else:
                strategy_perf = load_strategy_performance(data_dir)
        else:
            strategy_perf = load_strategy_performance(data_dir)

    # Flatten extra_json so all fields are accessible uniformly
    pick = _flatten_extra_json(pick)

    score = 0.0
    breakdown = {}

    # =========================================================================
    # 0. Copy trader confidence deflation (2026-03-19 scoring audit)
    # Copy trader scrapers set confidence based on trader profile quality
    # (PnL, account size, trade count) — NOT signal quality like other systems.
    # A 0.95 confidence from copy_hl means "good trader", not "strong signal".
    # The 80% WR correlation for conf>=0.70 was calibrated on non-copy picks.
    # Deflate to avoid gaming the ML replacement score component.
    # =========================================================================
    _ct_strategy = (pick.get("strategy") or "").lower()
    _ct_source = (pick.get("source_system") or "").lower()
    _is_copy_pick = any(tag in _ct_strategy for tag in [
        "copy_hl_", "copy_trader", "clone_hl_", "bitget_copy",
        "okx_copy", "okx_futures_",
    ]) or "copy_trader" in _ct_source
    if _is_copy_pick:
        raw_conf = float(pick.get("confidence", 0) or 0)
        # Cap copy trader confidence at 0.60 — "moderate" tier, not "proven"
        # This prevents them from getting 12-15 pts in the ML component
        if raw_conf > 0.60:
            pick = dict(pick)  # shallow copy to avoid mutating original
            pick["confidence"] = 0.60
        breakdown["_copy_trader"] = True
        breakdown["_original_confidence"] = raw_conf

    # =========================================================================
    # 1. ML replacement score (0-18 points) -- rule-based, halved per Method 4 backtest
    # =========================================================================
    # Recalibrated from 788 closed picks (2026-03-19):
    #   - Confidence >= 0.70 is THE #1 predictor (80% WR)
    #   - Kelly fraction: winners avg 0.367 vs losers 0.086
    #   - Strategy reputation rounds out the component
    ml_pts = float(compute_ml_replacement_score(pick))

    # Preserve ml_score for downstream consumers (leverage safety etc.)
    ml_score = pick.get("ml_score") or pick.get("confidence") or 0.5
    ml_score = float(ml_score)

    breakdown["ml_score"] = round(ml_pts, 1)
    score += ml_pts

    # =========================================================================
    # 2. Strategy forward-validated win rate (0-30 points) -- 2nd best predictor
    #    Strategies with >55% WR on 10+ trades get full marks.
    #    Also considers profit factor from strategy_performance.json.
    # =========================================================================
    fw_wr = pick.get("forward_wr", 0) or 0
    fw_trades = pick.get("forward_trades", 0) or 0
    strategy_name = pick.get("strategy", "")

    # =========================================================================
    # COPY TRADER DEFLATION (2026-03-19 scoring audit fix)
    # Copy trader picks inject the TRADER's historical WR/trades as forward_wr
    # and forward_trades. This massively inflates scores because a trader with
    # 1220 trades and 100% WR gets full 30 pts forward credit — but that's
    # the trader's self-reported stats, NOT our verified forward performance.
    # Fix: cap copy trader forward credit and flag as unverified.
    # =========================================================================
    _is_copy_trader = any(tag in strategy_name.lower() for tag in [
        "copy_hl_", "copy_trader", "clone_hl_", "bitget_copy",
        "okx_copy", "okx_futures_",
    ]) or "copy_trader" in (pick.get("source_system") or "").lower()

    if _is_copy_trader:
        # Trader-reported stats are NOT forward-validated system performance.
        # Cap: max 8 pts (equivalent to 3-4 verified trades with decent WR).
        # The real edge must be proven by our own closed-pick tracking.
        _trader_wr = fw_wr
        _trader_trades = fw_trades
        # Reset to reflect actual system-verified performance (0 until proven)
        fw_wr = 0
        fw_trades = 0
        # Check if strategy_performance has real closed data for this strategy
        if strategy_perf and strategy_name in strategy_perf:
            sp = strategy_perf[strategy_name]
            _real_trades = sp.get("closed_picks", 0)
            if _real_trades >= 1:
                fw_trades = _real_trades
                fw_wr = sp.get("win_rate", 0)
                # These are real verified trades — normal scoring applies

    # Enrich from strategy_performance if available
    if strategy_perf and strategy_name in strategy_perf:
        sp = strategy_perf[strategy_name]
        if fw_trades == 0:
            fw_trades = sp.get("closed_picks", 0)
        if fw_wr == 0:
            fw_wr = sp.get("win_rate", 0)
        profit_factor = sp.get("profit_factor", 0) or 0
    else:
        profit_factor = 0

    # For ml_enhanced strategies, extract base strategy name for perf lookup
    if fw_trades == 0 and strategy_name.startswith("ml_enhanced_") and strategy_perf:
        # Extract symbol from strategy name (e.g., "ml_enhanced_FETUSDT_1d_B_lightgbm" -> "FETUSDT")
        parts = strategy_name.replace("ml_enhanced_", "").split("_")
        strat_symbol = parts[0] if parts else ""
        for sp_name, sp_data in strategy_perf.items():
            # Only match if same symbol prefix AND enough data
            if (sp_name.startswith(f"ml_enhanced_{strat_symbol}")
                    and sp_data.get("closed_picks", 0) >= 10):
                fw_trades = sp_data.get("closed_picks", 0)
                fw_wr = sp_data.get("win_rate", 0)
                profit_factor = sp_data.get("profit_factor", 0) or 0
                break

    fwd_pts = 0.0
    if fw_trades >= 10 and fw_wr > 0.55:
        # Scale: 40% WR = 0 pts, 65%+ WR = 30 pts
        fwd_pts = min(30, (fw_wr - 0.40) * 120)
        # Bonus for strong profit factor
        if profit_factor >= 2.0:
            fwd_pts = min(30, fwd_pts * 1.15)
    elif fw_trades >= 5 and fw_wr > 0.45:
        fwd_pts = min(22, (fw_wr - 0.35) * 73)
        if profit_factor >= 1.5:
            fwd_pts = min(22, fwd_pts * 1.1)
    elif fw_trades >= 3 and fw_wr > 0.40:
        fwd_pts = min(12, (fw_wr - 0.30) * 48)
    elif fw_trades >= 1:
        fwd_pts = min(6, fw_wr * 12)

    # Unvalidated strategies: give baseline pts -- shouldn't be punished for being new
    if fw_trades == 0 and fwd_pts == 0:
        # Verified copy traders (copy_hl_* with 50+ trader-reported trades) get higher baseline
        if _is_copy_trader and "copy_hl_" in _ct_strategy:
            if _trader_trades >= 50:
                fwd_pts = 15  # Verified copy trader with deep track record (15/30)
            else:
                fwd_pts = 5   # Unverified/new copy trader -- standard baseline (5/30)
        else:
            fwd_pts = 5  # Baseline for unproven -- better than 0, less than proven (30)
    elif fw_trades < 10:
        fwd_pts = max(fwd_pts, 5)  # At least 5 pts even with few trades
        fwd_pts = min(fwd_pts, 10)  # Cap at 10 until 10+ trades

    # =========================================================================
    # MERGED: Track Record into Forward WR (2026-03-24)
    # Previously Forward WR (0-30 pts) and Track Record (-5 to +20 pts) were
    # scored independently, allowing up to 50 pts combined from the same
    # data source (strategy_performance.json). This double-counted strategy WR.
    # Now merged into a single component capped at 30 pts total.
    # Track Record adds a bonus/penalty on top of Forward WR, but the sum
    # is clamped to [-5, 30] so the combined weight stays within budget.
    # =========================================================================
    _track_adj = 0
    _track_basis = "none"
    if strategy_perf and strategy_name in strategy_perf:
        _sp_track = strategy_perf[strategy_name]
        _sp_closed = _sp_track.get("closed_picks", 0)
        _sp_wr = _sp_track.get("win_rate", 0)
        if _sp_closed >= 5:
            _track_basis = "strategy"
            if _sp_wr > 0.55:
                _track_adj = 10   # Proven winner bonus (folded from old track_record 20 -> 10)
            elif _sp_wr > 0.45:
                _track_adj = 5    # Decent track record (folded from old track_record 10 -> 5)
            elif _sp_wr < 0.25 and _sp_closed >= 20:
                _track_adj = -5   # Extreme loser penalty
            elif _sp_wr < 0.35 and _sp_closed >= 10:
                _track_adj = -4   # Proven loser penalty
    # Fallback: system-level proxy (partial credit)
    if _track_adj == 0 and _track_basis == "none":
        _sys_wr = float(pick.get("system_win_rate", pick.get("win_rate", 0)) or 0)
        _sys_closed = int(pick.get("system_closed_picks", pick.get("closed_picks", 0)) or 0)
        if _sys_wr > 0 and _sys_closed >= 5:
            _track_basis = "system"
            if _sys_wr > 0.55:
                _track_adj = 3
            elif _sys_wr > 0.45:
                _track_adj = 2
            elif _sys_wr < 0.35:
                _track_adj = -2
        elif _sys_wr > 0:
            _track_basis = "system_sparse"
            if _sys_wr > 0.55:
                _track_adj = 1

    # Combine Forward WR + Track Record, clamp to [-5, 30]
    fwd_pts = max(-5, min(30, fwd_pts + _track_adj))

    breakdown["forward_wr"] = round(max(-5, fwd_pts), 1)
    breakdown["_forward_wr_includes_track_record"] = True
    breakdown["_track_record_adj"] = _track_adj
    breakdown["_track_record_basis"] = _track_basis
    score += fwd_pts

    # =========================================================================
    # 2b. Source System Tier (0-20 points) -- strongest predictor per audit
    #     Source system alone predicts winners better than any other component.
    #     Calibrated from 2,000 closed picks forward test data.
    # =========================================================================
    SYSTEM_TIERS = {
        # TIER 1: Proven winners (60%+ WR, 20+ trades)
        "alpha_engine": 20, "super_signals": 20,
        "claude_gainer_st": 18, "claude_gainer": 18,
        # TIER 2: Reliable (50-60% WR, 20+ trades)
        "battleground": 15, "baby_strats_forward": 12,
        "aggregated_picks": 12, "mercury2": 12,
        # TIER 3: Unproven but active (< 20 trades or 40-50% WR)
        "kimi_riseoftheclaw": 8, "luxalgo_filters": 8,
        "kimi_signal_tracking": 8, "quan_engine": 5,
        "coinglass": 5, "rapid_fire": 3,
        # TIER 3b: Copy trader systems — unverified external trader stats
        # Score conservatively: trader WR is self-reported, not our forward test
        "copy_trader_intel": 5, "copy_trader_bitget": 5,
        "copy_trader_okx": 5, "copy_trader_clones": 6,
        "copy_trader_highscore": 8, "copy_trader_consensus": 10,
        "copy_trader_variations": 3, "okx_futures_leaderboard": 5,
        # TIER 4: Known losers (< 30% WR)
        "alpha_engine_fast": 0, "stocks_competition": 0,
        "claude_gainer_ml_perf": 0,
    }
    source_sys = (pick.get("source_system") or "").lower().strip()
    sys_pts = 0.0
    for sys_key, pts in SYSTEM_TIERS.items():
        if sys_key in source_sys:
            sys_pts = pts
            break
    # Unknown systems get 3 pts (benefit of the doubt, but capped)
    if sys_pts == 0 and source_sys and source_sys not in ("alpha_engine_fast", "stocks_competition", "claude_gainer_ml_perf"):
        sys_pts = 3
    breakdown["source_system"] = round(sys_pts, 1)
    score += sys_pts

    # =========================================================================
    # 3. Confluence PENALTY (-5 to 0 points) -- CONTRARIAN SIGNAL
    #    Flipped per cross-AI consensus (6/6 agree: consensus = contrarian signal)
    #    In crypto, herding is anti-predictive. More agreement = more penalty.
    #    Audit data: 34% WR when confluence active, -0.69% avg P/L.
    #    Solo conviction picks perform best.
    # =========================================================================
    confluence_strategies = pick.get("confluence_strategies", [])
    n_strategies = len(confluence_strategies)
    convergence = pick.get("convergence", 0) or 0

    confl_pts = 0.0
    # Flipped per cross-AI consensus: ALL agreement is now a penalty (contrarian signal)
    if n_strategies >= 4 or convergence >= 4:
        confl_pts = -5  # Strong herding -- maximum penalty
    elif n_strategies >= 2 or convergence >= 2:
        confl_pts = -2  # Moderate herding -- still penalize (was +2, now -2)
    # Solo picks (0-1 strategies) get 0 -- no penalty (best performers)

    breakdown["confluence"] = round(confl_pts, 1)
    score += confl_pts

    # =========================================================================
    # 3b. Position performance (0-10 points)
    #     Market validation: picks that are actively profitable deserve credit.
    #     A pick +1% unrealized with TP progress > 50% is clearly working.
    #     This component ensures "WINNING" picks score higher than "FLAT" ones.
    # =========================================================================
    pos_pts = 0.0
    unrealized_pnl = pick.get("unrealized_pnl_pct", 0) or 0
    # Normalize to fraction: if magnitude >= 1.0, treat as percentage and convert
    # e.g. 111 (meaning 111%) -> 1.11; 0.05 (meaning 5%) stays 0.05
    if abs(unrealized_pnl) >= 1.0:
        pnl_frac = unrealized_pnl / 100.0
    else:
        pnl_frac = unrealized_pnl

    tp_progress = pick.get("tp_progress_pct", 0) or 0

    # Position PnL scoring (fraction-based, centered at 5/10 for neutral)
    # +100% = 10, +50% = 9, +20% = 8, +5% = 7, 0% = 5, -5% = 3, -20% = 1
    if pnl_frac >= 1.00:
        pos_pts = 10  # 100%+ -- exceptional
    elif pnl_frac >= 0.50:
        pos_pts = 9   # 50%+ -- outstanding
    elif pnl_frac >= 0.20:
        pos_pts = 8   # 20%+ -- strongly profitable
    elif pnl_frac >= 0.05:
        pos_pts = 7   # 5%+ -- mildly profitable
    elif pnl_frac >= 0:
        pos_pts = 5   # 0% -- neutral (breakeven)
    elif pnl_frac >= -0.05:
        pos_pts = 3   # -5% -- slightly losing
    elif pnl_frac >= -0.20:
        pos_pts = 1   # -20% -- losing significantly
    else:
        pos_pts = 0   # < -20% -- deep loss, no credit

    # TP progress bonus: if price is >50% toward TP, thesis is confirmed
    if tp_progress >= 80:
        pos_pts = min(10, pos_pts + 3)
    elif tp_progress >= 50:
        pos_pts = min(10, pos_pts + 2)
    elif tp_progress >= 25:
        pos_pts = min(10, pos_pts + 1)

    breakdown["position"] = round(pos_pts, 1)
    score += pos_pts

    # =========================================================================
    # 3c. Regime bonus (0-5 pts) -- direction-aware regime matching
    #     Picks that match market regime direction get a bonus:
    #     LONG in bull/trending = +5, SHORT in bear = +5
    #     Generic trending/bull without direction check = +3 (legacy)
    #     Transition = +1
    # =========================================================================
    regime_bonus = 0
    _regime = (pick.get("regime_at_entry") or pick.get("regime_trend_direction") or
               pick.get("regime_at_signal") or pick.get("btc_regime") or
               pick.get("hmm_regime") or pick.get("market_regime") or "").lower().strip()
    # LIVE REGIME LOOKUP: if pick has no regime data, read from hmm_regime.json
    if not _regime:
        try:
            import os as _os
            _hmm_path = _os.path.join(_os.path.dirname(__file__), "data", "hmm_regime.json")
            if _os.path.exists(_hmm_path):
                import json as _json
                with open(_hmm_path, encoding="utf-8") as _hf:
                    _hmm = _json.load(_hf)
                _agg = _hmm.get("aggregate", {})
                _regime = str(_agg.get("market_regime", _hmm.get("market_regime", ""))).lower().strip()
                if not _regime:
                    _overview = _hmm.get("market_overview", {})
                    _n_bear = _overview.get("bear_count", _hmm.get("n_bear", 0))
                    _n_bull = _overview.get("bull_count", _hmm.get("n_bull", 0))
                    if _n_bear > _n_bull * 1.5:
                        _regime = "bear"
                    elif _n_bull > _n_bear * 1.5:
                        _regime = "bull"
        except Exception:
            pass
    # Map non-standard regime values
    _regime_map = {"momentum": "trending", "accumulation": "bullish", "distribution": "bearish",
                   "recovery": "bullish", "correction": "bearish", "breakout": "trending",
                   "consolidation": "ranging", "range": "ranging", "mean_reverting": "ranging"}
    _regime = _regime_map.get(_regime, _regime)
    _fg = float(pick.get("fear_greed_index", 50) or 50)
    # If no regime AND no F&G, try to infer from regime_compatible
    if not _regime and pick.get("regime_compatible") is True:
        _regime = "neutral"  # At least compatible, give it neutral credit
    _dir_raw = pick.get("direction", "") or ""
    if _dir_raw in ("None", "none", "null", ""):
        _dir_raw = pick.get("signal_type", "") or ""
    if _dir_raw in ("None", "none", "null", ""):
        _dir_raw = pick.get("side", "") or ""
    _direction = str(_dir_raw).upper().strip()

    # Direction-aware scoring (best predictor when direction matches regime)
    if _direction in ("LONG", "BUY"):
        if _regime in ("bull", "trending", "bullish", "uptrend"):
            regime_bonus = 5   # LONG in bull market = strong alignment
        elif _regime in ("ranging", "sideways", "range"):
            regime_bonus = 15  # Ranging regime = 92.3% WR (best regime)
        elif _regime in ("bear", "bearish", "downtrend", "crash", "crisis"):
            regime_bonus = 0   # LONG in bear = counter-trend, no bonus
        elif _regime in ("neutral",) and _fg > 50:
            regime_bonus = 2   # Neutral but sentiment positive
        elif _regime in ("choppy", "neutral"):
            regime_bonus = 0
        elif _regime in ("transition", "transitional"):
            regime_bonus = 1
        elif not _regime and _fg > 60:
            regime_bonus = 2   # No regime data but sentiment is greedy
        elif not _regime and _fg < 25:
            regime_bonus = 0   # Extreme fear
    elif _direction in ("SHORT", "SELL"):
        if _regime in ("bear", "bearish", "downtrend", "crash", "crisis"):
            regime_bonus = 15  # SHORT in bear = strong alignment (was +5, boosted: SHORTs 100% green in bear)
        elif _regime in ("ranging", "sideways", "range"):
            regime_bonus = 15  # Ranging regime = 92.3% WR (best regime)
        elif _regime in ("bull", "trending", "bullish", "uptrend"):
            regime_bonus = -30  # SELL in non-bearish regime: penalize (30.1% WR for SELL overall)
        elif _regime in ("neutral",) and _fg < 50:
            regime_bonus = 2   # Neutral but sentiment fearful = good for shorts
        elif _regime in ("choppy", "neutral"):
            regime_bonus = 0
        elif _regime in ("transition", "transitional"):
            regime_bonus = 1
        elif not _regime and _fg < 25:
            regime_bonus = 2   # No regime data but extreme fear = good for shorts
    else:
        # No direction info -- fall back to generic regime bonus
        if _regime in ("ranging", "sideways", "range"):
            regime_bonus = 15  # Ranging = 92.3% WR
        elif _regime in ("trending", "bull", "bullish"):
            regime_bonus = 3
        elif _regime in ("neutral",) and _fg > 50:
            regime_bonus = 2   # Neutral but sentiment positive
        elif _regime in ("choppy", "neutral"):
            regime_bonus = 0
        elif _regime in ("bearish", "bear", "crash", "crisis"):
            regime_bonus = 0   # No bonus in bearish
        elif _regime in ("transition", "transitional"):
            regime_bonus = 1
        elif not _regime and _fg > 60:
            regime_bonus = 2   # No regime data but sentiment is greedy
        elif not _regime and _fg < 25:
            regime_bonus = 0   # Extreme fear

    breakdown["regime_bonus"] = regime_bonus
    score += regime_bonus

    # =========================================================================
    # Session bonus -- DISABLED per cross-AI consensus (Kimi audit: no edge)
    # Was 0-5 points based on Asia/London/NY session. xBrat data unvalidated.
    # =========================================================================
    session_pts = 0  # Disabled per cross-AI consensus (Kimi audit: no edge)
    breakdown["session_bonus"] = 0

    # =========================================================================
    # 3d. Age-based score adjustment (-5 to +5 points)
    #     Fresh picks get a boost, stale picks get penalized.
    #     Strategies with proven late-entry durability get age immunity.
    # =========================================================================
    age_pts = 0
    try:
        _ts = pick.get("timestamp", pick.get("generated_at", ""))
        if _ts:
            from datetime import datetime, timezone
            _dt = datetime.fromisoformat(str(_ts).replace("Z", "+00:00"))
            _age_h = (datetime.now(timezone.utc) - _dt).total_seconds() / 3600

            if _age_h < 1:
                age_pts = 5    # Very fresh (< 1h) — strong entry timing
            elif _age_h < 4:
                age_pts = 3    # Fresh (1-4h) — good timing
            elif _age_h < 12:
                age_pts = 1    # Moderate (4-12h) — still OK
            elif _age_h < 24:
                age_pts = 0    # Getting stale (12-24h) — neutral
            elif _age_h < 48:
                age_pts = -3   # Stale (24-48h) — entry price likely drifted
            else:
                age_pts = -5   # Very stale (>48h) — should be refreshed

            # Age immunity for long-duration strategies (swing, position)
            _tf = str(pick.get("timeframe", "")).upper()
            if _tf in ("SWING", "POSITION", "1D", "1W"):
                age_pts = max(0, age_pts)  # Never penalize swing/position for age
    except Exception:
        pass

    breakdown["age_freshness"] = age_pts
    score += age_pts

    # =========================================================================
    # 4. Risk:Reward ratio (0-5 points) -- weak predictor per audit (+0.23 sep)
    # =========================================================================
    rr = pick.get("risk_reward", 0) or 0
    # Also compute from entry/tp/sl if not provided
    if rr == 0:
        entry = float(pick.get("entry_price", 0) or 0)
        tp = float(pick.get("take_profit", 0) or 0)
        sl = float(pick.get("stop_loss", 0) or 0)
        if entry > 0 and tp > 0 and sl > 0 and abs(entry - sl) > 0:
            rr = abs(tp - entry) / abs(entry - sl)

    # 2026-03-24: R:R weights recalibrated from verified data (8 code audits).
    # R:R 2.0-2.5 was 26% WR not 73.7% as previously claimed.
    # R:R <1.0 = 87.5% WR (best, small sample), 1.0-1.5 = 52.2%, 1.5-2.0 = 36.7%,
    # 2.0-2.5 = 26.0% (WORST bucket), 2.5-3.0 = 14.3%, 3.0+ = 0% (never hits TP)
    if rr < 1.0 and rr > 0:
        rr_pts = 5  # 87.5% WR -- best bucket (small sample)
    elif 1.0 <= rr < 1.5:
        rr_pts = 4  # 52.2% WR -- good
    elif 1.5 <= rr < 2.0:
        rr_pts = 3  # 36.7% WR -- decent
    elif 2.0 <= rr < 2.5:
        rr_pts = 1  # 26.0% WR -- worst bucket (was wrongly scored 5)
    elif 2.5 <= rr < 3.0:
        rr_pts = 0  # 14.3% WR -- terrible
    elif rr >= 3.0:
        rr_pts = 0  # 0% WR -- TP never reached
    else:
        rr_pts = 0

    breakdown["risk_reward"] = rr_pts
    score += rr_pts

    # =========================================================================
    # 5. Monte Carlo validation -- DISABLED (always 0)
    #    Disabled per cross-AI consensus (dead code, anti-predictive: 10% WR)
    #    Audit data: 10% WR when MC active, -1.95% avg P/L = ANTI-PREDICTIVE.
    #    MC "PROVEN" strategies actually performed WORSE than unvalidated ones.
    #    Zeroed out to stop rewarding statistical noise.
    # =========================================================================
    mc_pts = 0.0  # Disabled per cross-AI consensus (dead code, anti-predictive: 10% WR)
    breakdown["monte_carlo"] = 0
    # score += 0  # intentionally no contribution

    # =========================================================================
    # 5b. Leverage Safety (0-10 points) -- BEST PREDICTOR per audit
    #     Audit data: 67% WR when high, +1.21% avg P/L.
    #     Tight stops + low volatility + high ML confidence = safer for leverage.
    #     Capped at 10 pts max to prevent inflation (was 20, could reach 16+).
    # =========================================================================
    lev_pts = 0.0
    entry = float(pick.get("entry_price", 0) or 0)
    sl_price = float(pick.get("stop_loss", 0) or 0)

    # Recalibrated from 2,000 closed picks:
    # <1% stops = 39% WR (shaken out), 1-2% = 57.8% WR, 2-3% = 63.4% WR (sweet spot)
    if entry > 0 and sl_price > 0:
        stop_pct = abs(entry - sl_price) / entry
        if 0.015 <= stop_pct <= 0.030:
            lev_pts += 10   # 1.5-3% stop -- sweet spot for leverage (doubled)
        elif 0.010 <= stop_pct < 0.015:
            lev_pts += 6    # 1-1.5% -- tight but ok (doubled)
        elif 0.030 < stop_pct <= 0.040:
            lev_pts += 4    # 3-4% -- wider but still safe (doubled)
        elif stop_pct < 0.010:
            lev_pts += 2    # Too tight -- gets shaken out (39% WR)

    # High ML confidence bonus (doubled)
    if ml_score >= 0.80:
        lev_pts += 6
    elif ml_score >= 0.70:
        lev_pts += 2

    # Forward-validated bonus (doubled)
    if fw_trades >= 10 and fw_wr >= 0.60:
        lev_pts += 4

    lev_pts = min(8, lev_pts)  # Cap at 8 (was 10, leverage safety outweighed ML+FWD)
    breakdown["leverage_safety"] = round(lev_pts, 1)
    score += lev_pts

    # =========================================================================
    # 6. Volume confirmation (0-5 points) -- enhanced with surge detection
    #    Audit showed volume_ratio > 2.0 at entry correlates with winners.
    #    Bumped from 0-3 to 0-5 pts with better thresholds.
    # =========================================================================
    vol_pts = 0
    vr = float(pick.get("volume_ratio", 0) or 0)
    # Audit finding: volume_ratio < 5.0 = better WR than extreme spikes
    if vr >= 5.0:
        vol_pts = -8   # Extreme volume spike -- penalize (proportional to +5 max)
    elif vr >= 3.0:
        vol_pts = 2   # High volume -- mild positive
    elif vr >= 1.5:
        vol_pts = 5   # Normal-elevated volume -- best zone
    elif vr >= 1.0:
        vol_pts = 3   # Normal volume -- good
    elif vr > 0:
        vol_pts = 1   # Below average but present
    breakdown["volume"] = vol_pts
    score += vol_pts

    # =========================================================================
    # 7. Signal quality bonus (0-10 pts) -- aggregates new module outputs
    # =========================================================================
    sq_pts = 0
    # Pattern predictor: golden pattern = +5, danger = -5
    pattern_wr = pick.get("pattern_predicted_wr")
    if pattern_wr is not None:
        try:
            pw = float(pattern_wr)
            if pw >= 0.65:
                sq_pts += 5   # golden pattern
            elif pw <= 0.30:
                sq_pts -= 5   # danger pattern
        except (ValueError, TypeError):
            pass

    # Entry zone: strong = +3, weak = -3
    ez_score = pick.get("entry_zone_score")
    if ez_score is not None:
        try:
            ez = float(ez_score)
            if ez >= 70:
                sq_pts += 3   # strong entry zone
            elif ez < 30:
                sq_pts -= 3   # weak entry zone
        except (ValueError, TypeError):
            pass

    # Net edge: profitable after costs = +2
    net_edge = pick.get("net_edge_bps")
    if net_edge is not None:
        try:
            if float(net_edge) >= 20:
                sq_pts += 2   # clearly profitable after costs
        except (ValueError, TypeError):
            pass

    sq_pts = max(-5, min(10, sq_pts))  # clamp
    score += sq_pts
    breakdown["signal_quality"] = sq_pts

    # =========================================================================
    # 8. Meta-Label Score -- DISABLED per cross-AI consensus (same as broken ML)
    #    Was -5 to +3 points from meta-labeler ML model.
    #    ML model not trained on sufficient data; same broken pipeline as MC.
    # =========================================================================
    meta_pts = 0  # Disabled per cross-AI consensus (same as broken ML)
    breakdown["meta_label"] = 0

    # =========================================================================
    # 9. Hindsight winner bonus -- DISABLED per cross-AI consensus (survivorship bias)
    #    Was 0-3 points from winner_patterns.json. Pure survivorship bias:
    #    rewarding symbols that already won doesn't predict future winners.
    # =========================================================================
    hindsight_pts = 0  # Disabled per cross-AI consensus (survivorship bias)
    pick_symbol = (pick.get("symbol") or "").upper().replace("-USD", "USDT")
    breakdown["hindsight_winner"] = 0

    # =========================================================================
    # 10. Skyrocket potential bonus -- DISABLED per cross-AI consensus (unvalidated)
    #     Was 0-5 points from skyrocket_detector alerts. No forward-test
    #     validation exists for this signal; pure hype detection.
    # =========================================================================
    skyrocket_pts = 0  # Disabled per cross-AI consensus (unvalidated)
    breakdown["skyrocket_potential"] = 0

    # =========================================================================
    # 10b. Proven Strategy Bonus (0-10 points)
    #      Academically-backed strategies with out-of-sample (OOS) evidence
    #      deserve a score boost independent of our forward data (which may
    #      have too few picks yet). These WRs/CAGRs are from published
    #      research and verified OOS backtests.
    # =========================================================================
    PROVEN_STRATEGY_BONUSES = {
        # +10: 75% OOS WR (Keltner compression)
        "keltner_compression_btc": 10,
        "keltner_compression_sol": 10,
        # +8: 122% CAGR proven / 35% OOS / Sharpe 1.42
        "rsi5_momentum_btc": 8,
        "btc_overnight_session": 8,
        "weekly_momentum_rotation": 8,
        # +6: proven pattern / Sharpe 1.8-3.5
        "connors_rsi2_crypto": 6,
        "funding_rate_carry": 6,
        "funding_rate_scalp": 6,
    }
    proven_pts = PROVEN_STRATEGY_BONUSES.get(strategy_name, 0)

    # Active strategy pattern matching -- these families are actively producing picks
    if proven_pts == 0:
        _strat_lower = strategy_name.lower()
        if any(_strat_lower.startswith(pfx) for pfx in [
            "bitget_copy_", "hs_nmtd_", "copy_hl_",
            "ml_enhanced_",
        ]):
            proven_pts = 8  # Proven active strategy families
        elif _strat_lower.startswith("binance_smart_money"):
            proven_pts = 8
        elif _strat_lower.startswith("copy_trader_consensus"):
            proven_pts = 8
        elif _strat_lower.startswith("strong consensus"):
            proven_pts = 6  # Consensus picks -- moderate evidence
        elif _strat_lower.startswith("winner_pattern_precursor"):
            proven_pts = 0  # DEMOTED: 20% WR over 84 picks, alpha=-0.49, no lookahead bias -- just a bad strategy
        elif "winner_pattern" in _strat_lower:
            proven_pts = 4  # Generic winner pattern -- needs more data
        elif any(tag in _strat_lower for tag in [
            "copy_hl_", "hs_nmtd", "bitget_copy", "okx_copy",
            "bybit_copy", "copy_trader",
        ]):
            proven_pts = 6  # Other copy trader systems

    score += proven_pts
    breakdown["proven_strategy_bonus"] = proven_pts

    # =========================================================================
    # 10c. Strategy Track Record -- MERGED into Forward WR (section 2)
    #      Previously scored independently (-5 to +20 pts) but this double-counted
    #      strategy WR from the same data source as Forward WR.
    #      Now folded into Forward WR with a combined 30 pt cap.
    #      Kept as 0 in breakdown for backward compatibility with dashboards.
    # =========================================================================
    breakdown["strategy_track_record"] = 0  # Merged into forward_wr
    breakdown["_track_record_basis"] = "merged_into_forward_wr"

    # =========================================================================
    # 10d. Copy Trader Evidence Bonus (-6 to +12 points)
    #      External trader stats stay conservative. The boost only comes from
    #      our own tracked history (clone/highscore tracker) and CT consensus.
    # =========================================================================
    ct_edge_pts = 0.0
    if _is_copy_trader:
        if copy_trader_scorebook is None:
            copy_trader_scorebook = load_copy_trader_scorebook()

        ct_stats, ct_basis = _lookup_copy_trader_history(pick, copy_trader_scorebook)
        ct_edge_pts += _copy_trader_history_bonus(ct_stats)

        consensus_count = int(pick.get("consensus_count", 0) or 0)
        if consensus_count >= 5:
            ct_edge_pts += 6
        elif consensus_count == 4:
            ct_edge_pts += 4
        elif consensus_count == 3:
            ct_edge_pts += 2
        elif consensus_count == 2:
            ct_edge_pts += 1

        if "copy_trader_variations" in source_sys or strategy_name.lower().startswith("variation_"):
            variation_stats = copy_trader_scorebook.get("variation", {}).get(
                _normalize_copytrader_key(strategy_name)
            )
            if variation_stats and variation_stats.get("trades", 0) >= 10:
                if variation_stats.get("win_rate", 0) >= 0.60 and variation_stats.get("pnl_pct", 0) > 0:
                    ct_edge_pts += 4
                elif variation_stats.get("win_rate", 0) < 0.40:
                    ct_edge_pts -= 3
                breakdown["_variation_trades"] = variation_stats.get("trades", 0)

        ct_edge_pts = max(-6.0, min(12.0, ct_edge_pts))
        breakdown["copy_trader_edge"] = round(ct_edge_pts, 1)
        if ct_stats:
            breakdown["_copy_history_basis"] = ct_basis
            breakdown["_copy_history_trades"] = ct_stats.get("trades", 0)
            breakdown["_copy_history_wr"] = round(ct_stats.get("win_rate", 0) * 100, 1)
            breakdown["_copy_history_avg_pnl"] = round(ct_stats.get("avg_pnl", 0), 2)
        score += ct_edge_pts

    # =========================================================================
    # 11. Risk-warning penalty (-3 points)
    #     Symbols flagged with risk_warning in config.py (low liquidity,
    #     micro-cap, extreme volatility) get a small penalty to naturally
    #     deprioritize them vs safer picks at similar score levels.
    # =========================================================================
    risk_penalty = 0
    _pick_sym_upper = pick_symbol  # already uppercased + normalized above
    if _pick_sym_upper in _RISK_WARNING_SYMBOLS:
        risk_penalty = -3
    # Also check the raw symbol field (may be BAKEUSDT instead of BTC-USD format)
    elif (pick.get("symbol") or "").upper() in _RISK_WARNING_SYMBOLS:
        risk_penalty = -3
    score += risk_penalty
    breakdown["risk_warning_penalty"] = risk_penalty

    # =========================================================================
    # 12. Technical alignment gate (+5 / -25 points)
    #     Multi-timeframe RSI/MACD/SMA confirmation from technical_analyzer.
    #     Aligned picks (2/3 timeframes agree with direction) get a bonus.
    #     Misaligned picks get a TIERED penalty based on how many timeframes
    #     agree with the pick direction. Paper trade evidence: 6/8 misaligned
    #     picks lost money; only technically aligned picks survived.
    #
    #     technical_buy_tfs / technical_sell_tfs = count of 1h/4h/1d timeframes
    #     that signal BUY or SELL respectively (0-3 each).
    # =========================================================================
    tech_alignment = pick.get("technical_alignment")
    tech_pts = 0
    if tech_alignment is True:
        tech_pts = 5   # Technicals confirm direction (2/3+ TFs agree)
    elif tech_alignment is False:
        # Tiered penalty based on how many timeframes agree with direction
        _buy_tfs = int(pick.get("technical_buy_tfs", 0) or 0)
        _sell_tfs = int(pick.get("technical_sell_tfs", 0) or 0)
        # Count TFs agreeing with the pick's direction
        if _direction in ("LONG", "BUY"):
            _agreeing_tfs = _buy_tfs
        elif _direction in ("SHORT", "SELL"):
            _agreeing_tfs = _sell_tfs
        else:
            _agreeing_tfs = max(_buy_tfs, _sell_tfs)  # best guess
        if _agreeing_tfs == 0:
            tech_pts = -25  # 0/3 TFs agree -- catastrophic misalignment
        elif _agreeing_tfs == 1:
            tech_pts = -15  # 1/3 TFs agree -- strong misalignment
        else:
            tech_pts = -5   # 2/3 TFs agree but still flagged misaligned
        breakdown["_technical_agreeing_tfs"] = _agreeing_tfs
    # else: no technical data available, no adjustment
    score += tech_pts
    breakdown["technical_alignment"] = tech_pts
    if pick.get("technical_verdict"):
        breakdown["_technical_verdict"] = pick["technical_verdict"]

    # =========================================================================
    # 12b. Technical Confirmation from indicator correlation findings (-5 to +9)
    #      Uses indicator_predictive_power.json (self-tuning from closed picks).
    #      Fixed rules: VWAP deviation, consecutive candles, ATR%, stoch, RSI(2)
    #      Dynamic rules: auto-applies medium/strong recommendations
    #      Returns 0 if indicator data is missing (backwards-compatible).
    # =========================================================================
    if indicator_pp is None:
        indicator_pp = load_indicator_predictive_power()
    tech_conf_pts, tech_conf_detail = compute_technical_confirmation_score(pick, indicator_pp)
    score += tech_conf_pts
    breakdown["technical_confirmation"] = tech_conf_pts
    if tech_conf_detail:
        breakdown["_tech_conf_detail"] = tech_conf_detail

    # =========================================================================
    # 12b2. BTC Lead-Lag Causal Signal (+3 / -5 pts)
    #       From Granger causality tests: if BTC Granger-causes this alt,
    #       BTC's recent return predicts alt direction.
    #       +3 if BTC direction aligns with pick, -5 if opposing.
    #       Backwards-compatible: 0 if causal_filter not available.
    # =========================================================================
    btc_lead_pts = 0
    try:
        _extra_cf = pick.get("extra", {}) or {}
        btc_lead_pts = int(_extra_cf.get("btc_lead_boost", 0))
        # Clamp to [-5, +3] range
        btc_lead_pts = max(-5, min(3, btc_lead_pts))
    except (ValueError, TypeError):
        btc_lead_pts = 0
    score += btc_lead_pts
    breakdown["btc_lead_causal"] = btc_lead_pts

    # =========================================================================
    # 12c. Prediction Uncertainty bonus/penalty (-3 to +3)
    #      High ensemble agreement = +3, high disagreement = -3
    #      From model_calibration.py (backwards-compatible: 0 if unavailable)
    # =========================================================================
    uncertainty_adj = 0
    try:
        from model_calibration import get_uncertainty_elite_adjustment
        uncertainty_adj = get_uncertainty_elite_adjustment(pick)
    except ImportError:
        pass
    except Exception:
        pass
    score += uncertainty_adj
    breakdown["uncertainty_adjustment"] = uncertainty_adj

    # =========================================================================
    # Final score and grade
    # =========================================================================
    # Max theoretical: 35+30+20+0+10+15+5+0+20+5+10+5+3+5+10+10+5 = 188
    # But penalties (confluence -3, regime -30, volume -20, meta -5, risk -3, track -5)
    # can push score negative; floor at 0.
    # Scoring v2 (backtested 2026-03-22 on 547 closed picks):
    # Method 4 (Track Record Heavy) won:
    #   Top20% WR: 74.3% | PnL: +4.36% | PF: 1.90 | Separation: 59.6%
    # vs Current:
    #   Top20% WR: 74.3% | PnL: -2.87% | PF: 0.76 | Separation: 58.7%
    # Change: doubled track_record weight, halved ML heuristic weight

    # Normalize to 0-100 scale
    # New theoretical max ~114: ml(18) + fwd(30) + track(20) + lev(8) + pos(10) + rr(5) + prv(8) + sess(5) + reg(5) + vol(5)
    # Realistic achievable max ~90 (about 80% of theoretical)
    # Use 90 as divisor so a genuinely excellent pick scores 90-100
    raw_score = max(0, score)
    final_score = round(raw_score * 100 / 90)
    final_score = max(0, min(100, final_score))

    # =========================================================================
    # Super-signal score cap
    # Strategy names containing "super" inflate scores via source_system tier.
    # If the strategy has < 5 closed picks OR < 40% WR in our data, cap at 70.
    # This prevents unproven "super" strategies from ranking as elite.
    # =========================================================================
    if "super" in strategy_name.lower():
        _super_capped = False
        if strategy_perf and strategy_name in strategy_perf:
            _sp_super = strategy_perf[strategy_name]
            _super_closed = _sp_super.get("closed_picks", 0)
            _super_wr = _sp_super.get("win_rate", 0)
            if _super_closed < 5 or _super_wr < 0.40:
                _super_capped = True
        else:
            # No performance data at all — unproven, cap it
            _super_capped = True
        if _super_capped:
            final_score = min(final_score, 52)  # ~70/133 normalized
            breakdown["_super_signal_capped"] = True

    # =========================================================================
    # Regime + misalignment hard cap
    # If regime is adverse for the pick direction AND technicals are misaligned,
    # cap score at 65 -- below "conviction" threshold (70).
    # Paper trade evidence: misaligned longs in choppy/bearish regimes were
    # the worst performers (6/8 lost money).
    # =========================================================================
    if tech_alignment is False:
        _regime_cap_applied = False
        if _direction in ("LONG", "BUY") and _regime in (
            "choppy", "bear", "bearish", "downtrend", "crash", "crisis"
        ):
            final_score = min(final_score, 65)
            _regime_cap_applied = True
        elif _direction in ("SHORT", "SELL") and _regime in (
            "bull", "bullish", "trending", "uptrend"
        ):
            final_score = min(final_score, 65)
            _regime_cap_applied = True
        if _regime_cap_applied:
            breakdown["_regime_misalign_cap"] = 65

    # Score health check: detect if scoring is broken
    # If ml_pts + sys_pts + fwd_pts are ALL zero, something is wrong with data
    score_health = "OK"
    if ml_pts == 0 and sys_pts == 0 and fwd_pts == 0:
        score_health = "DATA_MISSING"  # No ML, no system tier, no forward data
    elif ml_pts == 0 and ml_score == 0.5:
        score_health = "ML_FALLBACK"  # Using default confidence, no real ML score
    breakdown["_health"] = score_health

    # Grade thresholds on 0-100 normalized scale:
    # S (90+), A (75+), B (55+), C (40+), D (25+), F (<25)
    if final_score >= 90:
        grade = "S"
    elif final_score >= 75:
        grade = "A"
    elif final_score >= 55:
        grade = "B"
    elif final_score >= 40:
        grade = "C"
    elif final_score >= 25:
        grade = "D"
    else:
        grade = "F"

    return {
        "elite_score": final_score,
        "elite_breakdown": breakdown,
        "elite_grade": grade,
    }


def enrich_picks_with_elite_score(
    picks: list[dict],
    data_dir: Optional[str | Path] = None,
) -> list[dict]:
    """
    Compute and attach elite_score to every pick in the list.
    Loads Monte Carlo results and strategy performance once,
    then scores all picks.

    Modifies picks in-place and returns them.
    """
    if not picks:
        return picks

    mc_results = load_monte_carlo_results(data_dir)
    strat_perf = load_strategy_performance(data_dir)
    copy_trader_scorebook = load_copy_trader_scorebook()

    scored_count = 0
    for pick in picks:
        result = compute_elite_score(pick, mc_results, strat_perf, copy_trader_scorebook)
        pick["elite_score"] = result["elite_score"]
        pick["elite_breakdown"] = result["elite_breakdown"]
        pick["elite_grade"] = result["elite_grade"]
        scored_count += 1

    # =========================================================================
    # Directional diversity penalty (-5 pts)
    # If ALL active picks are the same direction (all LONG or all SHORT),
    # apply a concentration penalty to encourage directional balance.
    # =========================================================================
    if scored_count >= 2:
        _dirs = []
        for p in picks:
            _d = (p.get("direction") or p.get("side") or "").upper().strip()
            if _d in ("LONG", "BUY"):
                _dirs.append("LONG")
            elif _d in ("SHORT", "SELL"):
                _dirs.append("SHORT")
        _unique_dirs = set(_dirs)
        if len(_dirs) >= 2 and len(_unique_dirs) == 1:
            # All picks same direction -- apply concentration penalty
            _conc_dir = list(_unique_dirs)[0]
            for p in picks:
                _p_score = p.get("elite_score", 0)
                p["elite_score"] = max(0, _p_score - 5)
                _bd = p.get("elite_breakdown", {})
                _bd["_concentration_penalty"] = -5
                _bd["_concentration_dir"] = _conc_dir
                p["elite_breakdown"] = _bd
            print(f"  [ELITE] Concentration penalty: all {len(_dirs)} picks are {_conc_dir}, -5 applied")

    if scored_count > 0:
        # Sort by elite_score descending
        picks.sort(key=lambda p: p.get("elite_score", 0), reverse=True)

        top = picks[0]
        top_score = top.get("elite_score", 0)
        top_grade = top.get("elite_grade", "?")
        print(f"  [ELITE] Scored {scored_count} picks. "
              f"Top: {top.get('symbol', '?')} ({top.get('strategy', '?')}) "
              f"= {top_score}/183 [{top_grade}]")

        # Distribution summary
        s_count = sum(1 for p in picks if p.get("elite_grade") == "S")
        a_count = sum(1 for p in picks if p.get("elite_grade") == "A")
        b_count = sum(1 for p in picks if p.get("elite_grade") == "B")
        rest = scored_count - s_count - a_count - b_count
        print(f"  [ELITE] Distribution: {s_count}S / {a_count}A / {b_count}B / {rest} other")

    return picks


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Test with a mock pick
    test_pick = {
        "strategy": "rsi_macd_confluence",
        "symbol": "BTC-USD",
        "ml_score": 0.82,
        "confidence": 0.75,
        "forward_wr": 0.65,
        "forward_trades": 20,
        "forward_validated": True,
        "risk_reward": 2.5,
        "volume_ratio": 1.8,
        "convergence": 2,
        "regime_compatible": True,
        "regime_penalty": 0,
        "entry_price": 80000,
        "take_profit": 85000,
        "stop_loss": 78000,
        "direction": "LONG",
        "regime_at_entry": "bull",
    }

    mc = load_monte_carlo_results()
    sp = load_strategy_performance()

    result = compute_elite_score(test_pick, mc, sp)
    print(f"\nTest pick score: {result['elite_score']}/183 [{result['elite_grade']}]")
    print(f"Breakdown: {json.dumps(result['elite_breakdown'], indent=2)}")

    # Test with a weak pick
    weak_pick = {
        "strategy": "unknown_strategy_xyz",
        "symbol": "SHIB-USD",
        "ml_score": 0.35,
        "confidence": 0.40,
        "forward_wr": 0,
        "forward_trades": 0,
        "risk_reward": 0.8,
        "volume_ratio": 0.5,
        "regime_compatible": False,
        "regime_penalty": 0.30,
    }

    result2 = compute_elite_score(weak_pick, mc, sp)
    print(f"\nWeak pick score: {result2['elite_score']}/183 [{result2['elite_grade']}]")
    print(f"Breakdown: {json.dumps(result2['elite_breakdown'], indent=2)}")
    print(f"\nElite scoring differentiates: {result['elite_score']} vs {result2['elite_score']} "
          f"(delta={result['elite_score'] - result2['elite_score']})")
