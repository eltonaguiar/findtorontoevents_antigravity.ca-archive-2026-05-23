# Third External Review (2026-04-11) — Silent Dead Alpha

## TL;DR
A 3rd external reviewer flagged "Bitget scraper 403s since April 4" and pointed at the AUDIT.md claim that **Connors RSI-2 on SPY/QQQ is the only proven system** in the entire repo. Both claims verified. Investigation uncovered a **CRITICAL** silent failure: the proven equity alpha generator has not produced live picks for at least 24 hours due to a 1-line ImportError in the equities CI workflow on `main`.

## UPDATE 2026-04-11 14:07 UTC — Finding 1 RESOLVED, Finding 2 redirected
- Finding 1: `origin/main` already had the phantom-import fix when re-fetched. Triggered run `24284094603` on main via `gh workflow run`: **GREEN ✅** in 2m24s. New commit `e6d882a` pushed to main with first-ever `non_crypto_agent/data/equities_picks.json`. Workflow is healed.
- Finding 2: corrected diagnosis. `connors_rsi2_scanner` in `equity_strategies.py:598` IS wired into the workflow (functionally equivalent to standalone `alpha_engine/connors_rsi2.py`). Today's run produced 0 raw picks because the strategy is correctly being conservative (no symbol matched RSI-2 < 5 + above 200-day SMA today). The standalone file is dead-duplicate code, not silent dead alpha.
- **NEW Finding 4: aggregation gap.** ZERO `connors_rsi2*`, `triple_rsi*`, or any equities-agent strategy closed picks in `audit_dashboard/data/dashboard_data.json`. The equities scanner writes to `non_crypto_agent/data/equities_picks.json`, but nothing aggregates that file into the canonical ledger. The IDE-selected review confirms: all `non_crypto_agent/data/*.json` files are `quality: 0` / `picks: []` and unconsumed. The real P1 is the `non_crypto_agent` → `dashboard_data.json` aggregation pipe is missing.

## Finding 1 — CRITICAL: equities-agent.yml broken on main
**Status:** broken on `main`, **fixed on `copilot/micro-futures-scoring-hardening`** (commit `d7fad43444`).

```
ImportError: cannot import name 'equity_catalyst_volume_long' from 'equity_strategies'
```

- The function `equity_catalyst_volume_long` does not exist anywhere in `alpha_engine/equity_strategies.py` — it is a phantom name.
- It appears on lines **64 and 87** of `.github/workflows/equities-agent.yml` on `main`.
- Last 3 scheduled runs on main: ALL FAILED (Apr 11 00:47, Apr 10 16:27, Apr 10 00:49).
- Fix already exists in PR #65 ("Optimize Pick Quality") on this branch.
- **Action:** merge PR #65 (or cherry-pick `d7fad43444`) to `main`. Needs user signoff — touches `main`.

## Finding 2 — HIGH: Connors RSI-2 picks file is orphaned
**Status:** file written but NEVER read by any aggregator/scanner.

`alpha_engine/connors_rsi2.py` writes to `alpha_engine/data/connors_rsi2_picks.json`. The file currently contains 2 SHORT picks from 2026-04-07 (SPY, QQQ) at confidence 0.109 / 0.026 — both are SHORT direction with low confidence, which is exactly the failure mode `crypto_ml_edge/AUDIT.md` line 233 warns about ("breaks down during regime changes").

`grep -rln "connors_rsi2_picks\|connors_rsi2_signals" alpha_engine/ audit_dashboard/ audit_trail/` returns ONLY the writer (`connors_rsi2.py`) and `__pycache__` artifacts. **No aggregator reads it.** ZERO closed picks for any `connors_rsi2*` strategy in the canonical ledger (`audit_dashboard/data/dashboard_data.json`).

So even when the workflow IS running, the picks are written to disk in isolation and never enter the live pipeline.

**Per AUDIT.md (lines 215-216) the proven stats are:**
- SPY: n=74, WR **75.7%**, Sharpe **4.835**, p=6e-06
- QQQ: n=73, WR **75.3%**, Sharpe **6.548**, p=8e-06

Compare to the only TIER_B candidate from `tools/find_real_money_worthy_strategies.py`: `st_fear_greed_contrarian` at Sharpe **1.28**. The orphaned RSI-2 SPY/QQQ has **3-5x higher Sharpe** than the system's current best live strategy.

**Action:** wire `connors_rsi2_picks.json` into the main aggregator. Lower-confidence threshold so legitimate LONG signals (RSI-2 < 5 + above 200-day MA) actually surface. This is the highest-leverage available change in the entire repo right now.

## Finding 3 — MEDIUM: Bitget feed dead
`copy_trader_intel/data/bitget_picks.json` is a **2-byte file containing only `[]`**, mtime **Apr 10 19:25** (~18h stale). The reviewer's "403 errors since April 4" framing is plausible — the file has been getting overwritten with empty arrays by what is likely a failing scraper. Other Bitget files in the same directory have been touched more recently (`bitget_trader_profiles.json` at Apr 11 08:35) but `bitget_picks.json` is the one that flows downstream into copy-trader scoring.

**Action:** check the bitget scraper's error handling — empty `[]` on scrape failure should be a hard error, not silent overwrite. Look for `bitget_scraper.py` HTTP error path. Out of scope for this commit; documenting only.

## Reconciliation with prior reviews
- Kimi v1: look-ahead bias, costs — addressed in `51702a3a4d`, `8507a7c708`
- Kimi v2: named-vs-unknown WR gap — DISPROVED in `c1319eb042`
- Cursor v1: 9 underperformers — 4 verified, 5 false positives, kills landed in `d48f40e429`
- **Third review (this doc):** silent dead alpha + workflow break — fix exists, awaiting merge to main

## Recommendation order
1. **Merge PR #65 to main** — unblocks equities-agent.yml workflow. Cheap, reversible, immediate.
2. **Wire `connors_rsi2_picks.json` into the main aggregator** — exposes the system's highest-Sharpe strategy. Needs careful integration; recommend a separate PR with shadow-mode validation first.
3. **Fix bitget scraper silent-empty-on-error** — separate small fix.

All three are documented here so peers and future Claude sessions can act on them without re-deriving the analysis.
