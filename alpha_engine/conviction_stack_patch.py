"""
conviction_stack_patch.py — Drop-in patch for alpha_engine/conviction_stack.py

Changes (v1 → v2):
1. When forward_trades == 0, use confidence >= 0.80 as proxy instead of rejecting
2. Add non-crypto tier paths for PEAD, quality_value strategies
3. Relax elite range (30-90 instead of 41-80) — most picks have backfilled elite

Apply: copy the relevant functions into conviction_stack.py, replacing the originals.
"""

from typing import Any, Optional


# === PATCH 1: Relaxed _wr_elite_ok with fallback ===
# Replace the inner _wr_elite_ok function in classify_hf_conviction_tier

def _wr_elite_ok_patched(pick: dict, n: int, wr: float, elite: float, 
                          emin: float, emax: float, min_wr: float, min_n: int,
                          conf_threshold: float = 0.0) -> bool:
    """
    Relaxed WR/elite check with confidence fallback.
    
    Original: required n >= 5 AND wr >= 55 AND elite in [41,80]
    Patched:  if n >= 3 AND wr >= 50 AND elite in [30,90] → pass
              elif n == 0 AND confidence >= 0.80 → pass (proxy for missing data)
              else → fail
    """
    if n >= min_n and wr >= min_wr and emin <= elite <= emax:
        return True
    
    # Fallback: no forward data but high confidence
    if n == 0 and conf_threshold > 0:
        conf = pick.get("confidence", 0)
        if conf and float(conf) >= conf_threshold:
            return True
    
    return False


# === PATCH 2: Non-crypto tier classification ===
# Add after the existing Tier B INTRADAY block

NON_CRYPTO_TIER_B_STRATEGIES = {
    "pead_earnings_drift", "quality_minus_junk", "quality_value", 
    "earnings_drift", "pead",
}

NON_CRYPTO_TIER_A_STRATEGIES = {
    "pead_earnings_drift", "quality_value",
}


def classify_non_crypto_conviction(pick: dict, cfg: dict) -> tuple[Optional[str], list[str]]:
    """
    Non-crypto conviction tiers.
    
    Tier A: PEAD/quality strategies + confidence >= 0.82 + LONG + regime OK
    Tier B: PEAD/quality strategies + confidence >= 0.75
    """
    from alpha_engine.conviction_stack import _is_crypto_pick, _norm_sym, _pick_regime_blob, _regime_bull_neutral
    
    sym = _norm_sym(str(pick.get("symbol") or ""))
    if _is_crypto_pick(pick, sym):
        return None, []  # Crypto handled by existing logic
    
    strat = str(pick.get("strategy") or "").lower()
    direction = str(pick.get("direction") or "LONG").upper()
    conf = float(pick.get("confidence", 0) or 0)
    regime = _pick_regime_blob(pick)
    
    # Normalize confidence to 0-1
    if conf > 1:
        conf = conf / 100
    
    is_tier_a_strat = any(s in strat for s in NON_CRYPTO_TIER_A_STRATEGIES)
    is_tier_b_strat = any(s in strat for s in NON_CRYPTO_TIER_B_STRATEGIES)
    
    a_threshold = float(cfg.get("non_crypto_tier_a_confidence_threshold", 0.82))
    b_threshold = float(cfg.get("non_crypto_tier_b_confidence_threshold", 0.75))
    
    # Tier A: high-quality strategy + high confidence + regime OK
    if is_tier_a_strat and conf >= a_threshold and direction == "LONG":
        if _regime_bull_neutral(regime, cfg):
            return "A", ["non_crypto_pead_quality_high_conf"]
    
    # Tier B: proven strategy + decent confidence
    if is_tier_b_strat and conf >= b_threshold and direction == "LONG":
        return "B", ["non_crypto_proven_strategy_conf"]
    
    return None, []


# === PATCH 3: Integration instruction ===
# In classify_hf_conviction_tier(), before the final `return None, []`, add:
#
#     # Non-crypto tier paths
#     nc_tier, nc_reasons = classify_non_crypto_conviction(pick, cfg)
#     if nc_tier:
#         return nc_tier, nc_reasons
#
# And replace _wr_elite_ok() with _wr_elite_ok_patched() passing conf_threshold.


if __name__ == '__main__':
    # Test with mock non-crypto picks
    test_picks = [
        {"symbol": "AAPL", "strategy": "pead_earnings_drift", "direction": "LONG",
         "confidence": 0.85, "regime": "bull", "asset_class": "EQUITY"},
        {"symbol": "PFE", "strategy": "quality_minus_junk", "direction": "LONG",
         "confidence": 0.76, "regime": "neutral", "asset_class": "EQUITY"},
        {"symbol": "XOM", "strategy": "momentum_cascade", "direction": "LONG",
         "confidence": 0.70, "regime": "bull", "asset_class": "EQUITY"},
    ]
    
    cfg = {"non_crypto_tier_a_confidence_threshold": 0.82, 
           "non_crypto_tier_b_confidence_threshold": 0.75,
           "bull_neutral_substrings": ["bull", "neutral"]}
    
    for pick in test_picks:
        tier, reasons = classify_non_crypto_conviction(pick, cfg)
        print(f"{pick['symbol']:6} {pick['strategy']:25} conf={pick['confidence']} → Tier: {tier} {reasons}")
