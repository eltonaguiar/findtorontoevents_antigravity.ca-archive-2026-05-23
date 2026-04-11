"""Tiered take-profit executor — splits a single pick's position across
3 RR-based exit tiers and moves SL to break-even after first target hit.

Source: Kimi parallel agent recommendation in
docs/superpowers/specs/2026-04-11-tiered-tp-source.md (placeholder ref;
also captured in HIGH_CONVICTION_EDGE_ANALYSIS_v2.md). Directly
addresses the negative-skew problem the 2026-04-11 Opus session
diagnosed: PROVEN tier picks winners 72% of the time but realize
~zero cumulative PnL because winners are small and losers are big.

Pure function. No IO. No trade execution. Returns a structured plan
that a downstream executor (TV paper trading skill, live broker
client, or backtest engine) can consume.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


Direction = Literal["LONG", "SHORT"]


@dataclass(frozen=True)
class TpTier:
    tier: int                  # 1, 2, or 3
    fraction: float            # 0.33, 0.33, 0.34
    rr_multiple: float         # 1.0, 2.0, 3.0
    target_price: float
    description: str


@dataclass(frozen=True)
class TieredTpPlan:
    direction: Direction
    entry_price: float
    initial_stop_loss: float
    initial_take_profit: float
    tiers: tuple[TpTier, ...]
    breakeven_stop_after_tier_1: float  # equals entry_price by definition
    final_take_profit: float             # max(tier_3.target, initial_take_profit)
    risk_per_unit: float                 # |entry - sl|
    notes: str = ""


def build_tiered_tp_plan(
    *,
    entry_price: float,
    stop_loss: float,
    direction: Direction = "LONG",
    take_profit: float | None = None,
    tier_fractions: tuple[float, float, float] = (0.33, 0.33, 0.34),
) -> TieredTpPlan | None:
    """Build a 3-tier take-profit ladder for a single pick.

    Args:
        entry_price: Entry price (positive)
        stop_loss: Stop loss price (positive, on opposite side of entry vs direction)
        direction: "LONG" or "SHORT"
        take_profit: Optional original TP price. If provided and further than
            tier 3 target, the final tier rides to this TP. If None or closer,
            tier 3 uses 3.0 RR.
        tier_fractions: Position fraction allocated to each tier. Must sum to ~1.0.

    Returns:
        TieredTpPlan or None if inputs are invalid (entry<=0, sl<=0, sl on
        wrong side of entry for direction, etc).
    """
    if entry_price <= 0 or stop_loss <= 0:
        return None
    if direction not in ("LONG", "SHORT"):
        return None
    if abs(sum(tier_fractions) - 1.0) > 0.01:
        return None
    if any(f <= 0 for f in tier_fractions):
        return None

    risk = abs(entry_price - stop_loss)
    if risk <= 0:
        return None

    # Validate sl is on the correct side of entry
    if direction == "LONG" and stop_loss >= entry_price:
        return None
    if direction == "SHORT" and stop_loss <= entry_price:
        return None

    sign = 1 if direction == "LONG" else -1
    tier_targets = []
    for i, rr in enumerate((1.0, 2.0, 3.0)):
        target = entry_price + sign * rr * risk
        tier_targets.append(TpTier(
            tier=i + 1,
            fraction=tier_fractions[i],
            rr_multiple=rr,
            target_price=round(target, 8),
            description=f"{rr:.1f}:1 RR exit ({tier_fractions[i]*100:.0f}% of position)",
        ))

    # Decide final TP: use original TP if it's further than tier 3 target
    tier_3_target = tier_targets[2].target_price
    if take_profit is not None and take_profit > 0:
        if direction == "LONG":
            final_tp = max(tier_3_target, take_profit)
        else:
            final_tp = min(tier_3_target, take_profit)
    else:
        final_tp = tier_3_target

    return TieredTpPlan(
        direction=direction,
        entry_price=entry_price,
        initial_stop_loss=stop_loss,
        initial_take_profit=take_profit if take_profit is not None else tier_3_target,
        tiers=tuple(tier_targets),
        breakeven_stop_after_tier_1=entry_price,
        final_take_profit=final_tp,
        risk_per_unit=round(risk, 8),
        notes="After tier 1 fires, move SL to entry_price for BE protection. "
              "Final tier rides to take_profit if it exceeds 3.0 RR target.",
    )


def expected_pnl_at_each_tier(plan: TieredTpPlan, position_size_usdt: float) -> dict:
    """Compute the realized + unrealized USDT PnL at each tier exit.

    Useful for backtesting / sim displays. Pure function.
    """
    if position_size_usdt <= 0:
        return {}

    base_unit = position_size_usdt / plan.entry_price
    out: dict = {}
    for t in plan.tiers:
        units_exited = base_unit * t.fraction
        if plan.direction == "LONG":
            tier_pnl = (t.target_price - plan.entry_price) * units_exited
        else:
            tier_pnl = (plan.entry_price - t.target_price) * units_exited
        out[f"tier_{t.tier}"] = {
            "rr_multiple": t.rr_multiple,
            "fraction_exited": t.fraction,
            "exit_price": t.target_price,
            "tier_pnl_usdt": round(tier_pnl, 4),
            "tier_pnl_pct_of_position": round(tier_pnl / position_size_usdt * 100, 4),
        }
    out["total_if_all_tiers_hit_pnl_usdt"] = round(
        sum(o["tier_pnl_usdt"] for o in out.values() if isinstance(o, dict)), 4
    )
    return out


# ---------------------------------------------------------------------------
# Stop-hierarchy integration (QUANT_FORENSIC_REVIEW §5.3)
# ---------------------------------------------------------------------------


def compute_initial_levels(pick: dict, asset_class: str, atr: float) -> dict:
    """Compute initial hard-stop, break-even target, and 3-tier TP ladder
    from the §5.3 stop hierarchy for a new position.

    Delegates per-asset-class TP/SL multiples to
    ``alpha_engine.stop_hierarchy.compute_stop_hierarchy``. The returned
    ladder uses 1/3, 2/3, 3/3 of the take-profit distance (matching the
    33/33/34 position split consumed by ``build_tiered_tp_plan``).

    Args:
        pick: Dict containing ``entry_price`` and ``direction`` keys. Defaults
            to LONG if direction missing.
        asset_class: Raw asset class label (CRYPTO / EQUITY / FUTURES / ...).
        atr: ATR value in price units (must be > 0).

    Returns:
        For CRYPTO / EQUITY / FOREX / COMMODITY / BOND:
            ``{hard_stop, breakeven_target, tp1, tp2, tp3, max_hold_hours}``
        For FUTURES / ETF (BLOCKED / PAUSED):
            ``{status, reason}`` passed through from stop_hierarchy.
    """
    # Local import avoids a hard cycle if stop_hierarchy ever needs to import
    # from tiered_tp_executor (and keeps this module standalone-testable).
    from alpha_engine import stop_hierarchy

    entry_price = float(pick.get("entry_price") or 0.0)
    direction = str(pick.get("direction") or "LONG").strip().upper()
    if direction not in ("LONG", "SHORT"):
        direction = "LONG"

    hierarchy = stop_hierarchy.compute_stop_hierarchy(
        entry_price=entry_price,
        direction=direction,
        atr=float(atr),
        asset_class=asset_class,
    )

    # FUTURES / ETF gate — pass through the BLOCKED / PAUSED status untouched
    # so the caller can skip the tiered TP plan entirely.
    if "status" in hierarchy:
        return dict(hierarchy)

    hard_stop = hierarchy["hard_stop"]
    take_profit = hierarchy["take_profit"]
    max_hold_hours = hierarchy["max_hold_hours"]

    sign = 1 if direction == "LONG" else -1
    tp_distance = take_profit - entry_price  # signed
    be_target = entry_price + sign * 1.0 * float(atr)
    tp1 = entry_price + 0.5 * tp_distance
    tp2 = entry_price + 1.0 * tp_distance
    tp3 = entry_price + 1.5 * tp_distance

    return {
        "hard_stop": hard_stop,
        "breakeven_target": be_target,
        "tp1": tp1,
        "tp2": tp2,
        "tp3": tp3,
        "max_hold_hours": max_hold_hours,
    }


def attach_stop_hierarchy(pick: dict, atr: float) -> dict:
    """Return a copy of ``pick`` with ``stop_hierarchy_*`` fields populated
    from :func:`compute_initial_levels`.

    Intended as a pipeline step after the scanner has determined asset class,
    entry, and direction. For BLOCKED / PAUSED asset classes the status is
    surfaced as ``stop_hierarchy_status`` / ``stop_hierarchy_reason`` and no
    levels are attached.

    The asset class is read from ``pick['asset_class']`` (falling back to
    ``pick['assetClass']`` / ``pick['asset']`` / ``'CRYPTO'``).
    """
    out = dict(pick)
    asset_class = (
        pick.get("asset_class")
        or pick.get("assetClass")
        or pick.get("asset")
        or "CRYPTO"
    )

    levels = compute_initial_levels(pick, asset_class, atr)

    if "status" in levels:
        out["stop_hierarchy_status"] = levels["status"]
        out["stop_hierarchy_reason"] = levels.get("reason", "")
        return out

    out["stop_hierarchy_hard_stop"] = levels["hard_stop"]
    out["stop_hierarchy_breakeven_target"] = levels["breakeven_target"]
    out["stop_hierarchy_tp1"] = levels["tp1"]
    out["stop_hierarchy_tp2"] = levels["tp2"]
    out["stop_hierarchy_tp3"] = levels["tp3"]
    out["stop_hierarchy_take_profit"] = levels["tp3"]
    out["stop_hierarchy_max_hold_hours"] = levels["max_hold_hours"]
    return out
