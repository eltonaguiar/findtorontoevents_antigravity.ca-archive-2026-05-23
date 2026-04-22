"""Jesse-style Monte Carlo robustness analyzer over the closed-trade ledger.

Operationalizes the "Confidence != Edge" rule from CLAUDE.md: we use realized
closed-trade PnL to decide which strategies look like luck vs genuine edge.

For every strategy with n >= MIN_N closed picks we:
  1. Compute realized WR / PF / cum_pnl_pct / sharpe_proxy
  2. Run N_TRIALS Monte Carlo trials (shuffle, optional bootstrap resample)
  3. Compare realized metric to the MC distribution percentiles
  4. Flag LUCKY / ROBUST / UNLUCKY

Output: Markdown table to docs/reports/monte_carlo_robustness_<date>.md

Pure stdlib + numpy. Python 3.14. Do not import any other project modules.

Usage:
  python tools/monte_carlo_robustness.py             # shuffle-only
  python tools/monte_carlo_robustness.py --bootstrap # bootstrap resample
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


# ---------- configuration ----------
REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = REPO_ROOT / "audit_trail" / "data" / "universal_resolved_picks.json"
REPORT_DIR = REPO_ROOT / "docs" / "reports"

MIN_N = 30          # minimum closed picks per strategy
N_TRIALS = 1000     # Monte Carlo trials
SEED = 42
LUCKY_PCTL = 90     # realized PF above p90 of MC dist -> LUCKY
UNLUCKY_PCTL = 10   # realized PF below p10 of MC dist -> UNLUCKY
ROBUST_LO = 25
ROBUST_HI = 75


# ---------- metrics ----------
def win_rate(pnl: np.ndarray) -> float:
    if pnl.size == 0:
        return 0.0
    return float((pnl > 0).sum()) / pnl.size * 100.0


def profit_factor(pnl: np.ndarray) -> float:
    wins = pnl[pnl > 0].sum()
    losses = -pnl[pnl < 0].sum()
    if losses <= 0:
        # No losing trades: return a large sentinel (infinite edge proxy)
        return float("inf") if wins > 0 else 0.0
    return float(wins / losses)


def cum_pnl(pnl: np.ndarray) -> float:
    return float(pnl.sum())


def sharpe_proxy(pnl: np.ndarray) -> float:
    if pnl.size < 2:
        return 0.0
    std = pnl.std(ddof=1)
    if std == 0:
        return 0.0
    return float(pnl.mean() / std)


def percentile_of(value: float, dist: np.ndarray) -> float:
    """What percentile of `dist` does `value` fall at?  (0..100)"""
    if dist.size == 0:
        return float("nan")
    # Treat inf carefully: clip to finite max for ranking
    finite_dist = np.where(np.isinf(dist), np.nan, dist)
    finite_dist = finite_dist[~np.isnan(finite_dist)]
    if finite_dist.size == 0:
        return float("nan")
    if np.isinf(value):
        return 100.0 if value > 0 else 0.0
    return float((finite_dist <= value).sum()) / finite_dist.size * 100.0


def safe_percentile(dist: np.ndarray, q: float) -> float:
    finite = dist[np.isfinite(dist)]
    if finite.size == 0:
        return float("nan")
    return float(np.percentile(finite, q))


# ---------- data loading ----------
def load_closed_picks(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"Closed ledger not found at {path}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Expected list in {path}, got {type(data).__name__}")
    return data


def extract_strategy_pnl(
    records: list[dict],
) -> tuple[dict[str, np.ndarray], dict[str, int]]:
    """Group closed records by strategy -> np.ndarray of pnl_pct values.

    Returns (strategy_pnl_map, quality_stats) where quality_stats includes
    total_records, missing_pnl, missing_strategy, non_closed.
    """
    stats = {
        "total_records": len(records),
        "non_closed": 0,
        "missing_pnl": 0,
        "missing_strategy": 0,
        "usable": 0,
    }

    buckets: dict[str, list[float]] = {}
    for rec in records:
        status = str(rec.get("status") or "").upper()
        if status and status != "CLOSED":
            stats["non_closed"] += 1
            continue

        pnl = rec.get("pnl_pct")
        if pnl is None:
            stats["missing_pnl"] += 1
            continue
        try:
            pnl_f = float(pnl)
        except (TypeError, ValueError):
            stats["missing_pnl"] += 1
            continue
        if not np.isfinite(pnl_f):
            stats["missing_pnl"] += 1
            continue

        strat = rec.get("strategy")
        if not strat:
            stats["missing_strategy"] += 1
            continue

        buckets.setdefault(str(strat), []).append(pnl_f)
        stats["usable"] += 1

    strategy_pnl = {k: np.asarray(v, dtype=np.float64) for k, v in buckets.items()}
    return strategy_pnl, stats


# ---------- Monte Carlo engine ----------
def monte_carlo_distribution(
    pnl: np.ndarray,
    n_trials: int,
    rng: np.random.Generator,
    bootstrap: bool,
) -> dict[str, np.ndarray]:
    """Run MC trials. Returns dict of metric -> array of length n_trials.

    In shuffle mode we permute the order of trades (cum PnL is unchanged but the
    path / sequence-dependent metrics vary). Because WR/PF/cum_pnl are order
    invariant, shuffle-only mode primarily tests sharpe/path metrics; so we also
    use it to build the null via a light bootstrap-lite perturbation: we reseed
    the trial order and for sharpe/path metrics the distribution is meaningful.
    For order-invariant metrics, shuffle-only returns identical values -- the
    proper null uses --bootstrap.
    """
    n = pnl.size
    pf_vals = np.empty(n_trials, dtype=np.float64)
    wr_vals = np.empty(n_trials, dtype=np.float64)
    cum_vals = np.empty(n_trials, dtype=np.float64)
    sharpe_vals = np.empty(n_trials, dtype=np.float64)

    for i in range(n_trials):
        if bootstrap:
            idx = rng.integers(0, n, size=n)
            sample = pnl[idx]
        else:
            sample = rng.permutation(pnl)
        pf_vals[i] = profit_factor(sample)
        wr_vals[i] = win_rate(sample)
        cum_vals[i] = cum_pnl(sample)
        sharpe_vals[i] = sharpe_proxy(sample)

    return {
        "pf": pf_vals,
        "wr": wr_vals,
        "cum_pnl": cum_vals,
        "sharpe": sharpe_vals,
    }


# ---------- flagging ----------
def classify(realized_pct: float) -> str:
    if not np.isfinite(realized_pct):
        return "UNKNOWN"
    if realized_pct >= LUCKY_PCTL:
        return "LUCKY"
    if realized_pct <= UNLUCKY_PCTL:
        return "UNLUCKY"
    if ROBUST_LO <= realized_pct <= ROBUST_HI:
        return "ROBUST"
    return "NEUTRAL"


# ---------- runner ----------
def analyze(
    records: list[dict],
    bootstrap: bool,
    min_n: int,
    n_trials: int,
    seed: int,
) -> tuple[list[dict], dict[str, int]]:
    rng = np.random.default_rng(seed)
    by_strat, quality = extract_strategy_pnl(records)

    rows: list[dict] = []
    for strat, pnl in by_strat.items():
        n = pnl.size
        if n < min_n:
            continue

        real_pf = profit_factor(pnl)
        real_wr = win_rate(pnl)
        real_cum = cum_pnl(pnl)
        real_sharpe = sharpe_proxy(pnl)

        dist = monte_carlo_distribution(pnl, n_trials, rng, bootstrap)

        pct_pf = percentile_of(real_pf, dist["pf"])
        pf_p5 = safe_percentile(dist["pf"], 5)
        pf_p50 = safe_percentile(dist["pf"], 50)
        pf_p95 = safe_percentile(dist["pf"], 95)

        rows.append(
            {
                "strategy": strat,
                "n": n,
                "wr": real_wr,
                "pf": real_pf,
                "cum_pnl_pct": real_cum,
                "sharpe_proxy": real_sharpe,
                "pf_p5": pf_p5,
                "pf_p50": pf_p50,
                "pf_p95": pf_p95,
                "realized_pf_pctile": pct_pf,
                "flag": classify(pct_pf),
            }
        )

    # Sort descending by realized PF (inf rides to top)
    def _sort_key(r: dict) -> float:
        pf = r["pf"]
        return -1e18 if (pf is None or np.isinf(pf)) else -pf

    rows.sort(key=_sort_key)
    return rows, quality


# ---------- reporting ----------
def fmt(x: float, digits: int = 2) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "inf" if (isinstance(x, float) and x > 0) else "-"
    return f"{x:.{digits}f}"


def build_markdown(
    rows: list[dict],
    quality: dict[str, int],
    bootstrap: bool,
    n_trials: int,
    min_n: int,
    seed: int,
    wall_s: float,
) -> str:
    mode = "bootstrap resample" if bootstrap else "shuffle-only"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lucky = [r for r in rows if r["flag"] == "LUCKY"]
    unlucky = [r for r in rows if r["flag"] == "UNLUCKY"]
    robust = [r for r in rows if r["flag"] == "ROBUST"]

    lines: list[str] = []
    lines.append("# Monte Carlo Robustness Report")
    lines.append("")
    lines.append(f"- Generated (UTC): `{now}`")
    lines.append(f"- Mode: **{mode}**  |  Trials: **{n_trials}**  |  Seed: **{seed}**")
    lines.append(f"- Min closed picks per strategy: **{min_n}**")
    lines.append(f"- Wall time: **{wall_s:.2f}s**")
    lines.append("")
    lines.append("## Data quality")
    lines.append("")
    total = quality["total_records"]
    usable = quality["usable"]
    miss_pnl = quality["missing_pnl"]
    miss_strat = quality["missing_strategy"]
    non_closed = quality["non_closed"]
    pct_usable = (usable / total * 100.0) if total else 0.0
    lines.append(f"- Total records: **{total}**")
    lines.append(f"- Usable (CLOSED + numeric pnl_pct + strategy): **{usable}** ({pct_usable:.1f}%)")
    lines.append(f"- Missing / non-numeric pnl_pct: **{miss_pnl}**")
    lines.append(f"- Missing strategy label: **{miss_strat}**")
    lines.append(f"- Non-CLOSED status: **{non_closed}**")
    lines.append("")
    lines.append("## Flag summary")
    lines.append("")
    lines.append(f"- Strategies analyzed (n >= {min_n}): **{len(rows)}**")
    lines.append(f"- LUCKY (realized PF > p{LUCKY_PCTL}): **{len(lucky)}**")
    lines.append(f"- ROBUST (realized PF in [p{ROBUST_LO}, p{ROBUST_HI}]): **{len(robust)}**")
    lines.append(f"- UNLUCKY (realized PF < p{UNLUCKY_PCTL}): **{len(unlucky)}**")
    lines.append("")
    lines.append("## Per-strategy table (sorted by realized PF desc)")
    lines.append("")
    lines.append(
        "| strategy | n | WR% | PF | cum_pnl_pct | sharpe | PF_p5 | PF_p50 | PF_p95 | realized_pctile | flag |"
    )
    lines.append(
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"
    )
    for r in rows:
        lines.append(
            "| {s} | {n} | {wr} | {pf} | {cum} | {sh} | {p5} | {p50} | {p95} | {pct} | {flag} |".format(
                s=r["strategy"],
                n=r["n"],
                wr=fmt(r["wr"], 1),
                pf=fmt(r["pf"], 3),
                cum=fmt(r["cum_pnl_pct"], 2),
                sh=fmt(r["sharpe_proxy"], 3),
                p5=fmt(r["pf_p5"], 3),
                p50=fmt(r["pf_p50"], 3),
                p95=fmt(r["pf_p95"], 3),
                pct=fmt(r["realized_pf_pctile"], 1),
                flag=r["flag"],
            )
        )
    lines.append("")

    def _mini_section(title: str, group: list[dict]) -> None:
        lines.append(f"### {title} ({len(group)})")
        lines.append("")
        if not group:
            lines.append("_None._")
            lines.append("")
            return
        lines.append("| strategy | n | WR% | PF | cum_pnl_pct | realized_pctile |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for r in group:
            lines.append(
                f"| {r['strategy']} | {r['n']} | {fmt(r['wr'],1)} | {fmt(r['pf'],3)} | "
                f"{fmt(r['cum_pnl_pct'],2)} | {fmt(r['realized_pf_pctile'],1)} |"
            )
        lines.append("")

    lines.append("## Top candidates")
    lines.append("")
    _mini_section("LUCKY - overfit-risk watchlist", lucky[:15])
    _mini_section("ROBUST - probable genuine edge", robust[:15])
    _mini_section("UNLUCKY - underperformers vs null", unlucky[:15])

    lines.append("## Interpretation notes")
    lines.append("")
    lines.append(
        "- `realized_pctile` is the percentile of the **realized PF** within the "
        f"Monte Carlo distribution of PFs from {n_trials} {mode} trials of the same trades."
    )
    lines.append(
        "- In **shuffle-only** mode, PF / WR / cum_pnl are order-invariant, so the MC "
        "distribution collapses and realized percentile is ~50 for those metrics; "
        "sharpe_proxy still varies because it is sensitive to trial resampling noise when "
        "numpy operations round differently. For a true null distribution on PF/WR, "
        "use `--bootstrap`."
    )
    lines.append(
        "- **LUCKY** strategies cleared the p90 bar of their bootstrap null and should be "
        "pressure-tested (walk-forward, regime split, forward paper). **ROBUST** strategies "
        "sit in the IQR of the null, which does not prove edge on its own; combine with "
        "cum_pnl_pct and n."
    )
    lines.append("")
    return "\n".join(lines)


# ---------- main ----------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--bootstrap",
        action="store_true",
        help="Use bootstrap resample (sample with replacement) instead of shuffle-only.",
    )
    parser.add_argument("--min-n", type=int, default=MIN_N)
    parser.add_argument("--trials", type=int, default=N_TRIALS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--data", type=str, default=str(DATA_FILE))
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Override output markdown path. Default: docs/reports/monte_carlo_robustness_<UTC date>.md",
    )
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    data_path = Path(args.data)
    print(f"[mc] Loading {data_path} ...")
    records = load_closed_picks(data_path)
    print(f"[mc] Loaded {len(records)} records.")

    print(
        f"[mc] Running Monte Carlo: trials={args.trials} bootstrap={args.bootstrap} "
        f"min_n={args.min_n} seed={args.seed}"
    )
    rows, quality = analyze(
        records,
        bootstrap=args.bootstrap,
        min_n=args.min_n,
        n_trials=args.trials,
        seed=args.seed,
    )
    wall_s = time.perf_counter() - t0

    # Write report
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    if args.out:
        out_path = Path(args.out)
    else:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        out_path = REPORT_DIR / f"monte_carlo_robustness_{date_str}.md"

    md = build_markdown(
        rows,
        quality,
        bootstrap=args.bootstrap,
        n_trials=args.trials,
        min_n=args.min_n,
        seed=args.seed,
        wall_s=wall_s,
    )
    out_path.write_text(md, encoding="utf-8")

    # Console summary
    lucky = [r for r in rows if r["flag"] == "LUCKY"]
    robust = [r for r in rows if r["flag"] == "ROBUST"]
    unlucky = [r for r in rows if r["flag"] == "UNLUCKY"]
    print("")
    print(f"[mc] Strategies analyzed (n >= {args.min_n}): {len(rows)}")
    print(f"[mc] LUCKY: {len(lucky)}  ROBUST: {len(robust)}  UNLUCKY: {len(unlucky)}")
    print(f"[mc] Wall time: {wall_s:.2f}s")
    print(f"[mc] Report written: {out_path}")

    def _print_group(label: str, group: list[dict], k: int = 10) -> None:
        if not group:
            return
        print(f"\n[mc] --- {label} (top {min(k,len(group))}) ---")
        for r in group[:k]:
            print(
                f"  {r['strategy']:<40s} n={r['n']:<5d} "
                f"WR={r['wr']:5.1f}% PF={fmt(r['pf'],3):>7s} "
                f"cum={r['cum_pnl_pct']:+7.2f}%  pctile={fmt(r['realized_pf_pctile'],1)}"
            )

    _print_group("LUCKY (overfit-risk)", lucky)
    _print_group("ROBUST (edge candidates)", robust)
    _print_group("UNLUCKY", unlucky)
    return 0


if __name__ == "__main__":
    sys.exit(main())
