#!/usr/bin/env python3
"""Feature stability audit for closed-pick ledger.

Ports the López de Prado purged-K-fold-CV concept (without the mlfinlab
dependency) to identify which categorical / derived features predict
realized PnL OUT-OF-SAMPLE consistently across time folds.

Why this matters: scoring weights tuned on a single in-sample window often
fail OOS. Features that survive purged + embargoed folds are safer to
boost in the HC gate or add as scoring multipliers.

Method:
  1. Load closed picks from audit_trail/data/universal_resolved_picks.json
  2. Restrict to 100%-coverage fields (direction, strategy, symbol,
     source_system, exit_reason, entry_price, exit_price, take_profit,
     stop_loss, pnl_pct, resolved_at, status) plus derived features
     (tod_bucket, dow, tp_sl_ratio, hold_hours).
  3. Sort by resolved_at, split into K=5 contiguous time folds.
  4. For each fold (TEST), use the OTHER 4 folds (TRAIN) to compute
     per-feature-value mean PnL and WR. Apply embargo: drop the EMBARGO_BARS
     trades nearest the test boundaries on both sides of TRAIN to prevent
     leakage from auto-correlated picks.
  5. For each feature value, evaluate its TRAIN-derived edge prediction
     against the TEST realized mean PnL: same sign? predicted magnitude?
  6. Stability score = % of folds (out of K) where the feature value's
     train-edge sign matched the test-edge sign AND test |mean_pnl| > 0.5%.
  7. Rank features:
       - HIGH-STAB (>=4 of 5): scoring booster candidate
       - MID-STAB (3 of 5): keep but watch
       - LOW-STAB (<=2 of 5): noise, demote in scoring
  8. Emit Markdown report with ranked tables + concrete scoring suggestions.

Usage:
  python tools/feature_stability_audit.py
  python tools/feature_stability_audit.py --min-n 30 --embargo 5 --folds 5

Outputs:
  - stdout: top-line summary
  - docs/reports/feature_stability_<YYYY-MM-DD>.md: full report
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

_ROOT = Path(__file__).resolve().parents[1]
_PICKS_PATH = _ROOT / "audit_trail" / "data" / "universal_resolved_picks.json"
_REPORTS_DIR = _ROOT / "docs" / "reports"


# ---------------------------------------------------------------------------
# Data loading + feature engineering
# ---------------------------------------------------------------------------

def _parse_dt(s: str) -> datetime | None:
    if not s:
        return None
    try:
        # Handle both "2026-04-21T20:42:00Z" and "...+00:00"
        s2 = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s2)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _tod_bucket(dt: datetime | None) -> str:
    if not dt:
        return "unknown"
    h = dt.astimezone(timezone.utc).hour
    # 4-hour UTC buckets
    return f"{h - h % 4:02d}-{h - h % 4 + 3:02d}"


def _dow(dt: datetime | None) -> str:
    if not dt:
        return "unknown"
    return ["mon", "tue", "wed", "thu", "fri", "sat", "sun"][
        dt.astimezone(timezone.utc).weekday()
    ]


def _tp_sl_ratio_bucket(entry: float, tp: float, sl: float, direction: str) -> str:
    """Discretize R:R ratio into buckets."""
    try:
        e, t, s = float(entry), float(tp), float(sl)
        if e <= 0 or t <= 0 or s <= 0:
            return "unknown"
        d = (direction or "LONG").upper()
        if d == "LONG":
            tp_dist = (t - e) / e
            sl_dist = (e - s) / e
        else:
            tp_dist = (e - t) / e
            sl_dist = (s - e) / e
        if sl_dist <= 0:
            return "unknown"
        rr = tp_dist / sl_dist
        if rr < 0.5:
            return "<0.5"
        if rr < 1.0:
            return "0.5-1.0"
        if rr < 1.5:
            return "1.0-1.5"
        if rr < 2.0:
            return "1.5-2.0"
        if rr < 3.0:
            return "2.0-3.0"
        return "3.0+"
    except (TypeError, ValueError, ZeroDivisionError):
        return "unknown"


def _hold_bucket(entry_dt: datetime | None, exit_dt: datetime | None) -> str:
    """Discretize hold duration into buckets."""
    if not entry_dt or not exit_dt:
        return "unknown"
    try:
        hours = (exit_dt - entry_dt).total_seconds() / 3600
    except Exception:
        return "unknown"
    if hours < 1:
        return "<1h"
    if hours < 4:
        return "1-4h"
    if hours < 12:
        return "4-12h"
    if hours < 24:
        return "12-24h"
    if hours < 72:
        return "1-3d"
    return "3d+"


def load_and_enrich(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: list[dict[str, Any]] = []
    for p in raw:
        if not isinstance(p, dict):
            continue
        if str(p.get("status", "")).upper() != "CLOSED":
            continue
        if p.get("pnl_pct") is None:
            continue
        try:
            pnl = float(p["pnl_pct"])
        except (TypeError, ValueError):
            continue
        # Sanity bound: clip extreme outliers (likely data errors)
        if abs(pnl) > 1000:
            continue
        ts = _parse_dt(p.get("timestamp", ""))
        rs = _parse_dt(p.get("resolved_at", ""))
        if rs is None:
            continue
        e = {
            "pnl_pct": pnl,
            "is_win": pnl > 0,
            "resolved_at": rs,
            "timestamp": ts,
            # 100%-coverage categorical features
            "direction": str(p.get("direction", "LONG")).upper(),
            "strategy": str(p.get("strategy", "unknown")),
            "symbol": str(p.get("symbol", "unknown")).upper(),
            "source_system": str(p.get("source_system", "unknown")),
            "exit_reason": str(p.get("exit_reason", "unknown")).upper(),
            # Derived from 100%-coverage fields
            "tod_bucket": _tod_bucket(ts),
            "dow": _dow(ts),
            "rr_bucket": _tp_sl_ratio_bucket(
                p.get("entry_price"),
                p.get("take_profit"),
                p.get("stop_loss"),
                p.get("direction", "LONG"),
            ),
            "hold_bucket": _hold_bucket(ts, rs),
        }
        out.append(e)
    out.sort(key=lambda r: r["resolved_at"])
    return out


# ---------------------------------------------------------------------------
# Purged K-Fold split with embargo
# ---------------------------------------------------------------------------

def purged_kfold_splits(
    n: int, k: int, embargo: int
) -> Iterable[tuple[list[int], list[int]]]:
    """Yield (train_idx, test_idx) for K contiguous time folds with embargo.

    Records are assumed to be sorted by time. For each test fold, drop the
    `embargo` records adjacent to the test boundary on both sides of train
    to prevent leakage from auto-correlated picks.
    """
    fold_size = n // k
    for fold in range(k):
        start = fold * fold_size
        end = (fold + 1) * fold_size if fold < k - 1 else n
        test_idx = list(range(start, end))
        train_left = list(range(0, max(0, start - embargo)))
        train_right = list(range(min(n, end + embargo), n))
        train_idx = train_left + train_right
        yield train_idx, test_idx


# ---------------------------------------------------------------------------
# Per-value edge calculator
# ---------------------------------------------------------------------------

@dataclass
class EdgeStat:
    n: int = 0
    mean_pnl: float = 0.0
    win_rate: float = 0.0


def compute_edges(
    rows: list[dict[str, Any]], indices: list[int], feature: str, min_n: int
) -> dict[str, EdgeStat]:
    """For each value of `feature` in `rows[indices]`, compute mean PnL and WR.

    Only return values with n >= min_n.
    """
    bucket: dict[str, list[float]] = defaultdict(list)
    for i in indices:
        v = rows[i].get(feature)
        if v in (None, "", "unknown"):
            continue
        bucket[v].append(rows[i]["pnl_pct"])
    out: dict[str, EdgeStat] = {}
    for v, pnls in bucket.items():
        if len(pnls) < min_n:
            continue
        out[v] = EdgeStat(
            n=len(pnls),
            mean_pnl=statistics.fmean(pnls),
            win_rate=sum(1 for p in pnls if p > 0) / len(pnls),
        )
    return out


# ---------------------------------------------------------------------------
# Stability scoring
# ---------------------------------------------------------------------------

@dataclass
class StabilityResult:
    feature: str
    value: str
    folds_agree: int  # of K folds where train sign matched test sign
    folds_significant: int  # of K folds where |test mean_pnl| > pnl_threshold
    folds_used: int  # of K folds where this value had >= min_n in both train + test
    train_mean_pnl_overall: float
    train_wr_overall: float
    test_mean_pnls: list[float] = field(default_factory=list)
    test_wrs: list[float] = field(default_factory=list)
    total_n: int = 0

    @property
    def stability(self) -> float:
        if self.folds_used == 0:
            return 0.0
        return self.folds_agree / self.folds_used

    @property
    def consistency(self) -> float:
        """% of folds with same direction AND significant magnitude."""
        if self.folds_used == 0:
            return 0.0
        return min(self.folds_agree, self.folds_significant) / self.folds_used


def assess_feature_stability(
    rows: list[dict[str, Any]],
    feature: str,
    k: int,
    embargo: int,
    min_n_per_fold: int,
    pnl_threshold: float,
) -> list[StabilityResult]:
    """Per-value stability scores for one feature across K folds."""
    n = len(rows)
    splits = list(purged_kfold_splits(n, k, embargo))
    # Per-value tracking: agree_counter, significant_counter, used_counter
    agg: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "agree": 0,
            "sig": 0,
            "used": 0,
            "train_pnls": [],
            "train_wins": 0,
            "train_n": 0,
            "test_pnls": [],
            "test_wrs": [],
            "total_n": 0,
        }
    )
    for train_idx, test_idx in splits:
        train_edges = compute_edges(rows, train_idx, feature, min_n_per_fold)
        test_edges = compute_edges(rows, test_idx, feature, min_n_per_fold)
        for v, te in test_edges.items():
            tre = train_edges.get(v)
            if tre is None:
                continue
            agg[v]["used"] += 1
            agg[v]["test_pnls"].append(te.mean_pnl)
            agg[v]["test_wrs"].append(te.win_rate)
            agg[v]["total_n"] += te.n
            agg[v]["train_pnls"].append(tre.mean_pnl)
            agg[v]["train_wins"] += int(tre.win_rate * tre.n)
            agg[v]["train_n"] += tre.n
            # Agreement: signs match
            if (tre.mean_pnl >= 0) == (te.mean_pnl >= 0):
                agg[v]["agree"] += 1
            # Significance: |test mean_pnl| above threshold
            if abs(te.mean_pnl) >= pnl_threshold:
                agg[v]["sig"] += 1
    out: list[StabilityResult] = []
    for v, d in agg.items():
        if d["used"] == 0:
            continue
        train_mean = statistics.fmean(d["train_pnls"]) if d["train_pnls"] else 0.0
        train_wr = d["train_wins"] / d["train_n"] if d["train_n"] else 0.0
        out.append(
            StabilityResult(
                feature=feature,
                value=v,
                folds_agree=d["agree"],
                folds_significant=d["sig"],
                folds_used=d["used"],
                train_mean_pnl_overall=train_mean,
                train_wr_overall=train_wr,
                test_mean_pnls=list(d["test_pnls"]),
                test_wrs=list(d["test_wrs"]),
                total_n=d["total_n"],
            )
        )
    return out


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def render_report(
    rows: list[dict[str, Any]],
    results_by_feature: dict[str, list[StabilityResult]],
    k: int,
    embargo: int,
    min_n_per_fold: int,
    pnl_threshold: float,
) -> str:
    today = datetime.now(timezone.utc).date().isoformat()
    lines: list[str] = []
    lines.append(f"# Feature Stability Audit — {today}")
    lines.append("")
    lines.append(
        f"**Method:** Purged K-fold CV over closed-pick ledger. K={k}, "
        f"embargo={embargo} bars, min_n_per_fold={min_n_per_fold}, "
        f"pnl significance threshold ±{pnl_threshold}%."
    )
    lines.append(
        "**Stability** = fraction of folds where the train-derived edge "
        "sign matched the test-realized edge sign. **Consistency** = "
        "fraction where signs match AND |test mean_pnl| > threshold."
    )
    lines.append("")
    lines.append(f"**Dataset:** {len(rows)} closed picks (status=CLOSED, |pnl|<=1000%).")
    if rows:
        lines.append(
            f"**Time range:** {rows[0]['resolved_at'].isoformat()} -> "
            f"{rows[-1]['resolved_at'].isoformat()}"
        )
    lines.append("")
    lines.append(
        "> **Caveat (per project memory rule 'Confidence != Edge'):** "
        "high stability on past data is necessary but not sufficient to "
        "promote a feature. Forward-paper before adjusting live scoring."
    )
    lines.append("")
    # Per-feature ranked tables
    HIGH = max(1, int(0.8 * k))  # >=80% of folds
    LOW = max(1, int(0.4 * k))   # <=40% of folds
    booster_candidates: list[StabilityResult] = []
    drag_candidates: list[StabilityResult] = []

    for feature, results in results_by_feature.items():
        if not results:
            continue
        # Sort by consistency desc, then total_n desc
        results.sort(key=lambda r: (-r.consistency, -r.total_n))
        lines.append(f"## Feature: `{feature}`")
        lines.append("")
        lines.append(
            "| Value | Folds Used | Agree/Sig | Stability | Train PnL% | Train WR | Test PnL% (per-fold) | n |"
        )
        lines.append(
            "|-------|------------|-----------|-----------|------------|----------|----------------------|---|"
        )
        for r in results[:30]:
            test_pnls_str = ", ".join(f"{p:+.2f}" for p in r.test_mean_pnls)
            lines.append(
                f"| `{r.value}` | {r.folds_used}/{k} | "
                f"{r.folds_agree}/{r.folds_significant} | "
                f"{100 * r.stability:.0f}% | "
                f"{r.train_mean_pnl_overall:+.2f} | "
                f"{100 * r.train_wr_overall:.1f}% | "
                f"{test_pnls_str} | "
                f"{r.total_n} |"
            )
            # Booster: high stability AND positive train edge AND >= 50% wr
            if (
                r.folds_used >= HIGH
                and r.folds_agree >= HIGH
                and r.train_mean_pnl_overall > pnl_threshold
                and r.train_wr_overall >= 0.5
            ):
                booster_candidates.append(r)
            # Drag: high stability of LOSS AND negative train edge
            if (
                r.folds_used >= HIGH
                and r.folds_agree >= HIGH
                and r.train_mean_pnl_overall < -pnl_threshold
            ):
                drag_candidates.append(r)
        lines.append("")
    # Action section
    lines.append("---")
    lines.append("")
    lines.append("## Concrete Scoring Recommendations")
    lines.append("")
    if booster_candidates:
        booster_candidates.sort(
            key=lambda r: (-r.stability, -r.train_mean_pnl_overall)
        )
        lines.append("### Boost in HC scoring (HIGH stability + positive edge)")
        lines.append("")
        lines.append("| Feature | Value | Stability | Train Mean PnL | Train WR | n |")
        lines.append("|---------|-------|-----------|----------------|----------|---|")
        for r in booster_candidates[:25]:
            lines.append(
                f"| `{r.feature}` | `{r.value}` | {100 * r.stability:.0f}% | "
                f"{r.train_mean_pnl_overall:+.2f}% | "
                f"{100 * r.train_wr_overall:.1f}% | {r.total_n} |"
            )
        lines.append("")
        lines.append(
            "**Action:** Add a small positive multiplier to HC `score` "
            "(e.g., +5 to +10) when one or more of these feature values "
            "matches the candidate pick. Forward-paper for >=2 weeks "
            "before promoting to production weights."
        )
        lines.append("")
    else:
        lines.append("_No HIGH-stability boosters found at current thresholds._")
        lines.append("")
    if drag_candidates:
        drag_candidates.sort(
            key=lambda r: (-r.stability, r.train_mean_pnl_overall)
        )
        lines.append("### Demote/block in HC scoring (HIGH stability + negative edge)")
        lines.append("")
        lines.append("| Feature | Value | Stability | Train Mean PnL | Train WR | n |")
        lines.append("|---------|-------|-----------|----------------|----------|---|")
        for r in drag_candidates[:25]:
            lines.append(
                f"| `{r.feature}` | `{r.value}` | {100 * r.stability:.0f}% | "
                f"{r.train_mean_pnl_overall:+.2f}% | "
                f"{100 * r.train_wr_overall:.1f}% | {r.total_n} |"
            )
        lines.append("")
        lines.append(
            "**Action:** Add a negative multiplier (-5 to -10) or a hard "
            "block when one of these feature values is present. For "
            "strategy-level drags, follow MUTATION_THREE_AXIS_PROTOCOL "
            "before retiring."
        )
        lines.append("")
    else:
        lines.append("_No HIGH-stability drags found at current thresholds._")
        lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Methodology Notes")
    lines.append("")
    lines.append(
        "- Sparse-coverage features (`elite_score`, `forward_wr`, "
        "`trust_tier`, `regime`, `confidence`, `volume_ratio`, "
        "`rsi_at_entry`) excluded — coverage <50% would force "
        "imputation that biases CV toward the imputed default. The "
        "Optuna sweep on 2026-04-21 already showed sparse fields "
        "dominate non-binding plateaus."
    )
    lines.append(
        "- Records are sorted by `resolved_at` (chronological close), "
        "then split into K contiguous folds. Embargo trims the "
        f"{embargo} adjacent records on both sides of TRAIN to prevent "
        "leakage from auto-correlated entries by the same scanner."
    )
    lines.append(
        "- Outliers with |pnl_pct| > 1000% dropped (likely data errors)."
    )
    lines.append(
        "- A 'win' is `pnl_pct > 0` (excludes flat closes from win-rate)."
    )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--embargo", type=int, default=10)
    parser.add_argument("--min-n", type=int, default=20, dest="min_n")
    parser.add_argument(
        "--pnl-threshold",
        type=float,
        default=0.5,
        help="Minimum |mean_pnl_pct| for a fold to count as 'significant'.",
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Output Markdown path. Defaults to docs/reports/feature_stability_<date>.md.",
    )
    args = parser.parse_args()

    print(f"Loading {_PICKS_PATH} ...")
    rows = load_and_enrich(_PICKS_PATH)
    print(f"Loaded {len(rows)} closed picks (after filtering).")
    if len(rows) < args.folds * args.min_n * 5:
        print(
            f"WARN: only {len(rows)} rows; need at least "
            f"{args.folds * args.min_n * 5} for meaningful K={args.folds} CV."
        )

    features = [
        "direction",
        "exit_reason",
        "tod_bucket",
        "dow",
        "rr_bucket",
        "hold_bucket",
        "source_system",
        "strategy",
        "symbol",
    ]
    results_by_feature: dict[str, list[StabilityResult]] = {}
    for f in features:
        print(f"  ... auditing feature `{f}`")
        results_by_feature[f] = assess_feature_stability(
            rows,
            f,
            args.folds,
            args.embargo,
            args.min_n,
            args.pnl_threshold,
        )

    today = datetime.now(timezone.utc).date().isoformat()
    out_path = Path(args.out) if args.out else _REPORTS_DIR / f"feature_stability_{today}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = render_report(
        rows,
        results_by_feature,
        args.folds,
        args.embargo,
        args.min_n,
        args.pnl_threshold,
    )
    out_path.write_text(report, encoding="utf-8")
    print(f"Report written to {out_path}")
    # Top-line summary
    total = sum(len(v) for v in results_by_feature.values())
    high = 0
    for v in results_by_feature.values():
        for r in v:
            if r.folds_used >= max(1, int(0.8 * args.folds)) and r.folds_agree >= max(
                1, int(0.8 * args.folds)
            ):
                high += 1
    print(f"Total feature-value pairs assessed: {total}")
    print(f"HIGH-stability pairs (>=80% fold agreement): {high}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
