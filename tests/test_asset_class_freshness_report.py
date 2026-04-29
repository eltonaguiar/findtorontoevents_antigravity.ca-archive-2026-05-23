from datetime import datetime, timezone
import json

import pytest

from tools.generate_asset_class_freshness_report import build_report


def test_build_report_computes_metrics_and_staleness(tmp_path):
    payload = {
        "picks": {
            "recent_closed": [
                {
                    "asset_class": "EQUITY",
                    "pnl_pct": 0.05,
                    "closed_at": "2026-04-27T00:00:00+00:00",
                    "timestamp": "2026-04-27T00:00:00+00:00",
                },
                {
                    "asset_class": "EQUITY",
                    "pnl_pct": -0.02,
                    "closed_at": "2026-04-26T00:00:00+00:00",
                    "timestamp": "2026-04-26T00:00:00+00:00",
                },
                {
                    "asset_class": "BOND",
                    "pnl_pct": 0.01,
                    "closed_at": "2026-04-20T00:00:00+00:00",
                    "timestamp": "2026-04-20T00:00:00+00:00",
                },
            ]
        }
    }
    fp = tmp_path / "dash.json"
    fp.write_text(json.dumps(payload), encoding="utf-8")
    now = datetime(2026, 4, 28, tzinfo=timezone.utc)
    out = build_report(fp, stale_days=2.0, now=now)

    by = {r["asset_class"]: r for r in out["asset_classes"]}
    assert by["EQUITY"]["n"] == 2
    assert by["EQUITY"]["win_rate_pct"] == 50.0
    assert by["EQUITY"]["profit_factor"] == 2.5
    assert "BOND" in out["stale_asset_classes"]
    assert "EQUITY" not in out["stale_asset_classes"]


# ---------------------------------------------------------------------------
# Regression tests: empty / invalid input payloads (Goal #1, Wave 2).
#
# `build_report(input_path, stale_days, now)` is the only public consumer of
# the on-disk JSON. It does:
#   1. payload = json.loads(input_path.read_text(...))
#   2. picks   = ((payload.get("picks") or {}).get("recent_closed") or [])
#   3. defensive filter: drop non-list / non-dict shapes inside picks
#
# So an empty `{}` and a dict with the `picks` key missing must both produce
# a well-formed empty report. A malformed JSON file MUST raise (the loader
# itself rejects it). A non-mapping top-level (number / string) currently
# raises `AttributeError` because step 2 calls `.get` on `payload`. We pin
# that to today's behaviour so a future change becomes an explicit decision.
# ---------------------------------------------------------------------------


_NOW = datetime(2026, 4, 28, tzinfo=timezone.utc)


def _write(tmp_path, name, text):
    fp = tmp_path / name
    fp.write_text(text, encoding="utf-8")
    return fp


def test_freshness_report_handles_empty_payload(tmp_path, monkeypatch):
    """Empty `{}` payload -> well-formed empty report, no exceptions."""
    fp = _write(tmp_path, "empty_object.json", json.dumps({}))

    out = build_report(fp, stale_days=2.0, now=_NOW)

    assert isinstance(out, dict)
    assert out["asset_classes"] == []
    assert out["stale_asset_classes"] == []
    assert out["stale_days_threshold"] == 2.0
    assert out["input_path"] == str(fp)
    # generated_at is the `now` we passed in -> deterministic.
    assert out["generated_at"] == _NOW.isoformat()


def test_freshness_report_handles_missing_required_keys(tmp_path, monkeypatch):
    """Dict without `picks` / `recent_closed` -> empty rows, no exceptions."""
    # Two structurally-valid-but-key-missing shapes:
    #   a) top-level dict missing `picks` entirely
    #   b) `picks` present but missing `recent_closed`
    for label, payload in (
        ("no_picks_key", {"foo": "bar", "asset_classes": ["EQUITY"]}),
        ("picks_but_no_recent_closed", {"picks": {"active": [{"x": 1}]}}),
    ):
        fp = _write(tmp_path, f"{label}.json", json.dumps(payload))
        out = build_report(fp, stale_days=2.0, now=_NOW)

        assert out["asset_classes"] == [], f"{label}: expected no rows"
        assert out["stale_asset_classes"] == [], f"{label}: expected no stale"


def test_freshness_report_handles_invalid_json_payload(tmp_path, monkeypatch):
    """Malformed JSON -> json.JSONDecodeError (documented failure mode).

    `build_report` calls `json.loads(...)` directly with no try/except, so a
    truncated / non-JSON file raises. We pin the exception type so a future
    softer-handling change becomes a deliberate, reviewed code update.
    """
    fp = _write(tmp_path, "broken.json", "{this is : not, valid json")

    with pytest.raises(json.JSONDecodeError):
        build_report(fp, stale_days=2.0, now=_NOW)


def test_freshness_report_handles_unexpected_top_level_type(tmp_path, monkeypatch):
    """Top-level scalar / list -> raises AttributeError (today's behaviour).

    `build_report` does `payload.get("picks")` after `json.loads(...)`. If the
    JSON top-level is a number, string, or list, `.get` is missing and an
    `AttributeError` is raised. We pin the current behaviour rather than
    masking it -- if/when the script gains a defensive check, this test
    should be updated alongside the code change.
    """
    for label, raw in (
        ("number", "123"),
        ("string", json.dumps("hello")),
        ("list", json.dumps([{"asset_class": "EQUITY", "pnl_pct": 0.1}])),
    ):
        fp = _write(tmp_path, f"{label}.json", raw)
        with pytest.raises(AttributeError):
            build_report(fp, stale_days=2.0, now=_NOW)

