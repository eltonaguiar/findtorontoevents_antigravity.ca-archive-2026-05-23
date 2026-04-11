"""Tests for pick_outcome_ledger writer + reader."""
import json
import tempfile
from pathlib import Path

import pytest

from audit_trail.pick_outcome_ledger import (
    LedgerRow,
    append_rows,
    iter_rows,
    row_key,
)


@pytest.fixture
def tmp_ledger(tmp_path):
    p = tmp_path / "ledger.jsonl"
    return p


def test_append_and_read_roundtrip(tmp_ledger):
    row = LedgerRow(
        id="abc-1",
        source_system="kimi",
        symbol="BINANCE:BTCUSDT",
        asset_class="crypto",
        entry_price=65000.0,
        exit_price=66500.0,
        direction="LONG",
        entry_time="2026-04-01T10:00:00Z",
        closed_at="2026-04-01T14:30:00Z",
        status="closed",
        pnl_pct=0.0231,
        confidence=0.72,
        exit_reason="take_profit",
        strategy="fear_greed_contrarian",
        signal_type="forward",
    )
    append_rows(tmp_ledger, [row])
    rows = list(iter_rows(tmp_ledger))
    assert len(rows) == 1
    assert rows[0].id == "abc-1"
    assert rows[0].pnl_pct == pytest.approx(0.0231)


def test_idempotent_append_skips_duplicate(tmp_ledger):
    row = LedgerRow(id="abc-1", source_system="kimi", symbol="X", asset_class="crypto",
                    entry_price=1.0, exit_price=1.1, direction="LONG",
                    entry_time="t0", closed_at="t1", status="closed",
                    pnl_pct=0.1, confidence=0.5, exit_reason="tp",
                    strategy="s", signal_type="forward")
    append_rows(tmp_ledger, [row])
    append_rows(tmp_ledger, [row])  # same key
    assert sum(1 for _ in iter_rows(tmp_ledger)) == 1


def test_append_multiple_sources_no_collision(tmp_ledger):
    r1 = LedgerRow(id="1", source_system="kimi", symbol="X", asset_class="crypto",
                   entry_price=1.0, exit_price=1.1, direction="LONG",
                   entry_time="t0", closed_at="t1", status="closed",
                   pnl_pct=0.1, confidence=0.5, exit_reason="tp",
                   strategy="s", signal_type="forward")
    r2 = LedgerRow(id="1", source_system="alpha_engine", symbol="Y", asset_class="crypto",
                   entry_price=2.0, exit_price=2.2, direction="LONG",
                   entry_time="t0", closed_at="t1", status="closed",
                   pnl_pct=0.1, confidence=0.5, exit_reason="tp",
                   strategy="s", signal_type="forward")
    append_rows(tmp_ledger, [r1, r2])
    assert sum(1 for _ in iter_rows(tmp_ledger)) == 2


def test_row_key_combines_source_and_id():
    row = LedgerRow(id="abc", source_system="kimi", symbol="X", asset_class="crypto",
                    entry_price=1.0, exit_price=1.1, direction="LONG",
                    entry_time="t0", closed_at="t1", status="closed",
                    pnl_pct=0.1, confidence=0.5, exit_reason="tp",
                    strategy="s", signal_type="forward")
    assert row_key(row) == "kimi::abc"


def test_iter_rows_on_missing_file_returns_empty(tmp_path):
    missing = tmp_path / "nope.jsonl"
    assert list(iter_rows(missing)) == []


def test_invalid_json_line_is_skipped(tmp_ledger):
    # Write a valid row, then a corrupt line, then another valid row
    tmp_ledger.write_text(
        '{"id":"1","source_system":"k","symbol":"X","asset_class":"crypto",'
        '"entry_price":1.0,"exit_price":1.1,"direction":"LONG","entry_time":"t0",'
        '"closed_at":"t1","status":"closed","pnl_pct":0.1,"confidence":0.5,'
        '"exit_reason":"tp","strategy":"s","signal_type":"forward"}\n'
        'this is not json\n'
        '{"id":"2","source_system":"k","symbol":"Y","asset_class":"crypto",'
        '"entry_price":1.0,"exit_price":1.1,"direction":"LONG","entry_time":"t0",'
        '"closed_at":"t1","status":"closed","pnl_pct":0.1,"confidence":0.5,'
        '"exit_reason":"tp","strategy":"s","signal_type":"forward"}\n',
        encoding="utf-8",
    )
    rows = list(iter_rows(tmp_ledger))
    assert len(rows) == 2
    assert rows[0].id == "1"
    assert rows[1].id == "2"
