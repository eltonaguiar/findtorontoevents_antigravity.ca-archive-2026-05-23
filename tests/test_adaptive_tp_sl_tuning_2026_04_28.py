from __future__ import annotations

import json
from pathlib import Path


ADAPTIVE_PATH = Path("alpha_engine/data/adaptive_tp_sl.json")


def _load_per_strategy() -> dict:
    data = json.loads(ADAPTIVE_PATH.read_text(encoding="utf-8"))
    return data.get("per_strategy", {})


def test_sl_tightening_targets_written_from_tpsl_research():
    """Regression lock for 2026-04-28 TP/SL sensitivity rollout.

    Research source:
    updates/long_term_value_project_2026-04-27/research/17_tpsl_sensitivity.md
    """
    per_strategy = _load_per_strategy()
    expected_sl = {
        "ml_enhanced_RENDERUSDT_4h_D_ensemble_stack": 0.0333,
        "ml_enhanced_DYDXUSDT_15m_D_ensemble_stack": 0.0071,
        "ml_enhanced_STRKUSDT_15m_D_ensemble_stack": 0.0017,
        "ml_enhanced_FETUSDT_15m_B_lightgbm": 0.0078,
        "volume_spike_breakout": 0.0125,
        "ml_enhanced_TRXUSDT_1d_B_lightgbm": 0.0349,
        "macd_rsi_confluence": 0.0100,
        "quan_engine_scalp": 0.0027,
        "ml_enhanced_APEUSDT_1d_D_ensemble_stack": 0.0796,
    }
    for strat, expected in expected_sl.items():
        assert strat in per_strategy, f"missing strategy in adaptive_tp_sl: {strat}"
        got = float(per_strategy[strat]["optimal_sl_pct"])
        assert abs(got - expected) < 1e-9, (
            f"{strat} expected optimal_sl_pct={expected}, got {got}"
        )


def test_tp_variant_strategies_not_force_overwritten_to_sl_half():
    """Two strategies in the top-13 table had TP-led recommendations, not SL 0.5x."""
    per_strategy = _load_per_strategy()

    # FET 1d: recommendation was TP widening, not mandatory SL halving.
    fet_1d_sl = float(per_strategy["ml_enhanced_FETUSDT_1d_B_lightgbm"]["optimal_sl_pct"])
    assert fet_1d_sl > 0.05

    # INJ 1d: recommendation was TP narrowing for faster realization.
    inj_1d_sl = float(per_strategy["ml_enhanced_INJUSDT_1d_B_lightgbm"]["optimal_sl_pct"])
    assert inj_1d_sl >= 0.03
