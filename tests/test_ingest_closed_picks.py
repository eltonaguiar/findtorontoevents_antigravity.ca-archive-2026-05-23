"""Tests for the ingestion CLI."""
import json
from pathlib import Path

import pytest

from tools.ingest_closed_picks import (
    ingest_claude_gainer_ml,
    ingest_dashboard_data,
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


def _make_dashboard_data_source(tmp_path: Path) -> Path:
    data = {
        "picks": {
            "recent_closed": [
                {
                    "id": "aggregated_picks_LINKUSDT_LONG_st_fear_greed_contrarian_20260409T134759Z",
                    "symbol": "LINKUSDT",
                    "direction": "LONG",
                    "entry_price": 8.74,
                    "exit_price": 8.94,
                    "timestamp": "2026-04-09T13:47:59Z",
                    "closed_at": "2026-04-09T16:27:02Z",
                    "pnl_pct": 2.31,  # percent form
                    "status": "WON",
                    "exit_reason": "TP_HIT",
                    "strategy": "st_fear_greed_contrarian",
                    "source_system": "aggregated_picks",
                    "asset_class": "CRYPTO",
                    "confidence": 0.0,
                    "rr_ratio": 2.0,
                },
                {
                    # No id field — must synthesize
                    "symbol": "ETHUSDT",
                    "direction": "SHORT",
                    "entry_price": 3000.0,
                    "exit_price": 2940.0,
                    "timestamp": "2026-04-10T08:00:00Z",
                    "closed_at": "2026-04-10T12:00:00Z",
                    "pnl_pct": 0.02,  # fraction form, must NOT be re-divided
                    "status": "WON",
                    "exit_reason": "TP_HIT",
                    "strategy": "st_obv_support_divergence",
                    "source_system": "super_signals",
                    "confidence": 0.6,
                },
            ]
        }
    }
    p = tmp_path / "dashboard_data.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_dashboard_data_ingestion_normalizes_units_via_hygiene(tmp_path, tmp_ledger):
    src = _make_dashboard_data_source(tmp_path)
    n = ingest_dashboard_data(src, tmp_ledger)
    assert n == 2
    rows = list(iter_rows(tmp_ledger))
    by_strat = {r.strategy: r for r in rows}
    fg = by_strat["st_fear_greed_contrarian"]
    # 2.31 (percent) → 0.0231 (fraction) via closed_picks_hygiene.normalize_pnl_units
    assert fg.pnl_pct == pytest.approx(0.0231)
    assert fg.source_system == "aggregated_picks"
    assert fg.asset_class == "crypto"
    assert fg.status == "WON"  # NOT lowercased — rollup _CLOSED_STATES expects uppercase
    obv = by_strat["st_obv_support_divergence"]
    assert obv.pnl_pct == pytest.approx(0.02)  # fraction stays fraction
    assert obv.direction == "SHORT"


def test_dashboard_data_ingestion_synthesizes_id_when_missing(tmp_path, tmp_ledger):
    src = _make_dashboard_data_source(tmp_path)
    ingest_dashboard_data(src, tmp_ledger)
    rows = list(iter_rows(tmp_ledger))
    obv = next(r for r in rows if r.strategy == "st_obv_support_divergence")
    assert obv.id.startswith("dd-super_signals-ETHUSDT-SHORT-")


def test_dashboard_data_ingestion_is_idempotent(tmp_path, tmp_ledger):
    src = _make_dashboard_data_source(tmp_path)
    ingest_dashboard_data(src, tmp_ledger)
    second = ingest_dashboard_data(src, tmp_ledger)
    assert second == 0


def test_kimi_percent_detector_divides_sub_one_band_values(tmp_path, tmp_ledger):
    """Regression for the per-row `|v|>=1 → /100` heuristic on the
    _row_from_upstream path (kimi/rapid_fire/claude_gainer/copy_trader_intel).

    The batch is clearly percent-form (median magnitude > 0.3), so the new
    `_detect_pnl_unit` classifier must flip ALL rows — including the sub-1
    band ones — to fraction form.
    """
    data = {
        "closed_picks": [
            {"id": f"k{i}", "symbol": f"BINANCE:SYM{i}USDT",
             "direction": "LONG", "entry_price": 100.0, "exit_price": 101.0,
             "entry_time": f"2026-04-01T{i:02d}:00:00Z",
             "closed_at": f"2026-04-01T{i:02d}:30:00Z",
             "pnl_pct": v, "strategy": "kimi_strat"}
            for i, v in enumerate([
                2.1, 1.4, 3.2, 1.8, 2.5, 4.1, 1.2, 2.7,
                0.5,   # sub-1 band → must become 0.005
                0.25,  # sub-1 band → must become 0.0025
            ])
        ]
    }
    src = tmp_path / "kimi_mixed.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    n = ingest_kimi_riseoftheclaw(src, tmp_ledger)
    assert n == 10
    rows = list(iter_rows(tmp_ledger))
    by_id = {r.id: r for r in rows}
    assert by_id["k8"].pnl_pct == pytest.approx(0.005)
    assert by_id["k9"].pnl_pct == pytest.approx(0.0025)
    assert by_id["k0"].pnl_pct == pytest.approx(0.021)


def test_dashboard_data_percent_form_divides_sub_one_band_values(tmp_path, tmp_ledger):
    """Regression: the old per-row `|v|>=1 → /100` heuristic left values in
    the [0,1] band untouched even when they were percent-form. For example a
    0.5% gain written as 0.5 would stay at 0.5 (interpreted as 50%) instead
    of becoming 0.005. The new per-source-system detector must divide ALL
    rows in a percent-form batch, regardless of magnitude.

    We force the detector into "percent" by giving the batch a clear
    percent-form majority (medians well above 0.3), then assert that even
    the sub-1 band rows are scaled /100.
    """
    source = "consistent_percent_src"
    picks = [
        {
            "symbol": f"ASSET{i}USDT",
            "direction": "LONG",
            "entry_price": 100.0,
            "exit_price": 101.0,
            "timestamp": f"2026-04-09T10:{i:02d}:00Z",
            "closed_at": f"2026-04-09T11:{i:02d}:00Z",
            "pnl_pct": v,
            "status": "WON",
            "exit_reason": "TP_HIT",
            "strategy": "percent_strat",
            "source_system": source,
        }
        for i, v in enumerate([
            # 8 clearly-percent values to lock the detector's median > 0.3
            3.2, 1.8, 2.5, 4.1, 1.2, 2.7, 3.8, 1.5,
            # 3 sub-1 band values that must ALSO be divided by 100
            0.5,   # true 0.5% → 0.005
            0.25,  # true 0.25% → 0.0025
            0.9,   # true 0.9%  → 0.009
        ])
    ]
    data = {"picks": {"recent_closed": picks}}
    src = tmp_path / "dd_percent.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    n = ingest_dashboard_data(src, tmp_ledger)
    assert n == len(picks)
    rows = list(iter_rows(tmp_ledger))
    by_sym = {r.symbol: r for r in rows}
    # Sub-1 band rows must be divided, not left as-is.
    assert by_sym["ASSET8USDT"].pnl_pct == pytest.approx(0.005)
    assert by_sym["ASSET9USDT"].pnl_pct == pytest.approx(0.0025)
    assert by_sym["ASSET10USDT"].pnl_pct == pytest.approx(0.009)
    # Above-1 rows still divided.
    assert by_sym["ASSET0USDT"].pnl_pct == pytest.approx(0.032)


def test_dashboard_data_ingestion_dedupes_fingerprint_collisions(tmp_path, tmp_ledger):
    # Two rows with identical fingerprint must collapse to one via
    # closed_picks_hygiene.dedupe_picks_by_fingerprint
    pick = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "entry_price": 60000.0,
        "exit_price": 61000.0,
        "timestamp": "2026-04-09T10:00:00Z",
        "closed_at": "2026-04-09T11:00:00Z",
        "pnl_pct": 1.67,
        "status": "WON",
        "exit_reason": "TP_HIT",
        "strategy": "test_strat",
        "source_system": "test_src",
    }
    data = {"picks": {"recent_closed": [pick, dict(pick), dict(pick)]}}
    src = tmp_path / "dd_dupes.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    n = ingest_dashboard_data(src, tmp_ledger)
    assert n == 1  # 3 fingerprint-identical rows collapse to 1
