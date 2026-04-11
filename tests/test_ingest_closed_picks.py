"""Tests for the ingestion CLI."""
import json
from pathlib import Path

import pytest

from tools.ingest_closed_picks import (
    ingest_claude_gainer_ml,
    ingest_kimi_riseoftheclaw,
    ingest_rapid_fire,
)
from audit_trail.pick_outcome_ledger import iter_rows


@pytest.fixture
def tmp_ledger(tmp_path):
    return tmp_path / "ledger.jsonl"


def _make_kimi_source(tmp_path: Path) -> Path:
    data = {
        "closed_picks": [
            {
                "id": "kimi-001",
                "symbol": "BINANCE:BTCUSDT",
                "direction": "LONG",
                "entry_price": 65000.0,
                "exit_price": 66000.0,
                "entry_time": "2026-04-01T10:00:00Z",
                "closed_at": "2026-04-01T14:00:00Z",
                "pnl_pct": 1.54,
                "confidence": 0.72,
                "exit_reason": "take_profit",
                "strategy": "fear_greed_contrarian",
            },
            {
                "id": "kimi-002",
                "symbol": "FX:EURUSD",
                "direction": "SHORT",
                "entry_price": 1.0850,
                "exit_price": 1.0820,
                "entry_time": "2026-04-02T08:00:00Z",
                "closed_at": "2026-04-02T12:00:00Z",
                "pnl_pct": 0.28,
                "confidence": 0.65,
                "exit_reason": "take_profit",
                "strategy": "session_breakout",
            },
        ]
    }
    p = tmp_path / "kimi.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_kimi_ingestion_writes_normalized_rows(tmp_path, tmp_ledger):
    src = _make_kimi_source(tmp_path)
    n = ingest_kimi_riseoftheclaw(src, tmp_ledger)
    assert n == 2
    rows = list(iter_rows(tmp_ledger))
    assert len(rows) == 2
    assert rows[0].asset_class == "crypto"
    assert rows[1].asset_class == "forex"
    assert rows[0].source_system == "kimi_riseoftheclaw"
    assert rows[0].pnl_pct == pytest.approx(0.0154)  # percent normalized to fraction


def test_kimi_ingestion_is_idempotent(tmp_path, tmp_ledger):
    src = _make_kimi_source(tmp_path)
    ingest_kimi_riseoftheclaw(src, tmp_ledger)
    second = ingest_kimi_riseoftheclaw(src, tmp_ledger)
    assert second == 0
    assert sum(1 for _ in iter_rows(tmp_ledger)) == 2


def test_rapid_fire_ingestion_infers_asset_class(tmp_path, tmp_ledger):
    data = {
        "picks": [
            {
                "id": "rf-1",
                "symbol": "BTCUSDT",
                "direction": "LONG",
                "entry_price": 65000.0,
                "exit_price": 65800.0,
                "entry_time": "2026-04-01T10:00:00Z",
                "closed_at": "2026-04-01T10:30:00Z",
                "pnl_pct": 1.23,
                "status": "closed",
                "strategy": "rapid_fire_rsi",
            }
        ]
    }
    src = tmp_path / "rf.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    n = ingest_rapid_fire(src, tmp_ledger)
    assert n == 1
    rows = list(iter_rows(tmp_ledger))
    assert rows[0].asset_class == "crypto"


def test_claude_gainer_ingestion_defaults_confidence(tmp_path, tmp_ledger):
    data = [
        {
            "id": "cg-1",
            "symbol": "NASDAQ:AAPL",
            "direction": "LONG",
            "entry_price": 200.0,
            "exit_price": 210.0,
            "entry_time": "2026-04-01",
            "closed_at": "2026-04-03",
            "pnl_pct": 5.0,
            "strategy": "momentum_7d",
        }
    ]
    src = tmp_path / "cg.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    n = ingest_claude_gainer_ml(src, tmp_ledger)
    assert n == 1
    rows = list(iter_rows(tmp_ledger))
    assert rows[0].confidence == 0.5  # default
    assert rows[0].asset_class == "equity"
