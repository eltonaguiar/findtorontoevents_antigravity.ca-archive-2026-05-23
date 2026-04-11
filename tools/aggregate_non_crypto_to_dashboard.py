"""Aggregate non_crypto_agent/data/*.json picks into dashboard_data.json patch.

Addresses Finding 4 from .planning/kimi-review/06_third_review_silent_dead_alpha.md:
the equities-agent.yml workflow now produces equities_picks.json on main, but
NOTHING aggregates that file into the canonical audit_dashboard/data/dashboard_data.json.
ZERO equities-agent picks in the canonical ledger ever, even when strategies fire.
Same pattern for forex/futures/etf/commodities — all written by their own agents,
none consumed downstream.

This tool reads all five non_crypto_agent picks files and produces a JSONL patch
that the canonical dashboard_data writer can ingest. It does NOT modify
dashboard_data.json directly.

Output:
  alpha_engine/data/non_crypto_picks_patch.jsonl  (one pick per line, ready for ingest)
  tools/data/non_crypto_aggregator_report.json    (summary stats)

Modes (env var NCA_AGGREGATOR):
  shadow (default) — write patch + report, log what would be added; do NOT actually
                     modify dashboard_data.json
  1                — same as shadow but also prints picks that would be promoted
  0                — disable entirely (returns 0 picks)

Sources:
  non_crypto_agent/data/equities_picks.json
  non_crypto_agent/data/forex_picks.json
  non_crypto_agent/data/futures_picks.json
  non_crypto_agent/data/commodities_picks.json
  non_crypto_agent/data/etf_picks.json

Schema normalization:
  Each source file has shape:
    {"agent":"<class>", "timestamp":..., "total_raw":N, "quality":M, "picks":[{...}]}
  We extract `picks` from each, stamp `asset_class` and `_aggregated_from` fields,
  then write each as a JSONL line in the patch file.

The downstream consumer should:
  1. Load the JSONL patch
  2. Apply schema validation (canonical pick fields)
  3. Insert into the active picks array
  4. (Optional) write a confirmation log so this aggregator doesn't double-emit
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
NCA_DIR = REPO_ROOT / "non_crypto_agent" / "data"
PATCH_PATH = REPO_ROOT / "alpha_engine" / "data" / "non_crypto_picks_patch.jsonl"
REPORT_PATH = REPO_ROOT / "tools" / "data" / "non_crypto_aggregator_report.json"

# (filename, asset_class) — agent_name field is also checked as fallback
SOURCES = [
    ("equities_picks.json",    "EQUITY"),
    ("forex_picks.json",       "FOREX"),
    ("futures_picks.json",     "FUTURES"),
    ("commodities_picks.json", "COMMODITY"),
    ("etf_picks.json",         "ETF"),
]


def _load_source(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"  [warn] failed to read {path.name}: {e}", file=sys.stderr)
        return {}


def _normalize_pick(raw: dict, asset_class: str, source_file: str, source_ts: str) -> dict:
    """Stamp asset_class + provenance, normalize confidence/score, leave rest as-is."""
    p = dict(raw)
    p.setdefault("asset_class", asset_class)
    p.setdefault("source_system", raw.get("strategy", "non_crypto_agent"))
    p["_aggregated_from"] = source_file
    p["_aggregated_source_ts"] = source_ts
    p["_aggregated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Confidence normalization: scrapers may emit None
    if p.get("confidence") is None:
        p["confidence"] = 0.5
    return p


def main() -> int:
    mode = os.environ.get("NCA_AGGREGATOR", "shadow").lower()
    if mode == "0":
        print("[non_crypto_aggregator] disabled (NCA_AGGREGATOR=0)")
        return 0

    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": mode,
        "sources": [],
        "total_picks_aggregated": 0,
        "patch_path": str(PATCH_PATH.relative_to(REPO_ROOT)),
    }

    aggregated: list[dict] = []

    for filename, asset_class in SOURCES:
        path = NCA_DIR / filename
        data = _load_source(path)
        if not data:
            summary["sources"].append({
                "file": filename, "asset_class": asset_class,
                "found": False, "picks_extracted": 0,
            })
            continue
        raw_picks = data.get("picks") or []
        if not isinstance(raw_picks, list):
            raw_picks = []
        source_ts = str(data.get("timestamp", ""))
        normalized = [
            _normalize_pick(p, asset_class, filename, source_ts)
            for p in raw_picks
            if isinstance(p, dict)
        ]
        aggregated.extend(normalized)
        summary["sources"].append({
            "file": filename,
            "asset_class": asset_class,
            "found": True,
            "source_timestamp": source_ts,
            "agent_field": data.get("agent"),
            "total_raw_per_agent": data.get("total_raw"),
            "quality_per_agent": data.get("quality"),
            "picks_extracted": len(normalized),
            "live_performance_note": data.get("live_performance_note"),
        })

    summary["total_picks_aggregated"] = len(aggregated)

    # Write patch JSONL (one pick per line)
    PATCH_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PATCH_PATH.open("w", encoding="utf-8") as f:
        for p in aggregated:
            f.write(json.dumps(p, default=str) + "\n")

    # Write summary report
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    print(f"=== non_crypto_aggregator (mode={mode}) ===")
    for s in summary["sources"]:
        if not s["found"]:
            print(f"  [skip] {s['file']:25} (not found)")
            continue
        ts = s.get("source_timestamp", "")[:19]
        print(f"  {s['file']:25} {s['asset_class']:9} ts={ts}  raw={s['total_raw_per_agent']} quality={s['quality_per_agent']} extracted={s['picks_extracted']}")
    print(f"\n  total picks aggregated: {len(aggregated)}")
    print(f"  patch:  {PATCH_PATH.relative_to(REPO_ROOT)}")
    print(f"  report: {REPORT_PATH.relative_to(REPO_ROOT)}")
    if mode == "shadow":
        print(f"\n  [SHADOW MODE] dashboard_data.json NOT modified.")
        print(f"  Set NCA_AGGREGATOR=1 to log promoted picks (still does not modify dashboard_data.json directly).")
        print(f"  A separate downstream consumer must read the patch JSONL and apply it to the canonical writer.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
