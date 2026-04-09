#!/usr/bin/env python3
"""
Offline validation: hedge-fund conviction tiers vs closed-book outcomes by asset class.
Run from repo root: python tools/validate_hf_by_asset_class.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from alpha_engine.conviction_stack import classify_hf_conviction_tier, load_conviction_tiers_config


def norm_ac(p: dict) -> str:
    ac = (p.get("asset_class") or p.get("category") or "").upper()
    if ac in ("", "MISSING"):
        sym = str(p.get("symbol") or "")
        if sym.endswith("USDT") or sym.endswith("USDC"):
            return "CRYPTO"
        return "UNKNOWN"
    if ac in ("STOCKS", "PENNY_STOCK", "EQUITIES", "STOCK"):
        return "EQUITY"
    if ac == "COMMODITIES":
        return "COMMODITY"
    return ac


def is_won(p: dict) -> bool:
    st = str(p.get("status", "")).upper()
    if st == "WON":
        return True
    if st in ("LOST", "EXPIRED"):
        return False
    er = str(p.get("exit_reason", "")).upper()
    if "TP" in er:
        return True
    if "SL" in er:
        return False
    pnl = p.get("pnl_pct")
    try:
        return float(pnl) > 0 if pnl is not None else False
    except (TypeError, ValueError):
        return False


def pct(w: int, n: int) -> float:
    return round(100.0 * w / n, 1) if n else 0.0


def main() -> int:
    path = _REPO / "alpha_engine" / "data" / "closed_picks.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    cfg = load_conviction_tiers_config()

    by_ac_tier: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: {"w": 0, "n": 0})
    by_ac: dict[str, dict[str, int]] = defaultdict(lambda: {"w": 0, "n": 0})
    by_tier: dict[str, dict[str, int]] = defaultdict(lambda: {"w": 0, "n": 0})
    hf_any: dict[str, dict[str, int]] = defaultdict(lambda: {"w": 0, "n": 0})

    for p in data:
        if not isinstance(p, dict):
            continue
        ac = norm_ac(p)
        tier, _ = classify_hf_conviction_tier(p, cfg)
        won = is_won(p)
        by_ac[ac]["n"] += 1
        if won:
            by_ac[ac]["w"] += 1
        if tier:
            by_ac_tier[(ac, tier)]["n"] += 1
            if won:
                by_ac_tier[(ac, tier)]["w"] += 1
            by_tier[tier]["n"] += 1
            if won:
                by_tier[tier]["w"] += 1
            hf_any[ac]["n"] += 1
            if won:
                hf_any[ac]["w"] += 1

    print("=== HF tier win rate (closed picks, classify_hf_conviction_tier) ===")
    for t in ("S", "A", "B"):
        d = by_tier[t]
        print("  Tier %s: %s/%s = %s%%" % (t, d["w"], d["n"], pct(d["w"], d["n"])))

    print()
    print("=== Baseline WR by asset class (all closed) ===")
    for ac in sorted(by_ac.keys(), key=lambda x: -by_ac[x]["n"]):
        d = by_ac[ac]
        print("  %s: %s/%s = %s%%" % (ac, d["w"], d["n"], pct(d["w"], d["n"])))

    print()
    print("=== Any HF tier (S/A/B) vs baseline within asset class ===")
    for ac in sorted(by_ac.keys(), key=lambda x: -by_ac[x]["n"]):
        b = by_ac[ac]
        h = hf_any[ac]
        if h["n"] == 0:
            print("  %s: no HF-tier classifications" % ac)
            continue
        lift = pct(h["w"], h["n"]) - pct(b["w"], b["n"])
        print(
            "  %s: HF %s/%s = %s%% | baseline %s%% | lift %+s pp | HF share %s%% of class"
            % (
                ac,
                h["w"],
                h["n"],
                pct(h["w"], h["n"]),
                pct(b["w"], b["n"]),
                round(lift, 1),
                round(100 * h["n"] / b["n"], 1),
            )
        )

    print()
    print("=== (asset_class, tier) cells with n >= 8 ===")
    rows = []
    for (ac, t), d in by_ac_tier.items():
        if d["n"] < 8:
            continue
        rows.append((pct(d["w"], d["n"]), ac, t, d["w"], d["n"]))
    rows.sort(key=lambda x: -x[3])
    for pctv, ac, t, w, n in rows:
        print("  %s tier %s: %s/%s = %s%%" % (ac, t, w, n, pctv))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
