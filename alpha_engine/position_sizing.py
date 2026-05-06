# position_sizing.py — Kelly criterion + hard cap position sizing for Antigravity
# Provides: annotate_signal_with_kelly(), get_position_size()
# Imported by: alpha_engine/forward_validator.py (line ~173)
# Kimi Risk Review: Kelly incompatible with 0.5% hard cap (kurtosis=77.1)
# Plan: USE 0.5% hard cap only — Kelly is decorative, cap dominates

import math
from typing import Optional

# ── Hard Cap (Primary — used for all positions) ─────────────────────────────
# Kimi Risk Review: kurtosis=77.1 = 25.7x normal tail risk.
# Kelly (26.7%) incompatible with 1% cap — effective Kelly is 0.019x.
# Recommendation: 0.5% hard cap only, no Kelly decoration.
PER_TRADE_RISK_CAP_PCT: float = 0.5  # 0.5% of capital per trade
MAX_OPEN_PICKS: int = 20  # matches circuit breaker GREEN limit

# ── Position Size Caps ───────────────────────────────────────────────────────
MAX_POSITION_PCT: float = 5.0  # max % of capital per single position

def compute_kelly_fraction(win_rate: float, avg_win: float, avg_loss: float) -> float:
    """Compute Kelly fraction for informational annotation. Not used for sizing."""
    r = avg_win / avg_loss if avg_loss > 0 else 1.0
    q = 1.0 - win_rate
    kelly = win_rate - q / r if r > 0 else 0.0
    return max(0.0, kelly)  # no cap needed — informational only


def get_position_size(
    capital: float,
    entry_price: float,
    stop_pct: float,
    kelly_fraction: Optional[float] = None,
    regime: str = 'NORMAL',
    kurtosis_override: Optional[float] = None,
) -> dict:
    r = PER_TRADE_RISK_CAP_PCT / 100.0  # 0.005

    if stop_pct <= 0 or entry_price <= 0 or capital <= 0:
        return {
            'position_size_usd': 0.0,
            'quantity': 0.0,
            'risk_amount': 0.0,
            'kelly_fraction': kelly_fraction or 0.0,
            'regime': regime,
            'method': 'zero_invalid',
        }

    # Primary method: hard cap at PER_TRADE_RISK_CAP_PCT
    risk_amount = capital * r

    if stop_pct > 0:
        quantity = risk_amount / (entry_price * (stop_pct / 100.0))
        position_usd = quantity * entry_price
    else:
        position_usd = capital * r
        quantity = position_usd / entry_price if entry_price > 0 else 0.0


    # Kurtosis penalty FIRST: reduce raw position for high-volatility regimes.
    # Then cap enforces the hard ceiling on the already-penalty-adjusted position.
    # This order ensures kurtosis meaningfully reduces sizing before the cap kicks in.
    # kurtosis=10 -> penalty=1.0 (no change), kurtosis=77.1 -> penalty=0.36 (36% of base)
    kurtosis = kurtosis_override if kurtosis_override is not None else 77.1
    if kurtosis > 10.0:
        penalty = math.sqrt(10.0 / max(kurtosis, 10.01))  # reciprocal, never exceeds 1.0
        penalty = max(penalty, 0.1)  # floor: never below 10% of base position
        position_usd *= penalty
        quantity *= penalty

    # Cap at MAX_POSITION_PCT of capital (hard ceiling, applied after penalty)
    max_pos_dollars = capital * (MAX_POSITION_PCT / 100.0)
    if position_usd > max_pos_dollars:
        position_usd = max_pos_dollars
        quantity = position_usd / entry_price if entry_price > 0 else 0.0

    return {
        'position_size_usd': round(position_usd, 2),
        'quantity': round(quantity, 8),
        'risk_amount': round(risk_amount, 2),
        'kelly_fraction': kelly_fraction or 0.0,
        'regime': regime,
        'method': 'hard_cap_0.5pct',
        'kurtosis_penalty': round(math.sqrt(10.0 / max(kurtosis, 10.01)), 4) if kurtosis > 10 else 1.0,
    }


def annotate_signal_with_kelly(
    signal: dict,
    capital: float,
    kelly_tier: str = 'half',  # 'half', 'quarter', 'full' — informational only
    regime: str = 'NORMAL',
    kurtosis_override: Optional[float] = None,
) -> dict:
    entry_price = signal.get('entry_price') or signal.get('current_price') or 0.0
    stop_pct = signal.get('stop_loss_pct') or signal.get('stop_pct') or 1.5  # default 1.5%

    win_rate = signal.get('win_rate', 0.5)
    avg_win = signal.get('avg_win_pct', 2.0)
    avg_loss = signal.get('avg_loss_pct', 1.0)

    kelly = compute_kelly_fraction(win_rate, avg_win, avg_loss)

    # Informational Kelly values (NOT used for sizing)
    kelly_tiers = {'full': 1.0, 'half': 0.5, 'quarter': 0.25, 'eighth': 0.125}
    tier_mult = kelly_tiers.get(kelly_tier, 0.5)
    kelly_fraction_used = kelly * tier_mult

    size_result = get_position_size(
        capital=capital,
        entry_price=entry_price,
        stop_pct=stop_pct,
        kelly_fraction=kelly_fraction_used,
        regime=regime,
        kurtosis_override=kurtosis_override,
    )

    # Annotate the signal dict in-place
    signal['kelly_fraction'] = round(kelly_fraction_used, 6)
    signal['kelly_full'] = round(kelly, 6)
    signal['kelly_tier'] = kelly_tier
    signal['position_size_usd'] = size_result['position_size_usd']
    signal['position_quantity'] = size_result['quantity']
    signal['risk_amount_usd'] = size_result['risk_amount']
    signal['position_method'] = size_result['method']  # always 'hard_cap_0.5pct'
    signal['per_trade_risk_pct'] = PER_TRADE_RISK_CAP_PCT

    return signal


def apply_conformal_multiplier(picks: list[dict], multiplier: float = 1.0) -> list[dict]:
    for p in picks:
        if 'position_size_usd' in p:
            p['position_size_usd'] = round(p['position_size_usd'] * multiplier, 2)
    return picks
