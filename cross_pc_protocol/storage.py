"""Durable event log storage used by protocol gateway and inspector."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, List


class EventStore:
    """Append-only JSONL log with simple query helpers."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def append(self, event: Dict[str, Any]) -> None:
        line = json.dumps(event, separators=(",", ":"), ensure_ascii=True)
        with self._lock:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")

    def _iter_events(self) -> Iterable[Dict[str, Any]]:
        if not self.path.exists():
            return []
        rows: List[Dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for raw in handle:
                text = raw.strip()
                if not text:
                    continue
                try:
                    rows.append(json.loads(text))
                except json.JSONDecodeError:
                    continue
        return rows

    def tail(self, limit: int = 20, topic: str = "") -> List[Dict[str, Any]]:
        rows = list(self._iter_events())
        if topic:
            rows = [row for row in rows if (row.get("envelope") or {}).get("topic") == topic]
        if limit <= 0:
            return []
        return rows[-limit:]

    def by_trace_id(self, trace_id: str, limit: int = 500) -> List[Dict[str, Any]]:
        trace = trace_id.strip()
        if not trace:
            return []
        rows = [
            row
            for row in self._iter_events()
            if (row.get("envelope") or {}).get("trace_id") == trace
        ]
        return rows[-limit:]

    def by_message_id(self, message_id: str) -> List[Dict[str, Any]]:
        needle = message_id.strip()
        if not needle:
            return []
        return [
            row
            for row in self._iter_events()
            if (row.get("envelope") or {}).get("message_id") == needle
        ]
