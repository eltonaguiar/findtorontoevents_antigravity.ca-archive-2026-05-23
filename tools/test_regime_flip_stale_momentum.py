"""Regression test for regime_flip_detector stale-momentum bug (2026-05-13).

Scope: prior bug at alpha_engine/regime_flip_detector.py:458 — when
fetch_btc_momentum() returned {} on API failure, the conditional
`if momentum:` block skipped the momentum-field writes, leaving the
existing dict's stale RSI/ATR/drawdown values alongside a fresh
regime_last_checked timestamp. Downstream consumers saw an
asymmetrically stale report.

Fix: stamp momentum_fresh=True/False and momentum_last_updated explicitly
on every run so consumers can detect stale momentum even when timestamps
look current.

Scenarios covered:
  1. Fresh momentum dict -> momentum_fresh=True + fields updated.
  2. Empty momentum dict (API failure) -> momentum_fresh=False, fields
     NOT silently retained.
  3. Empty momentum after fresh run -> previous fields stay but flag flips
     to False; momentum_last_updated preserved.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from alpha_engine import regime_flip_detector as rfd  # noqa: E402


def _fake_btc_change(*args, **kwargs):
    return 0.0  # CHOPPY


def run() -> int:
    fresh_momentum = {
        "rsi_4h": 55.0,
        "sma_slope": 0.2,
        "drawdown_from_high": -0.5,
        "price": 95000.0,
        "high_6bar": 96000.0,
        "adx": 22.0,
        "atr_pct": 1.8,
    }

    with tempfile.TemporaryDirectory() as td:
        report_path = Path(td) / "regime_report.json"
        flip_alert_path = Path(td) / "regime_flip_alert.json"

        with patch.object(rfd, "REGIME_REPORT_PATH", report_path), \
             patch.object(rfd, "FLIP_ALERT_PATH", flip_alert_path), \
             patch.object(rfd, "DATA_DIR", Path(td)), \
             patch.object(rfd, "fetch_btc_24h_change", _fake_btc_change):

            # Scenario 1: fresh momentum
            with patch.object(rfd, "fetch_btc_momentum", return_value=fresh_momentum):
                rfd.check_flip()
            data1 = json.loads(report_path.read_text())
            assert data1.get("momentum_fresh") is True, f"got {data1.get('momentum_fresh')}"
            assert data1.get("rsi_4h") == 55.0
            assert data1.get("momentum_last_updated"), "missing momentum_last_updated"
            t1 = data1["momentum_last_updated"]
            print(f"PASS fresh-run: momentum_fresh=True, rsi={data1['rsi_4h']}, mlu={t1}")

            # Scenario 2: API failure (empty momentum) — should flag stale
            with patch.object(rfd, "fetch_btc_momentum", return_value={}):
                rfd.check_flip()
            data2 = json.loads(report_path.read_text())
            assert data2.get("momentum_fresh") is False, f"got {data2.get('momentum_fresh')}"
            # rsi field should be preserved (we don't reset) but flag flipped
            assert data2.get("rsi_4h") == 55.0, "rsi was unexpectedly reset"
            # momentum_last_updated should still be the previous fresh value
            assert data2.get("momentum_last_updated") == t1, \
                f"momentum_last_updated should preserve previous fresh value, got {data2.get('momentum_last_updated')}"
            print(f"PASS api-fail-run: momentum_fresh=False, mlu preserved={data2['momentum_last_updated']}")

            # Scenario 3: API failure on first run (no prior state)
            report_path.unlink()
            with patch.object(rfd, "fetch_btc_momentum", return_value={}):
                rfd.check_flip()
            data3 = json.loads(report_path.read_text())
            assert data3.get("momentum_fresh") is False
            assert data3.get("momentum_last_updated") is None, \
                f"first-run-failure should leave momentum_last_updated=None, got {data3.get('momentum_last_updated')}"
            print(f"PASS first-run-failure: momentum_fresh=False, mlu=None")

    print("\nALL SCENARIOS PASS.")
    return 0


if __name__ == "__main__":
    sys.exit(run())
