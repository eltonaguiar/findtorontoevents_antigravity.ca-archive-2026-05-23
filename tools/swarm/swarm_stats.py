#!/usr/bin/env python3
"""Read swarm_runs/_calls.jsonl and print per-engine call stats.

Surfaces zombie/erroring engines: low_signal_rate >= 50% or ok_rate < 50%.

Usage:
    python tools/swarm/swarm_stats.py
    python tools/swarm/swarm_stats.py --since 2026-05-03
    python tools/swarm/swarm_stats.py --json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOG_PATH = REPO / "swarm_runs" / "_calls.jsonl"


def _load(since: str | None) -> list[dict]:
    if not LOG_PATH.exists():
        return []
    out: list[dict] = []
    with LOG_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if since and rec.get("ts_utc", "") < since:
                continue
            out.append(rec)
    return out


def aggregate(records: list[dict]) -> dict:
    by_engine: dict[str, dict] = defaultdict(lambda: {
        "calls": 0, "ok": 0, "low_signal": 0, "errors": 0,
        "total_latency_s": 0.0, "total_in_bytes": 0, "total_out_bytes": 0,
        "errors_seen": [], "models": set(),
    })
    for r in records:
        e = r.get("engine") or "?"
        b = by_engine[e]
        b["calls"] += 1
        if r.get("ok"):
            b["ok"] += 1
        if r.get("low_signal"):
            b["low_signal"] += 1
        if r.get("returncode", 0) != 0:
            b["errors"] += 1
            err = r.get("error") or ""
            if err and len(b["errors_seen"]) < 3:
                b["errors_seen"].append(err[:200])
        b["total_latency_s"] += r.get("latency_s", 0.0)
        b["total_in_bytes"] += r.get("prompt_bytes", 0)
        b["total_out_bytes"] += r.get("output_bytes", 0)
        m = r.get("model")
        if m:
            b["models"].add(m)

    summary = []
    for eng, b in sorted(by_engine.items()):
        n = b["calls"] or 1
        ok_rate = b["ok"] / n
        low_rate = b["low_signal"] / n
        flags = []
        if b["calls"] == 0:
            flags.append("UNUSED")
        if ok_rate < 0.5 and b["calls"] >= 2:
            flags.append("LOW_OK_RATE")
        if low_rate >= 0.5 and b["calls"] >= 2:
            flags.append("ZOMBIE_OUTPUT")
        if b["errors"] >= 1 and b["errors"] / n >= 0.5:
            flags.append("ERRORING")
        summary.append({
            "engine": eng, "calls": b["calls"], "ok": b["ok"],
            "ok_rate_pct": round(100 * ok_rate, 1),
            "low_signal": b["low_signal"], "errors": b["errors"],
            "avg_latency_s": round(b["total_latency_s"] / n, 2),
            "avg_in_bytes": int(b["total_in_bytes"] / n),
            "avg_out_bytes": int(b["total_out_bytes"] / n),
            "models": sorted(b["models"]), "flags": flags,
            "errors_seen": b["errors_seen"],
        })
    return {"engines": summary, "total_calls": sum(s["calls"] for s in summary)}


def render_table(summary: dict) -> str:
    rows = summary["engines"]
    if not rows:
        return "(no calls logged yet)"
    headers = ["engine", "calls", "ok", "ok%", "low", "err", "avg_s", "in_b", "out_b", "flags"]
    table = [headers]
    for r in rows:
        table.append([
            r["engine"], r["calls"], r["ok"], r["ok_rate_pct"],
            r["low_signal"], r["errors"], r["avg_latency_s"],
            r["avg_in_bytes"], r["avg_out_bytes"],
            ",".join(r["flags"]) or "-",
        ])
    widths = [max(len(str(row[i])) for row in table) for i in range(len(headers))]
    lines = [" | ".join(str(c).ljust(widths[i]) for i, c in enumerate(table[0]))]
    lines.append("-+-".join("-" * w for w in widths))
    for row in table[1:]:
        lines.append(" | ".join(str(c).ljust(widths[i]) for i, c in enumerate(row)))
    for r in rows:
        for err in r["errors_seen"]:
            lines.append(f"  [{r['engine']}] err: {err}")
    lines.append(f"\nTotal calls: {summary['total_calls']}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    records = _load(args.since)
    summary = aggregate(records)
    if args.json:
        print(json.dumps(summary, indent=2, default=list))
    else:
        print(render_table(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
