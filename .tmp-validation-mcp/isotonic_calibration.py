"""Isotonic recalibration tool for three miscalibrated scanner fields.

Reads a closed-picks CSV export, fits an isotonic regression for each of the
three calibration-broken fields, and emits a JSON config the scanner can load
to apply monotone-corrected WR predictions.

Bugs this tool fixes (from docs/CSV_EDGE_MINING_2026-04-14.md):
  1. Score > 70 inverts: 60-70 bucket = 55% WR, 70+ bucket = 46.9% WR
  2. Forward WR 70-80% bucket miscalibrated by -28.8 pp on 225 picks
  3. Confluence count >= 7 collapses to 17% WR (sweet spot is 3-5, U-shaped)

Output (JSON): a piecewise-constant mapping per field that turns raw
score/forward_wr/confluence into a calibrated win-probability estimate.

Usage:
    python isotonic_calibration.py \
      C:/Users/zerou/Downloads/antigravity_closed_picks_2026-04-14.csv \
      .tmp-validation-mcp/scanner_calibration_config.json

This is a READ-ONLY analysis script. It does NOT modify closed_picks.json
or any live pipeline. The operator is responsible for wiring the resulting
config file into the scanner.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


def load_closed_picks(csv_path: Path) -> pd.DataFrame:
    """Load the dashboard export with BOM handling and safe numeric coercion."""
    df = pd.read_csv(csv_path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    # Coerce numeric columns
    for col in ("PnL%", "Score", "Confluence Count", "Forward Trades"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    # Parse Forward WR "35.4%" → float
    if "Forward WR" in df.columns:
        df["Forward WR num"] = (
            df["Forward WR"].str.replace("%", "", regex=False).str.strip()
        )
        df["Forward WR num"] = pd.to_numeric(df["Forward WR num"], errors="coerce")
    # WIN column
    df = df[df["PnL%"].notna()].copy()
    df["WIN"] = (df["PnL%"] > 0).astype(int)
    return df


def bucket_wr(
    df: pd.DataFrame,
    field: str,
    bins: List[float],
    min_n: int = 20,
) -> List[Dict[str, Any]]:
    """Return observed WR for each bucket of `field` where n >= min_n."""
    if field not in df.columns:
        return []
    out: List[Dict[str, Any]] = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (df[field] >= lo) & (df[field] < hi)
        n = int(mask.sum())
        if n < min_n:
            continue
        wr = float(df.loc[mask, "WIN"].mean())
        out.append({
            "lo": lo,
            "hi": hi,
            "n": n,
            "raw_wr": round(wr, 4),
        })
    return out


def pav_isotonic(xs: List[float], ys: List[float], weights: List[int]) -> List[float]:
    """Pool-adjacent-violators algorithm for isotonic regression.

    Produces a non-decreasing fit y_hat that minimizes weighted squared error.
    xs are midpoints, ys are observed WRs, weights are sample counts.
    Returns a list of fitted y values aligned with xs.
    """
    n = len(xs)
    if n == 0:
        return []
    y = list(ys)
    w = list(weights)
    # Active blocks represented as (sum_wy, sum_w, start_idx, end_idx)
    blocks: List[Tuple[float, float, int, int]] = [
        (y[i] * w[i], float(w[i]), i, i) for i in range(n)
    ]
    # Merge violators
    i = 0
    while i < len(blocks) - 1:
        sw1, w1, s1, e1 = blocks[i]
        sw2, w2, s2, e2 = blocks[i + 1]
        m1 = sw1 / w1 if w1 > 0 else 0.0
        m2 = sw2 / w2 if w2 > 0 else 0.0
        if m1 > m2:
            # Merge block i+1 into i, then walk backward to check previous blocks
            merged = (sw1 + sw2, w1 + w2, s1, e2)
            blocks[i] = merged
            del blocks[i + 1]
            if i > 0:
                i -= 1
        else:
            i += 1
    # Expand
    fitted = [0.0] * n
    for sw, ww, s, e in blocks:
        m = sw / ww if ww > 0 else 0.0
        for k in range(s, e + 1):
            fitted[k] = round(m, 4)
    return fitted


def calibrate_field(
    df: pd.DataFrame, field: str, bins: List[float], min_n: int = 20
) -> Dict[str, Any]:
    raw = bucket_wr(df, field, bins, min_n=min_n)
    if not raw:
        return {"field": field, "buckets": [], "note": "insufficient data"}
    xs = [(b["lo"] + b["hi"]) / 2.0 for b in raw]
    ys = [b["raw_wr"] for b in raw]
    ns = [b["n"] for b in raw]
    fitted = pav_isotonic(xs, ys, ns)
    for b, fit in zip(raw, fitted):
        b["calibrated_wr"] = fit
        b["delta_pp"] = round(100.0 * (fit - b["raw_wr"]), 2)
    # Overall bucket stats for sanity
    total_n = sum(b["n"] for b in raw)
    overall_wr = round(
        sum(b["raw_wr"] * b["n"] for b in raw) / max(total_n, 1), 4
    )
    return {
        "field": field,
        "method": "pool_adjacent_violators",
        "min_n_per_bucket": min_n,
        "total_n": total_n,
        "overall_raw_wr": overall_wr,
        "buckets": raw,
    }


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print(f"usage: {argv[0]} <closed_picks.csv> [output.json]", file=sys.stderr)
        return 2
    csv_path = Path(argv[1])
    out_path = Path(argv[2]) if len(argv) > 2 else Path("scanner_calibration_config.json")

    df = load_closed_picks(csv_path)
    n_total = len(df)
    overall_wr = float(df["WIN"].mean())

    score_cfg = calibrate_field(
        df, "Score",
        bins=[0, 30, 40, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 101],
        min_n=15,
    )
    fwd_cfg = calibrate_field(
        df, "Forward WR num",
        bins=[0, 30, 40, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 101],
        min_n=15,
    )
    conf_cfg = calibrate_field(
        df, "Confluence Count",
        bins=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 30],
        min_n=10,
    )

    result = {
        "version": "1.0.0",
        "generated_from": str(csv_path),
        "n_closed_picks": n_total,
        "overall_raw_wr": round(overall_wr, 4),
        "note": (
            "Dashboard baseline is inflated by ~6.5pp vs universal_resolved_picks.json "
            "baseline of 34.8%. Apply these calibrations as a relative correction map, "
            "not as absolute WR ground truth. Validated against the 2026-04-14 closed-pick "
            "CSV export (~3.4k rows)."
        ),
        "calibrations": {
            "score": score_cfg,
            "forward_wr": fwd_cfg,
            "confluence_count": conf_cfg,
        },
        "scanner_wire_hint": (
            "Load this JSON at scanner startup; for each pick, look up the bucket "
            "for pick.score / pick.forward_wr / pick.confluence_count and use the "
            "bucket's calibrated_wr as the scoring input instead of the raw value. "
            "Three fields compound, so apply all three corrections in parallel "
            "(multiplicative or averaged — pick one, document which)."
        ),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    # Human-readable console summary
    print(f"n_total={n_total}  overall_raw_wr={overall_wr:.3f}")
    for field_name, cfg in [("Score", score_cfg), ("Forward WR", fwd_cfg), ("Confluence", conf_cfg)]:
        print(f"\n=== {field_name} ===")
        for b in cfg.get("buckets", []):
            print(
                f"  [{b['lo']:>5g}-{b['hi']:<5g}) n={b['n']:>4d} "
                f"raw={b['raw_wr']:.3f} -> iso={b['calibrated_wr']:.3f} "
                f"(d{b['delta_pp']:+.1f}pp)"
            )
    print(f"\nwrote {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
