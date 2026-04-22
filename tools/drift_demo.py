#!/usr/bin/env python3
"""End-to-end demonstration of alpha_engine.drift_aware_scoring on REAL data.

Loads the closed-pick ledger, splits it into "recent" (last 7 days resolved)
vs "historical" (everything older), computes drift severity per major
source_system using a KS test, formats structured alerts, and shows a worked
example of apply_drift_conservatism on a sample pick.

This is a DEMO -- read-only, no production state mutated. The output is a
single Markdown report at docs/reports/drift_demo_<date>.md.

Usage:
  python tools/drift_demo.py
  python tools/drift_demo.py --recent-days 14 --min-n 50
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))  # so alpha_engine.* imports work

from alpha_engine.drift_aware_scoring import (  # noqa: E402
    SEVERITY_NONE,
    apply_drift_conservatism,
    detect_simple_drift,
    format_drift_alert,
    severity_at_least,
)

_PICKS_PATH = _ROOT / "audit_trail" / "data" / "universal_resolved_picks.json"
_REPORTS_DIR = _ROOT / "docs" / "reports"


def _parse_dt(s: str) -> datetime | None:
    if not s:
        return None
    try:
        s2 = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s2)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recent-days", type=int, default=7)
    parser.add_argument("--min-n", type=int, default=30)
    args = parser.parse_args()

    raw = json.loads(_PICKS_PATH.read_text(encoding="utf-8"))
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.recent_days)

    # Bucket pnl_pct per source_system, split by recent vs historical
    recent: dict[str, list[float]] = defaultdict(list)
    historical: dict[str, list[float]] = defaultdict(list)
    for p in raw:
        if not isinstance(p, dict):
            continue
        if str(p.get("status", "")).upper() != "CLOSED":
            continue
        try:
            pnl = float(p["pnl_pct"])
        except (KeyError, TypeError, ValueError):
            continue
        if abs(pnl) > 1000:
            continue
        rs = _parse_dt(p.get("resolved_at", ""))
        if rs is None:
            continue
        src = str(p.get("source_system", "unknown"))
        if rs >= cutoff:
            recent[src].append(pnl)
        else:
            historical[src].append(pnl)

    # Compute drift per source with sufficient samples
    results: list[dict] = []
    for src in sorted(set(recent) | set(historical)):
        r, h = recent.get(src, []), historical.get(src, [])
        if len(r) < args.min_n or len(h) < args.min_n:
            continue
        sev = detect_simple_drift(r, h, min_n=args.min_n)
        results.append({
            "source": src,
            "n_recent": len(r),
            "n_historical": len(h),
            "mean_recent": statistics.fmean(r),
            "mean_historical": statistics.fmean(h),
            "severity": sev,
        })
    results.sort(key=lambda x: (-(severity_at_least(x["severity"], "monitor")), -x["n_recent"]))

    # Build report
    today = datetime.now(timezone.utc).date().isoformat()
    out = _REPORTS_DIR / f"drift_demo_{today}.md"
    out.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    lines.append(f"# Drift-Aware Scoring Demo -- {today}")
    lines.append("")
    lines.append(
        f"Read-only demonstration of `alpha_engine.drift_aware_scoring` on "
        f"`universal_resolved_picks.json`. Recent window = last "
        f"{args.recent_days} days; historical = older. Min sample {args.min_n} "
        f"per side per source."
    )
    lines.append("")

    # Drift table
    lines.append("## 1. Per-source drift severity (KS test on PnL distributions)")
    lines.append("")
    lines.append("| Source | n_recent | n_hist | mean_recent | mean_historical | Severity |")
    lines.append("|--------|----------|--------|-------------|-----------------|----------|")
    drifting = []
    for r in results:
        sev_tag = r["severity"] if r["severity"] != SEVERITY_NONE else "_none_"
        lines.append(
            f"| `{r['source']}` | {r['n_recent']} | {r['n_historical']} | "
            f"{r['mean_recent']:+.3f}% | {r['mean_historical']:+.3f}% | {sev_tag} |"
        )
        if severity_at_least(r["severity"], "monitor"):
            drifting.append(r)
    lines.append("")

    # Format alerts for drifting sources
    lines.append("## 2. format_drift_alert output (structured payloads)")
    lines.append("")
    if not drifting:
        lines.append("_No source crossed the monitor threshold in this window._")
        lines.append("")
    else:
        lines.append(
            f"{len(drifting)} source(s) crossed the monitor threshold. "
            f"Below are the structured alert payloads -- caller pipes "
            f"these to log/Discord/no-op as appropriate."
        )
        lines.append("")
        for r in drifting:
            alert = format_drift_alert(
                r["severity"],
                drifted_features=["pnl_pct"],
                summary=(
                    f"source={r['source']}: mean shifted "
                    f"{r['mean_historical']:+.3f}% -> {r['mean_recent']:+.3f}% "
                    f"(n_recent={r['n_recent']}, n_hist={r['n_historical']})"
                ),
            )
            lines.append("```json")
            lines.append(json.dumps(alert, indent=2))
            lines.append("```")
            lines.append("")

    # Worked example: apply_drift_conservatism on a synthetic pick
    lines.append("## 3. apply_drift_conservatism worked example")
    lines.append("")
    lines.append(
        "Sample candidate pick (would normally come from an active scanner). "
        "Applying conservatism for each severity level shows how "
        "`confidence` and `position_size_multiplier` would shrink under "
        "drift. Original dict is never mutated -- always returns a copy."
    )
    lines.append("")
    sample_pick = {
        "symbol": "BTCUSDT",
        "strategy": "demo",
        "direction": "LONG",
        "confidence": 0.85,
        "score": 65,
    }
    lines.append("**Input:**")
    lines.append("```json")
    lines.append(json.dumps(sample_pick, indent=2))
    lines.append("```")
    lines.append("")
    lines.append("**After apply_drift_conservatism:**")
    lines.append("")
    lines.append("| Severity | confidence | position_size_multiplier | drift_warning |")
    lines.append("|----------|-----------|--------------------------|---------------|")
    for sev in ("none", "monitor", "retrain", "urgent_retrain"):
        out_pick = apply_drift_conservatism(sample_pick, sev)
        lines.append(
            f"| `{sev}` | {out_pick['confidence']:.3f} | "
            f"{out_pick['position_size_multiplier']} | "
            f"{out_pick['drift_warning']} |"
        )
    lines.append("")

    # Wiring suggestion
    lines.append("## 4. Wiring suggestion (one paragraph)")
    lines.append("")
    lines.append(
        "Run this demo nightly via cron, log the alert payloads, and let "
        "scoring callers optionally consult the most-recent severity per "
        "source: `from alpha_engine.drift_aware_scoring import "
        "apply_drift_conservatism; pick = apply_drift_conservatism(pick, "
        "current_severity_for(pick['source_system']))`. Wire to Discord "
        "when traffic resumes; until then, log-only. Do NOT auto-block "
        "picks based on drift alone -- combine with the feature stability "
        "audit's HIGH-stability evidence per project memory rule "
        "'Confidence != Edge'."
    )
    lines.append("")

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out}")
    print(f"Sources analyzed: {len(results)}; drifting (>= monitor): {len(drifting)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
