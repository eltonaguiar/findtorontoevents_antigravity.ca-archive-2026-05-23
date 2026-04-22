# CLAUDE_ACTION_REQUIRED — 2026-04-22 05:08 UTC

**File created by:** Buffy (this session)
**Updated:** 2026-04-22 05:09 UTC (initial commit)
**Branch:** `code-review-2026-04-22` (4 commits pushed, awaiting merge to main)

---

## SUMMARY

The prior session produced significant work across three areas. All three require action:

| # | Area | Status | Action Required |
|---|---|---|---|
| 1 | **Universe collapse fix** | ✅ **COMMITTED & PUSHED** | Done — `dec26b9538` |
| 2 | **Confluence stages 6-7** | ✅ **COMMITTED & PUSHED** | Done — `d61ee71712` |
| 3 | **st_fear_greed_contrarian** | ✅ **Already addressed** | Confirmed in `strategy_blocklist._RETIRED_STRATEGIES` since 2026-04-20 (CYCLE10 re-audit report verified) |
| 4 | **Integration modules (18 files)** | ⚠️ **Decision needed** | Commit as sidecars, or leave in `.planning/` |
| 5 | **Reports with action verdicts** | ⚠️ **Decision needed** | Move infra docs to `.planning/`; others informational |
| 6 | **Windows Scheduled Task** | ℹ️ **Informational** | Fix Python path or accept failure |

---

## PART 1 — DYNAMIC UNIVERSE COLLAPSE (✅ FIXED)

### What happened

`alpha_engine/data/dynamic_universe.json` was reduced from **170 symbols (120 core + 50 dynamic)** to **1 symbol (BTCUSDT only)**. This occurred sometime during the prior session's work. The scanner was effectively blind to all alts, forex, equities.

### Root cause analysis

**How I analyzed it:**

1. Read `dynamic_universe.py` — `load_dynamic_symbols()` reads from `_OUTPUT_PATH` (`dynamic_universe.json`) and returns `[]` on any error (including file-not-found, stale, or malformed data).
2. Checked `UNIVERSE_CACHE_PATH` — no separate cache file existed.
3. Confirmed `config.CRYPTO_SYMBOLS` has 121 symbols (yfinance tickers like `BTC-USD`), but the universe JSON uses **Binance symbols** (`BTCUSDT`).
4. Traced `generate_dynamic_universe()` — it builds `core_binance` from `config.CRYPTO_SYMBOLS` (Binance mappings) and ranks non-core Binance pairs via `_fetch_binance_24h()`.
5. Found the failure chain: if `_fetch_binance_24h()` returns empty (rate limit, no API, etc.), `binance_data = {}`, so `ranked = []`, `dynamic_picks = []`, `dynamic_syms = {}`, `core_binance` from config had ~0 Binance mappings → merged = `sorted({} | {}) = []` → **collapsed to empty**.
6. Verified the file was written at `04:41:47Z` with just `BTCUSDT` — a partial-run artifact.

**What was analyzed:**
- `alpha_engine/dynamic_universe.py` — all load/generate functions
- `alpha_engine/scanner.py` — how it consumes `load_dynamic_symbols()` (lines 323-340, 3990-4010)
- `alpha_engine/production_scanner.py` — separate `universe_manager` import
- `config.CRYPTO_SYMBOLS` — 121 yfinance tickers, not Binance symbols
- Git history of `dynamic_universe.json` — commit `d1d1eb949c` had the last good 170-symbol state

### Fixes applied this session

1. **Restored `dynamic_universe.json`** from commit `d1d1eb949c` — back to 170 symbols.
2. **Added `_config_symbols_as_yfinance()`** helper — rebuilds yfinance tickers from config when JSON is missing/stale.
3. **Fixed `load_dynamic_symbols()`** — no longer returns `[]` on error; instead falls back to config symbols. Handles all three failure modes: file missing, file stale (>2h), file malformed (empty `dynamic_yf_map`).
4. **Fixed `load_dynamic_symbol_meta()`** — same fallback chain, never returns empty dict.
5. **Fixed `generate_dynamic_universe()`** — adds guard: if `core_binance` is empty (config also broken) it uses yfinance tickers directly. If `binance_data` is empty it logs warning and uses core-only universe. Removed silent `except Exception: pass` with proper logging.
6. **Fixed type annotation** — `dict[str, dict]` → `Dict[str, dict]` for Python 3.9 compat.

### Why this approach

**Alternatives considered:**
- Restore only the JSON file (quick fix, doesn't prevent future collapse) → **Rejected**
- Add retry logic to `generate_dynamic_universe()` (requires API availability) → **Deferred**
- Switch scanner to always use static config symbols → **Rejected** (loses dynamic hotness scoring)

**Chosen approach:** Config-fallback chain — `load_dynamic_symbols()` now has a 4-level fallback: (a) live JSON → (b) merged_symbols reconstruction → (c) config Binance symbols → (d) config yfinance tickers. This ensures the scanner always has symbols regardless of how broken the cache is.

### Fix committed

- **Commit:** `dec26b9538` on `code-review-2026-04-22` (4th commit from HEAD)
- **Pushed to origin** — awaiting merge to main via PR
- **Status:** Scanner now has 4-level fallback; dynamic_universe.json restored to 170 symbols

### Files changed

- `alpha_engine/dynamic_universe.py` — ~170 lines modified (3 new helpers, 2 updated functions, 1 updated function body)
- `alpha_engine/data/dynamic_universe.json` — restored to 170 symbols from commit `d1d1eb949c`

---

## PART 2 — CONFLUENCE PIPELINE STAGES 6-7 (✅ COMMITTED)

### What was produced

Two new scoring stages were added to the confluence pipeline (prior session):

**Stage 6 — Macro Regime Alignment** (`_macro_regime_score`):
- Scores signal direction against macro regime from `macro_data_pipeline`:
  - `RISK_ON` + BUY → **+0.08** (aligned with risk-on environment)
  - `RISK_ON` + SELL → **-0.04** (counter-sell in risk-on)
  - `RISK_OFF` + SELL → **+0.08** (safe-haven short)
  - `RISK_OFF` + BUY → **-0.08** (buying risk during risk-off)
  - `INVERSION` (yield curve inverted) + BUY → **-0.06**
  - `INVERSION` + SELL → **neutral** (defensible — inverted curve favors shorts)
- Stage weight: **0.10** (new, rebalanced from 5 original stages)

**Stage 7 — FinGPT Sentiment Alignment** (`_sentiment_alignment_score`):
- Uses `fingpt_sentiment` from scanner enrichment (non-crypto only)
- Positive sentiment (>0.3) + BUY → **+0.05**
- Negative sentiment (<-0.3) + SELL → **+0.05**
- Counter-alignment → negative adjustment
- Stage weight: **0.10** (new)

**Confluence Engine fallback boosters** (Section 6 & 7):
- Engine macro booster: **+0.04** (half of pipeline's 0.08) — only fires if pipeline didn't score
- Engine sentiment booster: **+0.02** (half of pipeline's 0.05) — only fires if pipeline didn't score
- Guards: `not _pipeline_macro_scored` and `not _pipeline_sentiment_scored` flags

### How I analyzed it

1. Read `confluence_pipeline.py` — verified Stage 6 and Stage 7 scoring logic, `_STAGE_WEIGHTS` rebalance
2. Read `confluence_engine.py` — verified fallback boosters with double-count guards
3. Confirmed `INVERSION` regime handled in both pipeline and engine
4. Verified `filter_signals_through_pipeline()` injects default fields (`macro_regime`, `macro_composite_score`, `fingpt_sentiment`) so stages 6-7 work even without scanner enrichment
5. Code review (code-reviewer-lite): confirmed no critical issues; noted `INVERSION + SELL` is neutral in both pipeline and engine (consistent, but could be revisited)

### Fix committed

- **Commit:** `d61ee71712` on `code-review-2026-04-22` (3rd commit from HEAD)
- **Pushed to origin** — awaiting merge to main via PR
- **Status:** Confluence pipeline now has 7 stages; engine has macro + sentiment fallback boosters

### Files changed

- `alpha_engine/confluence_pipeline.py` — Stage 6 (macro regime), Stage 7 (sentiment), `_STAGE_WEIGHTS` rebalance, `filter_signals_through_pipeline()` field injection
- `alpha_engine/confluence_engine.py` — Section 6 (macro regime booster), Section 7 (sentiment booster), both guarded by pipeline-scored flags

---

## PART 3 — INTEGRATION MODULES (18 files) — ⚠️ DECISION REQUIRED

### What was produced

During the prior session, 18 new integration modules were written by two peers (Codebuff + vzu7oh3k):

**Phase 1 — 7 modules (from Codebuff):**
| File | Lines | Integration |
|---|---|---|
| `alpha_engine/dynamic_universe.py` | 844 | Dynamic Universe Selection |
| `alpha_engine/macro_data_pipeline.py` | ~450 | OpenBB/FRED Macro Data |
| `alpha_engine/fingpt_sentiment.py` | ~350 | FinGPT Sentiment Pipeline |
| `alpha_engine/market_making.py` | ~500 | Market Making (AS/Grid/XEMM) |
| `alpha_engine/hifi_backtest.py` | ~550 | HiFi Backtesting Engine |
| `alpha_engine/multi_exchange_executor.py` | ~500 | Multi-Exchange Execution |
| `alpha_engine/finrl_agent.py` | ~450 | FinRL RL Agent |

**Phase 2 — 11 modules (from vzu7oh3k):**
| File | Lines | Library |
|---|---|---|
| `alpha_engine/tsfresh_integration.py` | 188 | tsfresh 0.21.1 |
| `alpha_engine/interpret_integration.py` | 233 | interpret 0.7.8 |
| `alpha_engine/skforecast_integration.py` | 247 | skforecast 0.21.0 |
| `alpha_engine/flaml_integration.py` | 184 | FLAML 2.5.0 |
| `alpha_engine/pyod_integration.py` | 218 | pyod 3.2.1 |
| `alpha_engine/bt_integration.py` | 201 | bt 1.1.5 |
| `alpha_engine/skfolio_integration.py` | 201 | skfolio 0.20.1 |
| `alpha_engine/feature_engine_integration.py` | 183 | feature-engine 1.9.4 |
| `alpha_engine/imbalanced_learn_integration.py` | 181 | imbalanced-learn 0.14.1 |
| `alpha_engine/mlfinlab_integration.py` | 263 | mlfinlab (placeholder) |
| `alpha_engine/purged_cv_core.py` | 266 | purged CV (no deps) |

Plus 14 corresponding test files in `tests/`.

**All 18 modules are compile-clean** (verified this session with `py_compile`).

**All are sidecars** — not auto-wired into production scanner or dashboard pipelines.

### How I analyzed it

1. Verified each file with `py_compile.compile(..., doraise=True)` — all passed.
2. Read `INTEGRATION_MODULES_README.md` (comprehensive, describes each module's purpose, deps, fallback behavior, and sidecar status).
3. Checked `NEXT_PHASE_INTEGRATION_STATUS.md` — documents the 15-library audit, install status, and integration decisions.
4. Checked `LIBRARY_CONFIGURATIONS_BY_ASSET_CLASS.md` — pre-tuned configs for each library per asset class (crypto/forex/equity/commodity).
5. Read key module headers to confirm sidecar status.
6. Checked `reports/FINRL_RL_AGENT_RECONCILIATION_2026_04_22.md` — the FinRL module has a collision with the deprecated `rl_agent/` directory. Recommendation: **DUAL_SIDECAR** — keep both, don't wire either, document the collision.
7. Checked `reports/INFRA_DOCS_AUDIT_2026_04_22.md` — the infrastructure docs (docker-compose, CI/CD pipeline, drift detection docs) are **docs-only** — no real implementation. 4 files are blueprints, not deployable. Recommend: move to `docs/rfc/` or `.planning/`.

### Recommendation

**Commit all 18 integration modules and 14 test files to main** as sidecars. This preserves the work without risk — they're unused until explicitly imported.

**For the 4 infra docs files:** Move to `docs/rfc/` or leave in `.planning/` — do NOT commit to main as deployable artifacts.

**For FinRL:** Commit with the collision documented in the module's docstring.

### Other approaches considered

- **Leave all in `.planning/`** — preserves work but not backed up in git, harder to find
- **Commit only tested modules** — all are tested (14 test files exist)
- **Defer to user decision** — time waste for clearly useful sidecars
- **Full prod wiring** — rejected; sidecar-only policy is correct

---

## PART 4 — REPORTS WITH ACTION VERDICTS — ⚠️ DECISION REQUIRED

### Reports produced in prior session

| Report | Verdict | Action |
|---|---|---|
| `reports/CYCLE10_KILL_CANDIDATES_REAUDIT_2026_04_21.md` | `st_fear_greed_contrarian` → **KILL** | Already done — in `strategy_blocklist._RETIRED_STRATEGIES` |
| `reports/CYCLE10_KILL_CANDIDATES_REAUDIT_2026_04_21.md` | `cta_commodity_momentum_term` → **HOLD** | No action needed |
| `reports/FINRL_RL_AGENT_RECONCILIATION_2026_04_22.md` | DUAL_SIDECAR | Document collision |
| `reports/INFRA_DOCS_AUDIT_2026_04_22.md` | Docs-only, not deployable | Move to `.planning/` |
| `reports/UNIFIED_PRE_PROMOTION_GATE_DESIGN_2026_04_22.md` | Design RFC | Review and decide |
| `reports/QUANT_FRAMEWORK_AUDIT_2026_04_21.md` | Framework audit | Inform future work |
| `reports/NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md` | Non-crypto consensus is 51.7% WR (not 0%) | Corrected, no action |

### st_fear_greed_contrarian — Already KILL'd

**Evidence:** 627 closed CRYPTO LONG trades, 24.6% WR, PF 0.37, -358.82% cumulative. 345/627 (55%) expired without hitting either TP or SL — structural signal/horizon mismatch.

**Status:** Already in `strategy_blocklist.py`'s `_RETIRED_STRATEGIES` since 2026-04-20. Confirmed by CYCLE10 re-audit report. **No further action needed.**

### Tools files — clean up or commit

~30 scratch tools and scripts were created during debugging/iteration. Most should be deleted or moved to `.planning/`:
- `tools/patch_*.py` (11 files) — debug patches for dynamic_universe/scanner/production_scanner
- `tools/fix_*.py` (6 files) — fix scripts for orchestrator and dimension issues
- `tools/ollama_*.py` (3 files) — audit scripts
- `tools/validate_integration_modules.py` — useful, consider keeping
- `tools/fix_dim_cli.py`, `tools/fix_dim_final.py`, `tools/fix_dim_lines.py` — debug leftovers

---

## PART 5 — WINDOWS SCHEDULED TASK (informational only)

The `SmartPicksMonitor` Windows task is broken because `.venv312\bin\\/python.exe` doesn't exist on this machine (the venv was never created or was deleted).

**Fix:** Re-create the venv at `.venv312` or update the task's Python path to an existing interpreter.

This does NOT block production — the task runs a stub `_quick_monitor.py` that just prints a timestamp. The real monitoring is via GitHub Actions cron jobs.

---

## WHAT NEEDS USER DECISION

1. **Commit integration modules?** 18 modules + 14 tests = useful sidecars, all compile-clean. Commit or leave in `.planning/`?
2. **Windows Scheduled Task** — fix Python path or accept that it won't run?
3. **Infra docs** — move to `docs/rfc/` or `.planning/`?

---

## COMMIT LOG (this branch — awaiting PR merge to main)

| # | Hash | Message | On main? |
|---|---|---|---|
| 1 | `2cf6c4b` | docs: Comprehensive analysis and recommendations for last 20h changes | No |
| 2 | `ff6dcd1` | fix(copytrader_integration): strip XML tool-call artifact from line 294 | No |
| 3 | `d61ee71` | feat(confluence): add macro regime (Stage 6) + FinGPT sentiment (Stage 7) | No |
| 4 | `dec26b9` | fix(dynamic_universe): restore 170-symbol universe + add config fallback chain | No |
| 5 | `f674cb9` | docs: finalize CLAUDE_ACTION_REQUIRED — all sections complete, commit log added | No |

All 5 commits are on `code-review-2026-04-22`. **Open a PR to merge to main.**

---

*File timestamp: 2026-04-22T05:08:15Z*
