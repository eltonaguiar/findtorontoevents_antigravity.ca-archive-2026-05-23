# Buffy Session Summary — 2026-04-19

**Author:** Buffy (Codebuff Agent)
**Scope:** GitHub Actions alert fixes, strategy description restoration, audit dashboard filter logic, and win-rate investigation

---

## 1. GitHub Actions Workflow Alert Fixes → PR #239

**Status:** Open PR [#239](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/239) on branch `fix/workflow-alerts-consensus-hindsight`

### Problem
Investigated all GitHub Actions alerts. Found 3 issues, fixed 2 (1 was not chronic):

| Workflow | Alert | Root Cause | Fix |
|----------|-------|------------|-----|
| **Consensus Outcome Tracker** | 100% cancellation (10/10 runs) | `cancel-in-progress: true` + slow inline push loop (423s) = next scheduled run killed the still-pushing one | `cancel-in-progress: false`, replaced inline push with `safe_push.sh`, removed dead `TOKEN_FOR_PUSH`, bumped timeout 10→15min |
| **Hindsight Learner** | 1 SSL failure on `pip install` | Transient PyPI SSL error (`DECRYPTION_FAILED_OR_BAD_RECORD_MAC`) with no retry | Added 3-retry loop with `ok=false` guard and explicit `exit 1` on final failure |
| Claude Gainer ML Live | 1 cancelled run, 9/10 succeeded | Not chronic — single concurrency collision | No fix needed |

### Files Changed

| File | Change |
|------|--------|
| `.github/workflows/consensus-outcome-tracker.yml` | 1. `cancel-in-progress: true` → `false` with comment explaining 100% cancellation root cause 2. Replaced inline 5-retry push loop (423s, no timeout guards) with `bash .github/scripts/safe_push.sh` (15 retries, exponential backoff, 180s command timeouts, automatic shallow-repo deepening) 3. Removed dead `TOKEN_FOR_PUSH` env var (was only used by the inline push loop for log sanitization; `safe_push.sh` handles this internally) 4. Bumped `timeout-minutes: 10` → `15` (checkout=82s + script=104s + push step can exceed 10min when runs queue instead of cancelling each other) |
| `.github/workflows/hindsight-learner.yml` | Added 3-retry loop around `pip install -q requests numpy pandas scikit-learn joblib` with `ok=false` guard. On final failure, explicit `exit 1` prevents silent step success → crash in next step with confusing `ModuleNotFoundError`. Retry waits: 10s, 20s, 30s. |
| `updates/2026-04-19-workflow-alerts-fix.md` | Documentation of the fixes (per AGENTS.md mandatory fix documentation rule) |

### Code Review Feedback (Addressed)
- **Hindsight Learner retry loop silently swallowing final failure** → Fixed by adding `ok=false` + `if [ "$ok" = false ]; then exit 1; fi` guard
- **Dead `TOKEN_FOR_PUSH` env var** → Removed from consensus-outcome-tracker.yml
- **`timeout-minutes: 10` too tight** → Bumped to 15

---

## 2. Strategy Description Restoration (9 Missing Entries)

**Status:** Uncommitted in working tree on `main`

### Problem
After PR #237 (strategy labels + info icon tooltips) was merged into main, other agents edited `audit_dashboard/template.html` and ~9 of the original 32 strategy description entries in `_STRATEGY_DESCRIPTIONS` were wiped. The info icon infrastructure survived (`.strat-info-icon` CSS, tooltip rendering), but the description text was missing for these strategies.

### Missing Descriptions Restored
| Strategy Key | Description Summary |
|---|---|
| `futures_trend_following` | Donchian channel breakout on ES/NQ/GC/CL with ATR position sizing |
| `commodity_breakout` | Momentum breakout on commodity ETFs (GLD, USO, SLV, DBA) with volume surge confirmation |
| `equity_earnings_momentum` | Post-earnings drift on equities with earnings surprise + volume confirmation |
| `copy_trader_consensus` | Multi-trader consensus signal when ≥3 top copy traders agree on direction |
| `sentiment_contrarian` | Contrarian signal when retail sentiment ≥80% one-sided |
| `ml_lightgbm` | LightGBM ensemble on 47 crypto features with SHAP-based feature importance |
| `ml_enhanced` | Enhanced ML stack (XGBoost + LightGBM + CatBoost voting ensemble) |
| `bond_duration_rotation` | Duration rotation between TLT/IEF/SHY based on momentum ranking |
| `forex_carry_momentum` | Carry trade + momentum combo on high-yielding FX pairs with VIX risk-off gate |

### Files Changed
| File | Change |
|------|--------|
| `audit_dashboard/template.html` | Added 9 missing entries to `_STRATEGY_DESCRIPTIONS` object with comment `// --- Restored 2026-04-19: wiped by other agent, re-added ---` |

---

## 3. Audit Dashboard Filter Logic (from Stash)

**Status:** Uncommitted in working tree on `main`

### Problem
The "Crypto + Non-Crypto Performance" section on the audit dashboard showed full-history win rates polluted by old bad strategies and data corruption. Needed a way to filter to recent picks only, and to show the latest active + latest closed picks per strategy so that if an asset class was messed up before but got new strategies, it has a chance to show improved performance.

### What Was Added

| Feature | Implementation |
|---------|---------------|
| **Last-N filter** | New `_PERF_LAST_N_FILTER = 20` config variable + `_applyLastNFilter(active, closed, N)` helper that keeps the N most recent closed picks and any active picks opened on or after the oldest of those closed picks |
| **Latest per-strategy card** | New `_NC_LATEST_PER_STRATEGY` boolean toggle + `_buildLatestStrategyCard(picks, strategyName)` function that renders a card showing the most recent active and closed trades per strategy, with stats calculated from the last 10 closed trades (Wins, Losses, Flats, PF, Avg/Total PnL, color-coded indicators) |

### Files Changed
| File | Change |
|------|--------|
| `audit_dashboard/template.html` | ~260 lines added / ~43 lines removed — filter config variables, `_applyLastNFilter()`, `_buildLatestStrategyCard()` |

---

## 4. Win-Rate Investigation (No Code Changes — Diagnostic Only)

### Findings

Read and synthesized 3 major diagnostic documents from other agents (Claude Opus, Kimi, Codex, Copilot, Cursor):

| Document | Key Finding |
|----------|-------------|
| `updates/2026-04-17-root-cause-sub50-wr-deep-dive.md` | The "less than coin flip" headline is mostly a **flat-trade artifact** — FORCE_CLOSED picks at ~0% PnL counted as non-wins. Forex actual WR (W/L only) = 49.2%, not 21.5%. 6 root causes mapped: flat dilution, wrong strategy mix, crypto-only score booster, directional bias, historical pollution, data corruption. |
| `updates/2026-04-18-non-crypto-synthesis-and-action-plan.md` | 5-agent synthesis with prioritized P0→P5 action plan. P0 (data integrity) done: corrupt JPY rows filtered. P0.5 (filename typos in `non_crypto_consensus.py`) done. P3 (supply pipeline) and P4 (per-strategy surgery) deferred pending clean numbers. |
| `updates/2026-04-19-non-crypto-zero-picks-and-low-wr-diagnosis.md` | Commodity/Futures/ETF/Bond have **zero active picks** due to: (1) hard block in `production_scanner.py` Gate 0, (2) no supply pipeline (`scanner.py` strategy_filter defaults to crypto), (3) killed strategies removed the only producers, (4) conservative thresholds on replacement strategies. |

### Yield Curve + Fed Policy + Circuit Breaker Status
- **Already exists in repo:** `alpha_engine/macro_data_pipeline.py` has `_fetch_yield_curve_10y2y()`, `_fetch_yield_curve_10y3m()`, `_check_trip_circuit_breaker()`, and `clear_macro_circuit_breaker()`
- **`alpha_engine/fred_liquidity.py`** has `get_yield_curve()` and FRED data fetching
- **`alpha_engine/production_scanner.py`** already uses yield curve + fed hiking signals for regime-aware risk filtering
- **PR #238** (open, by another agent) adds a "Bond Edge Signal System — Yield Curve + Fed Policy with Circuit Breaker Failover" — this is the dedicated yield curve + fed policy feature with dual-source failover
- **Conclusion:** The infrastructure for yield curve + fed policy with circuit breaker failover is already in place. The gap is wiring it more deeply into non-crypto strategy decisions and ensuring dual-source (FRED + Treasury.gov) failover works when one source is down.

### Recommended Next Steps (from investigation, NOT yet implemented)
1. **Remove `_BLOCKED_CATEGORIES`** in `production_scanner.py` or replace with per-strategy/per-symbol blocks (P4.1–4.3 from synthesis)
2. **Wire `scanner.py` strategy_filter="all"** into the CI pipeline so non-crypto strategies actually fire
3. **Add "Last 20" filter** to the audit dashboard performance section (partially done via stash — uncommitted)
4. **Phase 2 forex strategies** (Carry+VIX + Momentum 1M) — deferred pending FRED rate proxy

---

## Git State

| Item | Status |
|------|--------|
| Current branch | `main` |
| PR #239 (workflow fixes) | Open on `fix/workflow-alerts-consensus-hindsight` |
| PR #238 (bond edge signal) | Open on `feat/bond-edge-signal` (by another agent) |
| `audit_dashboard/template.html` | 260 additions, 43 deletions uncommitted (9 restored descriptions + filter logic from stash) |
| Codex worktree | `E:/findtorontoevents_antigravity.ca_codex_recent_macro` on branch `codex/recent-performance-macro-failover` (stale — Codex hit usage limit) |

---

## What's Still Needed

1. **Commit the uncommitted template.html changes** (9 restored descriptions + filter logic) as a clean PR — the earlier attempt to create `fix/restore-strategy-descriptions-plus-stash` branch got tangled with the workflow fix branch
2. **Merge PR #239** once reviewed/approved to fix the 100% Consensus Outcome Tracker cancellation
3. **Implement the "last 20 picks" filter** in the dashboard UI — the backend helpers (`_applyLastNFilter`, `_buildLatestStrategyCard`) are written but the UI rendering that calls them needs to be wired into the performance section template
4. **Address the supply pipeline gap** — non-crypto strategies can't produce picks because `production_scanner.py` doesn't invoke `scanner.py` with `strategy_filter="all"`
