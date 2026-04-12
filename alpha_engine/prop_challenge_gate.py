"""Hyrotrader prop-challenge runtime gate.

Per docs/superpowers/specs/2026-04-11-proven-winners-and-prop-challenge-design.md
section 5. Rejects any candidate pick that would violate a rule of the
HyroTrader $5K 2-step evaluation:

    per-trade risk   <= $150 (3%) [or $37.50 conservative (0.75%)]
    daily loss       <= $250 (5%)
    overall loss     <= $500 (10%) from high-water (trailing DD)
    stop_loss        mandatory
    consistency      no single day profit > $200 P1 / $100 P2

Pure function: takes candidate picks + challenge config + account state,
returns (accepted, rejected, breach_alerts). No IO. Callers are
responsible for reading hyrotrader_picks.json, hyrotrader_journal.json,
and any Redis publishing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class GateResult:
    accepted: list[dict] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)  # {pick, reason, detail}
    breach_alerts: list[dict] = field(default_factory=list)

    @property
    def accepted_count(self) -> int:
        return len(self.accepted)

    @property
    def rejected_count(self) -> int:
        return len(self.rejected)

    def summary(self) -> dict:
        return {
            "accepted_count": self.accepted_count,
            "rejected_count": self.rejected_count,
            "breach_count": len(self.breach_alerts),
            "rejections_by_reason": _count_by(self.rejected, "reason"),
        }


def _count_by(items: list[dict], field_name: str) -> dict:
    out: dict = {}
    for item in items:
        k = item.get(field_name, "unknown")
        out[k] = out.get(k, 0) + 1
    return out


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value) if value is not None else default
    except (TypeError, ValueError):
        return default


def _pick_risk_usdt(pick: dict, account_equity: float, conservative: bool = True) -> float:
    """Compute the USDT at risk for a single pick.

    Priority chain:
      1. position_size_conservative.risk_amount_usdt (hyrotrader pipeline field,
         pre-calibrated to the 0.75% conservative cap) if conservative=True
      2. position_size_max.risk_amount_usdt (pre-calibrated to 3% hyro_max cap)
         if conservative=False
      3. explicit position_size_usdt field × |entry-sl|/entry
      4. account_equity × |entry-sl|/entry (fallback)
    """
    # Tier 1: hyrotrader pre-calibrated fields
    cons = pick.get("position_size_conservative")
    max_size = pick.get("position_size_max")
    if conservative and isinstance(cons, dict):
        risk = _f(cons.get("risk_amount_usdt"))
        if risk > 0:
            return risk
    if not conservative and isinstance(max_size, dict):
        risk = _f(max_size.get("risk_amount_usdt"))
        if risk > 0:
            return risk

    # Tier 2: explicit position_size_usdt (treated as direct USD at risk,
    # matches legacy test fixtures and simple caller interface)
    explicit = _f(pick.get("position_size_usdt"))
    if explicit > 0:
        return explicit

    # Tier 3: fall back to account equity × price risk %
    entry = _f(pick.get("entry_price"))
    sl = _f(pick.get("stop_loss"))
    if entry <= 0 or sl <= 0:
        return 0.0
    risk_pct = abs(entry - sl) / entry
    return account_equity * risk_pct


def _pick_strategy_text(pick: dict) -> str:
    parts = [
        str(pick.get("strategy") or ""),
        str(pick.get("system") or ""),
        str(pick.get("thesis") or ""),
    ]
    return " ".join(parts).lower()


def prop_challenge_gate(
    picks: list[dict],
    challenge: dict,
    account_state: dict,
    *,
    conservative: bool = True,
) -> GateResult:
    """Filter candidate picks against HyroTrader prop-challenge rules.

    Args:
        picks: candidate hyrotrader picks with entry_price, stop_loss,
            direction, optional position_size_usdt
        challenge: dict from audit_dashboard/data/hyrotrader_picks.json
            'challenge' key — has max_daily_loss_usdt, max_overall_loss_usdt,
            max_risk_per_trade_usdt, etc.
        account_state: dict with keys: equity_usdt, day_start_equity_usdt,
            high_water_equity_usdt, cumulative_pnl_usdt, trading_days_logged,
            today_realized_pnl_usdt, today_unrealized_pnl_usdt
        conservative: if True use recommended_conservative_risk_usdt
            ($37.50) as the per-trade cap instead of hyro_max ($150).

    Returns:
        GateResult with accepted picks, rejected picks with reason +
        detail, and breach_alerts for any rule whose headroom was hit.
    """
    result = GateResult()

    max_risk = _f(
        challenge.get("recommended_conservative_risk_usdt") if conservative
        else challenge.get("hyro_max_risk_per_trade_usdt"),
        default=150.0,
    )
    max_daily_loss = _f(challenge.get("max_daily_loss_usdt"), 250.0)
    max_overall_loss = _f(challenge.get("max_overall_loss_usdt"), 500.0)
    phase = int(_f(account_state.get("eval_phase"), 1))
    consistency_cap = _f(
        challenge.get("consistency_max_profit_day_phase1_usdt") if phase == 1
        else challenge.get("consistency_max_profit_day_phase2_usdt"),
        default=200.0 if phase == 1 else 100.0,
    )
    stop_loss_required = bool(challenge.get("stop_loss_obligatory", True))
    no_consistency_rule = bool(challenge.get("no_consistency_rule", False))
    forbid_news_only = bool(challenge.get("forbid_news_only_trading", False))
    prohibited_keywords = [
        str(k).strip().lower()
        for k in (challenge.get("prohibited_strategy_keywords") or [])
        if str(k).strip()
    ]

    equity = _f(account_state.get("equity_usdt"))
    high_water = _f(account_state.get("high_water_equity_usdt"))
    day_start = _f(account_state.get("day_start_equity_usdt"), equity)
    today_realized = _f(account_state.get("today_realized_pnl_usdt"),
                        equity - day_start)
    today_unrealized = _f(account_state.get("today_unrealized_pnl_usdt"))

    # Headroom calculations
    overall_dd_used = max(0.0, high_water - equity) if high_water > 0 else 0.0
    overall_dd_headroom = max_overall_loss - overall_dd_used
    today_loss = -min(0.0, today_realized + today_unrealized)
    daily_dd_headroom = max_daily_loss - today_loss

    for pick in picks:
        # Rule 0: explicit strategy-policy restrictions by firm profile.
        strategy_text = _pick_strategy_text(pick)
        blocked_strategy = False
        for key in prohibited_keywords:
            if key and key in strategy_text:
                result.rejected.append({
                    "pick_id": pick.get("id", pick.get("symbol", "?")),
                    "symbol": pick.get("symbol"),
                    "reason": "prohibited_strategy",
                    "detail": f"strategy contains prohibited keyword '{key}'",
                })
                result.breach_alerts.append({
                    "key": "hyrotrader:breach:prohibited_strategy",
                    "payload": {
                        "pick_id": pick.get("id"),
                        "symbol": pick.get("symbol"),
                        "keyword": key,
                    },
                })
                blocked_strategy = True
                break
        if blocked_strategy:
            continue

        if forbid_news_only and bool(pick.get("news_driven")):
            result.rejected.append({
                "pick_id": pick.get("id", pick.get("symbol", "?")),
                "symbol": pick.get("symbol"),
                "reason": "news_only_forbidden",
                "detail": "firm profile forbids news-only trading setups",
            })
            result.breach_alerts.append({
                "key": "hyrotrader:breach:news_only_forbidden",
                "payload": {"pick_id": pick.get("id"), "symbol": pick.get("symbol")},
            })
            continue

        # Rule 1: stop_loss must be set
        sl = _f(pick.get("stop_loss"))
        if stop_loss_required and sl <= 0:
            result.rejected.append({
                "pick_id": pick.get("id", pick.get("symbol", "?")),
                "symbol": pick.get("symbol"),
                "reason": "stop_loss_missing",
                "detail": "stop_loss_obligatory=True but pick has no stop_loss",
            })
            continue

        # Rule 2: per-trade risk cap
        pick_risk = _pick_risk_usdt(pick, equity or 5000.0, conservative=conservative)
        if pick_risk > max_risk:
            result.rejected.append({
                "pick_id": pick.get("id", pick.get("symbol", "?")),
                "symbol": pick.get("symbol"),
                "reason": "per_trade_risk_exceeded",
                "detail": f"pick_risk={pick_risk:.2f} > max_risk={max_risk:.2f}",
            })
            result.breach_alerts.append({
                "key": "hyrotrader:breach:max_risk_per_trade",
                "payload": {"pick_id": pick.get("id"),
                            "symbol": pick.get("symbol"),
                            "risk_usdt": round(pick_risk, 2),
                            "cap_usdt": max_risk},
            })
            continue

        # Rule 3: daily DD headroom
        if pick_risk > daily_dd_headroom:
            result.rejected.append({
                "pick_id": pick.get("id", pick.get("symbol", "?")),
                "symbol": pick.get("symbol"),
                "reason": "daily_dd_would_exceed",
                "detail": f"pick_risk={pick_risk:.2f} + today_loss={today_loss:.2f} > {max_daily_loss}",
            })
            result.breach_alerts.append({
                "key": "hyrotrader:breach:daily_loss",
                "payload": {"pick_id": pick.get("id"),
                            "symbol": pick.get("symbol"),
                            "today_loss": round(today_loss, 2),
                            "pick_risk": round(pick_risk, 2),
                            "cap": max_daily_loss},
            })
            continue

        # Rule 4: overall DD headroom
        if pick_risk > overall_dd_headroom:
            result.rejected.append({
                "pick_id": pick.get("id", pick.get("symbol", "?")),
                "symbol": pick.get("symbol"),
                "reason": "overall_dd_would_exceed",
                "detail": f"pick_risk={pick_risk:.2f} + dd_used={overall_dd_used:.2f} > {max_overall_loss}",
            })
            result.breach_alerts.append({
                "key": "hyrotrader:breach:overall_loss",
                "payload": {"pick_id": pick.get("id"),
                            "symbol": pick.get("symbol"),
                            "dd_used": round(overall_dd_used, 2),
                            "pick_risk": round(pick_risk, 2),
                            "cap": max_overall_loss},
            })
            continue

        # Rule 5: consistency rule
        expected_profit = _f(pick.get("expected_profit_usdt"))
        if (not no_consistency_rule) and expected_profit > 0 and today_realized + expected_profit > consistency_cap:
            result.rejected.append({
                "pick_id": pick.get("id", pick.get("symbol", "?")),
                "symbol": pick.get("symbol"),
                "reason": "consistency_cap_would_exceed",
                "detail": f"today_realized={today_realized:.2f} + expected={expected_profit:.2f} > cap={consistency_cap}",
            })
            result.breach_alerts.append({
                "key": "hyrotrader:breach:consistency",
                "payload": {"pick_id": pick.get("id"),
                            "phase": phase,
                            "today_realized": round(today_realized, 2),
                            "expected": round(expected_profit, 2),
                            "cap": consistency_cap},
            })
            continue

        # Passed all rules
        result.accepted.append(pick)

    return result
