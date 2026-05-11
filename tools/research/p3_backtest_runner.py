"""P3 backtest runner — translates StrategySpec → BacktestResult.

For v1: stubs the backtest with synthetic-but-stable numbers derived
deterministically from the spec_id hash so the harness is end-to-end
runnable today without yfinance/parquet dependencies. Real
`alpha_engine.backtest.engine.BacktestEngine` integration ships in
PR 2 of the orchestrator rollout.

The stub is CLEARLY MARKED in the BacktestResult.notes field so the
HTML page and downstream readers don't mistake it for real edge.
"""

from __future__ import annotations

import hashlib

from .schemas import BacktestResult, StrategySpec


def _stub_metrics(spec_id: str) -> dict:
    """Deterministic pseudo-metrics from spec_id.

    Uses MD5 of the spec_id to derive stable PF/WR/MDD/Sharpe values
    in plausible ranges (PF 0.8-2.2, WR 35-65%, MDD 8-35%, Sharpe -0.3-1.5).
    """
    h = hashlib.md5(spec_id.encode()).digest()
    pf = 0.8 + (h[0] / 255) * 1.4  # 0.8-2.2
    wr = 35.0 + (h[1] / 255) * 30.0  # 35-65
    mdd = 8.0 + (h[2] / 255) * 27.0  # 8-35
    sharpe = -0.3 + (h[3] / 255) * 1.8  # -0.3-1.5
    n = 40 + (h[4] % 120)  # 40-160
    return {
        "pf": round(pf, 2),
        "wr": round(wr, 1),
        "mdd": round(mdd, 1),
        "sharpe": round(sharpe, 2),
        "n_trades": n,
    }


def run_candidate(spec: StrategySpec, walk_forward: bool = True) -> BacktestResult:
    """v1 STUB — synthetic but deterministic. Replace with BacktestEngine in PR 2."""
    m = _stub_metrics(spec.spec_id)
    folds: list[dict] = []
    if walk_forward:
        # 5-fold synthetic split
        for i in range(5):
            fold_h = hashlib.md5(f"{spec.spec_id}_fold{i}".encode()).digest()
            folds.append(
                {
                    "fold": i + 1,
                    "pf": round(m["pf"] * (0.7 + (fold_h[0] / 255) * 0.6), 2),
                    "wr": round(m["wr"] * (0.85 + (fold_h[1] / 255) * 0.3), 1),
                    "n_trades": int(m["n_trades"] / 5),
                }
            )
    return BacktestResult(
        spec_id=spec.spec_id,
        pf=m["pf"],
        wr=m["wr"],
        mdd=m["mdd"],
        sharpe=m["sharpe"],
        n_trades=m["n_trades"],
        walk_forward_folds=folds,
        data_window_start="2020-01-01",
        data_window_end="2026-05-01",
        cost_assumption="5bp round-trip per leg (placeholder)",
        notes=(
            "v1 STUB metrics — deterministic synthetic from spec_id hash. "
            "Replace with alpha_engine.backtest.engine.BacktestEngine in "
            "orchestrator PR 2. Do not interpret as live edge."
        ),
    )


def run_all(specs: list[StrategySpec]) -> list[BacktestResult]:
    return [run_candidate(s) for s in specs]
