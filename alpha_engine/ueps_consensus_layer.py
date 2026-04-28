"""UEPS consensus layer with configurable 6+ system overcrowding penalty."""
from __future__ import annotations

from typing import Any

DEFAULT_PENALTY_THRESHOLD = 6
DEFAULT_PENALTY_PER_EXTRA = 0.03
DEFAULT_MIN_MULTIPLIER = 0.70


def estimate_supporting_system_count(pick: dict[str, Any]) -> int:
    """Estimate number of distinct supporting systems for a pick."""
    for key in ("source_systems", "agreeing_systems"):
        raw = pick.get(key)
        if isinstance(raw, list):
            distinct = {str(x).strip().lower() for x in raw if str(x).strip()}
            if distinct:
                return max(1, len(distinct))
    cc = pick.get("consensus_count")
    if cc is not None:
        try:
            return max(1, int(cc))
        except (TypeError, ValueError):
            pass
    return 1


def compute_consensus_multiplier(
    system_count: int,
    *,
    threshold: int = DEFAULT_PENALTY_THRESHOLD,
    penalty_per_extra: float = DEFAULT_PENALTY_PER_EXTRA,
    min_multiplier: float = DEFAULT_MIN_MULTIPLIER,
) -> float:
    """Compute score multiplier; penalize overcrowded 6+ consensus cohorts."""
    n = max(1, int(system_count))
    if n < threshold:
        return 1.0
    excess = n - threshold + 1
    mult = 1.0 - (penalty_per_extra * excess)
    return max(float(min_multiplier), round(mult, 6))


def apply_consensus_penalty(
    pick: dict[str, Any],
    *,
    threshold: int = DEFAULT_PENALTY_THRESHOLD,
    penalty_per_extra: float = DEFAULT_PENALTY_PER_EXTRA,
    min_multiplier: float = DEFAULT_MIN_MULTIPLIER,
) -> dict[str, Any]:
    """Apply consensus overcrowding penalty to pick score and metadata."""
    systems = estimate_supporting_system_count(pick)
    mult = compute_consensus_multiplier(
        systems,
        threshold=threshold,
        penalty_per_extra=penalty_per_extra,
        min_multiplier=min_multiplier,
    )
    score = pick.get("score")
    if isinstance(score, (int, float)):
        pick["score_raw_pre_consensus"] = float(score)
        pick["score"] = round(float(score) * mult, 6)
    extra = pick.get("extra")
    if not isinstance(extra, dict):
        extra = {}
        pick["extra"] = extra
    extra["consensus_supporting_systems"] = systems
    extra["consensus_multiplier"] = mult
    extra["consensus_penalized"] = mult < 1.0
    return pick
