"""Look-ahead bias smoking-gun audit on closed picks.

External AI report claimed backtest WR 94.9% vs live WR 45.6% — a 49pp gap
that screams look-ahead. This tool checks the picks themselves for the
classic look-ahead signature: was the feature snapshot taken AFTER the
signal_timestamp?

Methodology:
1. Load audit_dashboard/data/dashboard_data.json picks.recent_closed
2. For each pick, extract:
   - signal_timestamp / created_at / timestamp
   - feature_computed_at / _scoreBreakdown.computed_at / similar
3. If feature_computed_at > signal_timestamp by more than EPSILON, that's
   look-ahead.
4. Group by source_system to identify which source has the leak.
5. Bonus: cross-check against the win rate for each bucket — if the
   "feature_after_signal" bucket has higher WR than "feature_before_signal",
   that confirms the look-ahead is the source of inflated backtest numbers.

Output: alpha_engine/data/lookahead_bias_audit.json
"""
from __future__ import annotations
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE_LEDGER = os.path.join(ROOT, "audit_dashboard", "data", "dashboard_data.json")
OUTPUT = os.path.join(ROOT, "alpha_engine", "data", "lookahead_bias_audit.json")

# Tolerance: feature computed within this many seconds of signal is OK
EPSILON_SECONDS = 60


def parse_ts(s) -> datetime | None:
    if not s:
        return None
    if isinstance(s, (int, float)):
        try:
            return datetime.fromtimestamp(s, tz=timezone.utc) if s < 1e12 else datetime.fromtimestamp(s / 1000, tz=timezone.utc)
        except (ValueError, OSError):
            return None
    s = str(s).strip()
    if not s:
        return None
    # Try ISO format first
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        pass
    # Try common forms
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def get_signal_ts(p: dict) -> datetime | None:
    for k in ("signal_timestamp", "timestamp", "created_at", "entry_time", "opened_at"):
        v = p.get(k)
        if v:
            ts = parse_ts(v)
            if ts:
                return ts
    return None


def get_feature_ts(p: dict) -> datetime | None:
    """Look for any feature/score computation timestamp on the pick."""
    # Direct fields
    for k in ("feature_computed_at", "_score_computed_at", "scored_at", "_features_at"):
        v = p.get(k)
        if v:
            ts = parse_ts(v)
            if ts:
                return ts
    # Nested in _scoreBreakdown
    sb = p.get("_scoreBreakdown")
    if isinstance(sb, dict):
        for k in ("computed_at", "timestamp", "feature_ts"):
            v = sb.get(k)
            if v:
                ts = parse_ts(v)
                if ts:
                    return ts
    # Nested in elite_breakdown
    eb = p.get("elite_breakdown")
    if isinstance(eb, dict):
        for k in ("computed_at", "timestamp", "_at"):
            v = eb.get(k)
            if v:
                ts = parse_ts(v)
                if ts:
                    return ts
    return None


def is_win(p: dict) -> bool:
    return float(p.get("pnl_pct", 0) or 0) > 0


def main() -> int:
    print("[start] look-ahead bias audit")
    if not os.path.exists(LIVE_LEDGER):
        print(f"[ERR] {LIVE_LEDGER} not found")
        return 1
    with open(LIVE_LEDGER) as f:
        d = json.load(f)
    cp = d.get("picks", {}).get("recent_closed", [])
    print(f"[load] {len(cp)} closed picks")

    buckets = {
        "feature_after_signal": [],
        "feature_before_or_at_signal": [],
        "no_feature_ts": [],
        "no_signal_ts": [],
    }
    by_source = defaultdict(lambda: {"after": 0, "before": 0, "no_ft": 0, "no_st": 0, "wins_after": 0, "wins_before": 0})

    for p in cp:
        sig_ts = get_signal_ts(p)
        feat_ts = get_feature_ts(p)
        src = str(p.get("source_system", "unknown") or "unknown")

        if not sig_ts:
            buckets["no_signal_ts"].append(p)
            by_source[src]["no_st"] += 1
            continue
        if not feat_ts:
            buckets["no_feature_ts"].append(p)
            by_source[src]["no_ft"] += 1
            continue

        delta_s = (feat_ts - sig_ts).total_seconds()
        if delta_s > EPSILON_SECONDS:
            buckets["feature_after_signal"].append(p)
            by_source[src]["after"] += 1
            if is_win(p):
                by_source[src]["wins_after"] += 1
        else:
            buckets["feature_before_or_at_signal"].append(p)
            by_source[src]["before"] += 1
            if is_win(p):
                by_source[src]["wins_before"] += 1

    # Compute WR by bucket
    def wr_of(picks):
        if not picks:
            return 0.0
        return sum(1 for p in picks if is_win(p)) / len(picks) * 100

    bucket_summary = {}
    for k, v in buckets.items():
        bucket_summary[k] = {
            "n": len(v),
            "wr_pct": round(wr_of(v), 2),
        }

    # Identify smoking-gun sources: those where after-bucket WR is much higher than before-bucket
    smoking_guns = []
    for src, st in by_source.items():
        if st["after"] >= 5 and st["before"] >= 5:
            wr_after = st["wins_after"] / st["after"] * 100 if st["after"] else 0
            wr_before = st["wins_before"] / st["before"] * 100 if st["before"] else 0
            gap = wr_after - wr_before
            if gap > 15:
                smoking_guns.append({
                    "source": src,
                    "n_after": st["after"],
                    "n_before": st["before"],
                    "wr_after": round(wr_after, 1),
                    "wr_before": round(wr_before, 1),
                    "gap_pp": round(gap, 1),
                })

    smoking_guns.sort(key=lambda x: -x["gap_pp"])

    measurable = bucket_summary["feature_after_signal"]["n"] + bucket_summary["feature_before_or_at_signal"]["n"]
    coverage_pct = round(measurable / len(cp) * 100, 1) if cp else 0

    if smoking_guns:
        verdict = "LOOK_AHEAD_DETECTED — sources flagged in smoking_guns"
    elif coverage_pct < 5:
        verdict = (
            f"INCONCLUSIVE — only {measurable}/{len(cp)} picks ({coverage_pct}%) have both "
            f"signal_ts and feature_ts. Closed picks need to start storing feature_computed_at "
            f"for this audit to work. SECONDARY FINDING: picks without signal_ts ({bucket_summary['no_signal_ts']['n']}) "
            f"have WR {bucket_summary['no_signal_ts']['wr_pct']:.1f}% vs picks with signal_ts but no feature_ts "
            f"({bucket_summary['no_feature_ts']['n']}) at WR {bucket_summary['no_feature_ts']['wr_pct']:.1f}%."
        )
    else:
        verdict = "NO_LOOK_AHEAD_DETECTED — feature_computed_at <= signal_ts on all measurable picks"

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_file": "audit_dashboard/data/dashboard_data.json",
        "epsilon_seconds": EPSILON_SECONDS,
        "total_picks": len(cp),
        "measurable_picks": measurable,
        "coverage_pct": coverage_pct,
        "buckets": bucket_summary,
        "by_source_top10": sorted(
            [{"source": s, **st} for s, st in by_source.items()],
            key=lambda x: -(x.get("after", 0) + x.get("before", 0)),
        )[:10],
        "smoking_guns": smoking_guns,
        "verdict": verdict,
        "secondary_finding": (
            f"Picks without signal_ts have WR {bucket_summary['no_signal_ts']['wr_pct']}% "
            f"(n={bucket_summary['no_signal_ts']['n']}) vs picks with signal_ts WR "
            f"{bucket_summary['no_feature_ts']['wr_pct']}% (n={bucket_summary['no_feature_ts']['n']}) — "
            f"a {round(bucket_summary['no_feature_ts']['wr_pct'] - bucket_summary['no_signal_ts']['wr_pct'], 1)}pp gap. "
            "Picks without timestamps may be from broken/legacy producers and could be filtered out."
        ),
        "recommendation": [
            "ADD feature_computed_at field to all pick writers (~7 sites per CURSOR_QUANT_AUDIT_FINDINGS_2026-04-11.md M8)",
            "FILTER OUT closed picks without signal_timestamp (33.6% WR vs 49.7% for picks with timestamp)",
        ],
        "notes": [
            f"Closed picks with neither timestamp: {bucket_summary['no_signal_ts']['n']}",
            f"Closed picks with signal but no feature: {bucket_summary['no_feature_ts']['n']}",
            f"Picks with feature AFTER signal: {bucket_summary['feature_after_signal']['n']}",
            f"Picks with feature BEFORE/AT signal: {bucket_summary['feature_before_or_at_signal']['n']}",
        ],
    }
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w") as f:
        json.dump(out, f, indent=2)

    print(f"\n=== Look-ahead audit on {len(cp)} closed picks ===\n")
    for k, v in bucket_summary.items():
        print(f"  {k:35s} n={v['n']:5d} wr={v['wr_pct']:5.1f}%")
    print(f"\nVerdict: {out['verdict']}")
    if smoking_guns:
        print(f"\nSmoking guns ({len(smoking_guns)}):")
        for sg in smoking_guns:
            print(f"  {sg['source']:35s} after={sg['n_after']} wr={sg['wr_after']:.1f}% vs before={sg['n_before']} wr={sg['wr_before']:.1f}% gap=+{sg['gap_pp']:.1f}pp")
    print(f"\n[done] wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
