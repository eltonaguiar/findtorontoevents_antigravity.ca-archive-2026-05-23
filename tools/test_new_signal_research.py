#!/usr/bin/env python3
"""Unit tests for tools/new_signal_research.py — leakage controls + harness wiring.

Network-free: tests the pure logic (rolling z, purged-CV, harness verdict,
record construction). Run: python tools/test_new_signal_research.py
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import new_signal_research as nsr  # noqa: E402

_fails = []


def check(cond, msg):
    if cond:
        print(f"  PASS  {msg}")
    else:
        print(f"  FAIL  {msg}")
        _fails.append(msg)


def test_rolling_z_strictly_past():
    series = [1.0] * 30 + [5.0]
    # idx 30 uses [0:30] = all 1.0 -> sd 0 -> None
    check(nsr._rolling_z(series, 30, 30) is None, "rolling_z returns None when past sd=0")
    series2 = list(range(40))
    z = nsr._rolling_z(series2, 35, 30)
    check(z is not None and z > 0, "rolling_z positive for rising series")
    # short index -> None
    check(nsr._rolling_z(series2, 5, 30) is None, "rolling_z None when idx < roll")


def test_make_record_status():
    r_win = nsr._make_record("2026-01-01", "2026-01-04", z=2.0, fwd_ret=0.05, direction=1)
    check(r_win["status"] == "WON", "LONG + positive fwd_ret -> WON")
    r_loss = nsr._make_record("2026-01-01", "2026-01-04", z=2.0, fwd_ret=0.05, direction=-1)
    check(r_loss["status"] == "LOST", "SHORT + positive fwd_ret -> LOST")
    check(r_win[nsr.ZED_HARNESS_FIELD] == 2.0, "signal_z stores conviction magnitude")


def test_purge_embargo_blocks():
    recs = []
    d0 = date(2026, 1, 1)
    for i in range(100):
        d = (d0 + timedelta(days=i)).isoformat()
        recs.append(nsr._make_record(d, d, z=1.5, fwd_ret=0.01 if i % 2 else -0.01,
                                     direction=1))
    cv = nsr._purge_embargo(recs)
    check(cv["oos_n"] == 100, "purged-CV counts all events")
    check(len(cv["blocks"]) >= 5, "purged-CV tiles into multiple 14-day blocks")
    check(cv["embargo_days"] == nsr.EMBARGO_DAYS, "embargo days reported")


def test_harness_verdict_noise_rejected():
    """A signal_z unrelated to outcome must NOT be admissible."""
    recs = []
    d0 = date(2026, 1, 1)
    for i in range(600):
        d = (d0 + timedelta(days=i // 6)).isoformat()  # ~6 picks/day -> dense windows
        # z alternates independently of win/loss -> pure noise
        z = 1.0 + (i % 5) * 0.1
        won = (i % 3 == 0)
        rec = {"status": "WON" if won else "LOST", "resolved_at": d,
               "entry_date": d, "timestamp": d, nsr.ZED_HARNESS_FIELD: z}
        recs.append(rec)
    v = nsr._harness_verdict(recs)
    check(not v["admissible"], "harness REJECTS a noise signal_z (no winner/loser sep)")


def test_evaluate_insufficient_data():
    res = {"hypothesis": "H-X", "asset_class": "TEST", "records": [{}] * 10}
    out = nsr._evaluate_signal(res)
    check(not out["harness"]["admissible"], "insufficient-data result is not admissible")
    check("INSUFFICIENT" in out["harness"]["reason"], "insufficient-data reason flagged")


if __name__ == "__main__":
    for name in sorted(n for n in dir() if n.startswith("test_")):
        print(f"# {name}")
        globals()[name]()
    if _fails:
        print(f"\n{len(_fails)} FAILURE(S)")
        raise SystemExit(1)
    print("\nALL TESTS PASSED")
