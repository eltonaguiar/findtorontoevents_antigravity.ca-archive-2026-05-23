#!/usr/bin/env python3
"""
tools/quarantine_enforcement.py

Drop-in filter that blocks quarantined and AVOID-verdict strategies
from generating live signals. Load at signal generation time.

This is an **opt-in sidecar** per AGENTS.md Wire-Up Rule. The repo already
has `audit_trail/quality_gates.py::BLOCKED_SOURCE_SYSTEMS` for source-level
blocks; this module adds a strategy-level filter that:

  1. Hard-blocks known toxic strategies (0% WR with meaningful sample)
  2. Blocks AVOID-verdict strategies from ml_performance data
  3. Enforces per-asset-class risk caps
  4. Auto-quarantines stale models (> N days since retrain)

Wiring plan (separate PR): call `QuarantineFilter.should_block(...)` from
`alpha_engine/smart_picks_engine.py::score_pick` before emitting a pick.

Usage:
    from tools.quarantine_enforcement import QuarantineFilter
    qf = QuarantineFilter()
    blocked, reason = qf.should_block(strategy_name, asset_class="CRYPTO")
    if blocked:
        return  # signal suppressed
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Optional, Set, Tuple

logger = logging.getLogger(__name__)

# ── Hard quarantine list (known draggers) ────────────────────────────
# These are NEVER allowed to trade live, regardless of recent performance.
HARD_QUARANTINE: Set[str] = {
    # Social sentiment crypto (proven toxic)
    "crypto_soc_micro_noise_filter_a09_v1",
    "crypto_soc_delta_divergence_a02_v1",
    "crypto_soc_delta_divergence_a01_v1",
    "crypto_soc_orderflow_absorption_a01_v1",

    # Dead sources (also enforced at source-level in quality_gates.py)
    "mutation_lab",
    "ml_crypto_pred",
    "stocksunify2",
    "multi_asset_scanner",

    # Zero-win-rate strategies with meaningful sample
    "drawdown_recovery_rsi_sol",            # 0% WR, 4 trades
    "drawdown_recovery_rsi_eth",            # 0% WR, 6 trades
    "b_flip_pricerocmeanreversion",         # 0% WR, 5 trades
    "crypto_vwap_volprofile_reversion_v1",  # 0% WR, 9 trades
    "macd_divergence",                      # 0% WR, 6 trades
}

# ── AVOID verdict strategies (from ml_performance data) ──────────────
# Quarantined automatically unless overridden.
AVOID_VERDICT: Set[str] = {
    "rapid_momentum_filter_mut",
    "meanreversionbb",
    "macd_rsi_confluence",
    "betting-against-beta",
    "dxy-reversal-scout",
    "ema_stack_momentum",
}

# ── Asset class risk caps ────────────────────────────────────────────
RISK_CAPS = {
    "CRYPTO":    0.12,   # max 12% of total risk
    "FOREX":     0.02,   # max 2% (effectively paper-only)
    "BOND":      0.05,   # max 5% until audit
    "FUTURES":   0.05,   # max 5%
    "COMMODITY": 0.40,   # highest allocation — strongest baseline
    "EQUITY":    0.30,   # second priority
    "ETF":       0.15,   # third priority
}

# Per-strategy cap
MAX_SINGLE_STRATEGY_RISK = 0.03  # 3%

# ── Staleness threshold ──────────────────────────────────────────────
MAX_MODEL_AGE_DAYS = 45  # auto-quarantine if retrained > 45 days ago


class QuarantineFilter:
    """
    Production filter that evaluates whether a signal should be allowed
    through to execution.
    """

    def __init__(
        self,
        manifest_path: Optional[str] = None,
        extra_quarantine: Optional[Set[str]] = None,
    ):
        self.hard_quarantine = set(HARD_QUARANTINE)
        self.avoid_verdict = set(AVOID_VERDICT)
        self.blocked_count: dict = {}

        if manifest_path and os.path.exists(manifest_path):
            try:
                with open(manifest_path) as fh:
                    manifest = json.load(fh)
                self.hard_quarantine.update(
                    manifest.get("quarantined_strategies", [])
                )
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("Failed to load quarantine manifest %s: %s",
                               manifest_path, exc)

        if extra_quarantine:
            self.hard_quarantine.update(extra_quarantine)

        logger.info(
            "QuarantineFilter initialized: %d hard-blocked, %d AVOID-blocked",
            len(self.hard_quarantine), len(self.avoid_verdict),
        )

    def should_block(
        self,
        strategy_name: str,
        asset_class: str = "UNKNOWN",
        model_age_days: Optional[int] = None,
        current_allocation_pct: float = 0.0,
    ) -> Tuple[bool, str]:
        """
        Check if a signal should be blocked.

        Returns: (blocked, reason)
        """
        # Check 1: Hard quarantine
        if strategy_name in self.hard_quarantine:
            self._record_block(strategy_name, "HARD_QUARANTINE")
            return True, f"HARD_QUARANTINE: {strategy_name} is permanently blocked"

        # Check 2: AVOID verdict
        if strategy_name in self.avoid_verdict:
            self._record_block(strategy_name, "AVOID_VERDICT")
            return True, f"AVOID_VERDICT: {strategy_name} has AVOID classification"

        # Check 3: Asset class allocation cap
        cap = RISK_CAPS.get(asset_class, 0.05)
        if current_allocation_pct >= cap:
            self._record_block(strategy_name, "ALLOCATION_CAP")
            return True, (
                f"ALLOCATION_CAP: {asset_class} at {current_allocation_pct:.1%} "
                f"(cap: {cap:.1%})"
            )

        # Check 4: Model staleness
        if model_age_days is not None and model_age_days > MAX_MODEL_AGE_DAYS:
            self._record_block(strategy_name, "STALE_MODEL")
            return True, (
                f"STALE_MODEL: {strategy_name} last trained "
                f"{model_age_days} days ago (max: {MAX_MODEL_AGE_DAYS})"
            )

        return False, "PASSED"

    def _record_block(self, strategy_name: str, reason: str) -> None:
        """Track blocked signals for monitoring."""
        key = f"{strategy_name}:{reason}"
        self.blocked_count[key] = self.blocked_count.get(key, 0) + 1

    def block_report(self) -> dict:
        """Generate summary of blocked signals."""
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_blocks": sum(self.blocked_count.values()),
            "by_reason": dict(self.blocked_count),
            "hard_quarantine_count": len(self.hard_quarantine),
            "avoid_count": len(self.avoid_verdict),
        }

    def summary(self) -> str:
        """Human-readable summary."""
        lines = [
            "Quarantine Status:",
            f"  Hard-blocked strategies: {len(self.hard_quarantine)}",
            f"  AVOID-blocked strategies: {len(self.avoid_verdict)}",
            f"  Total blocked signals:   {sum(self.blocked_count.values())}",
            f"  Risk caps: {json.dumps(RISK_CAPS, indent=4)}",
        ]
        return "\n".join(lines)


# ── Integration example ──────────────────────────────────────────────

def example_integration() -> None:
    """
    Shows how to wire the filter into the signal pipeline.
    """
    qf = QuarantineFilter()

    test_signals = [
        {"strategy": "cftc_cot_commercial_signal", "asset_class": "COMMODITY"},
        {"strategy": "crypto_soc_delta_divergence_a02_v1", "asset_class": "CRYPTO"},
        {"strategy": "meanreversionbb", "asset_class": "CRYPTO"},
        {"strategy": "rs-breakout-scout", "asset_class": "EQUITY"},
        {"strategy": "mutation_lab", "asset_class": "CRYPTO"},
        {"strategy": "claude_ml_moderate_mut", "asset_class": "CRYPTO"},
    ]

    for signal in test_signals:
        blocked, reason = qf.should_block(
            strategy_name=signal["strategy"],
            asset_class=signal["asset_class"],
        )
        status = "BLOCKED" if blocked else "ALLOWED"
        print(f"  [{status}] {signal['strategy']} ({signal['asset_class']}): {reason}")

    print(f"\n{qf.summary()}")


if __name__ == "__main__":
    example_integration()
