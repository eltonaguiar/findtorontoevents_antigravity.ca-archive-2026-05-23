"""Verify MiniMax non-crypto performance thesis against canonical ledger.

MiniMax Agent report (docs/non_crypto_performance_analysis.md, 2026-04-12):

  "Low non-crypto performance stems from a fundamental architectural
   mismatch: the scoring system was designed for crypto, with multiple
   components ZEROED due to anti-predictive behavior in crypto. These
   same components would likely be HIGHLY predictive for non-crypto."

Cited ZEROED components and their claimed crypto IC:
  ML Replacement Score      IC = -0.19  (zeroed)
  Source System Tier        IC = -0.18  (zeroed)
  Risk:Reward Ratio         IC = -0.13  (zeroed)
  Age Freshness             IC = -0.076 (zeroed)
  Leverage Safety           IC = -0.05  (zeroed)
  Proven Strategy Bonus     IC = -0.003 (zeroed)

The thesis: these components have POSITIVE Spearman rho on non-crypto
outcomes even if negative on crypto. If true, the "crypto-only scoring"
architecture is costing real alpha on equities/forex/commodities.

This verifier computes Spearman rho per (score_component, asset_class)
on the canonical closed-picks ledger. If rho is POSITIVE on non-crypto
and NEGATIVE on crypto for the same component, MiniMax's thesis is
confirmed for that component.

Components checked (whatever fields exist on closed picks):
  confidence, score, elite_score, ml_score, method_a_score,
  ml_composite_score, rr_ratio, trust_score, forward_wr

Asset classes: CRYPTO, EQUITY, FOREX, COMMODITY, ETF, FUTURES, BOND

Output:
  tools/data/minimax_noncrypto_thesis_verification.json
  + stdout table

Read-only. No production files modified.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DATA = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"
OUT_PATH = REPO_ROOT / "tools" / "data" / "minimax_noncrypto_thesis_verification.json"

COMPONENTS = [
    "confidence", "score", "elite_score", "ml_score", "method_a_score",
    "ml_composite_score", "rr_ratio", "trust_score", "forward_wr",
]

MIN_N_FOR_RHO = 30


def _load_picks() -> list[dict]:
    if not DASHBOARD_DATA.exists():
        return []
    try:
        d = json.loads(DASHBOARD_DATA.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return d.get("picks", {}).get("recent_closed", []) or []


def _is_win(p: dict) -> int | None:
    s = str(p.get("status") or p.get("outcome") or "").upper()
    if s in ("WON", "WIN", "TP_HIT"):
        return 1
    if s in ("LOST", "LOSS", "SL_HIT"):
        return 0
    pnl = p.get("pnl_pct")
    if pnl is None:
        return None
    try:
        return 1 if float(pnl) > 0 else 0
    except (TypeError, ValueError):
        return None


def _fnum(p: dict, key: str) -> float | None:
    v = p.get(key)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _pnl(p: dict) -> float | None:
    v = p.get("pnl_pct")
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def spearman(x: list[float], y: list[float]) -> float | None:
    n = len(x)
    if n < MIN_N_FOR_RHO:
        return None
    xr = sorted(range(n), key=lambda i: x[i])
    yr = sorted(range(n), key=lambda i: y[i])
    rx = [0.0] * n
    ry = [0.0] * n
    for i, idx in enumerate(xr):
        rx[idx] = i
    for i, idx in enumerate(yr):
        ry[idx] = i
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    dx = sum((rx[i] - mx) ** 2 for i in range(n)) ** 0.5
    dy = sum((ry[i] - my) ** 2 for i in range(n)) ** 0.5
    if dx * dy == 0:
        return None
    return num / (dx * dy)


def _asset_class(p: dict) -> str:
    v = p.get("asset_class") or p.get("category") or p.get("asset") or ""
    s = str(v).upper()
    if s in ("STOCK", "STOCKS"):
        return "EQUITY"
    if s in ("COMMODITIES",):
        return "COMMODITY"
    if s in ("FX",):
        return "FOREX"
    return s


def main() -> int:
    picks = _load_picks()
    if not picks:
        print("[error] no closed picks loaded", file=sys.stderr)
        return 2

    # Group picks by asset class
    by_class: dict[str, list[dict]] = defaultdict(list)
    for p in picks:
        w = _is_win(p)
        if w is None:
            continue
        ac = _asset_class(p)
        if not ac:
            continue
        by_class[ac].append(p)

    print(f"=== MiniMax non-crypto thesis verification ===")
    print(f"  total closed picks: {len(picks)}")
    print(f"  asset classes present: {sorted(by_class.keys())}")
    for ac in sorted(by_class.keys()):
        print(f"    {ac:12} n={len(by_class[ac]):>4}")
    print()

    # Build a rho matrix per (component, asset_class)
    matrix: dict[str, dict[str, dict]] = {}
    for comp in COMPONENTS:
        matrix[comp] = {}
        for ac, ap in by_class.items():
            xs, ys_win, ys_pnl = [], [], []
            for p in ap:
                xv = _fnum(p, comp)
                if xv is None:
                    continue
                w = _is_win(p)
                pn = _pnl(p)
                if w is None or pn is None:
                    continue
                xs.append(xv)
                ys_win.append(w)
                ys_pnl.append(pn)
            n = len(xs)
            rho_win = spearman(xs, ys_win)
            rho_pnl = spearman(xs, ys_pnl)
            matrix[comp][ac] = {
                "n": n,
                "rho_vs_win": round(rho_win, 4) if rho_win is not None else None,
                "rho_vs_pnl": round(rho_pnl, 4) if rho_pnl is not None else None,
                "coverage_pct": round(n / len(ap) * 100, 1) if ap else 0.0,
            }

    # Pretty print: one row per component, columns per asset class
    classes_ordered = ["CRYPTO", "EQUITY", "FOREX", "COMMODITY", "ETF", "FUTURES", "BOND"]
    classes_present = [c for c in classes_ordered if c in by_class]
    print(f"{'component':<22} " + " ".join(f"{c[:9]:>9}" for c in classes_present))
    print(f"{'(rho vs win)':<22} " + " ".join("-" * 9 for _ in classes_present))
    for comp in COMPONENTS:
        cells = []
        for c in classes_present:
            row = matrix[comp].get(c, {})
            rho = row.get("rho_vs_win")
            if rho is None:
                cells.append(f"{'n<30':>9}")
            else:
                cells.append(f"{rho:+9.4f}")
        print(f"{comp:<22} " + " ".join(cells))
    print()

    # Highlight thesis-confirming patterns
    confirmed = []
    for comp in COMPONENTS:
        crypto_rho = matrix[comp].get("CRYPTO", {}).get("rho_vs_win")
        if crypto_rho is None or crypto_rho >= -0.02:
            continue  # crypto rho not negative enough to be "anti-predictive"
        for ac in classes_present:
            if ac == "CRYPTO":
                continue
            nc_rho = matrix[comp].get(ac, {}).get("rho_vs_win")
            if nc_rho is None:
                continue
            if nc_rho > 0.05:  # strong positive
                confirmed.append({
                    "component": comp,
                    "crypto_rho": crypto_rho,
                    "non_crypto_class": ac,
                    "non_crypto_rho": nc_rho,
                    "diff": round(nc_rho - crypto_rho, 4),
                })

    if confirmed:
        print(f"--- THESIS-CONFIRMING ({len(confirmed)}) ---")
        print(f"  {'component':<22} {'class':<10} crypto_rho  non_crypto_rho  diff")
        for r in sorted(confirmed, key=lambda x: -x["diff"])[:20]:
            print(f"  {r['component']:<22} {r['non_crypto_class']:<10} "
                  f"{r['crypto_rho']:+9.4f}    {r['non_crypto_rho']:+9.4f}    {r['diff']:+9.4f}")
    else:
        print("--- NO THESIS-CONFIRMING PATTERNS ON CANONICAL DATA ---")
        print("  (crypto-negative component with non-crypto-positive rho > +0.05)")

    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_closed_picks": len(picks),
        "asset_class_counts": {c: len(p) for c, p in by_class.items()},
        "components_checked": COMPONENTS,
        "matrix": matrix,
        "thesis_confirmed_rows": confirmed,
        "minimax_claim": {
            "source": "docs/non_crypto_performance_analysis.md",
            "author": "MiniMax Agent",
            "date": "2026-04-12",
            "core_claim": "Crypto-zeroed components (ML score, R:R, proven strategy) are anti-predictive on crypto but POSITIVE on non-crypto",
            "verification_method": "Compute Spearman rho per (component, asset_class) on canonical closed-picks ledger. Confirmed if crypto rho < -0.02 AND non-crypto rho > +0.05 for the same component.",
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print()
    print(f"  wrote: {OUT_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
