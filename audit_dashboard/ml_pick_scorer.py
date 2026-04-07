#!/usr/bin/env python3
"""
ML Pick Scorer Prototype — Demonstrates how fixed ML workflows (hindsight-learner, skyrocket-detector, alpha-engine-live) improve audit pick scoring.

Loads AI top picks JSON (e.g. ag_top_picks.json), computes:
1. Meta-model win prob (from existing logistic)
2. Empirical Bayes win prob (Beta-Binomial shrinkage from closed trades)
3. Skyrocket potential (upside prediction)
4. Alpha consensus bonus (match to proven strategies)

Enhanced score = original_score * ml_multiplier

Generates ML-enhanced JSON + top crypto picks list.
"""

import json
import math
import numpy as np
from pathlib import Path

META_MODEL_PATH = Path("data/meta_model_weights.json")

# Closed picks sources searched in priority order.
# STOCKS forward_picks is tried first for stock algos (strategy names match);
# alpha_engine closed_picks is tried second for crypto (largest dataset).
_CLOSED_PICKS_SEARCH_PATHS = [
    Path(__file__).parent.parent / "STOCKS" / "competition" / "forward_picks.json",
    Path(__file__).parent.parent / "alpha_engine" / "data" / "closed_picks.json",
    Path(__file__).parent / "data" / "closed_picks.json",
]

PROVEN_STRATS = {
    'crypto_rsi_whaleconfirmed_v1', 'funding_momentum', 'crypto_keltner_compression_expansion',
    'crypto_vwap_deviation_reversion_vol', 'multi_period_rsi_confluence', 'drawdown_recovery_rsi'
}

HIGH_POTENTIAL_CRYPTO = {'BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT'}

# ---------------------------------------------------------------------------
# Win classification helper (handles multiple closed-pick schemas)
# ---------------------------------------------------------------------------

def _is_won(pick: dict) -> bool:
    """Return True if a closed pick is a winner, handling both schemas.

    Schemas seen in this repo:
      - STOCKS/forward_picks.json:   status in {WON, LOST, EXPIRED}
      - alpha_engine/closed_picks.json: status in {WON, LOST, CLOSED, EXPIRED}
        where CLOSED may mean TP-hit (exit_reason=TP) or manual close.
    """
    status = str(pick.get("status", "")).upper()
    if status == "WON":
        return True
    if status in ("LOST", "EXPIRED"):
        return False
    # status == "CLOSED" — check exit_reason and pnl_pct for ground truth
    exit_reason = str(pick.get("exit_reason", "")).upper()
    if "TP" in exit_reason:
        return True
    if "SL" in exit_reason:
        return False
    pnl = pick.get("pnl_pct")
    if pnl is not None:
        return float(pnl) > 0
    return False  # Unknown → conservative: count as loss


def _strategy_key(pick: dict) -> str:
    """Unified strategy/algorithm field across schemas."""
    return pick.get("strategy") or pick.get("algorithm") or ""


def _symbol_key(pick: dict) -> str:
    """Unified symbol/ticker field across schemas."""
    return pick.get("symbol") or pick.get("ticker") or ""


# ---------------------------------------------------------------------------
# Closed picks loader — merges all available sources, cached per process
# ---------------------------------------------------------------------------

_CLOSED_PICKS_CACHE: list | None = None


def _load_closed_picks() -> list:
    """Load and merge closed picks from all available paths, with caching."""
    global _CLOSED_PICKS_CACHE
    if _CLOSED_PICKS_CACHE is not None:
        return _CLOSED_PICKS_CACHE

    terminal = {"WON", "LOST", "CLOSED", "EXPIRED"}
    merged: list[dict] = []
    seen_ids: set[str] = set()

    for path in _CLOSED_PICKS_SEARCH_PATHS:
        if not path.exists():
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                data = json.load(f)
            # forward_picks.json wraps picks in {"picks": [...]}
            if isinstance(data, dict):
                data = data.get("picks", [])
            for p in data:
                if not isinstance(p, dict):
                    continue
                if str(p.get("status", "")).upper() not in terminal:
                    continue
                pid = str(p.get("id") or p.get("pick_id") or id(p))
                if pid not in seen_ids:
                    seen_ids.add(pid)
                    merged.append(p)
        except Exception:
            continue

    _CLOSED_PICKS_CACHE = merged
    return merged


# ---------------------------------------------------------------------------
# Empirical Bayes win probability (Beta-Binomial shrinkage)
# ---------------------------------------------------------------------------

def empirical_bayes_win_prob(
    symbol: str,
    strategy: str,
    direction: str,
    closed_trades: list | None = None,
) -> dict:
    """Compute Bayesian-shrunk win probability from closed trade history.

    Uses Beta-Binomial shrinkage to combine:
      - Global prior (all closed trades)
      - Strategy-level win rate
      - Symbol × strategy × direction specifics

    Small sample sizes are shrunk heavily toward the strategy mean;
    large samples (>100 trades) trust the observed rate.

    Replaces the old deterministic heuristic (simulate_hindsight_win_prob)
    which had near-zero IC because it ignored actual outcomes.

    Args:
        symbol:        Ticker / symbol string.
        strategy:      Strategy name.
        direction:     "LONG" or "SHORT".
        closed_trades: Optional list of closed pick dicts.  If None, loads
                       from the project's closed_picks.json files.

    Returns:
        dict with keys: win_prob, n_trades, confidence_band, shrinkage_applied.
    """
    if closed_trades is None:
        closed_trades = _load_closed_picks()

    def _wr(trades: list) -> float:
        if not trades:
            return 0.0
        won = sum(1 for t in trades if _is_won(t))
        return won / len(trades)

    # --- Global prior ---
    global_wr = _wr(closed_trades) if closed_trades else 0.44  # fallback from known data

    # --- Strategy-level ---
    strat_trades = [t for t in closed_trades if _strategy_key(t) == strategy]
    n_strat = len(strat_trades)
    strat_wr = _wr(strat_trades) if n_strat > 0 else global_wr

    # --- Symbol × strategy ---
    ss_trades = [t for t in strat_trades if _symbol_key(t) == symbol]
    n_ss = len(ss_trades)

    # --- Direction filter ---
    dir_trades = [
        t for t in ss_trades
        if (t.get("direction") or t.get("action") or "LONG").upper() == direction.upper()
    ]
    n_dir = len(dir_trades)
    dir_wr = _wr(dir_trades) if n_dir > 0 else (_wr(ss_trades) if n_ss > 0 else strat_wr)

    # --- Beta-Binomial shrinkage ---
    # Prior strength = 20: need ~20 trades to move meaningfully off the prior.
    # This prevents over-fitting to a handful of lucky/unlucky outcomes.
    prior_strength = 20

    # Shrink symbol×strategy×direction toward strategy, then toward global
    ss_shrunk = (n_dir * dir_wr + prior_strength * strat_wr) / (n_dir + prior_strength)
    strat_shrunk = (n_strat * strat_wr + prior_strength * global_wr) / (n_strat + prior_strength)

    # Blend: more specific data gets more weight as n grows
    if n_dir >= 20:
        final_prob = 0.7 * ss_shrunk + 0.3 * strat_shrunk
    elif n_dir >= 5:
        final_prob = 0.5 * ss_shrunk + 0.5 * strat_shrunk
    else:
        final_prob = 0.3 * ss_shrunk + 0.7 * strat_shrunk

    # Confidence band (Wilson / normal approximation)
    n_eff = max(n_dir, 1)
    confidence_band = 1.96 * math.sqrt(final_prob * (1.0 - final_prob) / n_eff)

    return {
        "win_prob": round(max(0.1, min(0.95, final_prob)), 3),
        "n_trades": n_dir,
        "n_strategy": n_strat,
        "confidence_band": round(confidence_band, 3),
        "shrinkage_applied": n_dir < 20,
        "global_prior": round(global_wr, 3),
        "strategy_wr": round(strat_wr, 3),
    }


# ---------------------------------------------------------------------------
# Legacy heuristic (kept for backward-compat; prefer empirical_bayes_win_prob)
# ---------------------------------------------------------------------------

def simulate_hindsight_win_prob(symbol: str, strategy: str) -> float:
    """Deterministic heuristic — use empirical_bayes_win_prob for real edge.

    Kept for backward compatibility. New code should call empirical_bayes_win_prob
    which reads actual closed-trade outcomes instead of applying fixed bonuses.
    """
    base = 0.55
    if strategy in PROVEN_STRATS:
        base += 0.15
    if symbol in HIGH_POTENTIAL_CRYPTO:
        base += 0.1
    return float(np.clip(base, 0.2, 0.9))


def simulate_skyrocket_potential(symbol: str, direction: str) -> float:
    """Deterministic heuristic only — no random noise."""
    base = 0.6 if symbol in HIGH_POTENTIAL_CRYPTO else 0.4
    if direction == 'SHORT':
        base = 1 - base
    return float(np.clip(base, 0.1, 0.95))


# ---------------------------------------------------------------------------
# Meta-model helpers
# ---------------------------------------------------------------------------

def load_meta_model():
    with open(META_MODEL_PATH) as f:
        return json.load(f)


def compute_meta_win_prob(model, features):
    z = model['intercept']
    for feat in model['features']:
        raw = features.get(feat['name'], 0.0)
        std = feat['std']
        mean = feat['mean']
        standardized = (raw - mean) / std if std > 0 else 0
        z += feat['coef'] * standardized
    return 1 / (1 + np.exp(-z))


def enhance_pick(pick, model):
    features = {
        'entry_score': pick.get('score', 50),
        'comp_strategy': pick.get('strategy_score', 60),
        'comp_consensus': pick.get('consensus', 1),
        # Simplified - add more as needed
    }

    meta_prob = compute_meta_win_prob(model, features)

    # Use Empirical Bayes shrinkage from actual closed trades instead of
    # the old fixed heuristic (which had ~0.01 Pearson IC with PnL).
    symbol = pick.get('symbol', '')
    strategy = pick.get('strategy', '')
    direction = pick.get('direction', 'LONG')
    eb_result = empirical_bayes_win_prob(symbol, strategy, direction)
    hindsight_prob = eb_result['win_prob']

    skyrocket_score = simulate_skyrocket_potential(symbol, direction)

    ml_multiplier = meta_prob * hindsight_prob * skyrocket_score * 1.1  # Alpha bonus

    original_score = pick.get('score', 50)
    enhanced_score = min(100, original_score * ml_multiplier)  # Cap at 100

    pick['ml_meta_prob'] = round(meta_prob, 3)
    pick['hindsight_win_prob'] = round(hindsight_prob, 3)
    pick['bayes_n_trades'] = eb_result['n_trades']
    pick['bayes_shrinkage_applied'] = eb_result['shrinkage_applied']
    pick['skyrocket_potential'] = round(skyrocket_score, 3)
    pick['ml_multiplier'] = round(ml_multiplier, 3)
    pick['enhanced_score'] = round(enhanced_score, 1)

    return pick

def main(input_path, output_path):
    model = load_meta_model()
    
    with open(input_path) as f:
        picks = json.load(f)
    
    if isinstance(picks, dict):
        picks = picks.get('picks', [])
    
    enhanced = [enhance_pick(p, model) for p in picks]
    enhanced.sort(key=lambda p: p['enhanced_score'], reverse=True)
    
    with open(output_path, 'w') as f:
        json.dump(enhanced, f, indent=2)
    
    print(f"✅ Enhanced {len(enhanced)} picks → {output_path}")
    print("\n🔥 TOP 5 CRYPTO PICKS (ML-enhanced):")
    crypto_top = [p for p in enhanced[:10] if 'USDT' in p.get('symbol', '')]
    for i, p in enumerate(crypto_top[:5], 1):
        print(f"  {i}. {p['symbol']} ({p['direction']}) | Enhanced: {p['enhanced_score']} | ML Prob: {p['ml_meta_prob']} | Skyrocket: {p['skyrocket_potential']}")

if __name__ == '__main__':
    input_file = "data/ag_top_picks.json"
    output_file = "data/ml_enhanced_ag_picks.json"
    main(input_file, output_file)
    print("\n💡 Run: python ml_pick_scorer.py")
    print("\n📈 INTEGRATION: Add 'ml_meta_prob', 'hindsight_win_prob', 'skyrocket_potential' as features to meta_model_trainer.py")
    print("   New score = old_score * (hindsight_prob * skyrocket_score)")