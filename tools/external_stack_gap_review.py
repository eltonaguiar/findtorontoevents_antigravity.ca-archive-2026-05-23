#!/usr/bin/env python3
"""External stack gap review for Antigravity.

Evaluates practical integration coverage for:
OpenBB, Freqtrade, Hummingbot, FinGPT, NautilusTrader, QuantConnect LEAN,
Jesse, vectorbt, FinRL, AlphaCartel.

Output:
- tools/data/external_stack_gap_review.json
"""
from __future__ import annotations

import importlib.util
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "tools" / "data" / "external_stack_gap_review.json"


@dataclass(frozen=True)
class StackItem:
    name: str
    python_pkg: str | None
    evidence_paths: List[str]
    integrated_paths: List[str]
    next_step: str


STACKS: List[StackItem] = [
    StackItem(
        name="OpenBB",
        python_pkg="openbb",
        evidence_paths=[
            "tools/migrate_to_openbb.py",
        ],
        integrated_paths=[
            "data_providers/openbb_provider.py",
        ],
        next_step="Wire OpenBB fundamentals/news snapshots into feature_store or ML feature builders.",
    ),
    StackItem(
        name="Freqtrade",
        python_pkg=None,
        evidence_paths=[
            "alpha_engine/incubator_strategies.py",
        ],
        integrated_paths=[
            "tools/platform_signal_exports.py",
            "tools/data/platform_exports/freqtrade_pairlist.json",
        ],
        next_step="Add optional Freqtrade webhook sink for live paper validation.",
    ),
    StackItem(
        name="Hummingbot",
        python_pkg=None,
        evidence_paths=[
            "alpha_engine/nextgen_strategies.py",
            "battleground/incubator/strategies/oi_divergence_liquidation_v1.py",
        ],
        integrated_paths=[
            "tools/platform_signal_exports.py",
            "tools/data/platform_exports/hummingbot_candidates.json",
        ],
        next_step="Map controller configs or Hummingbot API orchestration on top of hummingbot_candidates.json.",
    ),
    StackItem(
        name="FinGPT",
        python_pkg=None,
        evidence_paths=[
            "CRYPTO_ML_WORLDCLASS_RESEARCH/FINAL_SYNTHESIS_REPORT.md",
        ],
        integrated_paths=[],
        next_step="Add sentiment feature ingestion contract (headline -> score -> model feature).",
    ),
    StackItem(
        name="NautilusTrader",
        python_pkg="nautilus_trader",
        evidence_paths=[
            "CRYPTO_ML_WORLDCLASS_RESEARCH/researchers_001_030/researcher_022_findings.md",
        ],
        integrated_paths=[],
        next_step="Add one paper strategy adapter for BTCUSDT as a migration pilot.",
    ),
    StackItem(
        name="QuantConnect LEAN",
        python_pkg=None,
        evidence_paths=[
            "alpha_engine/community_strategies.py",
            "alpha_engine/triple_rsi_orb.py",
        ],
        integrated_paths=[
            "tools/platform_signal_exports.py",
            "tools/data/platform_exports/lean_insights_seed.csv",
        ],
        next_step="Build LEAN custom data reader for lean_insights_seed.csv and verify insight parity.",
    ),
    StackItem(
        name="Jesse",
        python_pkg="jesse",
        evidence_paths=[
            "CRYPTO_ML_WORLDCLASS_RESEARCH/researchers_001_030/researcher_022_findings.md",
        ],
        integrated_paths=[
            "tools/platform_signal_exports.py",
            "tools/data/platform_exports/jesse_routes.json",
        ],
        next_step="Add a Jesse strategy class bridge reading exported symbols plus local signal file.",
    ),
    StackItem(
        name="vectorbt",
        python_pkg="vectorbt",
        evidence_paths=[
            "alpha_engine/vectorized_backtest.py",
        ],
        integrated_paths=[
            "tools/vectorbt_signal_bridge.py",
        ],
        next_step="Pipe model outputs into vectorbt bridge for parameter sweeps in CI.",
    ),
    StackItem(
        name="FinRL",
        python_pkg="finrl",
        evidence_paths=[
            "alpha_engine/data/ml_integration_report.md",
            "CRYPTO_ML_WORLDCLASS_RESEARCH/researchers_001_030/researcher_022_findings.md",
        ],
        integrated_paths=[],
        next_step="Use FinRL only for offline allocation experiments; keep signal classification in current stack.",
    ),
    StackItem(
        name="AlphaCartel",
        python_pkg=None,
        evidence_paths=[],
        integrated_paths=[],
        next_step="Define AlphaCartel interface contract first (feeds, scoring, execution hooks), then add adapter.",
    ),
]


def _exists(rel_path: str) -> bool:
    return (REPO / rel_path).exists()


def _pkg_installed(pkg: str | None) -> bool | None:
    if pkg is None:
        return None
    return importlib.util.find_spec(pkg) is not None


def main() -> int:
    rows: List[Dict[str, object]] = []

    for item in STACKS:
        evidence_found = [p for p in item.evidence_paths if _exists(p)]
        integrated_found = [p for p in item.integrated_paths if _exists(p)]

        if integrated_found:
            status = "integrated"
        elif evidence_found:
            status = "referenced_only"
        else:
            status = "missing"

        rows.append(
            {
                "stack": item.name,
                "status": status,
                "python_pkg_installed": _pkg_installed(item.python_pkg),
                "evidence_found": evidence_found,
                "integrated_found": integrated_found,
                "next_step": item.next_step,
            }
        )

    report = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo_root": str(REPO).replace("\\", "/"),
        "summary": {
            "integrated": sum(1 for r in rows if r["status"] == "integrated"),
            "referenced_only": sum(1 for r in rows if r["status"] == "referenced_only"),
            "missing": sum(1 for r in rows if r["status"] == "missing"),
        },
        "stacks": rows,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
