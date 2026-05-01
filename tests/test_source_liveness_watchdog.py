"""B12 (2026-05-01) — Source-liveness watchdog unit tests."""
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from tools.source_liveness_watchdog import (  # noqa: E402
    _count_rows,
    check_sources,
    emit_artifact,
    main,
)


# ── _count_rows ────────────────────────────────────────────────────────────

def test_count_rows_list():
    assert _count_rows([1, 2, 3]) == 3


def test_count_rows_picks_key():
    assert _count_rows({"picks": [1, 2]}) == 2


def test_count_rows_long_picks_key():
    assert _count_rows({"long_picks": [1, 2, 3]}) == 3


def test_count_rows_active_picks_key():
    assert _count_rows({"active_picks": [1, 2, 3, 4]}) == 4


def test_count_rows_empty_dict():
    assert _count_rows({}) == 0


def test_count_rows_none():
    assert _count_rows(None) == 0


# ── check_sources ──────────────────────────────────────────────────────────

def test_check_sources_ok(tmp_path):
    """A fresh source file with picks → OK status."""
    src = tmp_path / "src.json"
    src.write_text(json.dumps({"picks": [{"id": "1"}]}), encoding="utf-8")
    state_file = tmp_path / "state.json"

    fake_sources = [("my_source", str(src), None)]
    results = check_sources(sources=fake_sources, repo_root=tmp_path, state_file=state_file)

    assert len(results) == 1
    r = results[0]
    assert r["source"] == "my_source"
    assert r["status"] == "OK"
    assert r["row_count"] == 1
    assert r["alerts"] == []


def test_check_sources_skips_none_path(tmp_path):
    """Sources with None active_path are skipped."""
    state_file = tmp_path / "state.json"
    fake_sources = [("ghost", None, None)]
    results = check_sources(sources=fake_sources, repo_root=tmp_path, state_file=state_file)
    assert results == []


def test_check_sources_missing_file(tmp_path):
    """A registered source that doesn't exist on disk → MISSING."""
    state_file = tmp_path / "state.json"
    fake_sources = [("ghost", str(tmp_path / "nonexistent.json"), None)]
    results = check_sources(sources=fake_sources, repo_root=tmp_path, state_file=state_file)

    assert len(results) == 1
    assert results[0]["status"] == "MISSING"
    assert results[0]["alerts"]


def test_check_sources_volume_drop_alert(tmp_path):
    """A >70% row-count drop triggers VOLUME DROP alert."""
    src = tmp_path / "src.json"
    # Write 10 picks now
    src.write_text(json.dumps([{"id": str(i)} for i in range(10)]), encoding="utf-8")
    state_file = tmp_path / "state.json"
    # Pretend previous run had 100 rows
    state_file.write_text(
        json.dumps({"my_src": {"row_count": 100, "mtime_iso": "2026-01-01T00:00:00Z", "checked_at": "2026-01-01T00:00:00Z"}}),
        encoding="utf-8",
    )

    fake_sources = [("my_src", str(src), None)]
    results = check_sources(sources=fake_sources, repo_root=tmp_path, state_file=state_file)

    assert len(results) == 1
    alerts = results[0]["alerts"]
    volume_alerts = [a for a in alerts if "VOLUME DROP" in a]
    assert volume_alerts, f"Expected VOLUME DROP alert, got: {alerts}"


def test_check_sources_no_volume_drop_below_threshold(tmp_path):
    """A <70% drop does NOT trigger an alert."""
    src = tmp_path / "src.json"
    src.write_text(json.dumps([{"id": str(i)} for i in range(50)]), encoding="utf-8")
    state_file = tmp_path / "state.json"
    # Previous: 60 rows, now 50 → 16.7% drop — below threshold
    state_file.write_text(
        json.dumps({"my_src": {"row_count": 60, "mtime_iso": "2026-01-01T00:00:00Z", "checked_at": "2026-01-01T00:00:00Z"}}),
        encoding="utf-8",
    )

    fake_sources = [("my_src", str(src), None)]
    results = check_sources(sources=fake_sources, repo_root=tmp_path, state_file=state_file)

    volume_alerts = [a for a in results[0].get("alerts", []) if "VOLUME DROP" in a]
    assert not volume_alerts


def test_check_sources_state_persisted(tmp_path):
    """State file is written with current row count for next comparison."""
    src = tmp_path / "src.json"
    src.write_text(json.dumps({"picks": [{"id": "1"}, {"id": "2"}]}), encoding="utf-8")
    state_file = tmp_path / "state.json"

    fake_sources = [("my_src", str(src), None)]
    check_sources(sources=fake_sources, repo_root=tmp_path, state_file=state_file)

    assert state_file.exists()
    saved = json.loads(state_file.read_text(encoding="utf-8"))
    assert saved["my_src"]["row_count"] == 2


# ── emit_artifact ──────────────────────────────────────────────────────────

def test_emit_artifact_creates_file(tmp_path):
    results = [
        {"source": "src_a", "status": "OK", "age_hours": 1.0, "row_count": 10, "alerts": []},
        {"source": "src_b", "status": "WARN", "age_hours": 30.0, "row_count": 0, "alerts": ["STALE: 30h"]},
    ]
    from tools import source_liveness_watchdog as slw  # noqa: PLC0415
    old_report = slw.REPORT_DIR
    slw.REPORT_DIR = tmp_path
    try:
        out = emit_artifact(results)
    finally:
        slw.REPORT_DIR = old_report

    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "src_a" in content
    assert "src_b" in content
    assert "STALE" in content


# ── main ───────────────────────────────────────────────────────────────────

def test_main_exits_zero_all_ok(tmp_path, capsys):
    """When all sources are OK, main() returns 0."""
    src = tmp_path / "src.json"
    src.write_text(json.dumps({"picks": [{"id": "1"}]}), encoding="utf-8")
    state = tmp_path / "state.json"
    fake_sources = [("ok_src", str(src), None)]

    from tools import source_liveness_watchdog as slw  # noqa: PLC0415
    old_check = slw.check_sources

    def patched_check(sources=None, repo_root=None, state_file=None):
        return old_check(sources=fake_sources, repo_root=tmp_path, state_file=state)

    slw.check_sources = patched_check
    try:
        rc = slw.main([])
    finally:
        slw.check_sources = old_check

    assert rc == 0


def test_main_exits_one_fail_on_warn(tmp_path, capsys):
    """--fail-on-warn returns 1 when there are warnings."""
    from tools import source_liveness_watchdog as slw  # noqa: PLC0415
    old_check = slw.check_sources

    def patched_check(sources=None, repo_root=None, state_file=None):
        return [{"source": "bad", "status": "MISSING", "alerts": ["gone"], "path": "x"}]

    slw.check_sources = patched_check
    try:
        rc = slw.main(["--fail-on-warn"])
    finally:
        slw.check_sources = old_check

    assert rc == 1
