"""Benchmark Numba JIT acceleration for alpha_engine/vectorized_backtest.py.

Generates 10,000 synthetic bars and runs the vectorized Keltner backtest with
and without the JIT kernels so the actual speedup can be measured.

The "without JIT" pass is achieved by monkey-patching the module's
`HAS_NUMBA` flag and swapping the JIT kernels back out for their pure-Python
equivalents (the decorator's identity fallback is byte-for-byte what you get
on a machine without numba installed).

Usage:
    python tools/_benchmark_numba_vectorized.py
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# Allow import of alpha_engine.vectorized_backtest from repo root
_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "alpha_engine"))

import numpy as np  # noqa: E402

import vectorized_backtest as vb  # noqa: E402 -- module under test
from vectorized_backtest import (  # noqa: E402
    DEFAULT_GENOME,
    batch_backtest,
    generate_synthetic_candles,
    random_genome,
    vectorized_keltner_backtest,
)


def _run_once(candles, genomes):
    total = 0
    for g in genomes:
        pnl, _, _ = vectorized_keltner_backtest(candles, g)
        total += len(pnl)
    return total


def main():
    # Defaults match the task spec (10k bars representative input). Allow
    # env overrides so we can sanity-check on larger workloads locally.
    n_bars = int(os.environ.get("NJB_BARS", "10000"))
    n_genomes = int(os.environ.get("NJB_GENOMES", "100"))

    print("=" * 70)
    print(f"NUMBA-JIT BENCHMARK -- {n_bars} bars x {n_genomes} genomes")
    print("=" * 70)
    print(f"HAS_NUMBA at import time: {vb.HAS_NUMBA}")

    closes, highs, lows, volumes = generate_synthetic_candles(n_bars)
    candles = (closes, highs, lows, volumes)

    rng = np.random.RandomState(42)
    genomes = [random_genome(rng) for _ in range(n_genomes)]

    # --- JIT path (uses @njit kernels if numba installed) ---
    # Warm the JIT compilation once so timing reflects steady-state.
    pnl_warm, _, _ = vectorized_keltner_backtest(candles, DEFAULT_GENOME)
    jit_warm_trades = len(pnl_warm)

    t0 = time.perf_counter()
    trades_jit = _run_once(candles, genomes)
    jit_time = time.perf_counter() - t0

    # --- Pure-numpy path (simulates numba not installed) ---
    if not vb.HAS_NUMBA:
        print("\nnumba is NOT installed -- only pure-numpy path available.")
        fallback_time = jit_time
        trades_fb = trades_jit
        speedup = 1.0
    else:
        # Monkey-patch: restore the pure-Python versions of the hot loops.
        # This is exactly what a machine without numba sees at import time.
        original_has = vb.HAS_NUMBA
        original_sim = vb._simulate_trades_jit
        original_cd = vb._apply_cooldown_jit
        original_ema = vb._ema_jit

        vb.HAS_NUMBA = False
        # Strip numba dispatch by replacing the .py_func (which is the raw
        # Python function the njit decorator wraps).
        vb._simulate_trades_jit = original_sim.py_func
        vb._apply_cooldown_jit = original_cd.py_func
        vb._ema_jit = original_ema.py_func

        try:
            t0 = time.perf_counter()
            trades_fb = _run_once(candles, genomes)
            fallback_time = time.perf_counter() - t0
        finally:
            vb.HAS_NUMBA = original_has
            vb._simulate_trades_jit = original_sim
            vb._apply_cooldown_jit = original_cd
            vb._ema_jit = original_ema

        speedup = fallback_time / jit_time if jit_time > 0 else float("inf")

    print(f"\nJIT warmup: {jit_warm_trades} trades on DEFAULT_GENOME")
    print(f"JIT path        : {jit_time:.3f}s ({n_genomes} genomes, {trades_jit} trades total)")
    print(f"Pure-numpy path : {fallback_time:.3f}s ({n_genomes} genomes, {trades_fb} trades total)")
    print(f"Speedup         : {speedup:.2f}x")
    print(f"Per-backtest JIT: {jit_time / n_genomes * 1000:.3f} ms")
    print(f"Per-backtest FB : {fallback_time / n_genomes * 1000:.3f} ms")

    # --- Numerical parity check ---
    # Both paths must yield identical trade counts & total PnL on a fixed genome.
    if vb.HAS_NUMBA:
        pnl_jit, idx_jit, _ = vectorized_keltner_backtest(candles, DEFAULT_GENOME)

        original_has = vb.HAS_NUMBA
        original_sim = vb._simulate_trades_jit
        original_cd = vb._apply_cooldown_jit
        original_ema = vb._ema_jit
        vb.HAS_NUMBA = False
        vb._simulate_trades_jit = original_sim.py_func
        vb._apply_cooldown_jit = original_cd.py_func
        vb._ema_jit = original_ema.py_func
        try:
            pnl_fb, idx_fb, _ = vectorized_keltner_backtest(candles, DEFAULT_GENOME)
        finally:
            vb.HAS_NUMBA = original_has
            vb._simulate_trades_jit = original_sim
            vb._apply_cooldown_jit = original_cd
            vb._ema_jit = original_ema

        max_pnl_diff = float(np.max(np.abs(pnl_jit - pnl_fb))) if len(pnl_jit) == len(pnl_fb) else float("inf")
        idx_match = len(idx_jit) == len(idx_fb) and bool(np.all(idx_jit == idx_fb))
        print(f"\nParity check    : n_trades_jit={len(pnl_jit)} n_trades_fb={len(pnl_fb)} "
              f"max|pnl_diff|={max_pnl_diff:.2e} index_match={idx_match}")
        parity_ok = len(pnl_jit) == len(pnl_fb) and idx_match and max_pnl_diff < 1e-6
        print(f"Parity          : {'PASS' if parity_ok else 'FAIL'}")
        return 0 if parity_ok else 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
