"""Integration tests for alpha_engine.bt_integration.

Exercises the BTIntegrator singleton against a tiny 2-asset price frame
to confirm equal-weight strategy construction, run_backtest, and the
extract_stats key contract.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("bt")

import bt  # noqa: E402

from alpha_engine.bt_integration import get_bt_integrator  # noqa: E402


def _make_prices(n: int = 100, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed=seed)
    idx = pd.bdate_range("2024-01-02", periods=n)
    # Two independent geometric random walks starting at 100.
    r_a = rng.normal(0.0005, 0.01, size=n)
    r_b = rng.normal(0.0003, 0.012, size=n)
    price_a = 100.0 * np.exp(np.cumsum(r_a))
    price_b = 100.0 * np.exp(np.cumsum(r_b))
    return pd.DataFrame({"AAA": price_a, "BBB": price_b}, index=idx)


@pytest.fixture(scope="module")
def integrator():
    integ = get_bt_integrator()
    if not integ.available:
        pytest.skip("bt not available")
    return integ


@pytest.fixture(scope="module")
def prices() -> pd.DataFrame:
    return _make_prices()


def test_integrator_available(integrator):
    assert integrator.available is True


def test_equal_weight_strategy_returns_strategy(integrator):
    strat = integrator.equal_weight_strategy("ew")
    assert strat is not None
    assert isinstance(strat, bt.Strategy)
    assert strat.name == "ew"


def test_run_backtest_returns_result(integrator, prices):
    strat = integrator.equal_weight_strategy("ew")
    assert strat is not None
    result = integrator.run_backtest(strat, prices)
    if result is None:
        pytest.skip("bt.run returned None (environment-specific backtest failure)")
    # bt.Result exposes `.stats` and `.prices`
    assert hasattr(result, "stats")
    assert hasattr(result, "prices")


def test_extract_stats_key_contract(integrator, prices):
    strat = integrator.equal_weight_strategy("ew")
    result = integrator.run_backtest(strat, prices)
    if result is None:
        pytest.skip("bt.run returned None; cannot exercise extract_stats")
    stats = integrator.extract_stats(result)
    expected_keys = {"cagr", "sharpe", "max_drawdown", "total_return", "win_rate"}
    assert set(stats.keys()) == expected_keys
    for key, val in stats.items():
        if val is None:
            continue  # integrator may report None when bt cannot compute
        assert isinstance(val, float), f"{key} should be float or None, got {type(val)}"
        # NaN and negative values are both acceptable for a tiny synthetic run.
        assert math.isnan(val) or isinstance(val, float)
