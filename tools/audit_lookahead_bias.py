"""Look-ahead bias smoking-gun audit for `audit_dashboard/data/dashboard_data.json`.

Open question E from `SESSION_INSIGHTS_2026-04-11.md` (`tgt115vn`/`claude-opus-4-6`):
the dashboard's HC button was using `strat_fwd_wr`, a field recomputed nightly
from CURRENT strategy stats and stamped onto every active pick. When that field
gets carried into `picks.recent_closed`, every closed pick ends up with a value
that reflects TODAY's strategy state -not the snapshot at signal time. That is
classic structural look-ahead bias.

This tool runs three independent tests against `picks.recent_closed`:

  TEST 1 -within-strategy variance of `forward_wr` and `strat_fwd_wr`:
    If a field was stamped at signal time, picks from the same strategy that
    closed at different times should show non-trivial variance in the field
    (because the field reflects evolving strategy stats over time).
    If a field was stamped from a single recent snapshot, the variance across
    a strategy's closed picks will be ~0. **Variance ~0 across many picks =
    smoking gun.**

  TEST 2 -`hindsight_winner` coverage:
    The pick `_scoreBreakdown` dict has a field literally named
    `hindsight_winner`. If a non-trivial fraction of closed picks have this set
    to true / non-zero, that is literal post-hoc labeling embedded in the
    score breakdown. Counts and value distribution surfaced for inspection.

  TEST 3 -`forward_wr` vs realized outcome correlation:
    Within each strategy with n >= 20 picks, compute Spearman correlation
    between the per-pick `forward_wr` value and the per-pick `pnl_pct`. If the
    field was set at signal time, correlation should be near 0 (the field was
    a noisy estimator of the future, made before the fact). If the field was
    set from current stats AFTER the picks closed, correlation will be high
    (the field implicitly knows which picks won/lost because the stats it
    reflects include those very picks).

Read-only on `audit_dashboard/data/dashboard_data.json`. Output written to
`alpha_engine/data/lookahead_bias_audit.json`. Prints summary table to stdout.

Usage:
    python tools/audit_lookahead_bias.py
    python tools/audit_lookahead_bias.py --json
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DASH = REPO / "audit_dashboard" / "data" / "dashboard_data.json"
OUT = REPO / "alpha_engine" / "data" / "lookahead_bias_audit.json"

MIN_PICKS_PER_STRATEGY = 20  # only run within-strategy tests on cohorts >= 20


def _to_float(x, default=0.0):
    try:
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return default
        return v
    except (TypeError, ValueError):
        return default


def _spearman(xs, ys):
    """Lightweight Spearman correlation without scipy. Returns 0.0 on degenerate inputs."""
    n = len(xs)
    if n < 3:
        return 0.0
    # Rank with average for ties
    def _rank(arr):
        idx = sorted(range(len(arr)), key=lambda i: arr[i])
        ranks = [0.0] * len(arr)
        i = 0
        while i < len(arr):
            j = i
            while j + 1 < len(arr) and arr[idx[j + 1]] == arr[idx[i]]:
                j += 1
            avg_rank = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                ranks[idx[k]] = avg_rank
            i = j + 1
        return ranks

    rx = _rank(xs)
    ry = _rank(ys)
    mx = sum(rx) / n
    my = sum(ry) / n
    cov = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    sx = math.sqrt(sum((r - mx) ** 2 for r in rx))
    sy = math.sqrt(sum((r - my) ** 2 for r in ry))
    if sx == 0 or sy == 0:
        return 0.0
    return cov / (sx * sy)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    d = json.loads(DASH.read_text(encoding="utf-8"))
    rc = d["picks"]["recent_closed"]
    n_total = len(rc)

    by_strat = defaultdict(list)
    for p in rc:
        s = (p.get("strategy") or "").strip() or "<empty>"
        by_strat[s].append(p)

    # ------------------------------------------------------------------
    # TEST 1 -within-strategy variance of forward_wr / strat_fwd_wr
    # ------------------------------------------------------------------
    # If variance is ~0 across many picks, the field was stamped from a single
    # snapshot. If variance is high, the field was set per-pick at signal time.
    test1 = {"description": "Within-strategy variance of forward_wr / strat_fwd_wr -variance~0 = smoking gun (field stamped from single snapshot, not per-pick)", "rows": []}
    smoking_gun_count = 0
    for strat, picks in sorted(by_strat.items(), key=lambda kv: -len(kv[1])):
        n = len(picks)
        if n < MIN_PICKS_PER_STRATEGY:
            continue

        fwd_wr_vals = []
        strat_fwd_wr_vals = []
        for p in picks:
            sb = p.get("_scoreBreakdown") or {}
            if isinstance(sb, dict) and "forward_wr" in sb:
                fwd_wr_vals.append(_to_float(sb.get("forward_wr"), 0.0))
            if "strat_fwd_wr" in p:
                strat_fwd_wr_vals.append(_to_float(p.get("strat_fwd_wr"), 0.0))

        def _variance_summary(vals):
            if len(vals) < 2:
                return None
            return {
                "n": len(vals),
                "min": round(min(vals), 4),
                "max": round(max(vals), 4),
                "range": round(max(vals) - min(vals), 4),
                "mean": round(statistics.fmean(vals), 4),
                "stdev": round(statistics.pstdev(vals), 4),
                "n_unique": len(set(round(v, 4) for v in vals)),
            }

        fwd_summary = _variance_summary(fwd_wr_vals)
        strat_summary = _variance_summary(strat_fwd_wr_vals)

        # Smoking gun: range < 0.01 (effectively zero variance) AND n >= 20
        smoking_gun = False
        reasons = []
        if fwd_summary and fwd_summary["range"] < 0.01 and fwd_summary["n"] >= MIN_PICKS_PER_STRATEGY:
            smoking_gun = True
            reasons.append(f"forward_wr range {fwd_summary['range']} on {fwd_summary['n']} picks ({fwd_summary['n_unique']} unique values)")
        if strat_summary and strat_summary["range"] < 0.01 and strat_summary["n"] >= MIN_PICKS_PER_STRATEGY:
            smoking_gun = True
            reasons.append(f"strat_fwd_wr range {strat_summary['range']} on {strat_summary['n']} picks ({strat_summary['n_unique']} unique values)")

        if smoking_gun:
            smoking_gun_count += 1

        test1["rows"].append({
            "strategy": strat,
            "n_picks": n,
            "_scoreBreakdown.forward_wr": fwd_summary,
            "top_level.strat_fwd_wr": strat_summary,
            "smoking_gun": smoking_gun,
            "reasons": reasons,
        })

    test1["smoking_gun_strategy_count"] = smoking_gun_count
    test1["strategies_tested"] = sum(1 for r in test1["rows"])

    # ------------------------------------------------------------------
    # TEST 2 -hindsight_winner field coverage
    # ------------------------------------------------------------------
    hw_present_count = 0
    hw_truthy_count = 0
    hw_value_dist = defaultdict(int)
    for p in rc:
        sb = p.get("_scoreBreakdown") or {}
        if isinstance(sb, dict) and "hindsight_winner" in sb:
            hw_present_count += 1
            v = sb.get("hindsight_winner")
            hw_value_dist[str(v)] += 1
            if v not in (None, 0, False, "", "false", "False"):
                hw_truthy_count += 1
    test2 = {
        "description": "hindsight_winner field coverage in _scoreBreakdown -non-zero truthy count = literal post-hoc labeling in the score input",
        "n_picks_with_field": hw_present_count,
        "n_picks_truthy": hw_truthy_count,
        "value_distribution": dict(hw_value_dist),
        "smoking_gun": hw_truthy_count > 0,
    }

    # ------------------------------------------------------------------
    # TEST 3 -forward_wr vs realized pnl_pct correlation per strategy
    # ------------------------------------------------------------------
    test3 = {
        "description": "Per-strategy Spearman correlation between forward_wr and realized pnl_pct. If forward_wr was stamped from current stats AFTER picks closed, correlation will be high (look-ahead). If stamped at signal time as a noisy estimator, correlation should be near 0.",
        "rows": [],
    }
    high_corr_count = 0
    for strat, picks in sorted(by_strat.items(), key=lambda kv: -len(kv[1])):
        n = len(picks)
        if n < MIN_PICKS_PER_STRATEGY:
            continue
        fwd = []
        pnl = []
        for p in picks:
            sb = p.get("_scoreBreakdown") or {}
            if not isinstance(sb, dict):
                continue
            if "forward_wr" not in sb:
                continue
            try:
                pnl_v = float(p.get("pnl_pct"))
            except (TypeError, ValueError):
                continue
            fwd.append(_to_float(sb.get("forward_wr"), 0.0))
            pnl.append(pnl_v)
        if len(fwd) < MIN_PICKS_PER_STRATEGY:
            continue
        rho = _spearman(fwd, pnl)
        if abs(rho) > 0.30:
            high_corr_count += 1
        test3["rows"].append({
            "strategy": strat,
            "n": len(fwd),
            "spearman_forward_wr_vs_pnl": round(rho, 4),
            "high_corr": abs(rho) > 0.30,
        })
    test3["high_correlation_count"] = high_corr_count
    test3["strategies_tested"] = len(test3["rows"])

    # ------------------------------------------------------------------
    # Verdict
    # ------------------------------------------------------------------
    verdict_parts = []
    if smoking_gun_count > 0:
        verdict_parts.append(f"TEST 1 SMOKING GUN: {smoking_gun_count} strategies have ~0 variance in forward_wr / strat_fwd_wr across many closed picks (proves the field was stamped from a single snapshot, not set per-pick at signal time)")
    if test2["smoking_gun"]:
        verdict_parts.append(f"TEST 2 SMOKING GUN: {hw_truthy_count} picks have hindsight_winner field set truthy")
    if high_corr_count > 0:
        verdict_parts.append(f"TEST 3 HIGH CORRELATION: {high_corr_count} strategies show |Spearman(forward_wr, pnl)| > 0.30 -suggests forward_wr was stamped from current stats which include those picks' outcomes")
    if not verdict_parts:
        verdict = "NO LOOK-AHEAD BIAS DETECTED across the 3 tests on the current dashboard_data.json snapshot. The forward_wr / strat_fwd_wr fields show non-trivial variance per strategy, the hindsight_winner field is unpopulated, and forward_wr correlation with pnl_pct is below 0.30 for all tested strategies."
    else:
        verdict = "LOOK-AHEAD BIAS CONFIRMED -" + " | ".join(verdict_parts)

    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "data_source": str(DASH.relative_to(REPO)),
        "n_picks_total": n_total,
        "min_picks_per_strategy": MIN_PICKS_PER_STRATEGY,
        "test1_within_strategy_variance": test1,
        "test2_hindsight_winner_coverage": test2,
        "test3_forward_wr_vs_pnl_correlation": test3,
        "verdict": verdict,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(payload, indent=2))
        return 0

    print(f"\nLook-ahead bias audit -{payload['ts']}")
    print(f"  data: {DASH.relative_to(REPO)}    picks: {n_total}    output: {OUT.relative_to(REPO)}\n")
    print(f"VERDICT: {verdict}\n")

    print("=== TEST 1 -Within-strategy forward_wr / strat_fwd_wr variance ===")
    print(f"  strategies tested (n>={MIN_PICKS_PER_STRATEGY}): {test1['strategies_tested']}    smoking-gun cohorts: {test1['smoking_gun_strategy_count']}")
    print(f"  {'strategy':40}  {'n':>5}  {'sb.fwd_wr range':>15}  {'sb.fwd_wr unique':>17}  {'top.strat_fwd_wr range':>22}  {'gun?':>5}")
    for r in test1["rows"][:25]:
        f = r["_scoreBreakdown.forward_wr"] or {}
        s = r["top_level.strat_fwd_wr"] or {}
        gun = "YES" if r["smoking_gun"] else "no"
        print(f"  {r['strategy'][:40]:40}  {r['n_picks']:>5}  {f.get('range','—'):>15}  {f.get('n_unique','—'):>17}  {s.get('range','—'):>22}  {gun:>5}")
    print()
    print("=== TEST 2 -hindsight_winner coverage ===")
    print(f"  field present in: {hw_present_count}/{n_total} picks")
    print(f"  field truthy in:  {hw_truthy_count}/{n_total} picks")
    print(f"  value distribution (top 5): {dict(list(sorted(hw_value_dist.items(), key=lambda kv: -kv[1]))[:5])}")
    print()
    print("=== TEST 3 - Spearman(forward_wr, pnl_pct) per strategy ===")
    print(f"  strategies tested: {test3['strategies_tested']}    high-correlation cohorts (|rho|>0.30): {test3['high_correlation_count']}")
    print(f"  {'strategy':40}  {'n':>5}  {'rho':>9}  {'high?':>6}")
    for r in sorted(test3["rows"], key=lambda r: -abs(r["spearman_forward_wr_vs_pnl"]))[:15]:
        flag = "YES" if r["high_corr"] else "no"
        print(f"  {r['strategy'][:40]:40}  {r['n']:>5}  {r['spearman_forward_wr_vs_pnl']:>9.4f}  {flag:>6}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
