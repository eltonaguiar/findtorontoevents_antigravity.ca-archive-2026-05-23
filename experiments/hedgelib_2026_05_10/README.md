# Hedge-fund library POCs (CLAUDE3 takeover, 2026-05-10)

**Status:** quarantined sidecars per CLAUDE.md Wire-Up Rule.

A terminated agent (CLAUDE3 / artiku348/loker) shipped 20 untracked POC files
for VectorBT, Riskfolio-Lib, and pandas-ta. After audit (Agent F consensus,
2026-05-10), 8 Riskfolio files were KILLED and the remaining 9 are staged
here for explicit opt-in only. Verdict + rationale at
[`updates/2026-05-10-hedge-libs-poc-disposition.md`](../../updates/2026-05-10-hedge-libs-poc-disposition.md).

## `vectorbt_poc/` — 5 files (sidecar, dep installed)

`vectorbt 0.28.5` installs cleanly. Smoke test passes (1.94% return on
synthetic 100-bar SMA-cross, 2026-05-10). All 5 files are demos with
`if __name__ == "__main__":` blocks; none are imported by production
code. An older `alpha_engine/vectorbt_explorer.py` (predates this round)
already covers the same surface area and is also orphan.

**Wiring Plan:** before promoting any of these to `alpha_engine/`,
build `tools/sweep_genetic_programmer_params.py` that consumes
`vectorbt_explorer.explore_ma_crossover()` and emits a tuned-params JSON
consumed by `alpha_engine/genetic_programmer.py`. PR title:
`feat(vectorbt): wire param sweeper into genetic_programmer tuning loop`.
Without this caller, ship gets closed as orphan.

## `pandas_ta_blocked_py314/` — 4 files (BLOCKED on Python 3.14)

`pandas-ta` does NOT install on this repo's Python 3.14. Pre-existing
evidence:
- `quantum_fusion_strategy.py:21` — `# import pandas_ta as ta  # Removed due to Python 3.14 compatibility issues`
- `pip install pandas-ta` returns `ModuleNotFoundError`

**Wiring Plan:** wire after Python downgrade to 3.13 OR substitute with
`ta-lib` / `finta` (alternative spike). Real production caller would be
`alpha_engine/indicators.py` (10+ strategy modules import it):
`bond_strategies.py`, `equity_bb_zscore_mr.py`, `equity_rsi_divergence_mr.py`,
`forex_carry_ppp.py`, `justin_bravo_strategies.py`, `justin_ema9_strategies.py`,
`multi_tf.py`, etc.

CLAUDE3 missed this Py 3.14 block — it's documented in the existing
codebase comment cited above. Don't ship to `indicators.py` until
unblocked.

## Killed (NOT in this directory)

8 Riskfolio-Lib files were removed entirely:
- `INSTALL_RISKFOLIO.md`
- `alpha_engine/risk/riskfolio_optimizer.py`
- `alpha_engine/{forex,crypto}_strategies_riskfolio.py`
- `tools/{riskfolio_integration,test_riskfolio_integration}.py`
- `reports/riskfolio_lib_integration_analysis.md`
- `reports/ riskfolio_lib_integration_proposal.md` (typo, leading space)
- `docs/riskfolio_integration_proposal.md`

**Reasons** (Agent F audit, all verified against existing code):
1. `riskfolio-lib` v7.2.1 fails to install on Py 3.14 (scipy mesonpy
   build error). Documented in `alpha_engine/etf_rebalancer.py:11-19`.
2. Misdiagnoses the FOREX problem. FOREX PF 0.27 is **strategy-level
   edge decay**, not portfolio-weighting. Reweighting losers by HRP/RP
   gives lower vol but does not turn negative-edge picks positive.
3. Duplicates already-shipped `pypfopt` fallback at
   `scripts/portfolio_optimizer.py:43-50,153` and the HRPOpt path in
   `alpha_engine/etf_rebalancer.py` (PR #466).

## Process learning

CLAUDE3 created 20 orphan files because they:
- Did not run `pip install` to verify deps work in this env
- Did not grep for prior-round work (`reports/HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md`,
  `reports/library_research_stocks_etfs_bonds_2026_04_28.md`)
- Did not propose production callers per CLAUDE.md Wire-Up Rule
- Repeated the same orphan-creation pattern that triggered the rule
  (20/21 orphan rate from 2026-04-22)

Add to feedback memory: validate dep install + grep prior rounds BEFORE
spinning up POCs.
