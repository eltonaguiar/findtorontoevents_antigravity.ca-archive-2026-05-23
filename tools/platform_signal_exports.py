#!/usr/bin/env python3
"""Export active picks into external platform handoff artifacts.

Integrations provided
- Freqtrade: dynamic pairlist + watchlist payload.
- Jesse: routes and symbols metadata JSON.
- Hummingbot: controller-friendly candidate feed for external execution.
- QuantConnect LEAN: insight seed CSV for custom loaders.

This is intentionally adapter-level glue, not a full runtime replacement.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parent.parent
DEFAULT_DASHBOARD = REPO / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_DIR = REPO / "tools" / "data" / "platform_exports"


def _norm_symbol(sym: Any) -> str:
    s = str(sym or "").upper().replace("-", "").replace("/", "")
    if s.endswith("USD") and not s.endswith("USDT"):
        s = s + "T"
    return s


def _hb_symbol(sym: Any) -> str:
    normalized = _norm_symbol(sym)
    if normalized.endswith("USDT"):
        return f"{normalized[:-4]}-USDT"
    return normalized


def load_active_picks(path: Path, max_rows: int) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        doc = json.load(f)
    picks = (doc.get("picks") or {}).get("active") or []
    if not isinstance(picks, list):
        return []
    out = []
    for row in picks:
        if not isinstance(row, dict):
            continue
        out.append(row)
        if len(out) >= max_rows:
            break
    return out


def _risk_reward(row: Dict[str, Any]) -> float | None:
    entry = row.get("entry_price")
    tp = row.get("take_profit")
    sl = row.get("stop_loss")
    direction = str(row.get("direction") or "").upper()
    try:
        entry_f = float(entry)
        tp_f = float(tp)
        sl_f = float(sl)
    except (TypeError, ValueError):
        return None
    if entry_f <= 0:
        return None
    if direction in {"SHORT", "SELL"}:
        reward = entry_f - tp_f
        risk = sl_f - entry_f
    else:
        reward = tp_f - entry_f
        risk = entry_f - sl_f
    if risk <= 0:
        return None
    return round(reward / risk, 4)


def export_freqtrade(active: List[Dict[str, Any]], out_dir: Path) -> Dict[str, Any]:
    pairs = sorted({
        _norm_symbol(p.get("symbol"))
        for p in active
        if _norm_symbol(p.get("symbol")).endswith("USDT")
    })
    freqtrade_pairs = [p.replace("USDT", "/USDT") for p in pairs]

    payload = {
        "pairlists": [
            {
                "method": "StaticPairList",
                "pairs": freqtrade_pairs,
            }
        ],
        "note": "Generated from dashboard active picks; combine with your strategy/risk config.",
    }

    out = out_dir / "freqtrade_pairlist.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"pairs": len(freqtrade_pairs), "path": str(out).replace("\\", "/")}


def export_jesse(active: List[Dict[str, Any]], out_dir: Path) -> Dict[str, Any]:
    symbols = sorted({
        _norm_symbol(p.get("symbol"))
        for p in active
        if _norm_symbol(p.get("symbol")).endswith("USDT")
    })

    routes = []
    for sym in symbols:
        routes.append({
            "exchange": "Binance",
            "symbol": f"{sym[:-4]}-USDT",
            "timeframe": "1h",
            "strategy": "AntigravityBridgeStrategy",
        })

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "routes": routes,
        "note": "Import routes into Jesse project config and map strategy class accordingly.",
    }

    out = out_dir / "jesse_routes.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"routes": len(routes), "path": str(out).replace("\\", "/")}


def export_hummingbot(active: List[Dict[str, Any]], out_dir: Path) -> Dict[str, Any]:
    candidates = []
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for row in active:
        symbol = _norm_symbol(row.get("symbol"))
        if not symbol.endswith("USDT"):
            continue

        candidates.append(
            {
                "connector_name": "binance",
                "trading_pair": _hb_symbol(symbol),
                "direction": str(row.get("direction") or "").upper(),
                "confidence": row.get("confidence"),
                "entry_price": row.get("entry_price"),
                "take_profit": row.get("take_profit"),
                "stop_loss": row.get("stop_loss"),
                "risk_reward": _risk_reward(row),
                "source_strategy": row.get("strategy_name") or row.get("strategy") or "",
                "source_system": row.get("source_system") or row.get("system") or "",
                "generated_at_utc": generated_at,
            }
        )

    payload = {
        "generated_at_utc": generated_at,
        "controller_hint": "directional_trading",
        "candidates": candidates,
        "note": (
            "Controller-friendly seed payload for Hummingbot Strategy V2 or API-driven "
            "orchestration. Map connector, leverage, and controller config in your "
            "deployment layer."
        ),
    }

    out = out_dir / "hummingbot_candidates.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"candidates": len(candidates), "path": str(out).replace("\\", "/")}


def export_lean(active: List[Dict[str, Any]], out_dir: Path) -> Dict[str, Any]:
    out = out_dir / "lean_insights_seed.csv"
    fields = [
        "utc_time",
        "symbol",
        "direction",
        "confidence",
        "source_strategy",
        "asset_class",
    ]

    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for p in active:
            writer.writerow(
                {
                    "utc_time": now,
                    "symbol": _norm_symbol(p.get("symbol")),
                    "direction": str(p.get("direction") or "").upper(),
                    "confidence": p.get("confidence") if p.get("confidence") is not None else "",
                    "source_strategy": p.get("strategy_name") or p.get("strategy") or "",
                    "asset_class": str(p.get("asset_class") or "").upper(),
                }
            )

    return {"rows": len(active), "path": str(out).replace("\\", "/")}


def main() -> int:
    ap = argparse.ArgumentParser(description="Export active picks to external-platform seed files")
    ap.add_argument("--dashboard", type=str, default=str(DEFAULT_DASHBOARD))
    ap.add_argument("--max-rows", type=int, default=300)
    ap.add_argument("--out-dir", type=str, default=str(OUT_DIR))
    args = ap.parse_args()

    dashboard = Path(args.dashboard)
    if not dashboard.is_file():
        raise SystemExit("Dashboard file not found: %s" % dashboard)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    active = load_active_picks(dashboard, args.max_rows)

    results = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "active_rows_used": len(active),
        "freqtrade": export_freqtrade(active, out_dir),
        "jesse": export_jesse(active, out_dir),
        "hummingbot": export_hummingbot(active, out_dir),
        "lean": export_lean(active, out_dir),
    }

    summary_path = out_dir / "export_summary.json"
    summary_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("wrote %s" % summary_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
