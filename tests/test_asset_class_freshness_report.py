from datetime import datetime, timezone
import json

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

