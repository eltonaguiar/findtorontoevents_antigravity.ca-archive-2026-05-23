"""Standalone data-quality gate for pick write-time validation.

NOT wired into scanner.py or dashboard_generator.py. To activate, the caller
imports `run_quality_gate` and invokes it before persisting each pick. Returns
(allow, reason, flags) so the caller can log the reject cause.

Rejects (with reason codes):
  DUPLICATE        — same (symbol, rounded pnl, rounded entry_ts) seen before
  ZERO_PNL_PAIRED  — pnl_pct == 0.0 with BOTH entry_price and exit_price set
                     (matches the 738 MATICUSDT zero-PnL ghost-row cluster)
  INSTANT_EXIT     — exit_time == entry_time (423/3435 dashboard CSV rows
                     had this — "age cannot be derived" failure mode)
  SYNTHETIC_PNL    — source_system is in the known-synthetic list

Flags (non-rejecting, attached to the pick for downstream metrics):
  pnl_is_real: bool          — False for the 12 synthetic-PnL sources
  quality_gate_version: str  — for change tracking

The synthetic-source list is derived from the 2026-04-14 CSV edge-mining pass:
docs/CSV_EDGE_MINING_2026-04-14.md. mape_evolver is the most egregious (56 rows
with exact pnl_pct == 0.0).

Usage:
    from alpha_engine.data_quality_gate import (
        QualityGate, run_quality_gate, SYNTHETIC_SOURCES,
    )

    gate = QualityGate()
    for pick in candidate_picks:
        allow, reason, flags = gate.evaluate(pick)
        if not allow:
            logger.info("reject %s: %s", pick.get("symbol"), reason)
            continue
        pick.update(flags)
        persist(pick)

Also runnable as a standalone audit:
    python -m alpha_engine.data_quality_gate <path_to_closed_picks.json>
"""

from __future__ import annotations

import json
import logging
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

QUALITY_GATE_VERSION = "1.0.0"

# Sources that ship fixed-bracket synthetic PnL per the 2026-04-14 CSV
# edge-mining analysis. Downstream WR/PF/Sharpe must not aggregate these
# with real-execution rows without segregation.
SYNTHETIC_SOURCES: frozenset[str] = frozenset({
    "predictions",
    "ml_crypto_pred",            # v11 only — v12+ is real
    "kimi_signal_tracking",
    "signal_validation",
    "revival_all",
    "aggregated_picks",
    "dna_winner_picks",
    "dna_rapid_fire_mutations",
    "battleground",
    "copy_trader_intel",
    "stocks_competition",
    "mape_evolver",
})

# ml_crypto_pred post-retrain (v12+) is real-PnL and should NOT be flagged
# as synthetic. Detect via version suffix in system / strategy name.
ML_CRYPTO_PRED_REAL_VERSIONS: frozenset[str] = frozenset({
    "ml_crypto_pred_v12",
    "ml_crypto_pred_v13",
    "ml_crypto_pred_v14",
})

# Tolerances
PNL_ROUND_PRECISION = 3        # 0.001% bucketing for duplicate detection
ZERO_PNL_EPSILON = 1e-6
# Cluster-duplicate detection: any (symbol, pnl_rounded) seen >= N times
# in a single audit pass is flagged as a ghost-row cluster. The 738-row
# MATICUSDT cluster at pnl_pct = -0.15% is the motivating example.
CLUSTER_DUP_THRESHOLD = 5


@dataclass
class QualityGate:
    """Stateful gate tracking recently-seen picks for duplicate detection.

    Maintains a rolling set of (symbol, pnl_key, ts_key) triples. Intended
    lifetime is one scanner run — instantiate fresh per invocation to avoid
    unbounded memory growth.
    """

    seen: Set[Tuple[str, int]] = field(default_factory=set)
    cluster_counts: Counter = field(default_factory=Counter)  # (symbol, pnl_key) -> count
    reject_counts: Counter = field(default_factory=Counter)
    flag_counts: Counter = field(default_factory=Counter)

    def _dup_key(self, pick: Dict[str, Any]) -> Optional[Tuple[str, int]]:
        """Return a (symbol, pnl_rounded_key) tuple for cluster-duplicate detection.

        Intentionally 2-key: matches the dedup semantics in
        analysis/duplicate_analysis_results.md. Adding timestamp to the key
        would let microsecond-unique MATIC ghost rows bypass detection
        (the 738-row cluster at pnl = -0.15% is the motivating example).
        """
        symbol = pick.get("symbol") or pick.get("Symbol")
        pnl = pick.get("pnl_pct", pick.get("PnL%"))
        if symbol is None or pnl is None:
            return None
        try:
            pnl_key = int(round(float(pnl) * (10 ** PNL_ROUND_PRECISION)))
            return (str(symbol).upper(), pnl_key)
        except (TypeError, ValueError):
            return None

    def _is_synthetic_source(self, pick: Dict[str, Any]) -> bool:
        source = pick.get("source_system") or pick.get("System") or ""
        source = str(source).lower().strip()
        if not source:
            return False
        # Exact match against known real versions wins first
        strategy = str(pick.get("strategy") or pick.get("Strategy") or "").lower()
        if any(real in source or real in strategy for real in ML_CRYPTO_PRED_REAL_VERSIONS):
            return False
        # Then the synthetic list
        return source in SYNTHETIC_SOURCES

    def evaluate(self, pick: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
        """Evaluate a candidate pick. Returns (allow, reason, flags)."""
        flags: Dict[str, Any] = {
            "quality_gate_version": QUALITY_GATE_VERSION,
            "pnl_is_real": True,
        }

        pnl = pick.get("pnl_pct", pick.get("PnL%"))
        entry_price = pick.get("entry_price") or pick.get("Entry Price")
        exit_price = pick.get("exit_price") or pick.get("Exit Price")
        entry_time = pick.get("entry_time") or pick.get("Entry Time")
        exit_time = pick.get("exit_time") or pick.get("Exit Time")

        # Zero-PnL paired with real prices — the MATIC ghost row pattern
        try:
            pnl_f = float(pnl) if pnl not in (None, "") else None
        except (TypeError, ValueError):
            pnl_f = None

        if pnl_f is not None and abs(pnl_f) < ZERO_PNL_EPSILON:
            if entry_price and exit_price:
                try:
                    if float(entry_price) > 0 and float(exit_price) > 0:
                        self.reject_counts["ZERO_PNL_PAIRED"] += 1
                        return False, "ZERO_PNL_PAIRED", flags
                except (TypeError, ValueError):
                    pass

        # Instant exit — exit_time == entry_time (can't derive holding period)
        if entry_time and exit_time and str(entry_time) == str(exit_time):
            self.reject_counts["INSTANT_EXIT"] += 1
            return False, "INSTANT_EXIT", flags

        # Duplicate detection: 2-key (symbol, pnl_rounded). First occurrence
        # is allowed; everything beyond is rejected.
        key = self._dup_key(pick)
        if key is not None:
            self.cluster_counts[key] += 1
            if self.cluster_counts[key] > 1:
                self.reject_counts["CLUSTER_DUPLICATE"] += 1
                return False, "CLUSTER_DUPLICATE", flags
            self.seen.add(key)

        # Synthetic-source flag (does NOT reject — flags for downstream)
        if self._is_synthetic_source(pick):
            flags["pnl_is_real"] = False
            self.flag_counts["SYNTHETIC_PNL"] += 1

        return True, "OK", flags

    def summary(self) -> Dict[str, Any]:
        return {
            "version": QUALITY_GATE_VERSION,
            "seen_unique_keys": len(self.seen),
            "rejects": dict(self.reject_counts),
            "flags": dict(self.flag_counts),
        }


def run_quality_gate(pick: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    """Stateless convenience wrapper. Creates a throwaway gate. For real use
    with duplicate detection, instantiate a `QualityGate` once per scanner
    run and call `.evaluate()` on each pick."""
    return QualityGate().evaluate(pick)


def audit_file(path: Path) -> Dict[str, Any]:
    """Run the gate over an existing JSON list of picks. Pure read-only audit
    — does NOT modify the file. Returns a dict with rejection counts per cause
    and identifies the worst offenders.
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    picks: List[Dict[str, Any]] = data if isinstance(data, list) else data.get("picks", [])

    gate = QualityGate()
    dupes_by_symbol: Counter = Counter()
    zero_pnl_by_symbol: Counter = Counter()
    instant_by_symbol: Counter = Counter()
    n_total = len(picks)
    n_allowed = 0

    for pick in picks:
        allow, reason, _flags = gate.evaluate(pick)
        sym = str(pick.get("symbol") or pick.get("Symbol") or "?").upper()
        if allow:
            n_allowed += 1
        elif reason == "CLUSTER_DUPLICATE":
            dupes_by_symbol[sym] += 1
        elif reason == "ZERO_PNL_PAIRED":
            zero_pnl_by_symbol[sym] += 1
        elif reason == "INSTANT_EXIT":
            instant_by_symbol[sym] += 1

    # Top cluster offenders (symbol, pnl_rounded) with count >= threshold
    worst_clusters = [
        {
            "symbol": k[0],
            "pnl_pct_rounded": k[1] / (10 ** PNL_ROUND_PRECISION),
            "count": v,
        }
        for k, v in gate.cluster_counts.most_common(15)
        if v >= CLUSTER_DUP_THRESHOLD
    ]

    return {
        "file": str(path),
        "version": QUALITY_GATE_VERSION,
        "n_total": n_total,
        "n_allowed": n_allowed,
        "n_rejected": n_total - n_allowed,
        "reject_rate_pct": round(100.0 * (n_total - n_allowed) / max(n_total, 1), 2),
        "rejects_by_reason": dict(gate.reject_counts),
        "flag_counts": dict(gate.flag_counts),
        "top_duplicate_symbols": dupes_by_symbol.most_common(10),
        "top_zero_pnl_symbols": zero_pnl_by_symbol.most_common(10),
        "top_instant_exit_symbols": instant_by_symbol.most_common(10),
        "worst_clusters": worst_clusters,
    }


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print(f"usage: {argv[0]} <picks_file.json>", file=sys.stderr)
        return 2
    path = Path(argv[1])
    if not path.exists():
        print(f"file not found: {path}", file=sys.stderr)
        return 1
    result = audit_file(path)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
