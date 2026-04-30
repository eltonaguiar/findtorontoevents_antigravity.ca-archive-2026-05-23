#!/usr/bin/env python3
"""Forward-only edge audit with after-cost reality check.

Reads audit_trail/data/universal_resolved_picks.json (all live-emitted closed
picks) and emits two artifacts:

  - reports/forward_edge_audit_<date>.md  — human-readable Markdown table
  - tools/data/forward_edge_audit_latest.json  — JSON consumed by dashboard_generator

Per-strategy stats (for every strategy with n >= 10 closed picks):
  - paper WR + Wilson 95% lower bound
  - paper sum_pnl
  - after-cost sum_pnl (class-specific bps from tools/data/transaction_costs.json)
  - top-3 symbol concentration
  - capacity (picks/week based on observed date span)

NOTE: No strategy_promotion_log.json exists in this repo. All picks in
universal_resolved_picks.json are live-system emissions (no _backfilled marker).
Forward-only here = all resolved picks, which IS the forward-tested dataset.

Usage:
    python tools/forward_edge_audit.py
    python tools/forward_edge_audit.py --resolved path/to/resolved.json
    python tools/forward_edge_audit.py --min-n 5
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

DEFAULT_RESOLVED = REPO / "audit_trail" / "data" / "universal_resolved_picks.json"
DEFAULT_DASHBOARD = REPO / "audit_dashboard" / "data" / "dashboard_data.json"
COSTS_JSON = REPO / "tools" / "data" / "transaction_costs.json"
OUT_JSON = REPO / "tools" / "data" / "forward_edge_audit_latest.json"
REPORTS_DIR = REPO / "reports"

MIN_N = 10
Z_95 = 1.96


# ---------------------------------------------------------------------------
# Core math helpers (stdlib-only — copied pattern from
# tools/protocol_closed_pick_backtest.py:51)
# ---------------------------------------------------------------------------

def wilson_lb(wins: int, n: int, z: float = Z_95) -> Optional[float]:
    """Wilson 95% confidence interval lower bound for a win rate."""
    if n <= 0:
        return None
    p = wins / n
    denom = 1 + z ** 2 / n
    center = p + z ** 2 / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2))
    return max(0.0, (center - margin) / denom)


def profit_factor(wins_pnl: list[float], losses_pnl: list[float]) -> Optional[float]:
    gross_profit = sum(v for v in wins_pnl if v > 0)
    gross_loss = abs(sum(v for v in losses_pnl if v < 0))
    if gross_loss == 0:
        return None  # infinite — report as None/inf
    return gross_profit / gross_loss


# ---------------------------------------------------------------------------
# Asset-class inference
# ---------------------------------------------------------------------------

def _infer_asset_class(symbol: str, source_system: str,
                       ss_ac_map: dict[str, str]) -> str:
    """Infer asset class from source_system lookup then symbol pattern fallback."""
    if ss_ac_map.get(source_system):
        ac = ss_ac_map[source_system]
        if ac not in ("UNKNOWN", ""):
            return ac
    sym = (symbol or "").upper()
    if sym.endswith("USDT") or sym.endswith("BUSD") or sym in (
        "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
    ):
        return "CRYPTO"
    if "=F" in sym:
        return "COMMODITY"
    if "=X" in sym:
        return "FOREX"
    # Default to EQUITY for plain ticker symbols
    return "EQUITY"


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def _load_ss_ac_map(dashboard_path: Path) -> dict[str, str]:
    """Build source_system → asset_class map from dashboard recent_closed."""
    if not dashboard_path.exists():
        return {}
    with open(dashboard_path) as f:
        d = json.load(f)
    result: dict[str, str] = {}
    for p in d.get("picks", {}).get("recent_closed", []):
        ss = p.get("source_system", "")
        ac = p.get("asset_class", "")
        if ss and ac and ac not in ("UNKNOWN", ""):
            result[ss] = ac
    return result


def _load_costs(costs_path: Path) -> dict[str, float]:
    """Return per-class transaction cost in basis points (e.g., 10 for 10bp = 0.10%)."""
    with open(costs_path) as f:
        raw = json.load(f)
    return {k: float(v) for k, v in raw.items() if not k.startswith("_")}


def _parse_ts(ts: str) -> Optional[datetime]:
    if not ts:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z",
                "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(ts, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    # Try isoformat parse for +00:00 suffix
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return None


# ---------------------------------------------------------------------------
# Per-strategy aggregation
# ---------------------------------------------------------------------------

def _build_strategy_stats(
    picks: list[dict],
    ss_ac_map: dict[str, str],
    costs: dict[str, float],
    min_n: int = MIN_N,
) -> list[dict]:
    by_strat: dict[str, list[dict]] = defaultdict(list)
    for p in picks:
        strat = str(p.get("strategy") or "unknown")
        by_strat[strat].append(p)

    rows = []
    for strat, strat_picks in by_strat.items():
        if len(strat_picks) < min_n:
            continue

        pnl_vals = []
        timestamps = []
        symbol_counter: Counter[str] = Counter()

        for p in strat_picks:
            try:
                pnl = float(p.get("pnl_pct") or 0)
            except (TypeError, ValueError):
                pnl = 0.0
            pnl_vals.append(pnl)
            sym = str(p.get("symbol") or "")
            if sym:
                symbol_counter[sym] += 1
            ts = _parse_ts(str(p.get("timestamp") or ""))
            if ts:
                timestamps.append(ts)

        n = len(strat_picks)
        wins = sum(1 for v in pnl_vals if v > 0)
        wr = wins / n
        wb = wilson_lb(wins, n)
        sum_pnl = sum(pnl_vals)
        win_pnl = [v for v in pnl_vals if v > 0]
        loss_pnl = [v for v in pnl_vals if v <= 0]
        pf = profit_factor(win_pnl, loss_pnl)

        # Asset class — majority vote across picks in this strategy
        ac_counter: Counter[str] = Counter()
        for p in strat_picks:
            ac = _infer_asset_class(
                str(p.get("symbol") or ""),
                str(p.get("source_system") or ""),
                ss_ac_map,
            )
            ac_counter[ac] += 1
        asset_class = ac_counter.most_common(1)[0][0] if ac_counter else "UNKNOWN"

        # After-cost: subtract bps per trade (cost applies to every trade, win or loss)
        # cost_bps is in basis points (e.g. 10 = 0.10%). pnl_vals are in %.
        cost_bps = costs.get(asset_class, costs.get("UNKNOWN", 20.0))
        cost_pct = cost_bps / 100.0  # convert bps to %: 10bp → 0.10%
        after_cost_pnl_vals = [v - cost_pct for v in pnl_vals]
        after_cost_sum = sum(after_cost_pnl_vals)
        after_cost_wins = sum(1 for v in after_cost_pnl_vals if v > 0)
        after_cost_wr = after_cost_wins / n
        after_cost_win_pnl = [v for v in after_cost_pnl_vals if v > 0]
        after_cost_loss_pnl = [v for v in after_cost_pnl_vals if v <= 0]
        after_cost_pf = profit_factor(after_cost_win_pnl, after_cost_loss_pnl)

        # Symbol concentration — top-3 share
        top3 = symbol_counter.most_common(3)
        top3_share = sum(cnt for _, cnt in top3) / n if n > 0 else 0.0
        top3_symbols = [sym for sym, _ in top3]

        # Capacity — picks/week (min 7-day window to avoid degenerate spikes)
        if len(timestamps) >= 2:
            ts_sorted = sorted(timestamps)
            span_days = max(7.0, (ts_sorted[-1] - ts_sorted[0]).total_seconds() / 86400)
            picks_per_week = n / span_days * 7
        else:
            picks_per_week = None

        rows.append({
            "strategy": strat,
            "asset_class": asset_class,
            "n": n,
            "wins": wins,
            "paper_wr_pct": round(wr * 100, 1),
            "wilson_lb_pct": round(wb * 100, 1) if wb is not None else None,
            "paper_sum_pnl": round(sum_pnl, 3),
            "paper_pf": round(pf, 3) if pf is not None else None,
            "cost_bps": int(cost_bps),
            "after_cost_sum_pnl": round(after_cost_sum, 3),
            "after_cost_wr_pct": round(after_cost_wr * 100, 1),
            "after_cost_pf": round(after_cost_pf, 3) if after_cost_pf is not None else None,
            "top3_symbols": top3_symbols,
            "top3_concentration_pct": round(top3_share * 100, 1),
            "picks_per_week": round(picks_per_week, 1) if picks_per_week is not None else None,
            "survives_after_cost": after_cost_sum > 0 and (wb or 0) * 100 >= 50.0,
        })

    # Sort by after_cost_sum_pnl descending
    rows.sort(key=lambda r: r["after_cost_sum_pnl"], reverse=True)
    return rows


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------

def _fmt_pf(pf) -> str:
    if pf is None:
        return "∞"
    return f"{pf:.2f}"


def _build_markdown(rows: list[dict], run_at: str) -> str:
    lines = [
        f"# Forward-Only Edge Audit — {run_at}",
        "",
        "> **NOTE:** No `strategy_promotion_log.json` exists in this repo.",
        "> All picks in `universal_resolved_picks.json` are live-system emissions",
        "> (no `_backfilled` marker). Forward-only here = all resolved picks.",
        "> Transaction costs from `tools/data/transaction_costs.json`.",
        "",
    ]

    # Summary counts
    survivors = [r for r in rows if r["survives_after_cost"]]
    lines += [
        f"**Strategies with n≥10:** {len(rows)}  |  "
        f"**After-cost survivors (sum>0 AND Wilson lb≥50%):** {len(survivors)}",
        "",
    ]

    # Main table
    lines += [
        "## Per-Strategy After-Cost Reality",
        "",
        "| Strategy | Class | n | Paper WR | Wilson lb | Paper ΣPnL | Cost(bp) | AC ΣPnL | Top-3 Conc. | Picks/wk | Survives |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for r in rows:
        survive_marker = "✅" if r["survives_after_cost"] else "❌"
        wlb = f"{r['wilson_lb_pct']:.1f}%" if r["wilson_lb_pct"] is not None else "n/a"
        ppw = f"{r['picks_per_week']:.1f}" if r["picks_per_week"] is not None else "n/a"
        lines.append(
            f"| {r['strategy']} | {r['asset_class']} | {r['n']} "
            f"| {r['paper_wr_pct']:.1f}% | {wlb} "
            f"| {r['paper_sum_pnl']:.1f} | {r['cost_bps']} "
            f"| {r['after_cost_sum_pnl']:.1f} "
            f"| {r['top3_concentration_pct']:.0f}% | {ppw} | {survive_marker} |"
        )

    # Survivors section
    lines += [
        "",
        "## Survivors (after-cost net > 0 AND Wilson lb ≥ 50%)",
        "",
    ]
    if survivors:
        lines += [
            "| Strategy | Class | n | Paper WR | Wilson lb | After-cost ΣPnL | Picks/wk |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
        for r in survivors:
            wlb = f"{r['wilson_lb_pct']:.1f}%" if r["wilson_lb_pct"] is not None else "n/a"
            ppw = f"{r['picks_per_week']:.1f}" if r["picks_per_week"] is not None else "n/a"
            lines.append(
                f"| {r['strategy']} | {r['asset_class']} | {r['n']} "
                f"| {r['paper_wr_pct']:.1f}% | {wlb} "
                f"| {r['after_cost_sum_pnl']:.1f} | {ppw} |"
            )
    else:
        lines.append("_No strategies pass both after-cost net > 0 AND Wilson lb ≥ 50%._")

    # Symbol concentration warnings
    high_conc = [r for r in rows if r["top3_concentration_pct"] >= 80 and r["n"] >= 10]
    if high_conc:
        lines += [
            "",
            "## High Symbol Concentration Warning (≥80% in top-3 symbols)",
            "",
            "| Strategy | Class | n | Top-3 Symbols | Concentration |",
            "|---|---|---:|---|---:|",
        ]
        for r in high_conc:
            lines.append(
                f"| {r['strategy']} | {r['asset_class']} | {r['n']} "
                f"| {', '.join(r['top3_symbols'])} | {r['top3_concentration_pct']:.0f}% |"
            )

    lines += ["", f"_Generated: {run_at}_"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

def run(
    resolved_path: Path = DEFAULT_RESOLVED,
    dashboard_path: Path = DEFAULT_DASHBOARD,
    costs_path: Path = COSTS_JSON,
    min_n: int = MIN_N,
    out_json: Path = OUT_JSON,
    reports_dir: Path = REPORTS_DIR,
) -> dict:
    if not resolved_path.exists():
        print(f"ERROR: resolved picks not found: {resolved_path}", file=sys.stderr)
        sys.exit(1)

    with open(resolved_path) as f:
        picks = json.load(f)

    ss_ac_map = _load_ss_ac_map(dashboard_path)
    costs = _load_costs(costs_path) if costs_path.exists() else {"UNKNOWN": 20.0}

    rows = _build_strategy_stats(picks, ss_ac_map, costs, min_n=min_n)

    run_at = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    date_str = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")

    # Write JSON artifact
    artifact = {
        "generated_at": run_at,
        "n_strategies": len(rows),
        "n_survivors": sum(1 for r in rows if r["survives_after_cost"]),
        "strategies": rows,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(out_json, "w") as f:
        json.dump(artifact, f, indent=2)
    print(f"Wrote JSON: {out_json}")

    # Write Markdown report
    md = _build_markdown(rows, run_at)
    md_path = reports_dir / f"forward_edge_audit_{date_str}.md"
    with open(md_path, "w") as f:
        f.write(md)
    print(f"Wrote report: {md_path}")

    # Print summary
    survivors = [r for r in rows if r["survives_after_cost"]]
    print(f"\nStrategies with n>={min_n}: {len(rows)}")
    print(f"After-cost survivors (sum>0 AND Wilson lb>=50%): {len(survivors)}")
    if survivors:
        print("\nSurvivors:")
        for r in survivors:
            print(
                f"  {r['strategy']:40s} [{r['asset_class']:8s}] "
                f"n={r['n']:4d}  WR={r['paper_wr_pct']:.1f}%  "
                f"wlb={r['wilson_lb_pct']:.1f}%  "
                f"AC_sum={r['after_cost_sum_pnl']:.1f}%  "
                f"ppw={r['picks_per_week']}"
            )

    return artifact


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resolved", default=str(DEFAULT_RESOLVED))
    parser.add_argument("--dashboard", default=str(DEFAULT_DASHBOARD))
    parser.add_argument("--costs", default=str(COSTS_JSON))
    parser.add_argument("--min-n", type=int, default=MIN_N)
    parser.add_argument("--out-json", default=str(OUT_JSON))
    args = parser.parse_args()

    run(
        resolved_path=Path(args.resolved),
        dashboard_path=Path(args.dashboard),
        costs_path=Path(args.costs),
        min_n=args.min_n,
        out_json=Path(args.out_json),
    )


if __name__ == "__main__":
    main()
