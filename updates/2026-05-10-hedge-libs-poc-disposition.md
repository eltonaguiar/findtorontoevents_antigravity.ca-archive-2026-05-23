# Hedge-libs POC disposition — 2026-05-10

**Trigger:** CLAUDE3 (artiku348/loker session, terminated) shipped 20 untracked POC files for VectorBT, Riskfolio-Lib, and pandas-ta integrations. Disposition decided by Agent F consensus + verification against existing repo state.
**Owner of disposition:** Claude Opus 4.7 (1M) — CLAUDE1.MD takeover of CLAUDE3 residual.
**Branch:** `feat/audit-dashboard-enhancements-hermes-2026-05-09`.

---

## Verdict table

| POC | Files | Verdict | Reason |
|-----|-------|---------|--------|
| **VectorBT** | 5 | Sidecar (quarantined to `experiments/hedgelib_2026_05_10/vectorbt_poc/`) | Dep installed (0.28.5), smoke passes, but no production caller. Real wiring target = `tools/sweep_genetic_programmer_params.py` (NOT YET BUILT). |
| **pandas-ta** | 4 | Sidecar BLOCKED (quarantined to `experiments/hedgelib_2026_05_10/pandas_ta_blocked_py314/`) | Dep does NOT install on Py 3.14 (verified — `quantum_fusion_strategy.py:21` already documents this). Real target = `alpha_engine/indicators.py` (10+ callers). Wire after Py downgrade or `ta-lib`/`finta` substitution spike. |
| **Riskfolio-Lib** | 8 | KILLED (removed from disk) | (a) Dep doesn't install on Py 3.14 — `etf_rebalancer.py:11-19` already documents it. (b) Misdiagnoses FOREX PF 0.27 (edge decay, not allocation). (c) Duplicates `pypfopt` HRPOpt fallback at `scripts/portfolio_optimizer.py:43-50,153` + `alpha_engine/etf_rebalancer.py`. |
| **Reports / chat artifacts** | 4 | Deleted | `chatlog_2026-05-10.md`, `proof_of_concepts_summary.md`, `reports/vectorbt_crypto_backtesting_improvement.md`, `reports/vectorbt_integration_summary.md` — chat-style narratives without engineering content; superseded by this doc. |
| **`github_libraries_analysis.md`** | 1 | Kept at repo root | Library survey is reusable reference even after POCs disposition. |

## Killed Riskfolio files (verbatim list)

```
INSTALL_RISKFOLIO.md
alpha_engine/risk/riskfolio_optimizer.py
alpha_engine/crypto_strategies_riskfolio.py
alpha_engine/forex_strategies_riskfolio.py
tools/riskfolio_integration.py
tools/test_riskfolio_integration.py
reports/riskfolio_lib_integration_analysis.md
docs/riskfolio_integration_proposal.md
reports/ riskfolio_lib_integration_proposal.md  (typo, leading space)
```

## Quarantined files

```
experiments/hedgelib_2026_05_10/vectorbt_poc/
├── vectorbt_crypto_poc.py
├── vectorbt_integration_demo.py
├── vectorbt_minimal_test.py
├── vectorbt_simple_test.py
└── vectorbt_test.py

experiments/hedgelib_2026_05_10/pandas_ta_blocked_py314/
├── pandas_ta_integration.py
├── pandas_ta_regime_enhancement.py
├── pandas_ta_demo.py  (was tools/)
└── PANDAS_TA_INTEGRATION_MIGRATION.md  (was docs/)
```

`experiments/hedgelib_2026_05_10/README.md` carries Wiring Plans + rationale.

## Verification of Agent F's destructive recommendations

All three "kill" claims were verified against existing repo state before any deletion:

1. ✅ `etf_rebalancer.py:11-19` — confirms riskfolio install fails on Py 3.14 + scipy mesonpy. Already shipped pypfopt HRPOpt fallback in PR #466.
2. ✅ `quantum_fusion_strategy.py:21` — confirms pandas-ta removed for Py 3.14 incompat. Comment present since prior session.
3. ✅ `scripts/portfolio_optimizer.py:43-50` — confirms `RISKFOLIO_AVAILABLE` flag with equal-weight fallback. Adding another riskfolio module is redundant with this one.

No claims were destructive without disk evidence.

## Post-implementation tests (Agent G design)

`tasks/aed5929159d2ce7e6.output` defines a 4-tier ladder for any future wire-in:
- **Tier 1 (smoke, every commit, blocking):** module imports gracefully without dep, feature flag default off, dashboard caller no-op when flag off.
- **Tier 2 (integration, PR check, blocking):** deterministic output vs golden file, schema unchanged for `template.html` consumers, fail-closed on dep error.
- **Tier 3 (perf nightly, advisory→blocking after 7d):** no class degrades by >0.05 PF / 1pp WR / 2pp MDD; <500ms compute budget; <20% RAM growth.
- **Tier 4 (7-day soak, advisory):** ≥1 sub-T2 class lifted to T2 (PF≥1.5, WR≥50, MDD<20, n≥100) OR documented "no edge found, sidecar retained".

Rollback ladder: Soft (flag off), Medium (revert wire-in commit, keep module), Hard (rm module + schema additions).

7-day calendar: D0 land tests + sidecars; D1 wire VectorBT behind flag; D2 10% prod canary; D3 50%; D4 100%; D5-6 soak; D7 verdict.

**No tier ships in this commit.** Tests + wiring scaffold belong in a separate PR after the user explicitly green-lights VectorBT promotion. This commit is disposition + quarantine only.

## Process learning

Adding to feedback memory:
- Before spinning up library POCs: run `pip install <lib>` to verify Py compatibility.
- Before spinning up library POCs: grep for prior `reports/HEDGE_LIBS_LEVERAGE_AUDIT_*.md` + `reports/library_research_*.md` to check if it was already tried.
- POCs without production callers shipped in same PR get closed per CLAUDE.md Wire-Up Rule. Don't ship breadth without depth.

## Files referenced

- `e:\findtorontoevents_antigravity.ca\alpha_engine\etf_rebalancer.py:11-19` — riskfolio install fail evidence
- `e:\findtorontoevents_antigravity.ca\quantum_fusion_strategy.py:21` — pandas-ta Py 3.14 block evidence
- `e:\findtorontoevents_antigravity.ca\scripts\portfolio_optimizer.py:43-50,153` — riskfolio fallback already shipped
- `e:\findtorontoevents_antigravity.ca\alpha_engine\indicators.py` — pandas-ta real wire target (10+ callers)
- `e:\findtorontoevents_antigravity.ca\alpha_engine\vectorbt_explorer.py` — pre-existing orphan covering same surface as 5 new POC files
- `e:\findtorontoevents_antigravity.ca\reports\HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md` — 20/21 prior orphan rate
- `tasks/af7f00205865029ce.output` — Agent F full audit
- `tasks/aed5929159d2ce7e6.output` — Agent G 4-tier post-impl test plan
