"""PR-H: assert quan_engine CRYPTO volume share <= 5% after enforce_cap.

Kimi finding (2026-05-11): quan_engine 18% volume @ PF 0.70 drags CRYPTO
aggregate metrics. Cap tightened from 12% -> 5% (2026-05-15 per_source_volume_cap.py).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpha_engine.per_source_volume_cap import (
    PER_SOURCE_VOLUME_CAP,
    enforce_cap,
)


def _mk(src: str, ac: str, score: float, sym: str = "BTCUSDT") -> dict:
    return {
        "symbol": sym,
        "source_system": src,
        "asset_class": ac,
        "smart_score": score,
        "ml_composite": score,
    }


def test_cap_constant_present():
    assert PER_SOURCE_VOLUME_CAP["quan_engine"]["CRYPTO"] == 0.05


def test_luxalgo_filters_cap_present():
    # Added 2026-05-15: luxalgo_filters CRYPTO volume capped at 10%.
    assert PER_SOURCE_VOLUME_CAP["luxalgo_filters"]["CRYPTO"] == 0.10


def test_luxalgo_filters_crypto_share_capped():
    # 40 luxalgo_filters CRYPTO + 60 other = 100; luxalgo share 40% -> trim to <=10%.
    picks = [_mk("luxalgo_filters", "CRYPTO", float(i)) for i in range(40)]
    picks += [_mk("other_strat", "CRYPTO", 100.0 + i) for i in range(60)]
    out = enforce_cap(picks)
    crypto = [p for p in out if p["asset_class"] == "CRYPTO"]
    lux = [p for p in crypto if p["source_system"] == "luxalgo_filters"]
    assert len(lux) / len(crypto) <= 0.10 + 1e-9


def test_quan_engine_crypto_share_capped_at_5pct():
    # 30 quan_engine CRYPTO + 70 other CRYPTO = 100 total, quan share = 30%.
    picks = []
    for i in range(30):
        picks.append(_mk("quan_engine", "CRYPTO", float(i)))
    for i in range(70):
        picks.append(_mk("other_strat", "CRYPTO", 50.0 + i))
    out = enforce_cap(picks)
    crypto = [p for p in out if p["asset_class"] == "CRYPTO"]
    quan = [p for p in crypto if p["source_system"] == "quan_engine"]
    share = len(quan) / len(crypto)
    assert share <= 0.05 + 1e-9, f"quan_engine CRYPTO share {share:.4f} > 5%"


def test_lowest_score_trimmed_first():
    picks = []
    for i in range(20):
        picks.append(_mk("quan_engine", "CRYPTO", float(i)))
    for i in range(80):
        picks.append(_mk("other_strat", "CRYPTO", 100.0 + i))
    out = enforce_cap(picks)
    quan_kept = [p for p in out if p["source_system"] == "quan_engine"]
    # The kept quan picks must be the highest-scored ones.
    kept_scores = sorted(p["smart_score"] for p in quan_kept)
    assert kept_scores == sorted(kept_scores, reverse=False)
    # Lowest kept score must exceed the trimmed picks' top score.
    if quan_kept:
        assert min(p["smart_score"] for p in quan_kept) >= 20 - len(quan_kept)


def test_non_crypto_quan_engine_untouched():
    picks = [_mk("quan_engine", "EQUITY", float(i)) for i in range(10)]
    picks += [_mk("other", "EQUITY", float(i)) for i in range(5)]
    out = enforce_cap(picks)
    assert len(out) == len(picks)


def test_empty_input():
    assert enforce_cap([]) == []


def test_below_cap_no_op():
    # quan_engine = 5 of 100 CRYPTO = 5% == cap boundary — no trim.
    picks = [_mk("quan_engine", "CRYPTO", float(i)) for i in range(5)]
    picks += [_mk("other", "CRYPTO", 100.0 + i) for i in range(95)]
    out = enforce_cap(picks)
    assert len(out) == 100
