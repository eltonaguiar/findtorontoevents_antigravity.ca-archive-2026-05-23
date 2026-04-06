#!/usr/bin/env python3
"""
Benjamini-Hochberg FDR Control for Strategy Win Rates.

Tests each strategy's win rate against H0: WR=50% using a binomial test,
then applies Benjamini-Hochberg procedure to control False Discovery Rate
at alpha=0.05.  Cross-references with DSR results for highest-confidence
strategy identification.

Usage:
    python tools/fdr_control.py
"""

import json
import math
import os
from collections import defaultdict
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(REPO, "audit_dashboard", "data", "dashboard_data.json")
DSR_PATH = os.path.join(REPO, "tools", "deflated_sharpe_results.json")
OUT_PATH = os.path.join(REPO, "tools", "fdr_results.json")

MIN_TRADES = 10
ALPHA = 0.05
H0_WR = 0.50  # null hypothesis: win rate = 50%


def _log_binom_pmf(k, n, p):
    """Log of binomial PMF: C(n,k) * p^k * (1-p)^(n-k)."""
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
            + k * math.log(p) + (n - k) * math.log(1 - p))


def binomial_pvalue_two_sided(wins, n, p0=H0_WR):
    """Two-sided binomial p-value: P(|X - np0| >= |wins - np0|)."""
    if n == 0:
        return 1.0
    # Sum probabilities of outcomes at least as extreme as observed
    observed_dev = abs(wins - n * p0)
    p_val = 0.0
    for k in range(n + 1):
        if abs(k - n * p0) >= observed_dev - 1e-9:
            p_val += math.exp(_log_binom_pmf(k, n, p0))
    return min(p_val, 1.0)


def benjamini_hochberg(pvalues_dict, alpha=ALPHA):
    """Apply BH procedure. Returns dict of strategy -> {p, rank, threshold, significant}."""
    items = sorted(pvalues_dict.items(), key=lambda x: x[1])
    m = len(items)
    results = {}
    # Find largest k where p(k) <= (k/m)*alpha
    max_significant_rank = 0
    for i, (strategy, p) in enumerate(items, 1):
        threshold = (i / m) * alpha
        if p <= threshold:
            max_significant_rank = i

    for i, (strategy, p) in enumerate(items, 1):
        results[strategy] = {
            "p_value": round(p, 6),
            "rank": i,
            "bh_threshold": round((i / m) * alpha, 6),
            "significant": i <= max_significant_rank,
        }
    return results


def main():
    # Load closed picks
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    picks = data["picks"]["recent_closed"]
    print(f"Loaded {len(picks)} closed picks")

    # Group by strategy
    by_strategy = defaultdict(lambda: {"wins": 0, "total": 0})
    for p in picks:
        pnl = p.get("pnl_pct")
        if pnl is None:
            continue
        strat = p.get("strategy", "unknown") or "unknown"
        by_strategy[strat]["total"] += 1
        if float(pnl) > 0:
            by_strategy[strat]["wins"] += 1

    # Filter to strategies with enough trades
    eligible = {k: v for k, v in by_strategy.items() if v["total"] >= MIN_TRADES}
    print(f"Strategies with >= {MIN_TRADES} trades: {len(eligible)}")

    # Compute binomial p-values
    pvalues = {}
    strategy_stats = {}
    for strat, stats in eligible.items():
        p_val = binomial_pvalue_two_sided(stats["wins"], stats["total"])
        pvalues[strat] = p_val
        wr = stats["wins"] / stats["total"] * 100
        strategy_stats[strat] = {"wins": stats["wins"], "total": stats["total"], "wr_pct": round(wr, 1)}

    # Apply Benjamini-Hochberg
    bh_results = benjamini_hochberg(pvalues)

    # Load DSR results for cross-reference
    dsr_survivors = set()
    if os.path.exists(DSR_PATH):
        with open(DSR_PATH, "r", encoding="utf-8") as f:
            dsr_data = json.load(f)
        for s in dsr_data.get("all_strategies", []):
            if s.get("survives"):
                dsr_survivors.add(s["key"])
        print(f"DSR survivors loaded: {len(dsr_survivors)}")

    # Build output
    rows = []
    for strat in sorted(bh_results.keys(), key=lambda s: bh_results[s]["p_value"]):
        bh = bh_results[strat]
        st = strategy_stats[strat]
        survives_dsr = strat in dsr_survivors
        rows.append({
            "strategy": strat,
            "trades": st["total"],
            "wins": st["wins"],
            "wr_pct": st["wr_pct"],
            "p_value": bh["p_value"],
            "bh_rank": bh["rank"],
            "bh_threshold": bh["bh_threshold"],
            "fdr_significant": bh["significant"],
            "dsr_survives": survives_dsr,
            "both_pass": bh["significant"] and survives_dsr,
        })

    sig_count = sum(1 for r in rows if r["fdr_significant"])
    both_count = sum(1 for r in rows if r["both_pass"])

    # Print results
    print(f"\n{'='*85}")
    print(f"BENJAMINI-HOCHBERG FDR CONTROL (alpha={ALPHA}, H0: WR=50%)")
    print(f"{'='*85}")
    print(f"{'Strategy':<35} {'N':>5} {'WR%':>6} {'p-val':>8} {'BH-thr':>8} {'FDR':>4} {'DSR':>4} {'BOTH':>5}")
    print("-" * 85)
    for r in rows[:30]:
        fdr = " YES" if r["fdr_significant"] else "  NO"
        dsr = " YES" if r["dsr_survives"] else "  NO"
        both = "  YES" if r["both_pass"] else "   NO"
        print(f"{r['strategy'][:34]:<35} {r['trades']:>5} {r['wr_pct']:>5.1f}% "
              f"{r['p_value']:>8.4f} {r['bh_threshold']:>8.4f} {fdr} {dsr} {both}")

    print(f"\nFDR-significant: {sig_count}/{len(rows)}")
    print(f"DSR survivors:   {len(dsr_survivors)}")
    print(f"Pass BOTH tests: {both_count} (highest confidence)")

    # Write JSON
    output = {
        "generated": datetime.now().isoformat() + "Z",
        "config": {"alpha": ALPHA, "h0_wr": H0_WR, "min_trades": MIN_TRADES},
        "summary": {
            "strategies_tested": len(rows),
            "fdr_significant": sig_count,
            "dsr_survivors": len(dsr_survivors),
            "both_pass": both_count,
        },
        "strategies": rows,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\nResults written to {OUT_PATH}")


if __name__ == "__main__":
    main()
