"""Strategy-level decay guard — rolling 7d WR monitoring with auto-reduce.

Integrates with concentration_model.py and auto_rollback_triggers.py.
Fires BEFORE pick emission; prevents decayed strategies from consuming capital.

Deploy: 2026-05-02 emergency triage for 11 strategies in rolling decay.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CLOSED_PICKS_PATH = REPO_ROOT / "alpha_engine" / "data" / "closed_picks.json"
DECAY_STATE_PATH = REPO_ROOT / "alpha_engine" / "data" / "strategy_decay_state.json"

# Thresholds
ROLLING_WINDOW_DAYS = 7
WR_DROP_THRESHOLD_PCT = 20.0  # >20pp drop from baseline triggers reduce
WR_KILL_THRESHOLD_PCT = 15.0  # <15% rolling 7d WR triggers kill
MIN_TRADES_IN_WINDOW = 5

# Emergency overrides from 2026-05-02 diagnostic
EMERGENCY_OVERRIDES: dict[str, dict[str, Any]] = {
    "gainer_compression_relaxed_mut": {"action": "kill", "reason": "mutated negative edge"},
    "signal_engine_momentum_mut": {"action": "kill", "reason": "mutation of decaying strategy"},
    "futures_momentum": {"action": "incubator", "reason": "insufficient n (~20 trades)"},
    "keltner_compression_expansion_xrp_v1": {"action": "suspend", "reason": "XRP microstructure change (SEC litigation volatility)"},
    "crypto_choppiness_regime_switch_v1": {"action": "suspend", "reason": "regime mismatch — high-vol directional not handled"},
    "forex_rsi2_mean_reversion": {"action": "paper_only", "reason": "forex asset class FAIL (PF 0.26 post-fix)"},
    "myfxbook_retail_contrarian": {"action": "paper_only", "reason": "forex asset class FAIL (PF 0.26 post-fix)"},
    "stocks_rsi2_pullback": {"action": "reduce_50", "max_hold_hours": 48, "reason": "mean-reversion time decay beyond 48h half-life"},
    "MomentumEMA": {"action": "reduce_25", "min_adx": 25, "reason": "whipsaw in low-ADX environment"},
    "goldmine_1x_consensus": {"action": "reduce_75", "weight_by_contributor_wr": True, "reason": "consensus dilution from degraded contributors"},
}


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    s = str(value).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _is_win(pick: dict) -> bool:
    pnl = pick.get("pnl_pct")
    if pnl is None:
        return str(pick.get("status", "")).upper() == "WON"
    try:
        return float(pnl) > 0
    except (TypeError, ValueError):
        return False


def load_closed_picks() -> list[dict]:
    try:
        with open(CLOSED_PICKS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def compute_rolling_wr(strategy_name: str, days: int = 7) -> dict:
    """Compute rolling WR for a specific strategy."""
    picks = load_closed_picks()
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    recent = [
        p for p in picks
        if p.get("strategy") == strategy_name
        and _parse_ts(p.get("closed_at")) is not None
        and _parse_ts(p.get("closed_at")) >= cutoff
    ]

    if len(recent) < MIN_TRADES_IN_WINDOW:
        return {"wr_pct": None, "n": len(recent), "status": "insufficient_data"}

    wins = sum(1 for p in recent if _is_win(p))
    wr_pct = (wins / len(recent)) * 100.0

    return {
        "wr_pct": round(wr_pct, 1),
        "n": len(recent),
        "status": "ok"
    }


def compute_baseline_wr(strategy_name: str, min_trades: int = 50) -> float | None:
    """Compute historical baseline WR (last 200 trades or all-time)."""
    picks = load_closed_picks()
    strategy_picks = [p for p in picks if p.get("strategy") == strategy_name]

    if len(strategy_picks) < min_trades:
        return None

    window = strategy_picks[-200:]
    wins = sum(1 for p in window if _is_win(p))
    return (wins / len(window)) * 100.0


def check_strategy_decay(strategy_name: str) -> dict:
    """Return decay assessment for a strategy.

    Priority: emergency overrides > kill threshold > reduce threshold > ok.
    """
    # 1. Check emergency overrides first
    if strategy_name in EMERGENCY_OVERRIDES:
        override = EMERGENCY_OVERRIDES[strategy_name]
        rolling = compute_rolling_wr(strategy_name)
        baseline = compute_baseline_wr(strategy_name)
        return {
            "strategy": strategy_name,
            "rolling_7d_wr": rolling.get("wr_pct"),
            "baseline_wr": baseline,
            "wr_drop_pp": round(baseline - rolling["wr_pct"], 1) if baseline and rolling.get("wr_pct") else None,
            "action": override["action"],
            "reason": override["reason"],
            "source": "emergency_override"
        }

    # 2. Compute rolling metrics
    rolling = compute_rolling_wr(strategy_name)
    baseline = compute_baseline_wr(strategy_name)

    if rolling["wr_pct"] is None:
        return {
            "strategy": strategy_name,
            "rolling_7d_wr": None,
            "baseline_wr": baseline,
            "wr_drop_pp": None,
            "action": "ok",
            "reason": f"insufficient_data (n={rolling['n']})",
            "source": "data"
        }

    wr_drop = baseline - rolling["wr_pct"] if baseline else None

    # 3. Kill threshold
    if rolling["wr_pct"] < WR_KILL_THRESHOLD_PCT:
        return {
            "strategy": strategy_name,
            "rolling_7d_wr": rolling["wr_pct"],
            "baseline_wr": baseline,
            "wr_drop_pp": round(wr_drop, 1) if wr_drop else None,
            "action": "kill",
            "reason": f"rolling 7d WR {rolling['wr_pct']}% < kill threshold {WR_KILL_THRESHOLD_PCT}%",
            "source": "threshold"
        }

    # 4. Reduce threshold
    if wr_drop and wr_drop > WR_DROP_THRESHOLD_PCT:
        return {
            "strategy": strategy_name,
            "rolling_7d_wr": rolling["wr_pct"],
            "baseline_wr": baseline,
            "wr_drop_pp": round(wr_drop, 1),
            "action": "reduce",
            "reason": f"WR dropped {wr_drop:.1f}pp from baseline {baseline:.1f}%",
            "source": "threshold"
        }

    return {
        "strategy": strategy_name,
        "rolling_7d_wr": rolling["wr_pct"],
        "baseline_wr": baseline,
        "wr_drop_pp": wr_drop,
        "action": "ok",
        "reason": "within thresholds",
        "source": "threshold"
    }


def batch_check(strategies: list[str] | None = None) -> list[dict]:
    """Check decay for multiple strategies."""
    if strategies is None:
        strategies = list(EMERGENCY_OVERRIDES.keys())
    return [check_strategy_decay(s) for s in strategies]


def save_decay_state(results: list[dict]) -> None:
    """Persist decay state for dashboard consumption."""
    try:
        DECAY_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(DECAY_STATE_PATH, "w", encoding="utf-8") as f:
            json.dump({
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "results": results,
            }, f, indent=2)
    except Exception:
        pass


# CLI
if __name__ == "__main__":
    import sys
    strategies = sys.argv[1:] or None
    results = batch_check(strategies)
    save_decay_state(results)
    print(json.dumps(results, indent=2))
