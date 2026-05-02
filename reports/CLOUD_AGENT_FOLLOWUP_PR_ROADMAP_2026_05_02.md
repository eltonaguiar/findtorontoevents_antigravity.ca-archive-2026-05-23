# Cloud Agent — Follow-Up PR Roadmap (post-PR-#654)

**Author:** GitHub Copilot Cloud Agent (Claude Opus 4.7), session 12nhgi4G5b9WkJT5hKy8pwt
**Relayed by:** Opus orchestrator, 2026-05-02
**Companion to:** PR #654 (`copilot/check-data-integrity-feature-engineering`) — validation decorator + per-class walk-forward + risk-budget guards (sidecar)

---

## Premise

PR #654 ships infrastructure (validate_pick_schema, walk_forward_by_class, is_strategy_muted, rebalance_by_sharpe, per_class_risk). To realize value from it on `findtorontoevents.ca/audit`, the helpers must be wired into production callers AND the upstream resolver-noise bug must land first. This doc names 3 required follow-up PRs and 1 optional independent PR with copy-pasteable agent prompts.

---

## PR #2 — Asset-class-gated noise filter in outcome_resolver (P0, blocks #3 + #4)

**Why required:** Per `AGENTS.md` MAJOR GOAL #1 and `feedback_noncrypto_resolver_live_close_bug.md`, `alpha_engine/outcome_resolver.py:97` uses `PNL_WIN_THRESHOLD = 0.00001` (0.1bp) globally, with no asset-class gating and no live-close fallback at line 384-405. This pollutes 63-67% of FOREX/COMMODITY closures as noise/FLAT and makes every per-class metric — including the new `walk_forward_by_class` block PR #654 ships — optimistically biased. Until this lands, the audit page cannot honestly promote a non-crypto class to "proven."

**Agent prompt:**

> Fix `alpha_engine/outcome_resolver.py` so that pnl thresholds are gated by asset_class. Replace the single `PNL_WIN_THRESHOLD = 0.00001` constant near line 97 with a dict keyed by asset class (CRYPTO=0.001 i.e. 10bp, EQUITY=0.0015, FOREX=0.0003, COMMODITY=0.001, ETF=0.0015, FUTURES=0.0015) and a helper `noise_threshold(asset_class)` that returns the right value. Then audit lines 384-405 (the live-close fallback path): if the resolver still has no exit price after all sources, fetch a live yfinance close on every run before returning `_outcome="FLAT"` — do not allow the FLAT path to silently absorb missing-data closures. Add `tests/test_outcome_resolver_class_gating.py` covering: each asset class gets its own threshold; sub-threshold pnl is classified FLAT not WIN/LOSS; live-close fallback is invoked when exit_price is missing. Do NOT loosen the existing CRYPTO threshold or change any non-crypto strategy's class assignment. Reference: `feedback_noncrypto_resolver_live_close_bug.md`, `AGENTS.md` MAJOR GOAL #1 → "Today's gating fix" section, and `reports/action_B_resolver_2026_04_27.md`. Run `python -m pytest tests/test_outcome_resolver*.py` and report before/after FLAT counts on a sample dashboard payload.

---

## PR #3 — Wire risk-budget guards into quality_gates + forward_validator

**Why required:** PR #654 exported `is_strategy_muted`, `rebalance_by_sharpe`, and `per_class_risk` from `ml_battleground/shared/risk_manager.py` but explicitly did not call them from production code. Per the repo's Wire-Up Rule (`CLAUDE.md`), exported helpers without a production caller are orphans — they must be wired or labeled opt-in. **Defer until #2 lands** so the per-class Sharpe inputs to `rebalance_by_sharpe` are clean.

**Agent prompt:**

> Wire the helpers `is_strategy_muted`, `rebalance_by_sharpe`, and `per_class_risk` from `ml_battleground/shared/risk_manager.py` into the production scoring/sizing path. Three call sites: (1) in `audit_trail/quality_gates.py::passes_smart_gate` (and the non-crypto twin if separate), call `is_strategy_muted(pick['strategy'], recent_closed_picks)` after the existing kill-list check and reject muted strategies with a clear rejection reason. (2) In `alpha_engine/forward_validator.py` at the Kelly-tier sizing block (~line 2761), wrap the half-Kelly base risk with `per_class_risk(base_risk, asset_class, weights)` where `weights` comes from `rebalance_by_sharpe(class_sharpes)` and `class_sharpes` is read from the `by_class` block in `alpha_engine/data/walkforward_results.json` (added in PR #654). (3) Add `audit_trail/data/active_class_weights.json` written by `audit_trail/dashboard_generator.py` so downstream consumers can introspect the current allocation. Add unit tests `tests/test_quality_gates_strategy_mute.py` and `tests/test_forward_validator_per_class_risk.py` covering: muted strategy rejected; rebalanced weights flow through to per-trade risk; absent weights file falls back to `CLASS_TARGET_BUDGET`. Do NOT touch the existing learning-phase globals (`MAX_DRAWDOWN=0.50`, `DRAWDOWN_HALT_PCT=0.40`, `MAX_CONCURRENT=999`) — additive only. Reference: PR #654 title "Validation decorator, per-class walk-forward, and risk-budget guards" and `AGENTS.md` → Wire-Up Rule.

---

## PR #4 — Surface walkforward_results.by_class on the audit dashboard

**Why required:** `walk_forward_by_class` now writes a `by_class` block to `alpha_engine/data/walkforward_results.json`, but `audit_dashboard/template.html` and `audit_trail/dashboard_generator.py` don't render it yet. Per `AGENTS.md` MAJOR GOAL #1 the per-class table is the central artifact for institutional-grade performance reporting on `/audit`.

**Agent prompt:**

> Surface the `by_class` block from `alpha_engine/data/walkforward_results.json` on the audit dashboard. (1) In `audit_trail/dashboard_generator.py`, read the file's `by_class` key (added by `walk_forward_by_class` in PR #654), pass it into the dashboard payload as `walkforward.by_class`, and ensure the kill-list sweep does NOT touch it (only the strategies list is gate-filtered — see memory note "dashboard gating"). (2) In `audit_dashboard/template.html`, add a new card under the existing MAJOR GOAL banner titled "Per-asset-class walk-forward (OOS)" that renders one row per asset class with columns: class, folds, oos_wr, oos_sharpe, decay, consistency, worst_fold_wr. Color-code: oos_sharpe>0.5 green, 0–0.5 yellow, <0 red. (3) Update `.github/workflows/audit-dashboard.yml` paths: registry — `alpha_engine/walkforward_validator.py` is already listed; verify it still triggers and add a comment near the path entry that it now feeds the per-class panel. Do NOT edit `index.html` directly (it's auto-generated; edit the template). Add a dashboard payload test in `tests/test_dashboard_generator.py` confirming `by_class` survives the kill-list sweep and serializes cleanly. Run `python -c "import py_compile; py_compile.compile('audit_trail/dashboard_generator.py', doraise=True)"` — never run the generator locally (overwrites live HTML, see `AGENTS.md` "Critical File Rules"). Reference: `AGENTS.md` MAJOR GOAL #1, memory notes "dashboard gating" and "non-crypto active gate exemptions".

---

## PR #5 (optional, parallel-safe) — Crypto MDD vol-targeting

**Why optional:** Independent of the schema/walk-forward/risk-budget work. `AGENTS.md` flags it as the named rescue plan for the CRYPTO class (PF 1.140, MDD lethal). Reference doc already exists.

**Agent prompt:**

> Implement vol-targeted position sizing for CRYPTO picks per `reports/deep_dive_crypto_mdd_reduction_2026_04_28.md`. Add `alpha_engine/vol_targeted_sizer.py` with a `vol_targeted_size(symbol, base_risk, lookback_bars=30, target_vol=0.02)` function that scales base risk inversely to the symbol's realized vol, clipped to [0.25x, 1.5x]. Wire into `alpha_engine/forward_validator.py` Kelly sizing AFTER the `per_class_risk` step (if PR #3 has merged) or in place of base risk otherwise. Add `tests/test_vol_targeted_sizer.py`. Acceptance: backtest replay on `audit_trail/data/dashboard_payload.json` shows MDD reduction without PF degradation. Do NOT change the per-trade base risk — only the multiplier. Reference: `AGENTS.md` MAJOR GOAL #1 → CRYPTO mention; `reports/deep_dive_crypto_mdd_reduction_2026_04_28.md`.

---

## Recommended merge order

| Order | PR | Depends on | Why this order |
|---|---|---|---|
| 1 | PR #2 (resolver noise filter) | nothing | Unblocks every per-class metric — without this, #3 and #4 ship optimistically-biased data |
| 2 | PR #3 (wire risk guards) | #2 | Per-class Sharpes that feed `rebalance_by_sharpe` need clean inputs |
| 3 | PR #4 (UI surface walkforward by_class) | #2 | Per-class table on `/audit` needs unbiased data |
| Parallel | PR #5 (crypto vol-targeting) | none | Independent rescue track for CRYPTO class |

---

## Cross-references

- **PR #654** (`copilot/check-data-integrity-feature-engineering`) — the infrastructure this roadmap completes
- `AGENTS.md` MAJOR GOAL #1 → "Today's gating fix" section (resolver bug)
- `reports/action_B_resolver_2026_04_27.md` — earlier diagnosis of the resolver bug
- `reports/deep_dive_crypto_mdd_reduction_2026_04_28.md` — vol-targeting reference for PR #5
- `reports/MIMO_STRUCTURAL_INVESTIGATION_FOLLOWUP_2026_05_02.md` (PR #649) — MIMO's structural framework that motivated walk-forward + risk-budget work
- `reports/STRATEGY_DECAY_AUDIT_2026_05_02.md` (PR #650) — empirical 60% SEVERE_DECAY finding that mute-strategy rule guards against
- `reports/SIGNAL_SOURCE_DISTRIBUTION_AUDIT_2026_05_02.md` (PR #651) — empirical CROSS_ASSET-only-edge finding that informs `rebalance_by_sharpe` weighting

---

**Saved by:** Opus orchestrator, 2026-05-02
**Source:** GitHub Copilot Cloud Agent session relayed via operator chat
