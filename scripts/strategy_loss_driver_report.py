#!/usr/bin/env python3
"""
Strategy Loss Driver Report
===========================
Builds an asset-class and strategy-level loss attribution report from closed picks,
with explicit focus on FOREX and COMMODITY underperformance.

Usage:
    python scripts/strategy_loss_driver_report.py

Outputs:
    tmp_analysis/loss_driver_report.json
    terminal summary table
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
CLOSED_PICKS = ROOT / "alpha_engine" / "data" / "closed_picks.json"
OUT_DIR = ROOT / "tmp_analysis"
OUT_JSON = OUT_DIR / "loss_driver_report.json"


def _infer_asset(symbol: str) -> str:
    s = (symbol or "").upper()
    if not s:
        return "UNKNOWN"
    if s.endswith("=X") or any(x in s for x in ["EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]):
        if s.endswith("=X"):
            return "FOREX"
    if s.endswith("-USD") or s.endswith("USDT") or s in {"BTC", "ETH", "SOL", "BNB", "XRP"}:
        return "CRYPTO"
    if s in {"GLD", "SLV", "USO", "DBC", "DBA", "GC=F", "CL=F", "SI=F", "HG=F", "ZC=F"}:
        return "COMMODITY"
    if s in {"TLT", "IEF", "LQD", "BND", "SHY", "HYG"}:
        return "BOND"
    if s in {"SPY", "QQQ", "IWM", "DIA", "XLF", "XLK", "XLV", "XLE", "XLI", "XLP", "XLU", "XLY", "XLB", "XLC", "XLRE"}:
        return "ETF"
    if s.isalpha() and len(s) <= 5:
        return "EQUITY"
    return "UNKNOWN"


def _safe_float(v, default=0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def build_report(rows: list[dict]) -> dict:
    by_asset = defaultdict(lambda: {
        "distinct_strategies": set(),
        "total_n": 0,
        "wins": 0,
        "losses": 0,
        "total_pnl": 0.0,
        "avg_loss": [],
        "avg_win": [],
    })
    by_asset_strategy = defaultdict(lambda: {
        "n": 0,
        "wins": 0,
        "losses": 0,
        "total_pnl": 0.0,
        "loss_magnitudes": [],
        "win_magnitudes": [],
        "symbols": defaultdict(float),
    })

    for r in rows:
        strat = r.get("strategy") or r.get("source_system") or "UNKNOWN_STRAT"
        sym = r.get("symbol") or r.get("ticker") or ""
        asset = r.get("asset_class") or _infer_asset(sym)
        pnl = _safe_float(r.get("pnl_pct", r.get("pnl", 0.0)), 0.0)

        a = by_asset[asset]
        a["distinct_strategies"].add(strat)
        a["total_n"] += 1
        a["total_pnl"] += pnl
        if pnl > 0:
            a["wins"] += 1
            a["avg_win"].append(pnl)
        elif pnl < 0:
            a["losses"] += 1
            a["avg_loss"].append(abs(pnl))

        s = by_asset_strategy[(asset, strat)]
        s["n"] += 1
        s["total_pnl"] += pnl
        s["symbols"][sym] += pnl
        if pnl > 0:
            s["wins"] += 1
            s["win_magnitudes"].append(pnl)
        elif pnl < 0:
            s["losses"] += 1
            s["loss_magnitudes"].append(abs(pnl))

    asset_summary = {}
    for asset, a in by_asset.items():
        n = a["total_n"]
        wr = (a["wins"] / n * 100.0) if n else 0.0
        asset_summary[asset] = {
            "distinct_strategies": len(a["distinct_strategies"]),
            "total_n": n,
            "aggregate_WR": round(wr, 2),
            "aggregate_PnL": round(a["total_pnl"], 4),
            "avg_win_pct": round(mean(a["avg_win"]) if a["avg_win"] else 0.0, 4),
            "avg_loss_pct": round(mean(a["avg_loss"]) if a["avg_loss"] else 0.0, 4),
            "loss_to_win_ratio": round((mean(a["avg_loss"]) / mean(a["avg_win"])) if a["avg_win"] and a["avg_loss"] else 0.0, 4),
        }

    top3 = defaultdict(list)
    worst3 = defaultdict(list)
    for (asset, strat), s in by_asset_strategy.items():
        n = s["n"]
        wr = (s["wins"] / n * 100.0) if n else 0.0
        row = {
            "strategy": strat,
            "n": n,
            "wr": round(wr, 2),
            "total": round(s["total_pnl"], 4),
            "avg_win_pct": round(mean(s["win_magnitudes"]) if s["win_magnitudes"] else 0.0, 4),
            "avg_loss_pct": round(mean(s["loss_magnitudes"]) if s["loss_magnitudes"] else 0.0, 4),
            "largest_symbol_drag": min(s["symbols"].items(), key=lambda kv: kv[1])[0] if s["symbols"] else None,
            "largest_symbol_boost": max(s["symbols"].items(), key=lambda kv: kv[1])[0] if s["symbols"] else None,
        }
        top3[asset].append(row)
        worst3[asset].append(row)

    for asset in list(top3.keys()):
        top3[asset] = sorted(top3[asset], key=lambda x: x["total"], reverse=True)[:3]
        worst3[asset] = sorted(worst3[asset], key=lambda x: x["total"])[:3]

    focus = {}
    for asset in ["FOREX", "COMMODITY"]:
        if asset not in asset_summary:
            continue
        a = asset_summary[asset]
        recommendations = []
        if a["aggregate_PnL"] < 0:
            recommendations.append("Apply regime-based volatility filter (RV percentile and spread filter) before entry")
            recommendations.append("Use volatility-scaled position sizing with hard max loss per trade")
            recommendations.append("Run 1.5x and 2.0x transaction-cost stress tests before promotion")
        if a["loss_to_win_ratio"] > 1.2:
            recommendations.append("Tighten stop-loss or add trailing stop to cut oversized losses")
        if a["aggregate_WR"] < 45:
            recommendations.append("Quarantine low-WR variants and test inverse/mutation only in rehab lane")

        focus[asset] = {
            "summary": a,
            "top3": top3.get(asset, []),
            "worst3": worst3.get(asset, []),
            "recommendations": recommendations,
        }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": str(CLOSED_PICKS.relative_to(ROOT)),
        "asset_summary": asset_summary,
        "top3_by_asset": top3,
        "worst3_by_asset": worst3,
        "loss_driver_focus": focus,
    }


def print_summary(report: dict) -> None:
    print("ASSET      distinct_strats  total_n   aggregate_WR   aggregate_PnL")
    print("=================================================================")
    for asset, a in sorted(report["asset_summary"].items()):
        print(f"{asset:10s} {a['distinct_strategies']:15d} {a['total_n']:8d} {a['aggregate_WR']:12.1f}% {a['aggregate_PnL']:14.1f}%")

    for asset in ["FOREX", "COMMODITY"]:
        focus = report["loss_driver_focus"].get(asset)
        if not focus:
            continue
        print(f"\n{asset} loss-driver recommendations:")
        for i, r in enumerate(focus["recommendations"], start=1):
            print(f"  {i}. {r}")


def main() -> int:
    if not CLOSED_PICKS.exists():
        print(f"ERROR: missing {CLOSED_PICKS}")
        return 1

    rows = json.loads(CLOSED_PICKS.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        print("ERROR: closed_picks.json should be a list")
        return 1

    report = build_report(rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print_summary(report)
    print(f"\nSaved report: {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
