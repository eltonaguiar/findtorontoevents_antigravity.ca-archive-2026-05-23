"""confidence_ic_monitor helper on score–PnL analysis report."""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
_MOD_PATH = _REPO / "tools" / "analyze_audit_scores_vs_pnl.py"
_spec = importlib.util.spec_from_file_location("analyze_audit_scores_vs_pnl", _MOD_PATH)
assert _spec and _spec.loader
_mod = importlib.util.module_from_spec(_spec)
sys.modules["analyze_audit_scores_vs_pnl"] = _mod
_spec.loader.exec_module(_mod)
_confidence_ic_monitor = _mod._confidence_ic_monitor


def _slice_stub(n: int, spearman: float | None) -> dict:
    cor: dict = {}
    if spearman is not None and not math.isnan(spearman):
        cor["confidence"] = {"spearman_pnl": spearman, "pearson_pnl": spearman * 0.9}
    return {
        "name": "recent_closed_all",
        "n": n,
        "correlations_vs_pnl_pct": cor,
        "confidence_bands_pnl": {
            "lt_0_5": {"n": 12, "mean_pnl_pct": 0.01},
            "gt_0_75": {"n": 11, "mean_pnl_pct": 0.02},
        },
    }


def test_confidence_ic_monitor_weak_ic_ok() -> None:
    slices = {"recent_closed_all": _slice_stub(100, 0.08)}
    m = _confidence_ic_monitor(slices)
    assert m["status"] == "OK_WEAK_IC"
    assert m["abs_spearman_ic"] == 0.08


def test_confidence_ic_monitor_elevated() -> None:
    slices = {"recent_closed_all": _slice_stub(80, 0.22)}
    m = _confidence_ic_monitor(slices)
    assert m["status"] == "REVIEW_ELEVATED_IC"


def test_confidence_ic_monitor_strong_alert() -> None:
    slices = {"recent_closed_all": _slice_stub(50, -0.35)}
    m = _confidence_ic_monitor(slices)
    assert m["status"] == "ALERT_STRONG_IC"


def test_confidence_ic_monitor_band_inversion_flag() -> None:
    main = _slice_stub(60, 0.05)
    main["confidence_bands_pnl"] = {
        "lt_0_5": {"n": 12, "mean_pnl_pct": 0.05},
        "gt_0_75": {"n": 12, "mean_pnl_pct": -0.02},
    }
    m = _confidence_ic_monitor({"recent_closed_all": main})
    assert m["confidence_band_inversion"] is True
