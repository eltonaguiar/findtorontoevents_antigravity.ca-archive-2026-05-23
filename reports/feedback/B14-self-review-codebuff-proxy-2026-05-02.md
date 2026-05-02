# B14 — Multi-AI Feedback (Codebuff proxy) — 2026-05-02

**Item reviewed:** B14 — Liquidity / Slippage Stress Test  
**Source doc:** `reports/REMAINING_ACTION_ITEMS_2026_04_30.md §B14`

---

## A. Confirmed assumptions

1. **`tools/data/transaction_costs.json` already exists** (merged via B16 / commit a6450684). No need to recreate it. The per-class costs (CRYPTO 30bp, EQUITY 10bp, FOREX 8bp, COMMODITY 15bp, BOND 5bp, ETF 10bp, FUTURES 15bp) are live and operator-tunable.

2. **Best closed-picks source: `audit_dashboard/data/dashboard_data.json` → `picks.recent_closed`** (3500 picks; `pnl_pct` in percent form matching `forward_edge_audit.py`; `asset_class` filled in; `status` WON/LOST). Fall back to `alpha_engine/data/closed_picks.json` (7445 picks; note fractional pnl_pct — multiply by 100 to normalise). Do NOT fall through to `universal_resolved_picks.json` as its `asset_class` field is `None`.

3. **Wire-Up Rule:** This is an OPT-IN SIDECAR — read-only offline analytics. No production caller in this PR. Wiring plan: `tools/forward_edge_audit.py` will call `run_stress_test()` as a sub-step in a follow-up PR, and `dashboard_generator.py` can consume the JSON artifact for a "Stress Readout" panel.

4. **Test reuse:** `tests/test_forward_edge_audit.py` already validates Wilson lb and `compute_strategy_stats` patterns. Do NOT duplicate; create a separate `tests/test_slippage_stress_test.py` that covers the stress-specific logic (multiplier math, survivor logic, stress-victim flagging).

5. **Risk classification LOW is accurate.** No production code path is touched. The tool runs offline and writes a report file.

## B. Surfaced contradictions / blockers

1. **pnl_pct unit ambiguity:** `closed_picks.json` uses fractional form (e.g., -0.032776 for -3.28%) while `dashboard_data.json` uses percent form (-2.2 for -2.2%). The stress test must normalise to percent form before applying the cost_pct from `transaction_costs.json` (which is already in percent form: 0.30 for CRYPTO). Recommend using dashboard_data.json as primary and documenting the unit assumption in the module docstring.

2. **`cost_pct` is ROUND-TRIP cost per trade.** Applied once per trade (not per leg). Already documented in `transaction_costs.json`. No issue, just confirm the implementation subtracts `cost_pct` once per trade, not twice.

3. **PR #586 was closed without merge.** The prior implementation is not on main. Treat this as a fresh implementation (do not cherry-pick from the closed PR branch).

## C. Recommended deltas to the action-item doc

1. Mark B14 as `🟢 ready (PR #586 closed without merge; re-implement fresh)` in the queue table.
2. Explicitly note that `transaction_costs.json` already exists (from B16) so this PR only needs the stress tool + tests.
3. Wiring plan target: `tools/forward_edge_audit.py:run_audit()` (add `stress_results` section to its output).

## D. Net verdict

**Ready-to-ship.** Prerequisites satisfied (B16's `transaction_costs.json` on main). No blockers. LOW risk. Multi-source fallback handles data availability. Stress multiplier default of 2.0 is consistent with the doc's "2× volume-spike" language. IMPLEMENT.
