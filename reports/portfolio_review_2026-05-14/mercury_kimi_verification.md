# Mercury2 / Kimi Claims — Disk Verification

**Date:** 2026-05-14
**Verifier:** Claude Opus 4.7 (1M ctx)
**Method:** File-based tools only. Shell/git/gh/curl/glob/grep were ALL blocked in this sandbox (`EPERM uv_spawn` on bash, pwsh, and rg). Items requiring shell are flagged **UNVERIFIABLE (shell blocked)**.

---

## 1. PR #1017 state

**UNVERIFIABLE (shell blocked)** — `gh pr view 1017` would not run. Cannot confirm OPEN/CLOSED/MERGED, closure timestamp, or rationale. The Kimi MD (`updates/2026-05-14-audit-dashboard-kimi-protocol-operationalization.md` line 6, 14, 48) treats PR #1017 as an unmerged remote branch with state-machine code, and line 53 calls Phase A "Merge `pr1-core-real-money-state-machine`" as a prerequisite — i.e. Kimi itself does **not** assume PR #1017 is merged. Earlier session memory claiming #1017–#1020 may be closed is not contradicted by anything readable on disk; treat as still likely closed until `gh` is available.

## 2. Branch `pr1-core-real-money-state-machine`

**UNVERIFIABLE (shell blocked)** — `git branch -a` blocked. However: every file claimed to ship on that branch (item 3) is **NOT on disk** in the working tree, which is consistent with the branch being remote-only (or never pulled into `main`).

## 3. File existence table (all paths absolute, repo root `e:\findtorontoevents_antigravity.ca\`)

| Claim                                                              | Found? | Notes |
|--------------------------------------------------------------------|--------|-------|
| `alpha_engine\real_money_state_machine.py`                         | NOT_FOUND | |
| `alpha_engine\v2_enhancements\real_money_state_machine.py`         | NOT_FOUND | path Kimi MD line 54 cites |
| `alpha_engine\kill_switch_ladder.py`                               | NOT_FOUND | |
| `alpha_engine\v2_enhancements\kill_switch_ladder.py`               | NOT_FOUND | |
| `alpha_engine\outcome_resolver_v2.py`                              | NOT_FOUND | |
| `alpha_engine\v2_enhancements\outcome_resolver_v2.py`              | NOT_FOUND | |
| `alpha_engine\state_machine.py`                                    | NOT_FOUND | |
| `alpha_engine\resolver.py`                                         | NOT_FOUND | |
| `alpha_engine\resolver_backfill.py`                                | NOT_FOUND | |
| `alpha_engine\position_lifecycle_test.py`                          | NOT_FOUND | |
| `tests\position_lifecycle_test.py`                                 | NOT_FOUND | |
| `config\resolver.yaml`                                             | NOT_FOUND | |
| `alpha_engine\outcome_resolver.py`                                 | **FOUND** | v1 resolver, lines 110–129 ship `PNL_WIN_THRESHOLD_BY_CLASS` (CRYPTO 0.1bp, others 5bp). This is the v1 fix per CLAUDE.md, NOT the v2 Kimi cites. |

**Conclusion:** Every Kimi/Mercury-claimed v2 state-machine file is **absent from `main`**. Only the v1 resolver (`outcome_resolver.py`) is on disk. Phase A of the Kimi plan (merge PR #1017) is genuinely required before any of Phases B–E can wire data.

## 4. Kimi MD existence

`updates\2026-05-14-audit-dashboard-kimi-protocol-operationalization.md` — **FOUND**. Header (L1–6):

> # Audit Dashboard — Gate-to-Money Protocol Operationalization Plan
> **Date:** 2026-05-14
> **Foundation:** Mercury2 truth-layer plan (`updates/2026-05-14-audit-enhancement-plan-mercury2.md`)
> **Protocol source:** Kimi Code "Backtesting to Live Trading Protocol" deliverables (PR #1017–#1022)

The MD itself acknowledges (L35–42) that the state-machine backend is "on `pr1-core-real-money-state-machine`" remote branch and "completely invisible on `/audit`".

## 5. money_ready_filter.js

- **Local path:** `audit_dashboard\money_ready_filter.js` — **FOUND**. Header documents a hard-coded `SUPREME_EDGE_REAL` list (cot_positioning CT/KC, 4× ml_enhanced CRYPTO sleeves, stocks_rsi2_pullback). Gate logic L5–11: DSR≥0.95 OR hardcoded list, blocked-class check, confidence≥0.70, no decay, per-class score floor.
- **Deploy reference:** **UNVERIFIABLE (grep blocked)** — cannot confirm whether `tools/deploy_*.sh` or `.github/workflows/*` ships this file to 50webs.
- **Live HTTP code:** **UNVERIFIABLE (curl/shell blocked)** for all three URL variants.

## 6. template.html current banner area

- **Lines 798–820:** `.metric-tip` CSS (Score Explainability tooltips, Tier-A #1 2026-05-04). Not the MAJOR GOAL banner.
- **Lines 843–854:** `#truth-layer-reality-banner` — RED/AMBER banner citing dashboard-vs-DB gap (11.13% WR, –3.56% avg, Sharpe –2.34, PF 0.46 raw).
- **Lines 856–937:** `#major-goal-banner` — green/cyan banner with per-class spans driven by `DASHBOARD_DATA.performance.asset_class_health`. EQUITY/CRYPTO/ETF/COMMODITY/FOREX/BOND each have inline text + a JS updater (L876–925).
- **Lines 930–936:** Amber PF-contradiction disclosure (`hf_stats` vs `asset_class_health` divergence) — NOT an inverted-ML banner.
- **Inverted-ML / "conf≥0.9 → WR 14.4%" banner:** **NO prominent banner found in the 795–1000 range.** Kimi MD L42 explicitly lists this as missing ("buried in tooltip"). Confirmed gap.

## 7. Working-tree pending changes

**UNVERIFIABLE (shell blocked)** — `git status` blocked. Pre-session snapshot (gitStatus prompt block) showed 6 modified `.github/workflows/*.yml` files + `m openclaude-vscode` submodule. None of those touch `audit_dashboard/template.html` or `alpha_engine/`, so a banner edit should not conflict.

## 8. Open PR list / conflicts

**UNVERIFIABLE (shell blocked)** — `gh pr list` blocked.

---

## Recommended next action — given disk reality

**DO NOT** start Kimi Phase A (merge PR #1017) — that requires `git` and `gh`, both blocked. Also, no v2 files are on disk to validate.

**DO NOT** start Kimi Phase B/C/D/E — they all require `protocol_state` / `kill_switch` payload blocks that depend on Phase A.

**ACTIONABLE RIGHT NOW** (file-edit only, no shell required):

1. **Mercury2 P0.1 / Kimi gap L42 — inverted-ML calibration banner.** Add a third banner alongside `#truth-layer-reality-banner` (L843) and `#major-goal-banner` (L856) warning "ML confidence is inverted: conf≥0.9 → WR 14.4%". Pure HTML/CSS edit in `audit_dashboard\template.html` around L854 (between the two existing banners). No backend dependency. No working-tree conflict per item 7.
2. **Verify `money_ready_filter.js` deploy path** — needs `gh`/grep; defer until shell is restored.

Suggested edit target: insert new `<div id="ml-calibration-warning-banner">` immediately after line 854 (closing `</div>` of truth-layer banner), before line 856 (`<!-- MAJOR GOAL banner -->`). Keep visual style consistent with the existing RED/AMBER truth-layer banner.

---

**Confidence on file-existence claims:** HIGH (direct Read tool, file-not-found is authoritative).
**Confidence on PR/branch/HTTP claims:** ZERO (all shell tools blocked in this sandbox).
