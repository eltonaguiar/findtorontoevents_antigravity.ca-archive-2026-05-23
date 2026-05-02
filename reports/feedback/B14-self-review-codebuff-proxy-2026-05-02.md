# B14 — Multi-AI Feedback (Codebuff proxy) — 2026-05-02

**Item reviewed:** B14 — Liquidity / Slippage Stress Test  
**Source doc:** `reports/REMAINING_ACTION_ITEMS_2026_04_30.md §B14`

---

## A. Confirmed assumptions

1. **`tools/data/transaction_costs.json` already exists** (merged via B16 / commit a6450684). No need to recreate it. The per-class costs (CRYPTO 30bp, EQUITY 10bp, FOREX 8bp, COMMODITY 15bp, BOND 5bp, ETF 10bp, FUTURES 15bp) are live and operator-tunable.

2. **Best closed-picks source: `audit_dashboard/data/dashboard_data.json` → `picks.recent_closed`** (3500 picks; `pnl_pct` in percent form; `asset_class` filled in; `status` WON/LOST). Fall back to `alpha_engine/data/closed_picks.json` (7445 picks; fractional pnl_pct — multiply by 100). Do NOT use `universal_resolved_picks.json` as its `asset_class` field is `None`.

3. **Wire-Up Rule:** OPT-IN SIDECAR. Wiring plan: `tools/forward_edge_audit.py` will call `run_stress_test()` as a sub-step in a follow-up PR.

4. **Test reuse:** Create separate `tests/test_slippage_stress_test.py` for stress-specific logic. Do not duplicate `test_forward_edge_audit.py` patterns.

5. **Risk LOW is accurate.** No production code path touched.

## B. Surfaced contradictions / blockers

1. **pnl_pct unit ambiguity:** `closed_picks.json` uses fractional form; `dashboard_data.json` uses percent form. Normalise to percent before applying cost_pct.

2. **`cost_pct` is ROUND-TRIP** — applied once per trade, not per leg.

3. **PR #586 was closed without merge.** Implement fresh.

## C. Recommended deltas

1. Mark B14 as `🟢 ready` in queue table.
2. Note `transaction_costs.json` exists (no need to recreate).
3. Wiring plan target: `tools/forward_edge_audit.py:run_audit()`.

## D. Net verdict

**Ready-to-ship.** No blockers. IMPLEMENT.
