"""
Liquidity / Slippage Stress Test (B14, 2026-05-01)
===================================================

Simulates normal and 2× volume-spike scenarios on closed picks from a given
asset class. Applies the existing `alpha_engine/slippage_model::estimate_slippage`
formula and computes after-cost net PnL under each scenario.

This is an offline analysis tool — no production gate changes.
Does NOT exit non-zero (warn-only report).

Scenarios:
  - normal   : actual 24h ADV (or per-category default)
  - spike_2x : ADV divided by 2 (2× volume spike inflates slippage)
  - spike_5x : ADV divided by 5 (extreme illiquidity stress)

Outputs:
  - reports/slippage_stress_<asset_class>_<date>.json
  - Console summary table

Usage:
    python tools/slippage_stress_test.py [--asset-class CRYPTO] [--order-size 500]
    python tools/slippage_stress_test.py --asset-class EQUITY --order-size 2000
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "alpha_engine"))
sys.path.insert(0, str(ROOT))

REPORTS_DIR = ROOT / "reports"

# Per-class default ADV (USD) when live volume data is unavailable
DEFAULT_ADV: dict[str, float] = {
    "CRYPTO": 500_000_000,   # BTC: ~$30B/day; altcoins ~$500M average
    "EQUITY": 50_000_000,    # large-cap ~$500M; use conservative mid-cap
    "ETF":    200_000_000,
    "FOREX":  1_000_000_000,
    "COMMODITY": 50_000_000,
    "BOND":   500_000_000,
}

# Per-class default fee (one-way, decimal)
DEFAULT_FEE: dict[str, float] = {
    "CRYPTO": 0.001,    # 10bps exchange fee
    "EQUITY": 0.0005,   # 5bps broker commission
    "ETF":    0.0005,
    "FOREX":  0.0002,
    "COMMODITY": 0.001,
    "BOND":   0.0003,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_base_spread(symbol: str, asset_class: str) -> float:
    """Minimal base spread by asset class / symbol tier."""
    sym = symbol.upper()
    if asset_class == "CRYPTO":
        if sym in ("BTCUSDT", "ETHUSDT"):
            return 0.0005
        elif any(sym.startswith(x) for x in ("BNB", "SOL", "XRP", "ADA", "AVAX")):
            return 0.0010
        return 0.0020
    elif asset_class == "EQUITY":
        return 0.0003
    elif asset_class == "ETF":
        return 0.0002
    elif asset_class == "FOREX":
        return 0.0001
    else:
        return 0.0005


def estimate_slippage_standalone(
    symbol: str,
    order_size_usd: float,
    adv_usd: float,
    asset_class: str,
    k: float = 0.1,
) -> float:
    """Simplified slippage estimate matching alpha_engine/slippage_model formula."""
    base = _get_base_spread(symbol, asset_class)
    if adv_usd <= 0:
        return base * 3
    impact = k * math.sqrt(max(order_size_usd, 0) / adv_usd)
    return base + impact


def stress_pick(
    pick: dict,
    order_size_usd: float,
    adv_normal: float,
    asset_class: str,
) -> dict[str, Any]:
    """Compute after-cost net PnL for one pick under 3 ADV scenarios."""
    symbol = pick.get("symbol", "UNKNOWN")
    pnl_pct = float(pick.get("pnl_pct") or pick.get("return_pct") or 0.0)
    fee = DEFAULT_FEE.get(asset_class, 0.001)

    scenarios: dict[str, dict] = {}
    for name, adv_mult in [("normal", 1.0), ("spike_2x", 0.5), ("spike_5x", 0.2)]:
        adv = adv_normal * adv_mult
        slip = estimate_slippage_standalone(symbol, order_size_usd, adv, asset_class)
        # Enter + exit slippage + round-trip fee
        total_cost = slip * 2 + fee
        net_pnl = pnl_pct - total_cost
        scenarios[name] = {
            "adv_usd": round(adv),
            "slippage_1way_pct": round(slip * 100, 4),
            "total_cost_pct": round(total_cost * 100, 4),
            "paper_pnl_pct": round(pnl_pct * 100, 4),
            "net_pnl_pct": round(net_pnl * 100, 4),
            "profitable": net_pnl > 0,
        }

    return {
        "symbol": symbol,
        "strategy": pick.get("strategy", "unknown"),
        "paper_pnl_pct": round(pnl_pct * 100, 4),
        "scenarios": scenarios,
        "flips_to_loss_under_spike": (
            scenarios["normal"]["profitable"]
            and not scenarios["spike_2x"]["profitable"]
        ),
    }


def run_stress_test(
    closed_picks: list[dict],
    asset_class: str,
    order_size_usd: float = 500.0,
    adv_override: float | None = None,
) -> dict[str, Any]:
    """Run stress test on a list of closed picks."""
    adv = adv_override or DEFAULT_ADV.get(asset_class, 500_000_000)
    ac_picks = [p for p in closed_picks if p.get("asset_class") == asset_class]

    if not ac_picks:
        return {
            "generated_at": _now_iso(),
            "asset_class": asset_class,
            "n_picks": 0,
            "message": f"No closed picks found for asset_class={asset_class}",
            "picks": [],
        }

    results = [stress_pick(p, order_size_usd, adv, asset_class) for p in ac_picks]

    # Aggregate stats by scenario
    agg: dict[str, dict] = {}
    for sc in ("normal", "spike_2x", "spike_5x"):
        sc_results = [r["scenarios"][sc] for r in results]
        wins = sum(1 for s in sc_results if s["profitable"])
        total_net = sum(s["net_pnl_pct"] for s in sc_results)
        agg[sc] = {
            "win_rate_pct": round(wins / len(sc_results) * 100, 1),
            "sum_net_pnl_pct": round(total_net, 2),
            "avg_net_pnl_pct": round(total_net / len(sc_results), 4),
        }

    flipped = sum(1 for r in results if r["flips_to_loss_under_spike"])

    return {
        "generated_at": _now_iso(),
        "asset_class": asset_class,
        "order_size_usd": order_size_usd,
        "assumed_adv_usd": adv,
        "n_picks": len(results),
        "aggregate": agg,
        "picks_that_flip_to_loss_under_2x_spike": flipped,
        "flip_pct": round(flipped / len(results) * 100, 1),
        "picks": results,
    }


def load_closed_picks(dashboard_path: Path) -> list[dict]:
    """Load closed picks from dashboard_data.json."""
    try:
        data = json.loads(dashboard_path.read_text(encoding="utf-8"))
        picks_data = data.get("picks", {})
        return picks_data.get("recent_closed", []) or []
    except Exception as e:
        print(f"[slippage_stress_test] Failed to load {dashboard_path}: {e}", file=sys.stderr)
        return []


def print_summary(report: dict) -> None:
    """Print a console summary table."""
    ac = report["asset_class"]
    n = report["n_picks"]
    if n == 0:
        print(f"[{ac}] No picks to test.")
        return

    print(f"\n{'='*60}")
    print(f"  Slippage Stress Test — {ac}  (n={n}, order=${report['order_size_usd']:,.0f})")
    print(f"  Assumed ADV: ${report['assumed_adv_usd']:,.0f}")
    print(f"{'='*60}")
    print(f"  {'Scenario':<12} {'WR%':>6} {'Σ Net PnL%':>12} {'Avg Net PnL%':>14}")
    print(f"  {'-'*46}")
    for sc, label in [("normal", "Normal"), ("spike_2x", "2× Spike"), ("spike_5x", "5× Spike")]:
        agg = report["aggregate"][sc]
        print(f"  {label:<12} {agg['win_rate_pct']:>6.1f} {agg['sum_net_pnl_pct']:>12.2f} {agg['avg_net_pnl_pct']:>14.4f}")
    print(f"\n  Picks that flip to loss under 2× spike: "
          f"{report['picks_that_flip_to_loss_under_2x_spike']} / {n} "
          f"({report['flip_pct']:.1f}%)")
    print(f"{'='*60}\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Slippage Stress Test (B14)")
    parser.add_argument("--asset-class", default="CRYPTO",
                        help="Asset class to stress test (default: CRYPTO)")
    parser.add_argument("--order-size", type=float, default=500.0,
                        help="Order size in USD (default: 500)")
    parser.add_argument("--adv", type=float, default=None,
                        help="Override ADV in USD (default: per-class default)")
    parser.add_argument("--dashboard", type=str,
                        default=str(ROOT / "audit_dashboard" / "data" / "dashboard_data.json"),
                        help="Path to dashboard_data.json")
    parser.add_argument("--out", type=str, default=None,
                        help="Output path (default: reports/slippage_stress_<class>_<date>.json)")
    args = parser.parse_args(argv)

    closed_picks = load_closed_picks(Path(args.dashboard))
    report = run_stress_test(
        closed_picks=closed_picks,
        asset_class=args.asset_class.upper(),
        order_size_usd=args.order_size,
        adv_override=args.adv,
    )

    print_summary(report)

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_path = (
        Path(args.out) if args.out
        else REPORTS_DIR / f"slippage_stress_{args.asset_class.upper()}_{date_str}.json"
    )
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"[slippage_stress_test] Report saved to {out_path}")


if __name__ == "__main__":
    main()
