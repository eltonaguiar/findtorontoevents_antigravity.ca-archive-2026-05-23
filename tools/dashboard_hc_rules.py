"""
Mirror of audit dashboard `passesHighConvictionPick` (template.html / index.html).

Keep in sync when JS changes — run `python tools/validate_dashboard_parity.py`.
"""
from __future__ import annotations

from typing import Any, Mapping

_HC_CRYPTO_SYMS = frozenset(
    [
        "DOTUSDT",
        "SUIUSDT",
        "LTCUSDT",
        "XRPUSDT",
        "NEARUSDT",
        "LINKUSDT",
        "ATOMUSDT",
        "SOLUSDT",
        "BNBUSDT",
        "ADAUSDT",
        "DOGEUSDT",
        "ETHUSDT",
        "BTCUSDT",
    ]
)
_HC_CRYPTO_STRATS = (
    "fear_greed_contrarian",
    "keltner",
    "obv_support_divergence",
    "drawdown_recovery_rsi",
)
_HC_EQUITY_STRATS = (
    "meme-velocity",
    "rs-breakout-scout",
    "rsi-divergence-scout",
    "classic momentum",
    "vix-mean-rev-scout",
    "bollinger mr",
)
_HC_EQUITY_SYMS = (
    "AMC",
    "MA",
    "CVX",
    "XOM",
    "CLOV",
    "GME",
    "NVDA",
    "AAPL",
    "TSLA",
    "MSFT",
)
_HC_COMMODITY_SYMS = (
    "GLD",
    "SLV",
    "USO",
    "UNG",
    "DBC",
    "DBE",
    "PDBC",
    "GOLD",
    "SILVER",
    "OIL",
    "NATURAL",
)


def _num(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def passes_high_conviction_heuristics_only(pick: Mapping[str, Any] | None) -> bool:
    """
    Same as `passes_high_conviction_pick` but **without** the hf_conviction_tier /
    conviction_tier short-circuit. Use for parity vs `classify_hf_conviction_tier` on
    rows that do not have tier fields persisted (e.g. closed_picks.json).
    """
    p = pick or {}
    return _passes_hc_body(p)


def passes_high_conviction_pick(pick: Mapping[str, Any] | None) -> bool:
    """
    Same logic as `function passesHighConvictionPick(p)` in audit_dashboard/template.html.
    """
    p = pick or {}
    ht = p.get("hf_conviction_tier")
    if ht in ("S", "A", "B"):
        return True
    ct = p.get("conviction_tier")
    if ct in ("S", "A", "B"):
        return True

    return _passes_hc_body(p)


def _passes_hc_body(p: Mapping[str, Any]) -> bool:
    sym = str(p.get("symbol") or "").upper()
    strat = str(p.get("strategy") or "").lower()
    asset_class = str(p.get("asset_class") or p.get("asset_class_type") or "").upper()
    if asset_class in ("STOCKS", "PENNY_STOCK", "EQUITIES"):
        asset_class = "EQUITY"
    if asset_class == "COMMODITIES":
        asset_class = "COMMODITY"
    if not asset_class:
        asset_class = "CRYPTO"

    trust = _num(p.get("trust_score") or p.get("trust_score_1"), 0.0)
    fwd_wr = _num(p.get("strat_fwd_wr") or p.get("forward_wr"), 0.0)
    if fwd_wr > 1.5:
        fwd_wr = fwd_wr / 100.0
    cf = _num(p.get("confidence"), 0.0)
    if cf > 1:
        cf = cf / 100.0
    sc = _num(p.get("score"), 0.0)

    if asset_class == "CRYPTO":
        if sym in _HC_CRYPTO_SYMS and any(s in strat for s in _HC_CRYPTO_STRATS):
            return True
        if trust >= 6 and fwd_wr >= 0.55:
            return True
        if cf >= 0.75 and sc >= 60:
            return True

    if asset_class in ("EQUITY", "STOCK"):
        if any(s in strat for s in _HC_EQUITY_STRATS):
            return True
        if any(s in sym for s in _HC_EQUITY_SYMS):
            return True
        if trust >= 4.0 and fwd_wr >= 0.40:
            return True
        if sc >= 65 and (trust >= 4.0 or fwd_wr >= 0.38):
            return True

    if asset_class == "FOREX":
        if "bollinger" in strat:
            return True
        if trust >= 4.0 and fwd_wr >= 0.35:
            return True
        if sc >= 70 and (trust >= 4.0 or "bollinger" in strat):
            return True

    if asset_class == "ETF":
        if trust >= 5.0 and fwd_wr >= 0.45:
            return True
        if sc >= 65 and trust >= 4.0:
            return True

    if asset_class == "COMMODITY":
        if any(s in sym for s in _HC_COMMODITY_SYMS):
            return True
        if trust >= 6.0 and fwd_wr >= 0.50 and sc >= 75:
            return True

    if asset_class == "FUTURES":
        if trust >= 7.0 and fwd_wr >= 0.60 and sc >= 80:
            return True

    return False


def passes_high_conviction_with_stamped_tier(
    pick: Mapping[str, Any] | None, tier: str | None
) -> bool:
    """Dashboard behavior if `hf_conviction_tier` were set from the classifier output."""
    p = dict(pick or {})
    if tier in ("S", "A", "B"):
        p["hf_conviction_tier"] = tier
    return passes_high_conviction_pick(p)
