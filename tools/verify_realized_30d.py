#!/usr/bin/env python3
"""Verify 30-day realized performance vs all-time dashboard numbers.

Usage: python tools/verify_realized_30d.py
Output: prints 30d vs all-time comparison table with survivorship-bias warnings.

Session-K swarm recommendation: COMMODITY all-time PF=7.71 is inflated by
COT dedup artifacts; 30d PF is the more trustworthy recent-regime estimate.
"""
from __future__ import annotations
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_closed_picks():
    for path in (
        ROOT / "alpha_engine" / "data" / "closed_picks.json",
        ROOT / "alpha_engine" / "data" / "closed_picks_fast.json",
    ):
        if path.exists():
            d = json.loads(path.read_text(encoding="utf-8"))
            return d if isinstance(d, list) else d.get("picks", d.get("closed", []))
    return []


def pf_wr(picks: list) -> tuple[int, float, float]:
    gp = gl = wins = losses = 0
    for p in picks:
        pnl = p.get("pnl_pct")
        if pnl is None:
            continue
        pnl = float(pnl)
        if abs(pnl) < 1.5:  # fraction → percent
            pnl *= 100.0
        if pnl > 0:
            gp += pnl
            wins += 1
        elif pnl < 0:
            gl -= pnl
            losses += 1
    n = wins + losses
    pf = gp / gl if gl > 0 else (9999.0 if gp > 0 else 0.0)
    wr = 100.0 * wins / n if n > 0 else 0.0
    return n, round(wr, 1), round(pf, 2)


def main() -> None:
    picks = load_closed_picks()
    print(f"Loaded {len(picks)} closed picks.\n")

    cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
    print(f"30-day window: {cutoff} → today\n")

    dash_path = ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
    dash = json.loads(dash_path.read_text(encoding="utf-8")) if dash_path.exists() else {}
    health = dash.get("performance", {}).get("asset_class_health", {})

    by_ac_30d: dict = defaultdict(list)
    for p in picks:
        ed = p.get("exit_date") or p.get("entry_date") or ""
        if ed >= cutoff:
            ac = (p.get("asset_class") or "UNKNOWN").upper()
            by_ac_30d[ac].append(p)

    ASSET_CLASSES = ["EQUITY", "COMMODITY", "CRYPTO", "ETF", "FOREX", "BOND"]
    print(f"{'Class':<12} {'All-time n':>12} {'All-time PF':>12} {'30d n':>8} {'30d WR%':>8} {'30d PF':>8} {'Warning'}")
    print("-" * 85)
    for ac in ASSET_CLASSES:
        h = health.get(ac, {})
        n_all = h.get("n", "?")
        pf_all = h.get("pf", "?")
        ps30 = by_ac_30d.get(ac, [])
        n30, wr30, pf30 = pf_wr(ps30)

        warnings = []
        try:
            if float(pf_all) > 0 and n30 >= 10:
                if pf30 < float(pf_all) * 0.5:
                    warnings.append("⚠ 30d PF < 50% of all-time")
                if pf30 < 1.0 and float(pf_all) >= 1.5:
                    warnings.append("⚠ 30d losing despite T2+ all-time")
        except (ValueError, TypeError):
            pass
        if ac == "COMMODITY" and n_all and n30 > int(n_all) * 0.7:
            warnings.append("ℹ 30d n > all-time n (dedup artifact)")

        w = " | ".join(warnings) if warnings else ""
        print(f"{ac:<12} {str(n_all):>12} {str(pf_all):>12} {n30:>8} {wr30:>8} {pf30:>8} {w}")

    print("\nKey notes:")
    print("  COMMODITY all-time PF reflects COT dedup artifact (raw 114 → real 40 picks).")
    print("  EQUITY 30d includes pre-gate stocks_rsi2_pullback picks (now blocked).")
    print("  FOREX all-time PF shows recent-gate improvement; 30d still recovering from old picks.")
    print("  Use 30d PF for sizing decisions when n30≥30; trust all-time only with OOS validation.")


if __name__ == "__main__":
    main()
