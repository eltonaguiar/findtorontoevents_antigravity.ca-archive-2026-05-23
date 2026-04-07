"""
Load unified risk policy JSON (HF P1).

Safe defaults if file missing or invalid. See config/risk_policy.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_PATH = _REPO_ROOT / "config" / "risk_policy.json"

_FALLBACK: dict[str, Any] = {
    "version": 1,
    "crypto": {
        "max_equity_pct_per_symbol": 10,
        "max_equity_pct_per_direction": 20,
        "max_portfolios_same_symbol_direction": 2,
        "per_trade_cap_pct": 5,
    },
    "hf_portfolio": {
        "max_daily_var_pct_cap": 5,
        "max_exposure_pct_per_asset_class": 10,
        "max_exposure_pct_per_symbol": 5,
        "atr_stop_multiplier": 2.0,
    },
    "sports": {"max_stake_pct_bankroll": 5},
}


def load_risk_policy(path: Path | None = None) -> dict[str, Any]:
    """Return merged policy dict; never raises."""
    p = path or _DEFAULT_PATH
    out = json.loads(json.dumps(_FALLBACK))
    if not p.is_file():
        return out
    try:
        raw = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        if isinstance(raw, dict):
            out.update(raw)
            if isinstance(raw.get("crypto"), dict):
                out["crypto"] = {**_FALLBACK["crypto"], **raw["crypto"]}
            if isinstance(raw.get("sports"), dict):
                out["sports"] = {**_FALLBACK["sports"], **raw["sports"]}
            if isinstance(raw.get("hf_portfolio"), dict):
                out["hf_portfolio"] = {**_FALLBACK["hf_portfolio"], **raw["hf_portfolio"]}
    except (json.JSONDecodeError, OSError, TypeError):
        pass
    return out


def get_atr_stop_multiplier(policy: dict[str, Any] | None = None) -> float:
    """ATR multiple for dynamic stops from ``hf_portfolio.atr_stop_multiplier`` (default 2.0)."""
    p = policy or load_risk_policy()
    hf = p.get("hf_portfolio") or {}
    try:
        return float(hf.get("atr_stop_multiplier", 2.0))
    except (TypeError, ValueError):
        return 2.0
