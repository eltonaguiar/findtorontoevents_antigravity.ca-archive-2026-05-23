# Open PR Review — 2026-05-15

**Scope:** All 12 open PRs against `main`.
**Method:** Pulled each PR head locally, computed `merge-base` and true diff sizes against `origin/main` (HEAD `9a565e21`), inspected actual file content (not just the GitHub MCP file-list summary, which paginates at 30 files).
**Reviewer:** Copilot agent on `copilot/review-open-prs-impact`.

---

## TL;DR — verdict matrix

| PR | Title | Verdict | Blocker |
|----|-------|---------|---------|
| #1049 | docs: 36 test failures root-cause | ✅ Merge | none |
| #1050 | fix(tests): unblock 32/36 tests | ✅ Merge | none — verify CI |
| #1037 | feat(crypto): BTC UTC-hour death-zone filter | ✅ Merge | none — verify CI |
| #1041 | docs: Grok eval + Section 21 | ✅ Merge | none |
| #1042 | docs: Grok Part-2 PR bodies | ✅ Merge after #1041 | retarget `main` |
| #1032 | docs(kimi-archive): read-only Kimi bundle | ✅ Merge | none |
| #1045 | feat(M-008/M-021): COT pub-lag + MATCH gate | 🟡 Dig | still draft; verify friction proxy |
| #1027 | feat(crypto): SHORT direction bias | 🟡 Dig | **Wire-Up Rule violated + double-count + stale branch** |
| #1029 | fix: disable 12 toxic systems + 3 symbols | 🟡 Dig | **Mutation-Before-Kill protocol + stale branch** |
| #1030 | fix(audit): Mercury2 P0.1 + P0.2 | 🔴 Rework | **stale branch (1957 files diff vs main)** |
| #1026 | feat: Phase J banner + Kilo P0 + recalibration | 🔴 Close + re-roll | **stale branch + kitchen sink** |
| #1052 | feat(safety): protocol_state + safety_status + slippage_validator | 🔴 Rework | **placeholder string for `safety_status.py`, missing `slippage_validator.py`** |

---

## Critical finding (applies to #1026, #1027, #1029, #1030)

These four PRs have **no merge-base with `origin/main`**. `git merge-base FETCH_HEAD prNNNN` returns empty — they were branched from a divergent history (either a long-lived fork point or a force-pushed `main` that has since been rewritten). Concrete diff sizes vs current `main`:

| PR | files | insertions | deletions |
|----|------:|-----------:|----------:|
| #1026 | 1,954 | 998,657 | 1,088,854 |
| #1027 |   375 |  177,116 |   120,450 |
| #1029 |   374 |  177,058 |   120,452 |
| #1030 | 1,957 |  993,268 | 1,087,208 |

Even PR #1029 — which advertises a one-file `kill_list.json` change — would rewrite **374 files / 177K LOC** if merged via squash because of the history mismatch. None of these can be merged as-is. Each must be rebased onto current `main` (or have its real intent re-applied on a clean branch from `origin/main`) before they're mergeable.

PR #1045 (base `0e5f07eb`, true diff 5 files / 802 LOC) and PR #1052 (base `95b74d10`, true diff 2 files / 440 LOC) are correctly based; their GitHub-reported numbers match reality.

---

## Per-PR verdicts

### ✅ #1049 — docs: 36 pre-existing test failures (`docs/test-debt-analysis-2026-05-15`)
Pure markdown. Captures root-cause: multi-agent commits added admission-time guards to `audit_trail/quality_gates.py` without test updates. Unblocks #1050. **Merge.**

### ✅ #1050 — fix(tests): conftest envs + cost-gate scope fix
Two-file surgical change:
- `tests/conftest.py` — `os.environ.setdefault` for 7 guard envs (`TRANSACTION_COST_GATE_DISABLED`, `FOREX_SHORT_ONLY_GATE_DISABLED`, `CRYPTO_HIGH_CONF_GUARD_ENABLED`, `DRIFT_PAUSE_GATE_ENABLED`, `BTC_BEAR_LONG_REJECT`, `ML_CRYPTO_PRED_LONG_REJECT`, `CRYPTO_UTC_HOUR_FILTER`).
- `audit_trail/quality_gates.py` — transaction-cost gate now only fires when `pnl_pct`/`net_pnl_pct`/`unrealized_pnl_pct` is set (i.e. a *closed* pick). Behind `TRANSACTION_COST_GATE_DISABLED=1` kill-switch.

The scope fix is correct: `apply_costs_to_pick` defaults `gross_pnl=0.0` and returns `cost_cleared=False`, blocking every prospective pick at admission. Cost-clearance is a closed-pick verdict. Closes 32 of 36 failures. **Merge after CI green.**

### ✅ #1037 — feat(crypto): BTC UTC-hour death-zone filter
- `alpha_engine/btc_hour_filter.py` (87 LOC) — `BTC_HOUR_PENALTIES = {8: -12, 9: -12, 22: 5}`, fail-open on missing/malformed timestamps, strips `BINANCE:`/`COINBASE:` prefixes.
- Wired into `alpha_engine/score_booster.run_score_booster` via try/except sidecar (Wire-Up Rule satisfied). Score clamped to `[0, 100]`.
- 85 LOC of tests covering Binance prefix, ISO/epoch timestamps, fail-open path, non-dict input.
- Bonus: `tests/test_dashboard_payload_contract.py` (254 LOC) — schema-drift detection for `audit_dashboard/data/dashboard_data.json`. Defensive against the recurring null-payload bug class. Already pinned to a baseline hash + soft-fails on drift.

Evidence cited (08-09 UTC = 18.2% WR, 22 UTC = 61.2% WR) matches the `feedback_clean_data_symbol_wr` stored memory. **Merge after CI green.**

### ✅ #1041 / #1042 — Grok evaluation + Section 21/21.7 (docs)
- #1041 adds `reports/grok_evaluation_2026-05-15.md` + Section 21 of `MASTER_ACTION_PLAN_2026-05-15.md` (Sections 1-20 immutable).
- #1042 stacks on #1041 with Part-2 PR bodies + Section 21.7. **Retarget base to `main` after #1041 lands** (currently `docs/grok-evaluation-2026-05-15`).

### ✅ #1032 — Kimi protocol archive
Read-only archive of the 27-file Kimi bundle that originated PRs #1017-#1022 (all closed unmerged per 3/3 swarm-consensus rejection). Preserves source so future agents can re-roll smaller wired versions. Zero production risk. **Merge.**

### 🟡 #1045 — COT 3-day pub-lag + MATCH gate (M-008/M-021)
Still **draft**. True diff:

| file | + |
|------|--:|
| `alpha_engine/config.py` | 11 |
| `audit_trail/quality_gates.py` | 35 |
| `reports/MASTER_ACTION_PLAN_2026-05-15.md` | 2 |
| `tests/test_cot_lag_corrector.py` | 218 |
| `tools/cot_lag_corrector.py` | 536 |

Verified:
- Imports `check_cot_gate` from `tools.cot_lag_corrector` at `audit_trail/quality_gates.py:5426-5427` (correct wire-up).
- Stored memory said this gate already exists on `main` — **NOT TRUE on current `main` HEAD `9a565e21`**: `grep cot_lag_corrector audit_trail/quality_gates.py` returns nothing. The memory was forward-looking. #1045 is the first wiring.
- Targets the look-ahead-biased `multi_asset_cot` signal (claimed PF=21.86 / WR=94.1% on dashboard). 3-calendar-day CFTC pub-lag + `commercial_net * speculator_net < 0` MATCH verdict + Bailey-López de Prado friction-adjusted DSR (8% round-trip, n_trials=500).

To verify before merge:
1. Body claims gate is shadow-by-default — confirm `COT_MATCH_GATE_ENABLED` defaults `0`/unset in code, not just env.
2. Friction proxy (8%) is conservative; verify it matches the DSR calc referenced in `MASTER_ACTION_PLAN_2026-05-15.md`.
3. Wait for author to mark "ready for review".

### 🟡 #1027 — CRYPTO SHORT direction bias (+25% SHORT / −25% LONG)
**Three problems** found on close read:

1. **Wire-Up Rule violation.** `alpha_engine/direction_bias.py` is imported nowhere in the production pick/score path. Grep result on PR head: only `tests/test_direction_bias.py` imports it. No `score_booster`, `production_scanner`, `quality_gates`, `smart_picks_engine`, or `dashboard_generator` call. Repo rule (`AGENTS.md`):
   > New integration modules must include at least one caller in the production pick-generation or scoring path — or be explicitly labeled opt-in with a wiring plan.

2. **Double-count with existing SHORT bonus.** `alpha_engine/score_booster.py:1167-1188` on current `main` already runs a "SHORT direction edge bonus" (+3 score, "proven 38.7% WR edge"). PR #1027 proposes +10/-5 score + ±25% position sizing. Without dedup these stack on the same pick.

3. **Stale branch.** 375 files / 177K LOC diff vs `main`; no merge-base.

The module itself is clean (146 LOC, 80 LOC tests, correct case-handling, summary helper). Path to merge: rebase, gate behind `CRYPTO_SHORT_BIAS_ENABLED=0` env, wire into `score_booster` *and* delete the existing 38.7%-WR bonus block to avoid double-count, ship as opt-in sidecar per Wire-Up Rule.

### 🟡 #1029 — disable 12 toxic systems + 3 toxic symbols
**Two problems:**

1. **Mutation-Before-Kill protocol gate.** `AGENTS.md`:
   > Do not expand `BLOCKED_SOURCE_SYSTEMS` without `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` and `docs/MUTATION_THREE_AXIS_PROTOCOL.md` (export closed CSV → `python tools/mutation_analysis.py`).

   PR body cites `ASSET_CLASS_DEEP_ANALYSIS_REPORT.md` + `algorithm_performance_analysis.json` but no per-strategy mutation CSV. MATICUSDT (553 trades / 0 wins) is unambiguous; the 11 learning-scan factors (n=266-349, WR 3-9%) deserve the protocol. ICPUSDT (148 trades / 29.1% WR / −0.231% avg) is borderline — 29% WR with negative expectancy could mutate into a SHORT-only winner.

2. **Stale branch.** 374 files / 177K LOC diff vs `main`; no merge-base.

Consumers of `kill_list.json`: `alpha_engine/auto_tuner.py:205-239`, `alpha_engine/kimi_inverse_scanner.py:615-648`, `alpha_engine/isolated_signal_integrator.py:118-665`, `alpha_engine/cross_asset_edge_discovery.py:1804`. So the entries do flow through to production gating once merged.

Path to merge: rebase onto `main`, ship MATICUSDT row alone now (safe), defer the 11 strategy kills + KASUSDT/ICPUSDT pending mutation analysis.

### 🔴 #1030 — Mercury2 P0.1 + P0.2 (deploy missing JS + parity test)
**Real intent is good but branch is broken.** P0.1 (add `ftp_upload` calls for `money_ready_filter.js` / `hc_filter.js` / `validation_metrics.js` to `.github/workflows/audit-dashboard.yml`) and P0.2 (`tests/test_dashboard_payload_contract.py`) are both correct and self-contained — these JS files are referenced in `audit_dashboard/template.html` lines 2287+18037 but were never in the FTP upload list, so live `/audit` 404s.

But the branch is 1957 files / 993K LOC vs main with no merge-base. Same divergent history as #1026. Path to merge: re-roll on a clean branch off `origin/main` containing only the workflow change + payload-contract test (P0.2 is also in #1037 — pick one).

### 🔴 #1026 — Phase J banner + Kilo P0 + score-booster recalibration
**Close + re-roll.** Three legitimate intents buried in a 1954-file kitchen sink:
1. Phase J ML-calibration sticky banner on `/audit` (template.html).
2. `alpha_engine/score_booster._calibrate_confidence` per-asset-class penalty/reward.
3. Revert Kilo Code's `_compute_consensus_score(pick)` call in `quality_gates.py:5865` that crashed `passes_smart_gate` with `NameError`.

Body confirms the Kilo P0 was the actual production bug. But the branch is on a divergent history (no merge-base) and ships ~24 generated-data JSON files + 5 unrelated `.claude/skills/tv-*` markdown drops. **Author's own PR #1049 documents that this branch is what surfaced the 36 test failures.** Close, re-roll as 2-3 surgical PRs on `origin/main`.

### 🔴 #1052 — protocol_state + safety_status + slippage_validator (Path 2 from #1026)
**Botched cherry-pick.** PR body claims 940 LOC scaffolding for 3 files. Reality:

| file | claim | reality |
|------|-------|---------|
| `audit_trail/protocol_state.py` | 438 LOC | ✅ 439 LOC, real |
| `audit_trail/safety_status.py` | 265 LOC | ❌ **1 line: the literal string `"the full safety_status.py content (265 lines from the read)"`** |
| `audit_trail/slippage_validator.py` | ~240 LOC | ❌ **missing from PR entirely** |

Verified by running `git show pr1052:audit_trail/safety_status.py` — exact placeholder output. The real 264-line `safety_status.py` and 235-line `slippage_validator.py` exist in PR #1026's branch and can be copied over.

`protocol_state.py` itself is clean: BLOCKED → REHAB → OOS_READY → SHADOW → LIVE_MICRO → LIVE_SCALE → KILL state machine, JSON persistence at `audit_dashboard/data/protocol_state.json`, demo block reads `dashboard_data.json::hf_stats.by_asset_class` to bootstrap. But importing `safety_status` would yield a `SyntaxError` (it's not valid Python).

Path to merge: author pastes the real `safety_status.py` content + adds `slippage_validator.py` + adds at least one production caller per Wire-Up Rule (currently no caller — `quality_gates.py` / `score_booster.py` / `production_scanner.py` don't import any of the three).

---

## Recommended merge sequence

1. **#1049** → **#1050** — unblock CI for everything else.
2. **#1041** → **#1042** ; **#1032** — docs.
3. **#1037** — BTC hour filter (smallest production-affecting change, cleanest sidecar).
4. **#1045** — when author lifts draft + items above are addressed.
5. **#1029** — rebase, ship MATICUSDT row only; defer rest until mutation analysis.
6. **#1027** — rebase, add wire-up, dedup the existing 38.7%-WR SHORT bonus.
7. **#1030** — re-roll as workflow-only PR off current `main`.
8. **#1052** — paste real `safety_status.py`, add `slippage_validator.py`, add caller.
9. **#1026** — close, re-roll 3 surgical PRs.

## Memory updates to file (separate task)

- Stored COT-gate memory (`tools/cot_lag_corrector.py` already wired at `quality_gates.py:5407-5440`) is **forward-looking, not current**. On `main` HEAD `9a565e21` the file does not exist and the import is not present. PR #1045 is the actual wiring PR.
