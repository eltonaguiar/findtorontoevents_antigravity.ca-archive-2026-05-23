"""Concept-aware scoring modifiers for elite_scorer.py (Cursor Phase 3 / B5).

Shadow mode only — this module is a no-op unless ``CONCEPT_SCORING_SHADOW=1``.
Do NOT flip the default until ≥7 days of shadow evidence have been reviewed
and the score distribution delta has been validated (±3 pts max per pick).

Usage in elite_scorer.py (section 13 — after all other sections):

    from alpha_engine.concept_scorer import compute_concept_modifier
    _concept_result = compute_concept_modifier(pick, strategy_perf)
    score += _concept_result["pts"]
    breakdown["concept_modifier"] = _concept_result["pts"]
    breakdown["_concept_modifier_detail"] = _concept_result

Wiring plan (per CLAUDE.md Wire-Up Rule opt-in clause):
  Caller: alpha_engine/elite_scorer.py::compute_elite_score (section 13 hook)
  Flag:   CONCEPT_SCORING_SHADOW=1 (default 0 → shadow/opt-in)
  Target default-on PR: after 7-day shadow review (≥2026-05-11)
"""

from __future__ import annotations

from typing import Optional

from alpha_engine.concept_registry import CONCEPT_SCORING_SHADOW, get_concept_family

__all__ = ["compute_concept_modifier"]

# ---------------------------------------------------------------------------
# Per-family scoring rules
#
# Each entry: (min_pts, max_pts, forward_n_gate, forward_wr_gate, reason)
#   min_pts / max_pts: bounds on the modifier (always within [-3, +3])
#   forward_n_gate:    minimum closed trades for the strategy to earn pts;
#                      if 0, no gate (unconditional small modifier).
#   forward_wr_gate:   minimum win-rate for a positive modifier;
#                      if 0.0, no WR gate.
#
# Skyrocket: re-enables the disabled elite_scorer section 10 bonus but only
#   when the strategy has ≥30 closed trades with ≥50% WR (the original
#   "No forward-test validation" objection is addressed by the gate).
# ---------------------------------------------------------------------------

_FAMILY_RULES: dict[str, dict] = {
    "skyrocket": {
        "pts_positive": 3,
        "pts_negative": 0,
        "forward_n_gate": 30,
        "forward_wr_gate": 0.50,
        "reason": "skyrocket_detector validated (n≥30, WR≥50%)",
        "reason_gated": "skyrocket_detector unvalidated (n<30 or WR<50%)",
    },
    "tradingagents": {
        "pts_positive": 2,
        "pts_negative": 0,
        "forward_n_gate": 30,
        "forward_wr_gate": 0.55,
        "reason": "TradingAgents LLM consensus validated (n≥30, WR≥55%)",
        "reason_gated": "TradingAgents unvalidated (n<30 or WR<55%)",
    },
    "long_term_value": {
        "pts_positive": 1,
        "pts_negative": 0,
        "forward_n_gate": 0,
        "forward_wr_gate": 0.0,
        "reason": "UEPS long-term value pick (unconditional small premium)",
        "reason_gated": "",
    },
    "penny_stock": {
        "pts_positive": 0,
        "pts_negative": -1,
        "forward_n_gate": 0,
        "forward_wr_gate": 0.0,
        "reason": "penny stock (unconditional small penalty)",
        "reason_gated": "",
    },
    "meme_coin": {
        "pts_positive": 0,
        "pts_negative": -2,
        "forward_n_gate": 0,
        "forward_wr_gate": 0.0,
        "reason": "meme coin (unconditional speculative penalty)",
        "reason_gated": "",
    },
    "mercury2": {
        "pts_positive": 0,
        "pts_negative": 0,
        "forward_n_gate": 0,
        "forward_wr_gate": 0.0,
        "reason": "mercury2 (neutral — no concept modifier)",
        "reason_gated": "",
    },
    "reverse_engineer": {
        "pts_positive": 0,
        "pts_negative": -1,
        "forward_n_gate": 0,
        "forward_wr_gate": 0.0,
        "reason": "reverse_engineer (stale emitter penalty)",
        "reason_gated": "",
    },
    "standard": {
        "pts_positive": 0,
        "pts_negative": 0,
        "forward_n_gate": 0,
        "forward_wr_gate": 0.0,
        "reason": "standard (no concept modifier)",
        "reason_gated": "",
    },
}


def compute_concept_modifier(
    pick: dict,
    strategy_perf: Optional[dict] = None,
) -> dict:
    """Return the concept-aware scoring modifier for *pick*.

    Always returns a dict with keys:
      pts       (int)   — points to add to elite_score; 0 when shadow OFF.
      family    (str)   — the concept family used.
      gated     (bool)  — True when the forward-test gate prevented a bonus.
      reason    (str)   — human-readable explanation for the modifier.
      shadow_on (bool)  — whether CONCEPT_SCORING_SHADOW was enabled.

    When ``CONCEPT_SCORING_SHADOW == 0`` (default), always returns
    ``pts=0`` and ``shadow_on=False`` so callers can safely add pts
    without any scoring side-effect.
    """
    if not CONCEPT_SCORING_SHADOW:
        return {
            "pts": 0,
            "family": pick.get("concept_family") or "standard",
            "gated": False,
            "reason": "shadow mode OFF (CONCEPT_SCORING_SHADOW=0)",
            "shadow_on": False,
        }

    family = (pick.get("concept_family") or "standard").strip().lower()
    if family not in _FAMILY_RULES:
        family = "standard"

    rule = _FAMILY_RULES[family]
    pts_pos = rule["pts_positive"]
    pts_neg = rule["pts_negative"]
    n_gate = rule["forward_n_gate"]
    wr_gate = rule["forward_wr_gate"]

    # Unconditional negative modifier (penny, meme, reverse_engineer).
    if pts_pos == 0 and pts_neg < 0:
        return {
            "pts": pts_neg,
            "family": family,
            "gated": False,
            "reason": rule["reason"],
            "shadow_on": True,
        }

    # No modifier at all (standard, mercury2).
    if pts_pos == 0 and pts_neg == 0:
        return {
            "pts": 0,
            "family": family,
            "gated": False,
            "reason": rule["reason"],
            "shadow_on": True,
        }

    # Conditional positive modifier (skyrocket, tradingagents, long_term_value).
    if n_gate == 0 and wr_gate == 0.0:
        # Unconditional positive (long_term_value).
        return {
            "pts": pts_pos,
            "family": family,
            "gated": False,
            "reason": rule["reason"],
            "shadow_on": True,
        }

    # Gated positive modifier — look up strategy stats.
    strategy_name = (pick.get("strategy") or "").strip()
    fw_trades = 0
    fw_wr = 0.0

    if strategy_perf and strategy_name and strategy_name in strategy_perf:
        sp = strategy_perf[strategy_name]
        fw_trades = int(sp.get("closed_picks", 0) or 0)
        fw_wr = float(sp.get("win_rate", 0) or 0)
        if fw_wr > 1.0:
            fw_wr = fw_wr / 100.0

    # Also check pick-level forward_wr/forward_trades as fallback.
    if fw_trades == 0:
        fw_trades = int(pick.get("forward_trades", 0) or 0)
    if fw_wr == 0:
        _fwr = float(pick.get("forward_wr", 0) or 0)
        if _fwr > 1.0:
            _fwr = _fwr / 100.0
        fw_wr = _fwr

    gate_passes = (fw_trades >= n_gate) and (fw_wr >= wr_gate)

    if gate_passes:
        return {
            "pts": pts_pos,
            "family": family,
            "gated": False,
            "reason": rule["reason"],
            "shadow_on": True,
            "_fw_trades": fw_trades,
            "_fw_wr": round(fw_wr * 100, 1),
        }
    else:
        return {
            "pts": 0,
            "family": family,
            "gated": True,
            "reason": rule["reason_gated"],
            "shadow_on": True,
            "_fw_trades": fw_trades,
            "_fw_wr": round(fw_wr * 100, 1),
            "_gate_requires": f"n≥{n_gate}, WR≥{wr_gate*100:.0f}%",
        }
