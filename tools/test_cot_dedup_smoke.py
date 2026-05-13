"""Smoke test for COT per-release emit dedup (2026-05-13).

Verifies the new ledger logic in alpha_engine/cot_positioning.py:
  - First call with fresh ledger -> emits N picks
  - Second call (same release dates) -> emits 0 picks
  - Bumping release date -> emits again

Mocks fetch_cot_data_cftc + compute_net_positioning to avoid CFTC API.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from alpha_engine import cot_positioning  # noqa: E402


def _fake_compute_net_positioning(reports):
    """Return canned non-NEUTRAL signal."""
    return {
        "signal": "BUY",
        "confidence": 80,
        "reason": "test",
        "percentile_rank": 5.0,
        "current_net": -50000,
        "lookback_weeks": 52,
        "latest_date": reports[0]["report_date_as_yyyy_mm_dd"],
    }


def _fake_fetch(release_date: str):
    def _f(code):
        return [{"report_date_as_yyyy_mm_dd": release_date,
                 "comm_positions_long_all": "1",
                 "comm_positions_short_all": "1"}]
    return _f


def run() -> int:
    with tempfile.TemporaryDirectory() as td:
        ledger = Path(td) / "cot_emitted_releases.json"
        # Use a release date >= 3 days old so lag guard passes
        public_date = (datetime.now(timezone.utc).date() - timedelta(days=10)).isoformat()
        bumped_date = (datetime.now(timezone.utc).date() - timedelta(days=5)).isoformat()

        with patch.object(cot_positioning, "EMITTED_RELEASES_PATH", str(ledger)), \
             patch.object(cot_positioning, "fetch_cot_data_cftc", _fake_fetch(public_date)), \
             patch.object(cot_positioning, "compute_net_positioning", _fake_compute_net_positioning):

            # 1st run — fresh ledger
            picks1 = cot_positioning.cot_positioning_strategy({})
            n1 = len(picks1)
            print(f"Run 1 (fresh ledger, release={public_date}): n={n1}")

            # 2nd run — same release date, should dedup to 0
            picks2 = cot_positioning.cot_positioning_strategy({})
            n2 = len(picks2)
            print(f"Run 2 (same release, ledger primed): n={n2}")

            # Bump release date
            with patch.object(cot_positioning, "fetch_cot_data_cftc",
                              _fake_fetch(bumped_date)):
                picks3 = cot_positioning.cot_positioning_strategy({})
            n3 = len(picks3)
            print(f"Run 3 (new release={bumped_date}): n={n3}")

            # Ledger contents
            data = json.loads(ledger.read_text())
            n_ledger = len(data.get("emitted", []))
            print(f"Ledger rows: {n_ledger}")

        # Assertions
        assert n1 == len(cot_positioning.COT_CONTRACTS), \
            f"Run 1 expected {len(cot_positioning.COT_CONTRACTS)} picks, got {n1}"
        assert n2 == 0, f"Run 2 (dedup) expected 0, got {n2}"
        assert n3 == len(cot_positioning.COT_CONTRACTS), \
            f"Run 3 (new release) expected {len(cot_positioning.COT_CONTRACTS)}, got {n3}"
        assert n_ledger == n1 + n3, \
            f"Ledger expected {n1 + n3} rows, got {n_ledger}"

        print("\nPASS: dedup works. First-emit -> N, dup -> 0, bumped release -> N again.")
        return 0


if __name__ == "__main__":
    sys.exit(run())
