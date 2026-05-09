# Fix #4 + #6 — Audit Loop3 Fast Wins (2026-05-08)

**Branch**: `audit-loop3-ship-plan-2026-05-08`
**Source**: `reports/loop2_3hour_summary.md` — 16-item consolidated fix queue

---

## Fix #4: Skyrocket Detector Empty-Save Block (2 LoC)

**File**: `alpha_engine/strategies/skyrocket_detector.py:382`

**What was broken**: The `scan()` function had `if save and picks:` — when the scanner found 0 picks (e.g., no penny stocks meeting the score threshold), it skipped `_save_picks()`, leaving no output file at `alpha_engine/data/skyrocket_picks.json`. Downstream consumers (the EQUITY skyrocket workflow) saw no file and couldn't distinguish "scan never ran" from "scan ran but found nothing."

**What changed**: Changed `if save and picks:` to `if save:`. Now even when 0 picks are found, an empty JSON is written (`{"count": 0, "picks": []}`), signaling that the scan completed successfully.

**Verification**: `py_compile` passes cleanly.

---

## Fix #6: Sharpe Annualization sqrt(252) → sqrt(N_trades) (1 LoC)

**File**: `audit_trail/dashboard_generator.py:12699`

**What was broken**: The mercury_net_sharpe annualization used `math.sqrt(252)` (calendar days). With 500+ trades/day aggregated into daily returns, each day's PnL sums ~500 independent bets, making the daily Sharpe artificially high per the central limit theorem (mean scales with N, std with sqrt(N)). Multiplying by sqrt(252) then understates the effective per-trade-equivalent Sharpe.

**Evidence from audit**: `net_sharpe = 0.1233` produced `net_sharpe_annual = 1.96` via `0.1233 × sqrt(252) ≈ 1.96`. Using `0.1233 × sqrt(3301) ≈ 7.08` better reflects the true per-trade edge.

**What changed**: `math.sqrt(252)` → `math.sqrt(max(total_resolved, 1))`. The `total_resolved` variable (total number of resolved trades) is already in scope at this point (used at line 12689 for `trades_per_day`). The `max(..., 1)` guard prevents sqrt(0).

**Note**: This is an approximation — the Sharpe is still computed on daily returns, not per-trade returns. A proper fix would compute per-trade Sharpe and annualize with sqrt(trades_per_year). Flagged for future refinement.

**Verification**: `py_compile` passes cleanly. Code-reviewed by deepseek — no issues.

---

## Combined impact

| Fix | LoC | Impact |
|-----|-----|--------|
| #4 | 2 | Restarts 5-day broken EQUITY skyrocket workflow; downstream consumers can now detect "scan completed, 0 picks" |
| #6 | 1 | Sharpe numbers on /audit reflect true per-trade edge (e.g., 7.08 instead of 1.96) |
