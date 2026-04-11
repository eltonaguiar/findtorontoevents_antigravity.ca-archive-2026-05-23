"""CLI + importable functions to ingest closed picks from easy sources into
the pick_outcome_ledger.

Easy sources (this file):
    - KIMI_RISEOFTHECLAW / kimi_riseoftheclaw
    - claude_gainer_ml short-term tracker
    - rapid_fire_data now_picks

Medium and hard sources get their own modules in follow-up plans.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from audit_trail.asset_class_inference import infer_asset_class
from audit_trail.pick_outcome_ledger import LedgerRow, append_rows


def _normalize_direction(raw: str | None) -> str:
    if not raw:
        return "LONG"
    r = str(raw).upper()
    if r in ("BUY", "LONG"):
        return "LONG"
    if r in ("SELL", "SHORT"):
        return "SHORT"
    return "LONG"


def _normalize_pnl(raw) -> float:
    """Upstream sources sometimes store pnl as a percent (1.54 for 1.54%) and
    sometimes as a fraction (0.0154). We canonicalize to a fraction.

    Heuristic: if |raw| >= 1 assume percent and divide by 100.
    """
    if raw is None:
        return 0.0
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return 0.0
    if abs(v) >= 1.0:
        return v / 100.0
    return v


def _row_from_upstream(
    *,
    source_system: str,
    pick: dict,
    default_strategy: str = "unknown",
) -> LedgerRow | None:
    try:
        symbol = str(pick.get("symbol", ""))
        if not symbol:
            return None
        return LedgerRow(
            id=str(pick.get("id") or f"{source_system}-{symbol}-{pick.get('entry_time','')}"),
            source_system=source_system,
            symbol=symbol,
            asset_class=infer_asset_class(symbol, pick.get("asset_class")),
            entry_price=float(pick.get("entry_price") or 0.0),
            exit_price=float(pick.get("exit_price") or 0.0),
            direction=_normalize_direction(pick.get("direction") or pick.get("side")),
            entry_time=str(pick.get("entry_time") or pick.get("created_at") or ""),
            closed_at=str(pick.get("closed_at") or pick.get("exit_time") or ""),
            status=str(pick.get("status") or "closed"),
            pnl_pct=_normalize_pnl(pick.get("pnl_pct") or pick.get("pnl")),
            confidence=float(pick.get("confidence") or 0.5),
            exit_reason=str(pick.get("exit_reason") or pick.get("reason") or "unknown"),
            strategy=str(pick.get("strategy") or default_strategy),
            signal_type="forward",
            take_profit=pick.get("take_profit"),
            stop_loss=pick.get("stop_loss"),
            hold_days=pick.get("hold_days"),
            reason=pick.get("reason"),
        )
    except (TypeError, ValueError):
        return None


def ingest_kimi_riseoftheclaw(src: Path, ledger_path: Path) -> int:
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    picks = data.get("closed_picks", []) if isinstance(data, dict) else data
    rows = [
        r for r in (
            _row_from_upstream(source_system="kimi_riseoftheclaw", pick=p)
            for p in picks
        ) if r is not None
    ]
    return append_rows(ledger_path, rows)


def ingest_rapid_fire(src: Path, ledger_path: Path) -> int:
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    picks = data.get("picks", []) if isinstance(data, dict) else data
    rows = [
        r for r in (
            _row_from_upstream(source_system="rapid_fire", pick=p,
                               default_strategy="rapid_fire")
            for p in picks
        ) if r is not None
    ]
    return append_rows(ledger_path, rows)


def ingest_claude_gainer_ml(src: Path, ledger_path: Path) -> int:
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    picks = data if isinstance(data, list) else data.get("picks", [])
    rows = [
        r for r in (
            _row_from_upstream(source_system="claude_gainer_ml", pick=p,
                               default_strategy="claude_gainer")
            for p in picks
        ) if r is not None
    ]
    return append_rows(ledger_path, rows)


def ingest_copy_trader_intel(src: Path, ledger_path: Path) -> int:
    """Ingest copy_trader_intel closed picks files.

    Handles clone_closed_picks.json, highscore_closed_picks.json,
    closed_trades.json. After peer's 2026-04-11 accounting fix
    (commit 02418a757b), these files have status in {WON, LOST, FLAT,
    CLOSED, EXPIRED} instead of always 'CLOSED'.
    """
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    if isinstance(data, list):
        picks = data
    else:
        picks = (data.get("picks") or data.get("closed_picks")
                 or data.get("trades") or [])
    rows = [
        r for r in (
            _row_from_upstream(source_system="copy_trader_intel", pick=p,
                               default_strategy="copy_trader")
            for p in picks
        ) if r is not None
    ]
    return append_rows(ledger_path, rows)


_SOURCES = {
    "kimi": ingest_kimi_riseoftheclaw,
    "rapid_fire": ingest_rapid_fire,
    "claude_gainer": ingest_claude_gainer_ml,
    "copy_trader_intel": ingest_copy_trader_intel,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest closed picks into the ledger.")
    parser.add_argument("--source", required=True, choices=sorted(_SOURCES.keys()))
    parser.add_argument("--input", required=True, type=Path, help="Source JSON file")
    parser.add_argument(
        "--ledger",
        type=Path,
        default=Path("audit_trail/data/pick_outcome_ledger.jsonl"),
    )
    args = parser.parse_args()
    n = _SOURCES[args.source](args.input, args.ledger)
    print(f"Wrote {n} new rows to {args.ledger}")


if __name__ == "__main__":
    main()
