#!/usr/bin/env python3
"""Walk-forward edge-stability harness.

THE GATE. A scoring signal is admissible to the pick gate ONLY if its ability
to separate winners from losers is *stable across time* — not a one-window
fluke. Three independent autopsies (Claude, Grok, codebuff — 2026-05-17) all
found the same trap: `method_a_score` separates winners in the last 14 days
(eff 1.14) but inverts in the prior window (eff 0.42, wrong sign). In-sample
`eff` is worthless; only walk-forward stability counts.

For each score field this harness:
  1. buckets resolved picks into consecutive 14-day windows,
  2. per window computes the signed standardised gap
     eff = (mean_score|WON - mean_score|LOST) / pooled_sd,
  3. verdicts the score ADMISSIBLE iff |eff| >= EFF_MIN with the SAME sign in
     at least MIN_STABLE_WINDOWS qualifying windows.

A score that flips sign, or is sub-threshold, is noise — it must not rank or
gate picks. `is_admissible()` is importable as the gate other code should call
before trusting any score.

    python tools/edge_stability_harness.py [--all] [--field method_a_score]
                                           [--window-days 14] [--json]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSED = ROOT / "alpha_engine" / "data" / "closed_picks.json"

SCORE_FIELDS = ("confidence", "elite_score", "ml_score", "ml_composite_score",
                "method_a_score", "forward_wr", "risk_reward")

EFF_MIN = 0.30           # standardised gap below which a window carries no signal
MIN_WINDOW_N = 80        # a window with fewer resolved picks is not scored
MIN_STABLE_WINDOWS = 3   # qualifying windows that must agree (eff>=EFF_MIN, same sign)


def _load() -> list[dict]:
    d = json.loads(CLOSED.read_text(encoding="utf-8"))
    picks = d if isinstance(d, list) else d.get("picks", d.get("closed", []))
    return [p for p in picks if isinstance(p, dict)]


def _rdate(p: dict) -> str:
    return str(p.get("resolved_at") or p.get("exit_date") or p.get("timestamp") or "")[:10]


def _won(p: dict):
    s = str(p.get("status") or "").upper()
    if s == "WON":
        return True
    if s == "LOST":
        return False
    v = p.get("pnl_pct")
    return None if v is None else float(v) > 0


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _windows(picks: list[dict], window_days: int) -> list[list[dict]]:
    """Bucket dated picks into consecutive windows, newest = window 0."""
    dated = [(p, _rdate(p)) for p in picks if _rdate(p)]
    if not dated:
        return []
    latest = date.fromisoformat(max(d for _, d in dated))
    buckets: dict[int, list[dict]] = {}
    for p, ds in dated:
        try:
            age = (latest - date.fromisoformat(ds)).days
        except ValueError:
            continue
        buckets.setdefault(age // window_days, []).append(p)
    return [buckets[k] for k in sorted(buckets)]


def _window_eff(window: list[dict], field: str):
    """Signed standardised gap for one score in one window, or None."""
    won = [v for v in (_num(p.get(field)) for p in window if _won(p) is True) if v is not None]
    lost = [v for v in (_num(p.get(field)) for p in window if _won(p) is False) if v is not None]
    if len(won) < 15 or len(lost) < 15:
        return None
    mw, ml = statistics.mean(won), statistics.mean(lost)
    sd = statistics.pstdev(won + lost) or 1e-9
    return round((mw - ml) / sd, 3)   # signed: + means winners score higher


def evaluate(field: str, window_days: int = 14) -> dict:
    """Walk-forward stability verdict for one score field."""
    wins = [w for w in _windows(_load(), window_days) if len(w) >= MIN_WINDOW_N]
    effs = []
    for i, w in enumerate(wins):
        e = _window_eff(w, field)
        effs.append({"window": i, "n": len(w), "eff": e})
    scored = [r for r in effs if r["eff"] is not None]
    strong = [r for r in scored if abs(r["eff"]) >= EFF_MIN]
    pos = [r for r in strong if r["eff"] > 0]
    neg = [r for r in strong if r["eff"] < 0]
    # admissible only if a single sign dominates with enough strong windows
    same_sign = pos if len(pos) >= len(neg) else neg
    admissible = len(same_sign) >= MIN_STABLE_WINDOWS and len(same_sign) == len(strong)
    sign = "+" if (admissible and same_sign and same_sign[0]["eff"] > 0) else \
           ("-" if (admissible and same_sign) else "mixed")
    return {
        "field": field,
        "windows_scored": len(scored),
        "windows_strong": len(strong),
        "strong_positive": len(pos),
        "strong_negative": len(neg),
        "per_window_eff": effs,
        "sign": sign,
        "admissible": admissible,
        "reason": (
            "ADMISSIBLE — stable same-sign separation"
            if admissible else
            f"REJECTED — strong in {len(strong)} windows but signs split "
            f"({len(pos)}+/{len(neg)}-); needs {MIN_STABLE_WINDOWS} same-sign"
            if (pos and neg) else
            f"REJECTED — only {len(strong)}/{len(scored)} windows reach eff>={EFF_MIN}"
        ),
    }


def is_admissible(field: str, window_days: int = 14) -> bool:
    """Gate other code should call before trusting a score to rank/filter."""
    return evaluate(field, window_days)["admissible"]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--field", default=None)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--window-days", type=int, default=14)
    ap.add_argument("--json", dest="as_json", action="store_true")
    args = ap.parse_args()

    fields = [args.field] if args.field else list(SCORE_FIELDS)
    results = [evaluate(f, args.window_days) for f in fields]

    if args.as_json:
        print(json.dumps(results, indent=2))
        return 0

    print(f"# Edge-Stability Harness — {args.window_days}-day walk-forward")
    print(f"# admissible iff |eff|>={EFF_MIN} same-sign in >={MIN_STABLE_WINDOWS} windows\n")
    for r in results:
        effs = " ".join(
            (f"{e['eff']:+.2f}" if e["eff"] is not None else "  n/a")
            for e in r["per_window_eff"])
        flag = "ADMISSIBLE" if r["admissible"] else "REJECTED"
        print(f"{r['field']:<20} [{flag:^10}] effs(new->old): {effs}")
        print(f"{'':<20}  {r['reason']}")
    adm = [r["field"] for r in results if r["admissible"]]
    print(f"\nADMISSIBLE scores: {adm or 'NONE'}")
    if not adm:
        print("=> No existing score may rank or gate picks. Every candidate "
              "signal must clear this harness before it is trusted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
