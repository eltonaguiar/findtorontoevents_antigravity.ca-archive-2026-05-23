"""Tests for the strategy stats rollup aggregator."""
import json
from pathlib import Path

import pytest

from audit_trail.pick_outcome_ledger import LedgerRow, append_rows
from audit_trail.strategy_stats_rollup import build_rollup, write_rollup


def _row(strategy: str, asset_class: str, pnl_frac: float, closed_at: str, idx: int) -> LedgerRow:
    return LedgerRow(
        id=f"{strategy}-{idx}",
        source_system="test",
        symbol="X",
        asset_class=asset_class,
        entry_price=100.0,
        exit_price=100.0 * (1 + pnl_frac),
        direction="LONG",
        entry_time="2026-01-01T00:00:00Z",
        closed_at=closed_at,
        status="closed",
        pnl_pct=pnl_frac,
        confidence=0.7,
        exit_reason="tp" if pnl_frac > 0 else "sl",
        strategy=strategy,
        signal_type="forward",
    )


@pytest.fixture
def populated_ledger(tmp_path):
    p = tmp_path / "l.jsonl"
    rows = [
        # strategy A in crypto: 8W 2L, PF high
        *(_row("A", "crypto", 0.02, f"2026-01-{i:02d}T00:00:00Z", i) for i in range(1, 9)),
        *(_row("A", "crypto", -0.01, f"2026-01-{i:02d}T00:00:00Z", i) for i in range(9, 11)),
        # strategy B in equity: 3W 7L
        *(_row("B", "equity", 0.03, f"2026-02-{i:02d}T00:00:00Z", i) for i in range(1, 4)),
        *(_row("B", "equity", -0.02, f"2026-02-{i:02d}T00:00:00Z", i) for i in range(4, 11)),
    ]
    append_rows(p, rows)
    return p


def test_rollup_groups_by_asset_class_and_strategy(populated_ledger):
    rollup = build_rollup(populated_ledger)
    rows = rollup["rows"]
    assert len(rows) == 2
    keys = {(r["asset_class"], r["strategy"]) for r in rows}
    assert keys == {("crypto", "A"), ("equity", "B")}


def test_rollup_wr_and_pf_correct(populated_ledger):
    rollup = build_rollup(populated_ledger)
    a = next(r for r in rollup["rows"] if r["strategy"] == "A")
    assert a["fwd_trades"] == 10
    assert a["fwd_wins"] == 8
    assert a["fwd_losses"] == 2
    assert a["fwd_wr"] == pytest.approx(0.8)
    # PF = sum_wins / abs(sum_losses) = (8 * 0.02) / (2 * 0.01) = 0.16/0.02 = 8.0
    assert a["fwd_pf"] == pytest.approx(8.0)


def test_rollup_handles_losers(populated_ledger):
    rollup = build_rollup(populated_ledger)
    b = next(r for r in rollup["rows"] if r["strategy"] == "B")
    assert b["fwd_trades"] == 10
    assert b["fwd_wr"] == pytest.approx(0.3)
    # PF = 3*0.03 / (7*0.02) = 0.09/0.14 ≈ 0.643
    assert b["fwd_pf"] == pytest.approx(0.09 / 0.14, rel=1e-3)


def test_rollup_date_bounds(populated_ledger):
    rollup = build_rollup(populated_ledger)
    a = next(r for r in rollup["rows"] if r["strategy"] == "A")
    assert a["fwd_first_pick"] == "2026-01-01T00:00:00Z"
    assert a["fwd_last_pick"] == "2026-01-10T00:00:00Z"


def test_rollup_empty_ledger_returns_empty(tmp_path):
    p = tmp_path / "empty.jsonl"
    p.touch()
    rollup = build_rollup(p)
    assert rollup["rows"] == []


def test_write_rollup_creates_valid_json(tmp_path, populated_ledger):
    out = tmp_path / "rollup.json"
    write_rollup(populated_ledger, out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "generated_at" in data
    assert "rows" in data
    assert len(data["rows"]) == 2


def test_pf_zero_losses_returns_sentinel(tmp_path):
    p = tmp_path / "perfect.jsonl"
    rows = [_row("perfect", "crypto", 0.02, "2026-01-01T00:00:00Z", i) for i in range(5)]
    append_rows(p, rows)
    rollup = build_rollup(p)
    r = rollup["rows"][0]
    assert r["fwd_wr"] == 1.0
    # no losses — PF is recorded as 999.0 sentinel (finite for JSON)
    assert r["fwd_pf"] == 999.0


# Task 6 additions: fwd_window_days + tier stamping

from audit_trail.forward_only_trust_gate import TrustTier


def test_rollup_includes_fwd_window_days(populated_ledger):
    rollup = build_rollup(populated_ledger)
    a = next(r for r in rollup["rows"] if r["strategy"] == "A")
    # strategy A has 10 trades from 2026-01-01 to 2026-01-10 = 9 days window
    assert a["fwd_window_days"] == 9


def test_rollup_stamps_trust_tier(populated_ledger):
    rollup = build_rollup(populated_ledger)
    a = next(r for r in rollup["rows"] if r["strategy"] == "A")
    # strategy A: 10 trades, 80% wr, pf 8.0, 9 day window
    # Gate B-alt needs window >= 30 → fails → not PROVEN
    # A-exception needs 25+ trades → fails
    # 10 trades with 80% wr → WATCH (5+ trades, wr >= 45%)
    assert a["tier"] == TrustTier.WATCH.value

    b = next(r for r in rollup["rows"] if r["strategy"] == "B")
    # strategy B: 10 trades, 30% wr → AVOID (5+ trades, wr < 35%)
    assert b["tier"] == TrustTier.AVOID.value


def test_window_days_falls_back_to_entry_time_when_closed_at_collapsed(tmp_path):
    """Some upstream sources (claude_gainer_ml) write all picks with the
    same closed_at timestamp. window_days should fall back to entry_time
    spread instead of falsely returning 0.
    """
    p = tmp_path / "ledger.jsonl"
    same_closed = "2026-04-10T20:00:00Z"
    rows = []
    # 16 picks spread over 35 entry days but ALL with the same closed_at
    for i in range(16):
        entry_day = 1 + (i * 2)  # day 1, 3, 5, ..., 31 → 30 day spread
        rows.append(LedgerRow(
            id=f"hc-{i}",
            source_system="claude_gainer_ml",
            symbol="BTCUSDT",
            asset_class="crypto",
            entry_price=100.0,
            exit_price=102.0,
            direction="LONG",
            entry_time=f"2026-03-{entry_day:02d}T10:00:00Z",
            closed_at=same_closed,  # all same — the upstream bug
            status="closed",
            pnl_pct=0.02,
            confidence=0.85,
            exit_reason="tp",
            strategy="st_fear_greed_contrarian",
            signal_type="forward",
        ))
    append_rows(p, rows)
    rollup = build_rollup(p)
    row = next(r for r in rollup["rows"] if r["strategy"] == "st_fear_greed_contrarian")
    assert row["fwd_window_days"] >= 28  # 30-day entry spread should NOT be flattened to 0
    # And it should now PASS Gate B-alt (n=16 >= 15, wr=100% >= 0.52, pf=999>=1.3, dd<=0.15, window>=30)
    assert row["tier"] == "PROVEN"


def test_rollup_skips_placeholder_rows(tmp_path):
    """The MATICUSDT-style resolver placeholder rows must be skipped and
    counted so the rollup aggregates stay clean (see redis key
    claude:data-bug:maticusdt-ghost-picks:2026-04-11)."""
    p = tmp_path / "l.jsonl"
    good_rows = [
        _row("clean", "crypto", 0.02, f"2026-01-{i:02d}T00:00:00Z", i)
        for i in range(1, 6)
    ]
    # 3 identical MATICUSDT-style placeholders
    placeholder = LedgerRow(
        id="matic-1",
        source_system="test",
        symbol="MATICUSDT",
        asset_class="crypto",
        entry_price=0.3794,
        exit_price=0.3794,
        direction="BUY",
        entry_time="2026-01-01T00:00:00Z",
        closed_at="2026-01-01T12:00:00Z",
        status="closed",
        pnl_pct=-0.15,
        confidence=0.5,
        exit_reason="TIME_EXIT",
        strategy="unknown",
        signal_type="forward",
    )
    placeholder2 = LedgerRow(**{**placeholder.__dict__, "id": "matic-2"})  # type: ignore
    placeholder3 = LedgerRow(**{**placeholder.__dict__, "id": "matic-3"})  # type: ignore
    append_rows(p, good_rows + [placeholder, placeholder2, placeholder3])

    rollup = build_rollup(p)
    assert rollup["placeholders_skipped"] == 3
    # The placeholder rows should NOT appear in any strategy group
    for row in rollup["rows"]:
        assert row["strategy"] != "unknown" or row["asset_class"] != "crypto" or row["fwd_trades"] < 3
    # The 'clean' strategy should have exactly 5 trades (no placeholder leakage)
    clean = next(r for r in rollup["rows"] if r["strategy"] == "clean")
    assert clean["fwd_trades"] == 5
