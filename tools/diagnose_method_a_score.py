"""Audit method_a_score predictive power across closed picks.

Initial diagnostic (tools/diagnose_hc_lookback_bias.py) found method_a_score>=70
gives only +2.5pp lift over baseline (n=478, 34.3% WR vs 31.85% overall) — far
weaker than confidence (+38.8pp) or elite_score (+33.2pp). This audit drills
down to see if ANY method_a_score threshold is actually predictive, or if it's
a curve-fit metric with no signal.

Methodology: bucket closed picks by method_a_score in 10-point bands, compute
WR / PF / avg PnL per bucket. If WR rises monotonically with score → real
edge. If WR is flat or non-monotonic → curve-fit, kill it.

Output: alpha_engine/data/method_a_score_audit.json
"""
from __future__ import annotations
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

CLOSED = os.path.join(ROOT, "alpha_engine", "data", "closed_picks.json")
OUTPUT = os.path.join(ROOT, "alpha_engine", "data", "method_a_score_audit.json")


def is_win(p: dict) -> bool:
    outcome = str(p.get("outcome", "") or p.get("status", "")).upper()
    if outcome in ("WON", "WIN", "TP", "TP_HIT", "PROFIT"):
        return True
    if outcome in ("LOST", "LOSS", "SL", "SL_HIT"):
        return False
    try:
        return float(p.get("pnl_pct", 0) or 0) > 0
    except Exception:
        return False


def normalize_pnl(v):
    try:
        v = float(v or 0)
        if -2 < v < 2 and v != 0:
            v *= 100
        return v
    except Exception:
        return 0.0


def stats(picks: list[dict]) -> dict:
    n = len(picks)
    wins = sum(1 for p in picks if is_win(p))
    pnls = [normalize_pnl(p.get("pnl_pct")) for p in picks]
    gross_win = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    pf = gross_win / gross_loss if gross_loss > 1e-9 else 0.0
    avg = sum(pnls) / len(pnls) if pnls else 0.0
    return {
        "n": n,
        "wins": wins,
        "wr_pct": round(wins / n * 100, 2) if n else 0.0,
        "profit_factor": round(pf, 2),
        "avg_pnl_pct": round(avg, 3),
        "total_pnl_pct": round(sum(pnls), 2),
    }


def main() -> int:
    print("[start] method_a_score predictive power audit")
    if not os.path.exists(CLOSED):
        print(f"[ERR] {CLOSED} not found")
        return 1
    with open(CLOSED) as f:
        closed = json.load(f)
    if isinstance(closed, dict):
        closed = closed.get("picks", closed.get("closed_picks", []))
    print(f"[load] {len(closed)} closed picks")

    overall = stats(closed)
    print(f"[baseline] n={overall['n']} wr={overall['wr_pct']}% pf={overall['profit_factor']}")

    # Bucket by method_a_score in 10-point bands
    bands: dict[str, list[dict]] = defaultdict(list)
    for p in closed:
        try:
            s = float(p.get("method_a_score", -1) or -1)
        except Exception:
            s = -1
        if s < 0:
            band = "missing"
        elif s < 10:
            band = "00-09"
        elif s < 20:
            band = "10-19"
        elif s < 30:
            band = "20-29"
        elif s < 40:
            band = "30-39"
        elif s < 50:
            band = "40-49"
        elif s < 60:
            band = "50-59"
        elif s < 70:
            band = "60-69"
        elif s < 80:
            band = "70-79"
        elif s < 90:
            band = "80-89"
        else:
            band = "90-100"
        bands[band].append(p)

    by_band = {}
    print(f"\n{'Band':>10} {'n':>6} {'wr%':>7} {'pf':>6} {'avg_pnl%':>10} {'lift_pp':>9}")
    for band in sorted(bands.keys()):
        s = stats(bands[band])
        s["lift_vs_baseline_pp"] = round(s["wr_pct"] - overall["wr_pct"], 2)
        by_band[band] = s
        print(f"{band:>10} {s['n']:>6} {s['wr_pct']:>7.1f} {s['profit_factor']:>6.2f} {s['avg_pnl_pct']:>10.3f} {s['lift_vs_baseline_pp']:>+9.2f}")

    # Compute Spearman-style monotonicity check: does wr rise with band?
    ordered_bands = ["00-09", "10-19", "20-29", "30-39", "40-49",
                     "50-59", "60-69", "70-79", "80-89", "90-100"]
    wrs = [(b, by_band.get(b, {}).get("wr_pct", None)) for b in ordered_bands
           if by_band.get(b, {}).get("n", 0) >= 20]  # only bands with n>=20
    monotonic_increasing = all(
        wrs[i][1] <= wrs[i + 1][1] for i in range(len(wrs) - 1)
    ) if len(wrs) >= 2 else None
    monotonic_decreasing = all(
        wrs[i][1] >= wrs[i + 1][1] for i in range(len(wrs) - 1)
    ) if len(wrs) >= 2 else None

    # Compare top vs bottom bucket
    top = by_band.get("90-100") or by_band.get("80-89") or {}
    bot = by_band.get("00-09") or by_band.get("10-19") or {}
    top_minus_bottom_pp = (top.get("wr_pct", 0) - bot.get("wr_pct", 0)) if top and bot else None

    verdict = "INCONCLUSIVE"
    if monotonic_increasing:
        verdict = "REAL_EDGE_MONOTONIC"
    elif top_minus_bottom_pp is not None and abs(top_minus_bottom_pp) < 5:
        verdict = "NO_EDGE_FLAT"
    elif top_minus_bottom_pp is not None and top_minus_bottom_pp < 0:
        verdict = "INVERTED_EDGE_HIGHER_SCORE_LOSES_MORE"
    elif top_minus_bottom_pp is not None and top_minus_bottom_pp >= 5:
        verdict = "WEAK_NON_MONOTONIC_EDGE"

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_file": "alpha_engine/data/closed_picks.json",
        "overall": overall,
        "by_band": by_band,
        "monotonicity": {
            "checked_bands": [b for b, _ in wrs],
            "monotonic_increasing_with_score": monotonic_increasing,
            "monotonic_decreasing_with_score": monotonic_decreasing,
            "top_minus_bottom_band_wr_pp": top_minus_bottom_pp,
        },
        "verdict": verdict,
        "recommendation": {
            "REAL_EDGE_MONOTONIC": "Keep method_a_score; consider raising the threshold to highest predictive band",
            "NO_EDGE_FLAT": "Kill or rebuild method_a_score - it has no predictive power, currently giving false confidence to picks",
            "INVERTED_EDGE_HIGHER_SCORE_LOSES_MORE": "INVERT the metric or kill it - high scores are LOSING bets",
            "WEAK_NON_MONOTONIC_EDGE": "Rebuild method_a_score - has some signal but isn't usable as a threshold gate",
            "INCONCLUSIVE": "Insufficient sample, gather more closed picks before deciding",
        }.get(verdict, "Insufficient data"),
    }
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nVerdict: {verdict}")
    print(f"Recommendation: {out['recommendation']}")
    print(f"\n[done] wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
