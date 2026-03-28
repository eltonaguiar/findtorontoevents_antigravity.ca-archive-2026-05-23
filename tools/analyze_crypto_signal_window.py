#!/usr/bin/env python3
"""
Rolling-window analysis of closed CRYPTO picks from audit_trail/data/dashboard_payload.json.

Methodology (documented in reports/crypto_signal_confluence_analysis_2026-03-28.md):
- Cohort: recent_closed rows with asset_class CRYPTO and closed_at in [generated_at - hours, generated_at].
- Outcomes: WON / TP_HIT -> win; LOST / SL_HIT -> loss.
- Buckets: agreement_count (0, 1-2, 3-4, 5+), rsi_at_entry bands, volume_ratio bands.
- Parses closed_at with Z, +offset, or trailing EST/EDT (fixed offset; not DST-perfect).

Usage:
  python tools/analyze_crypto_signal_window.py --hours 3
  python tools/analyze_crypto_signal_window.py --hours 24 --json
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PAYLOAD = ROOT / "audit_trail" / "data" / "dashboard_payload.json"


def parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    raw = str(s).strip()
    try:
        if raw.endswith(" EST"):
            raw = raw[: -len(" EST")] + "-05:00"
        elif raw.endswith(" EDT"):
            raw = raw[: -len(" EDT")] + "-04:00"
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


def classify_outcome(row: dict) -> str:
    st = (row.get("status") or "").upper()
    er = (row.get("exit_reason") or "").upper()
    if st == "WON" or er == "TP_HIT":
        return "win"
    if st == "LOST" or er == "SL_HIT":
        return "loss"
    return "other"


def rsi_bucket(v) -> str:
    if v is None:
        return "missing"
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "missing"
    if x < 35:
        return "<35"
    if x < 45:
        return "35-45"
    if x < 55:
        return "45-55"
    if x < 65:
        return "55-65"
    return "65+"


def agree_bucket(r: dict) -> str:
    a = r.get("agreement_count")
    if a is None:
        return "missing"
    try:
        ai = int(float(a))
    except (TypeError, ValueError):
        return "missing"
    if ai == 0:
        return "0"
    if ai <= 2:
        return "1-2"
    if ai <= 4:
        return "3-4"
    return "5+"


def vol_bucket(r: dict) -> str:
    v = r.get("volume_ratio")
    if v is None:
        return "missing"
    try:
        vf = float(v)
    except (TypeError, ValueError):
        return "missing"
    if vf < 1:
        return "<1"
    if vf < 1.5:
        return "1-1.5"
    return "1.5+"


def load_cohort(payload_path: Path, hours: int) -> tuple[datetime, list[dict]]:
    with payload_path.open(encoding="utf-8") as f:
        d = json.load(f)
    gen = parse_dt(d.get("generated_at"))
    if gen is None:
        raise SystemExit("payload missing or invalid generated_at")
    cutoff = gen - timedelta(hours=hours)
    rows: list[dict] = []
    for r in d.get("picks", {}).get("recent_closed", []):
        if (r.get("asset_class") or "").upper() != "CRYPTO":
            continue
        ca = parse_dt(r.get("closed_at"))
        if ca is None or ca < cutoff:
            continue
        oc = classify_outcome(r)
        rows.append(
            {
                "symbol": r.get("symbol"),
                "strategy": r.get("strategy") or r.get("source_system"),
                "outcome": oc,
                "rsi": r.get("rsi_at_entry"),
                "agreement_count": r.get("agreement_count"),
                "volume_ratio": r.get("volume_ratio"),
                "score": r.get("score"),
                "confluence_score": r.get("confluence_score"),
                "trust_tier": r.get("trust_tier"),
                "closed_at": ca.isoformat(),
            }
        )
    return gen, rows


def bucket_stats(rows: list[dict], key_fn) -> dict:
    b: dict[str, dict[str, int]] = defaultdict(lambda: {"w": 0, "l": 0})
    for r in rows:
        if r["outcome"] == "win":
            b[key_fn(r)]["w"] += 1
        elif r["outcome"] == "loss":
            b[key_fn(r)]["l"] += 1
    out: dict[str, dict] = {}
    for k, v in b.items():
        t = v["w"] + v["l"]
        out[k] = {
            "wins": v["w"],
            "losses": v["l"],
            "win_rate_pct": round(100.0 * v["w"] / t, 1) if t else 0.0,
        }
    return out


def mean_score(rows: list[dict], outcome: str) -> tuple[float | None, int]:
    vals = []
    for r in rows:
        if r["outcome"] != outcome:
            continue
        s = r["score"]
        if s is None:
            continue
        try:
            vals.append(float(s))
        except (TypeError, ValueError):
            continue
    if not vals:
        return None, 0
    return round(statistics.mean(vals), 2), len(vals)


def top_pairs(rows: list[dict], min_trades: int = 2) -> list[dict]:
    pair_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"w": 0, "l": 0})
    for r in rows:
        if r["outcome"] not in ("win", "loss"):
            continue
        pair = f"{r['strategy']}::{r['symbol']}"
        if r["outcome"] == "win":
            pair_counts[pair]["w"] += 1
        else:
            pair_counts[pair]["l"] += 1
    ranked = []
    for pair, v in pair_counts.items():
        t = v["w"] + v["l"]
        if t < min_trades:
            continue
        wr = v["w"] / t
        ranked.append(
            {
                "pair": pair,
                "wins": v["w"],
                "losses": v["l"],
                "win_rate_pct": round(100.0 * wr, 1),
            }
        )
    ranked.sort(key=lambda x: (-x["win_rate_pct"], -(x["wins"] + x["losses"])))
    return ranked[:20]


def build_report(gen: datetime, hours: int, rows: list[dict]) -> dict:
    wins = sum(1 for r in rows if r["outcome"] == "win")
    losses = sum(1 for r in rows if r["outcome"] == "loss")
    other = len(rows) - wins - losses
    decided = wins + losses
    wr = round(100.0 * wins / decided, 1) if decided else 0.0
    mw, nw = mean_score(rows, "win")
    ml, nl = mean_score(rows, "loss")
    return {
        "payload_generated_at": gen.isoformat(),
        "window_hours": hours,
        "total_trades": len(rows),
        "wins": wins,
        "losses": losses,
        "other_outcomes": other,
        "win_rate_pct": wr,
        "mean_score_winners": mw,
        "mean_score_winners_n": nw,
        "mean_score_losers": ml,
        "mean_score_losers_n": nl,
        "agreement_buckets": bucket_stats(rows, agree_bucket),
        "rsi_buckets": bucket_stats(rows, lambda r: rsi_bucket(r["rsi"])),
        "volume_ratio_buckets": bucket_stats(rows, vol_bucket),
        "top_strategy_symbol_pairs": top_pairs(rows),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Analyze closed crypto picks over a time window.")
    ap.add_argument("--hours", type=int, default=3, help="Hours before payload generated_at (default 3)")
    ap.add_argument(
        "--payload",
        type=Path,
        default=DEFAULT_PAYLOAD,
        help="Path to dashboard_payload.json",
    )
    ap.add_argument("--json", action="store_true", help="Print JSON only")
    args = ap.parse_args()

    if not args.payload.is_file():
        raise SystemExit(f"Payload not found: {args.payload}")

    gen, rows = load_cohort(args.payload, args.hours)
    report = build_report(gen, args.hours, rows)

    if args.json:
        print(json.dumps(report, indent=2))
        return

    print("Payload generated_at:", report["payload_generated_at"])
    print("Window: last", report["window_hours"], "h | Crypto closed picks:", report["total_trades"])
    print(
        "Win rate:",
        f"{report['win_rate_pct']}%",
        f"({report['wins']}W / {report['losses']}L, other={report['other_outcomes']})",
    )
    if report["mean_score_winners_n"] or report["mean_score_losers_n"]:
        print(
            "Mean score: winners",
            report["mean_score_winners"],
            f"n={report['mean_score_winners_n']}",
            "| losers",
            report["mean_score_losers"],
            f"n={report['mean_score_losers_n']}",
        )
    print("\nAgreement buckets:", json.dumps(report["agreement_buckets"], indent=2))
    print("\nRSI buckets:", json.dumps(report["rsi_buckets"], indent=2))
    print("\nVolume ratio buckets:", json.dumps(report["volume_ratio_buckets"], indent=2))
    print("\nTop pairs (min 2 trades):", json.dumps(report["top_strategy_symbol_pairs"][:10], indent=2))


if __name__ == "__main__":
    main()
