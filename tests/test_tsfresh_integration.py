"""Integration tests for alpha_engine.tsfresh_integration."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("tsfresh")

from alpha_engine.tsfresh_integration import get_tsfresh_integrator


def _build_tiny_ohlcv(n_per_symbol: int = 50) -> pd.DataFrame:
    """Build a small long-format OHLCV frame for 2 symbols."""
    rng = np.random.default_rng(seed=42)
    rows = []
    for sym in ("AAA", "BBB"):
        base = 100.0 if sym == "AAA" else 50.0
        # Use integer timestamps so tsfresh sees a clean monotonic sort key.
        for t in range(n_per_symbol):
            drift = rng.normal(0, 0.5)
            close = base + drift + 0.05 * t
            openp = close - rng.normal(0, 0.1)
            high = max(openp, close) + abs(rng.normal(0, 0.2))
            low = min(openp, close) - abs(rng.normal(0, 0.2))
            vol = float(rng.integers(1_000, 10_000))
            rows.append(
                {
                    "symbol": sym,
                    "timestamp": t,
                    "open": float(openp),
                    "high": float(high),
                    "low": float(low),
                    "close": float(close),
                    "volume": vol,
                }
            )
    return pd.DataFrame(rows)


def test_tsfresh_integrator_available() -> None:
    integ = get_tsfresh_integrator()
    assert integ.available is True


def test_extract_ohlcv_features_minimal_profile() -> None:
    integ = get_tsfresh_integrator()
    assert integ.available is True

    df = _build_tiny_ohlcv(n_per_symbol=50)
    feats = integ.extract_ohlcv_features(df, profile="minimal")

    assert isinstance(feats, pd.DataFrame)
    assert not feats.empty
    assert feats.shape[1] > 0
    # One row per symbol in tsfresh wide output.
    assert feats.shape[0] == 2


def test_select_relevant_shrinks_or_preserves_columns() -> None:
    integ = get_tsfresh_integrator()
    assert integ.available is True

    df = _build_tiny_ohlcv(n_per_symbol=50)
    feats = integ.extract_ohlcv_features(df, profile="minimal")
    assert not feats.empty

    rng = np.random.default_rng(seed=42)
    target = pd.Series(
        rng.integers(0, 2, size=len(feats)),
        index=feats.index,
        name="target",
    )

    selected = integ.select_relevant(feats, target)
    assert isinstance(selected, pd.DataFrame)
    assert selected.shape[1] <= feats.shape[1]
