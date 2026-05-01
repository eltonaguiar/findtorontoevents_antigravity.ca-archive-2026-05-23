#!/usr/bin/env python3
"""B14: Liquidity / slippage stress test for CRYPTO pick books.

Estimates realistic slippage under normal and 2× volume-spike market conditions
using the square-root market-impact model. Run this before flipping any CRYPTO
sidecar from paper to live to verify that strategy edge survives real-world
execution costs.

Wire-Up: opt-in sidecar per CLAUDE.md Wire-Up Rule.
Wiring plan: consumed via `tools/run_slippage_stress_test.sh` pre-live-flip
checklist (documented in `updates/2026-05-01-slippage-stress-test.md`).

Usage:
    python tools/slippage_stress_test.py [--input PATH] [--order-size 10000]
                                         [--out reports/slippage_stress.json]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# ADV (average daily volume in USD) tier defaults by market-cap tier
# ---------------------------------------------------------------------------
# Based on 2026 median trading volumes observed in the CRYPTO book.
# Override per-symbol via --adv-overrides JSON.
_ADV_TIERS: dict[str, float] = {
    "BTC":   4_000_000_000.0,   # Bitcoin: ~$4B/day
    "ETH":   2_000_000_000.0,   # Ethereum: ~$2B/day
    "BNB":     500_000_000.0,
    "SOL":     500_000_000.0,
    "XRP":     400_000_000.0,
    "ADA":     200_000_000.0,
    "AVAX":    200_000_000.0,
    "MATIC":   150_000_000.0,
    "LINK":    100_000_000.0,
    "NEAR":     80_000_000.0,
    "DOT":      80_000_000.0,
    "ATOM":     60_000_000.0,
    "UNI":      50_000_000.0,
    "LTC":      50_000_000.0,
    "DOGE":    200_000_000.0,
    "SHIB":     80_000_000.0,
    "FIL":      30_000_000.0,
    "SAND":     20_000_000.0,
    "MANA":     15_000_000.0,
    "AXS":      15_000_000.0,
}

# Default ADV for symbols not in the tier map (small/micro-cap)
_DEFAULT_ADV_SMALL_CAP = 5_000_000.0

# Assumed daily volatility fraction for crypto (20% annualised → ~1.26%/day)
_DAILY_VOL_CRYPTO = 0.0126

# Half-spread (BPS) by ADV tier
_HALF_SPREAD_BPS_BY_TIER = [
    (1_000_000_000, 5),    # >$1B ADV: 5 bps
    (100_000_000,  15),    # >$100M: 15 bps
    (10_000_000,   30),    # >$10M: 30 bps
    (0,            75),    # <$10M: 75 bps
]


def _lookup_adv(symbol: str, adv_overrides: dict[str, float]) -> float:
    """Return USD ADV for a symbol."""
    clean = str(symbol).upper().replace("-USD", "").replace("USDT", "").replace("-USDT", "")
    if clean in adv_overrides:
        return adv_overrides[clean]
    if clean in _ADV_TIERS:
        return _ADV_TIERS[clean]
    return _DEFAULT_ADV_SMALL_CAP


def _half_spread_bps(adv: float) -> float:
    for threshold, bps in _HALF_SPREAD_BPS_BY_TIER:
        if adv >= threshold:
            return float(bps)
    return float(_HALF_SPREAD_BPS_BY_TIER[-1][1])


def estimate_slippage_pct(
    order_size_usd: float,
    adv_usd: float,
    daily_vol_frac: float = _DAILY_VOL_CRYPTO,
    spike_mult: float = 1.0,
) -> float:
    """Square-root market impact + half-spread slippage estimate.

    spike_mult models a DEMAND spike: other buyers compete for the same
    liquidity, so effective available ADV is DIVIDED by spike_mult and
    spreads WIDEN proportionally.

    Model:
        effective_adv      = adv_usd / spike_mult   (liquidity consumed by demand)
        participation_rate = order / effective_adv
        half_spread        = base_half_spread * spike_mult
        market_impact      = 0.1 * daily_vol * sqrt(participation_rate)
        total              = half_spread + market_impact

    Returns slippage as a fraction of entry price (e.g. 0.003 = 30bps = 0.3%).
    """
    effective_adv = adv_usd / spike_mult if spike_mult > 0 else adv_usd
    participation_rate = order_size_usd / effective_adv if effective_adv > 0 else 0.0
    half_spread = _half_spread_bps(adv_usd) / 10_000.0 * spike_mult
    market_impact = 0.1 * daily_vol_frac * (participation_rate ** 0.5)
    return round(half_spread + market_impact, 6)


def stress_test_pick(
    pick: dict[str, Any],
    order_size_usd: float,
    adv_overrides: dict[str, float],
    spike_mult: float = 2.0,
) -> dict[str, Any]:
    """Compute slippage impact for one pick under normal and spiked conditions."""
    symbol = str(pick.get("symbol") or pick.get("coin_id") or "UNKNOWN")
    entry = float(pick.get("entry_price") or pick.get("entryPrice") or 0.0)
    tp_raw = pick.get("take_profit") or pick.get("tp1_price") or pick.get("takeProfitPrice")
    sl_raw = pick.get("stop_loss") or pick.get("sl_price") or pick.get("stopPrice")

    tp = float(tp_raw) if tp_raw is not None else None
    sl = float(sl_raw) if sl_raw is not None else None

    adv = _lookup_adv(symbol, adv_overrides)

    slip_normal = estimate_slippage_pct(order_size_usd, adv, spike_mult=1.0)
    slip_spike = estimate_slippage_pct(order_size_usd, adv, spike_mult=spike_mult)

    # Net TP/SL after slippage (entry is affected on entry + exit)
    gross_tp_pct = (tp - entry) / entry if (tp and entry > 0) else None
    gross_sl_pct = (entry - sl) / entry if (sl and entry > 0) else None

    net_tp_normal = (gross_tp_pct - 2 * slip_normal) if gross_tp_pct is not None else None
    net_sl_normal = (gross_sl_pct + 2 * slip_normal) if gross_sl_pct is not None else None
    net_tp_spike = (gross_tp_pct - 2 * slip_spike) if gross_tp_pct is not None else None
    net_sl_spike = (gross_sl_pct + 2 * slip_spike) if gross_sl_pct is not None else None

    edge_survives_normal = (net_tp_normal is not None and net_tp_normal > 0)
    edge_survives_spike = (net_tp_spike is not None and net_tp_spike > 0)

    return {
        "symbol": symbol,
        "entry_price": entry,
        "adv_usd": adv,
        "order_size_usd": order_size_usd,
        "slip_normal_pct": round(slip_normal * 100, 4),
        "slip_spike_pct": round(slip_spike * 100, 4),
        "spike_mult": spike_mult,
        "gross_tp_pct": round(gross_tp_pct * 100, 4) if gross_tp_pct is not None else None,
        "gross_sl_pct": round(gross_sl_pct * 100, 4) if gross_sl_pct is not None else None,
        "net_tp_normal_pct": round(net_tp_normal * 100, 4) if net_tp_normal is not None else None,
        "net_sl_normal_pct": round(net_sl_normal * 100, 4) if net_sl_normal is not None else None,
        "net_tp_spike_pct": round(net_tp_spike * 100, 4) if net_tp_spike is not None else None,
        "net_sl_spike_pct": round(net_sl_spike * 100, 4) if net_sl_spike is not None else None,
        "edge_survives_normal": edge_survives_normal,
        "edge_survives_spike": edge_survives_spike,
    }


def _load_picks(input_path: Path) -> list[dict[str, Any]]:
    raw = json.loads(input_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [p for p in raw if isinstance(p, dict)]
    for key in ("picks", "active_picks", "recent_closed", "consensus_picks"):
        val = raw.get(key)
        if isinstance(val, list):
            return [p for p in val if isinstance(p, dict)]
    return []


def run(
    input_path: Path,
    order_size_usd: float = 10_000.0,
    spike_mult: float = 2.0,
    adv_overrides: dict[str, float] | None = None,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run slippage stress test on picks from input_path.

    Returns a dict with per-pick results and summary statistics.
    """
    if adv_overrides is None:
        adv_overrides = {}

    picks = _load_picks(input_path)
    results = [
        stress_test_pick(p, order_size_usd, adv_overrides, spike_mult)
        for p in picks
        if p.get("symbol") or p.get("coin_id")
    ]

    n = len(results)
    n_survive_normal = sum(1 for r in results if r["edge_survives_normal"])
    n_survive_spike = sum(1 for r in results if r["edge_survives_spike"])
    avg_slip_normal = sum(r["slip_normal_pct"] for r in results) / n if n else 0.0
    avg_slip_spike = sum(r["slip_spike_pct"] for r in results) / n if n else 0.0

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_path": str(input_path),
        "parameters": {
            "order_size_usd": order_size_usd,
            "spike_mult": spike_mult,
        },
        "summary": {
            "n_picks": n,
            "n_edge_survives_normal": n_survive_normal,
            "n_edge_survives_spike": n_survive_spike,
            "pct_survives_normal": round(n_survive_normal / n * 100, 1) if n else 0.0,
            "pct_survives_spike": round(n_survive_spike / n * 100, 1) if n else 0.0,
            "avg_slip_normal_pct": round(avg_slip_normal, 4),
            "avg_slip_spike_pct": round(avg_slip_spike, 4),
        },
        "picks": results,
    }

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--input",
        default="claude_gainer_ml/tracker/claude_live_picks.json",
        help="Path to picks JSON file (default: claude_gainer_ml live picks)",
    )
    ap.add_argument("--order-size", type=float, default=10_000.0,
                    help="Assumed order size in USD per pick (default: $10,000)")
    ap.add_argument("--spike-mult", type=float, default=2.0,
                    help="Volume spike multiplier for stress scenario (default: 2.0)")
    ap.add_argument("--adv-overrides", default=None,
                    help="JSON string of {symbol: adv_usd} overrides")
    ap.add_argument("--out", default="reports/slippage_stress_latest.json",
                    help="Output JSON path")
    args = ap.parse_args()

    adv_overrides: dict[str, float] = {}
    if args.adv_overrides:
        try:
            adv_overrides = json.loads(args.adv_overrides)
        except json.JSONDecodeError as exc:
            print(f"ERROR: --adv-overrides is not valid JSON: {exc}")
            return 1

    report = run(
        input_path=Path(args.input),
        order_size_usd=args.order_size,
        spike_mult=args.spike_mult,
        adv_overrides=adv_overrides,
        out_path=Path(args.out),
    )

    s = report["summary"]
    print(f"Slippage stress test — {s['n_picks']} picks")
    print(f"  Normal  ({1.0:.1f}×ADV): avg slip {s['avg_slip_normal_pct']:.4f}% — "
          f"{s['n_edge_survives_normal']}/{s['n_picks']} edge survives "
          f"({s['pct_survives_normal']:.0f}%)")
    print(f"  Spike   ({args.spike_mult:.1f}×ADV): avg slip {s['avg_slip_spike_pct']:.4f}% — "
          f"{s['n_edge_survives_spike']}/{s['n_picks']} edge survives "
          f"({s['pct_survives_spike']:.0f}%)")
    print(f"Wrote: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
