"""Append-only JSONL ledger of closed picks.

Schema is deliberately conservative: 15 required core fields every row must
have, 11 optional extended fields. Idempotency is enforced by (source_system,
id) — the append_rows helper skips rows whose key already exists.

No updates, no deletes. If a pick outcome needs correction, append a new row
with id suffixed '-v2' and the fixer script filters to the highest version.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator


@dataclass(frozen=True)
class LedgerRow:
    # Core 15 - required
    id: str
    source_system: str
    symbol: str
    asset_class: str
    entry_price: float
    exit_price: float
    direction: str  # "LONG" | "SHORT"
    entry_time: str  # ISO8601 or raw upstream string
    closed_at: str
    status: str  # "closed" | "open" | "expired"
    pnl_pct: float
    confidence: float
    exit_reason: str
    strategy: str
    signal_type: str  # "forward" | "backtest"

    # Extended 11 - optional
    take_profit: float | None = None
    stop_loss: float | None = None
    position_size: float | None = None
    ml_score: float | None = None
    hold_days: float | None = None
    reason: str | None = None
    created_at: str | None = None
    current_price: float | None = None
    funding_rate: float | None = None
    cost_pct: float | None = None
    risk_reward: float | None = None

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None or k in CORE_FIELDS}


CORE_FIELDS = frozenset([
    "id", "source_system", "symbol", "asset_class", "entry_price",
    "exit_price", "direction", "entry_time", "closed_at", "status",
    "pnl_pct", "confidence", "exit_reason", "strategy", "signal_type",
])


def row_key(row: LedgerRow) -> str:
    return f"{row.source_system}::{row.id}"


def iter_rows(path: Path) -> Iterator[LedgerRow]:
    """Yield LedgerRow for every valid JSONL line in the file.

    Corrupt / malformed lines are skipped silently so a single bad write
    does not poison the whole rollup.
    """
    p = Path(path)
    if not p.exists():
        return
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            try:
                yield _row_from_dict(data)
            except (TypeError, KeyError):
                continue


def _row_from_dict(data: dict) -> LedgerRow:
    # Provide defaults for extended fields so older rows load cleanly
    extended = {
        "take_profit": None, "stop_loss": None, "position_size": None,
        "ml_score": None, "hold_days": None, "reason": None,
        "created_at": None, "current_price": None, "funding_rate": None,
        "cost_pct": None, "risk_reward": None,
    }
    merged = {**extended, **data}
    return LedgerRow(**{k: merged[k] for k in LedgerRow.__dataclass_fields__.keys()})


def append_rows(path: Path, rows: Iterable[LedgerRow]) -> int:
    """Append rows that are not already present by (source_system, id) key.

    Returns the number of rows actually written.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    existing: set[str] = {row_key(r) for r in iter_rows(p)}
    written = 0
    with p.open("a", encoding="utf-8") as f:
        for row in rows:
            key = row_key(row)
            if key in existing:
                continue
            f.write(json.dumps(row.to_dict(), ensure_ascii=False) + "\n")
            existing.add(key)
            written += 1
    return written
