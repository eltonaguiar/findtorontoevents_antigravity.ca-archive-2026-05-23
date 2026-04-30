# 2026-04-30 — Remaining Action Items + Multi-AI Feedback Request

This doc consolidates **all open follow-ups from the 2026-04-30 session**
into a single ranked queue for the next autonomous loop. Every item has:
acceptance criteria, risk classification, target file(s), and a
prerequisite chain so the loop never picks up an item whose dependency
isn't ready.

**Authoritative ordering:** the table at section 6 is the single source of
truth — the loop should walk it top-down. Section 4 has the unranked
backlog with technical detail; section 5 enumerates the multi-AI feedback
prompt to use before starting any item.

## 1. Context

Session 2026-04-30 shipped 6 sequenced PRs (#543–#548) that closed the
"no LONG_TERM Timeframe on EQUITY" complaint. All merged. Empirical
verification of impact lands once the next dashboard cron rebuilds
(within 1 hour of merge timestamp 20:12 UTC).

The remaining work falls into three buckets:

- **Bucket A — Verification follow-ups** (do these FIRST; no merge work)
- **Bucket B — Small UI / CI tweaks** (each ≤2 files, ≤30 minutes)
- **Bucket C — Phase 2-6 of Cursor's Audit Concepts plan** (each ≥1 PR)

## 2. Decision rules for the autonomous loop

The loop should **only** pick up an item if all of these are true:

1. The item is in the queue at section 6 below, ordered.
2. Its `prerequisites` column is empty OR every prerequisite is marked
   ✅ in this same doc (the loop updates this doc as items finish).
3. No more than **one item from Bucket C** is in flight at a time
   (Cursor's plan explicitly says scoring/gate enforcement is gated on
   evidence accruing — don't stack Phase 3 + Phase 5 simultaneously).
4. Every item PR follows the established session pattern:
   - branch off latest `main`
   - per-PR `updates/<date>-<short-name>.md` doc co-shipped
   - tests added / extended
   - `safe_push.sh` for any auto-commit workflow
   - Wire-Up Rule honored: opt-in flag if not yet wired to a production
     caller, OR explicit wiring plan in the PR body

## 3. Verification before code (Bucket A)

These run BEFORE the loop touches code. They convert the "expected
benefits" claims from this session into observed reality. No PR
follows; the loop just records findings under
`reports/POST_MERGE_VERIFICATION_<date>.md`.

| ID | Verification | How to verify | Pass criterion |
|----|---|---|---|
| **V1** | UEPS picks reach `active_picks.json` | `python -c "import json; d=json.load(open('alpha_engine/data/active_picks.json')); print(sum(1 for p in d.get('active_picks', d if isinstance(d,list) else []) if (p.get('id','').startswith('ueps_') or p.get('pick_type')=='long_term_value')))"` after next 4-hour cron | ≥1 row tagged `ueps_*` OR `pick_type=long_term_value` |
| **V2** | Existing closed equity picks reclassify to POSITION | `tools/asset_class_edge_audit.py` after dashboard rebuild | EQUITY × POSITION row count > 0 in the recent-window table |
| **V3** | TradingAgents emitter dormant when flag off | `python -m alpha_engine.tradingagents_emitter --dry-run` | "TRADINGAGENTS_EMITTER_ENABLED: OFF" + zero file writes |
| **V4** | Penny skyrocket cron wired | `gh workflow list --json name | jq '.[] | select(.name | test("Penny Skyrocket"))'` | workflow returned; not disabled |
| **V5** | PEAD cache persists across runs | After 2 alpha-engine-live cron cycles: `git log --oneline -- data/earnings/ \| head -5` | At least one auto-commit landed touching `data/earnings/` |
| **V6** | Concept taxonomy stamps on every pick | `python -c "import json; d=json.load(open('audit_dashboard/data/dashboard_data.json')); active=d['picks']['active']; print(f'tagged: {sum(1 for p in active if \"concept_family\" in p)}/{len(active)}')"` | 100% coverage on `picks.active` |
| **V7** | BOND credit-spread emits | After next bond-agent cron: `python -c "import json; d=json.load(open('non_crypto_agent/data/bond_picks.json')); print(sum(1 for p in d.get('picks',[]) if p.get('strategy')=='bond_credit_spread_mean_reversion'))"` | ≥1 pick (modulo signal-availability — if 0, log diagnostic, don't fail) |

## 4. Action-item backlog (unranked detail)

### B1 — "LONG-TERM" timeframe dropdown alias
- **Files:** `audit_dashboard/template.html` (one `<option>` add), `audit_dashboard/hc_filter.js` (one mapping)
- **What:** Add a "Long-Term (1y+)" option to the `<select id="f-timeframe">` dropdown that filters by `pick_type=long_term_value` rather than the system enum POSITION. Pure UI alias.
- **Risk:** LOW (additive UI option).
- **Tests:** Optional — UI only.
- **Prereqs:** None (PR #545's classifier already maps the picks).

### B2 — Asset-Class × Timeframe grid panel (Codebuff Commit 4)
- **Files:** `audit_trail/dashboard_generator.py` (new payload aggregation), `audit_dashboard/template.html` + `audit_dashboard/dashboard_enhancements.js` (new render)
- **What:** Render a 4×4 grid (CRYPTO/EQUITY/FOREX/BOND × SCALP/INTRADAY/SWING/POSITION) with active-pick counts per cell + "⚠ empty lane" tooltip on zero cells.
- **Risk:** LOW (additive panel; no behavior change).
- **Tests:** Playwright snapshot for the grid render; pytest for the aggregation.
- **Prereqs:** None.

### B3 — Freshness watchdog `empty_timeframe_lanes` extension (Codebuff Commit 5)
- **Files:** `tools/generate_asset_class_freshness_report.py` (extend schema)
- **What:** Add an `empty_timeframe_lanes` list to the daily artifact identifying (asset_class, timeframe) cells with 0 active picks over the trailing 24h.
- **Risk:** LOW (warn-only artifact).
- **Tests:** Extend `tests/test_asset_class_freshness_report*.py`.
- **Prereqs:** B2 lands first OR is in flight (so the human-facing rendering exists when the alert fires).

### B4 — Cursor Phase 2: Concept Producer Wiring + Feature Flags (Audit Concepts plan)
- **Files:** `audit_trail/dashboard_generator.py` (concept registry + JSON_PICK_SOURCES audit), config / env (staged feature flags `TAXONOMY_EMISSION`, `CONCEPT_SCORING_SHADOW`, `CONCEPT_GATE_ENFORCE`), `alpha_engine/concept_registry.py` (new)
- **What:** Centralize the source-system → concept-family map into a registry module. For each concept path declare either "wired now" or "explicit opt-in" with a wiring plan target. Add feature-flag rollout gate per Cursor's Phase 2.5.
- **Risk:** MEDIUM (touches the hot pick-loading path).
- **Tests:** Registry unit tests + a CI gate that fails if a new `JSON_PICK_SOURCES` entry has no concept mapping.
- **Prereqs:** PR #548 ✓ merged.

### B5 — Cursor Phase 3: Concept-Aware Scoring (skyrocket reconciliation)
- **Files:** `alpha_engine/elite_scorer.py` (re-enable the skyrocket boost guarded by a forward-test-n>=30 win-rate check), `alpha_engine/concept_scorer.py` (new shared module), `audit_trail/quality_gates.py` (consistent treatment of concept-tagged rows)
- **What:** Reconcile the skyrocket inconsistency (dashboard ML enrichment tags it; elite_scorer's contribution was disabled per `alpha_engine/elite_scorer.py:2547` comment). Add bounded scoring modifiers per concept family with explainability fields.
- **Risk:** HIGH (changes scoring; must ship default-OFF behind shadow flag for ≥7 days).
- **Tests:** New `tests/test_concept_scorer_*.py`; pre/post score-distribution capture per Cursor's Phase 0 baseline.
- **Prereqs:** B4 lands first AND has been on production for ≥48h (evidence accrual rule).

### B6 — Cursor Phase 5: Concept UI Chips & Filters
- **Files:** `audit_dashboard/template.html` (filter chips), `audit_dashboard/hc_filter.js` (concept-aware filter logic)
- **What:** Surface `concept_family` on /audit as filter chips + concept-level WR/PF aggregation snippets pulled from existing payload stats. Read-only; no client-side computation invented.
- **Risk:** LOW.
- **Tests:** Playwright smoke for the chip render + filter behavior.
- **Prereqs:** B4 lands first (concept_family must be in the payload schema).

### B7 — CFTC COT (Commitments of Traders) live-wire
- **Files:** `tools/cftc_cot_fetcher.py` (set `CFTC_COT_FETCHER_ENABLED=1` in the relevant cron workflow), `alpha_engine/cot_strategies.py` (existing scaffold from PR #526), JSON_PICK_SOURCES entry
- **What:** Flip the scaffold from default-OFF to default-ON behind a 14-day shadow run. Provides FOREX/COMMODITY/FUTURES extreme-positioning signal.
- **Risk:** MEDIUM (new emitter on three asset classes).
- **Tests:** Existing PR #526 test suite + live-cron monitoring.
- **Prereqs:** Verification V7 passes (BOND credit-spread emitting confirms the workflow-env-flag pattern works in production).

### B8 — Gemma4-cloud's PR-3: Kill-switch leak verification + fix
- **Files:** `alpha_engine/isolated_signal_integrator.py` (suspected bypass)
- **What:** Verify Gemma4's claim that 2 post-kill picks leaked through `isolated_signal_integrator.py`. If verified, patch the bypass; if not, document the false alarm.
- **Risk:** UNKNOWN (must verify before patching).
- **Tests:** New test that constructs a synthetic killed-strategy pick and asserts the integrator rejects it.
- **Prereqs:** None.

### B9 — TradingAgents emitter wire-in PR
- **Files:** `alpha_engine/long_term_pick_contract.py::emit_long_term_picks` (call `apply_to_picks` from `alpha_engine.adversarial_debate` before final picks.json write)
- **What:** Connect PR #543's adversarial debate sidecar to the UEPS emitter as a 14-day shadow run. Logs only, no filtering.
- **Risk:** LOW (default-off via env flag).
- **Tests:** Shadow-mode tests already exist; add a new integration test for the emitter call site.
- **Prereqs:** Verification V1 passes (UEPS picks reach active_picks).

### B10 — UEPS scoring KPI panel
- **Files:** `audit_trail/dashboard_generator.py` + `audit_dashboard/template.html`
- **What:** Add a KPI panel showing UEPS-only WR/PF/sum-pnl after n>=10 closes, separate from the broader EQUITY panel. Lets the operator validate UEPS as a distinct strategy.
- **Risk:** LOW (read-only aggregation).
- **Tests:** Pytest for the aggregation; Playwright snapshot.
- **Prereqs:** Verification V1 passes; n>=10 UEPS closes accrue (likely 1-2 weeks).

## 5. Multi-AI feedback prompt template

Before starting any item in section 4, run this prompt against **at
least 2** of: FreeBuff (GLM), Codebuff, OpenCode/DeepSeek, Roocode/Grok,
Gemma4-cloud, GitHub Copilot. Capture each AI's reply verbatim into
`reports/feedback/<item-id>-<ai-name>-<date>.md`. Apply consensus
deltas before writing code.

> **Prompt** (substitute `<ITEM>` with the item ID + title from section 4):
>
> Review action item `<ITEM>` from
> `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` in the
> `findtorontoevents_antigravity.ca` repository. Verify:
>
> 1. Are the proposed file paths the right hook points? Open them and
>    confirm; cite line numbers where the change applies.
> 2. Does the PR plan respect the project's Wire-Up Rule
>    (`CLAUDE.md`)? If the item adds an integration without a production
>    caller, flag it.
> 3. Are the prerequisites correctly identified? If you can name a
>    blocker the doc missed, surface it.
> 4. Is the test plan reasonable? Is there an existing test file to
>    extend (reuse-existing) instead of creating a new one?
> 5. Is the risk classification accurate? Cite specific code that
>    moves the risk up or down.
>
> Reply in 4 sections:
> A. Confirmed assumptions
> B. Surfaced contradictions / blockers
> C. Recommended deltas to the action-item doc
> D. Net verdict: ready-to-ship / needs-rewrite / blocked-by-X

## 6. Authoritative queue (loop walks this top-down)

| Order | ID | Title | Risk | Prereqs (must be ✅) | Status |
|------:|---|---|---|---|---|
| 1 | V1 | UEPS picks reach active_picks | n/a | merge of #547 ✓ | ⏳ pending next 4h cron |
| 2 | V2 | Equity reclassify to POSITION | n/a | dashboard rebuild | ⏳ pending next hourly cron |
| 3 | V3 | TradingAgents dry-run dormant | n/a | merge of #544 ✓ | ⏳ pending |
| 4 | V4 | Penny skyrocket cron wired | n/a | merge of #546 ✓ | ⏳ pending |
| 5 | V5 | PEAD cache persists | n/a | merge of #545 ✓ + 2 cron cycles | ⏳ pending ≥4h |
| 6 | V6 | Concept taxonomy 100% coverage | n/a | merge of #548 ✓ | ⏳ pending next dashboard rebuild |
| 7 | V7 | BOND credit-spread emits | n/a | merge of #545 ✓ + next bond-agent cron | ⏳ pending |
| 8 | B1 | LONG-TERM TF dropdown alias | LOW | none | 🟢 ready |
| 9 | B2 | Asset-Class × TF grid panel | LOW | none | 🟢 ready |
| 10 | B3 | Freshness empty_lanes ext | LOW | B2 in flight | 🟢 ready (after B2 starts) |
| 11 | B4 | Cursor Phase 2 concept registry | MED | #548 ✓ | 🟢 ready |
| 12 | B8 | Kill-switch leak verify | UNK | none | 🟢 ready |
| 13 | B9 | TradingAgents wire-in (shadow) | LOW | V1 ✓ | ⏳ blocked on V1 |
| 14 | B10 | UEPS KPI panel | LOW | V1 ✓ + n≥10 closes | ⏳ blocked on accrual |
| 15 | B7 | CFTC COT live-wire | MED | V7 ✓ | ⏳ blocked on V7 |
| 16 | B5 | Cursor Phase 3 scoring | HIGH | B4 ✓ + 48h soak | ⏳ blocked on B4 |
| 17 | B6 | Cursor Phase 5 UI filters | LOW | B4 ✓ | ⏳ blocked on B4 |

The loop walks rows 1-7 (verification) every iteration first, marks ✅
where applicable, then picks the highest-`Order` row whose status is
🟢 ready. One in-flight item from Bucket C at a time (rule §2.3).

## 6.5. External-AI cross-check log (validated 2026-04-30 ~20:18 UTC)

When external AIs (Grok, Codebuff, FreeBuff, etc.) submit cross-reference
audits of the live dashboard, the loop should validate their specific
claims against current state BEFORE adding their items to the queue.
Many external audits work from **stale dashboard snapshots** (the public
dashboard rebuilds hourly, but external sessions may quote a snapshot
from days earlier). The loop must distinguish "stale concern" from
"real new finding".

### Grok cross-reference (received 2026-04-30 ~20:15 UTC) — empirical validation

| Grok claim | Empirical reality (validated against `audit_dashboard/data/dashboard_data.json` 2026-04-30) | Verdict |
|---|---|---|
| "n=0 active equity picks" | 4 active EQUITY picks: AMD (rs-breakout-scout, INTRADAY), AMZN (mtf-align-scout, INTRADAY), PEP (stocks_ema_golden_cross, SWING), LLY (smart_money_accumulation, SWING) | ❌ STALE |
| "UEPS path NOT producing visible output" | `ueps_picks.json` fresh @ 2026-04-30T17:02 UTC, n_long=30 (ADBE/QCOM/META/PYPL/HD/MSFT/MA/XOM/CRM/GOOG…). PR #547 (active_picks sync) merged 20:12 UTC; next 4h cron at ~23:15 UTC will surface them on the main /audit table | ❌ PARTIALLY STALE — UEPS *generation* working; *active-table sync* fixed in PR #547 (just merged); next cron will resolve. |
| "1,860 affected picks need re-resolve" | Per `reports/re_resolve_dry_run_2026_04_30.md`: actual scope **73 picks**, 13.7% flip rate. The 1,860 number came from an earlier draft. | ❌ STALE NUMBER |
| "Resolver bug still blocking Forex/Commodity" | PR #531 shipped; A/B replay measured 13.7% flip; verdict REJECTED on unachievable non-JPY PF≥5 bar (panel itself flagged that bar suspicious). Empirical: JPY pair PF 2.08 OUTPERFORMS non-JPY 1.41. Renegotiation queued (drop non-JPY 5.0→1.5). | ⚠️ MISCHARACTERIZED — the resolver isn't "still blocking"; the project is in threshold-renegotiation phase, not bug-fix phase. |
| "kimi_riseoftheclaw / luxalgo_confluence edge-delivery validation needed" | Already validated 2026-04-30 ~04:00 UTC: kimi ~294/wk vs 30/wk target; luxalgo ~588/wk vs 110/wk target. Both well above. | ❌ STALE — already verified PASS earlier today |
| "Vol-target Kelly sidecar (PR #527/#533) not yet shadow-started" | TRUE. Default-off pending 14-day shadow. Tracked in our queue at row 13 (B9 prerequisite path). | ✅ REAL — already in queue |
| "Full 5-stream consensus weighting not wired" (qwen3.5 audit flag) | TRUE. PR #527 description claims 5-stream but code uses `realized_vol_pct` only. | ✅ REAL — already in 04:00 UTC backlog |
| "FOREX non-JPY threshold renegotiation 5.0→1.5" | TRUE. Already in 04:00 UTC update as queued action. | ✅ REAL — already tracked |
| "ETF source diversification (86.8% kimi concentration)" | TRUE. Real risk. | ✅ REAL — add to queue (NEW B11) |
| "CFTC COT live-wire" | Already in our queue at row 15 (B7). | ✅ REAL — already in queue |
| "Source-liveness watchdog" | Per `reports/silent_failure_investigation_2026_04_29.md` Fix 4. Design exists, no code yet. | ✅ REAL — add to queue (NEW B12) |
| "Per-class HMM regime detection" | Design specs in `reports/NEXT_SESSION_P0_DESIGN_SPECS_2026_04_29.md`. Local prototype exists; uncommitted. | ✅ REAL — add to queue (NEW B13) |
| "Liquidity / slippage stress test before live" | TRUE. CRYPTO sidecars (#525/#527) lack slippage realism in current backtest. | ✅ REAL — add to queue (NEW B14) |
| "Cross-asset correlation monitor" | TRUE. No monitor exists for cross-class beta shifts when SHORT regime-gate flips. | ✅ REAL — add to queue (NEW B15) |

### Net additions from Grok review

The following items are **genuinely new** and should be appended to the
backlog. They were NOT in §4 / §6 before this validation pass.

#### B11 — ETF source diversification
- **Files:** new emitter (TBD — likely `alpha_engine/etf_*` modules), JSON_PICK_SOURCES entry
- **What:** Reduce kimi 86.8% concentration in the ETF active book by adding ≥1 alternative ETF source. Candidates: SPDR sector-ETF rotation feed, iShares low-vol screen, RAFI factor weights.
- **Risk:** LOW (additive emitter).
- **Tests:** New `tests/test_etf_*.py`.
- **Prereqs:** None.

#### B12 — Source-liveness watchdog
- **Files:** new `tools/source_liveness_watchdog.py`, optional CI workflow
- **What:** Per Fix 4 of `reports/silent_failure_investigation_2026_04_29.md`. Measures source-file modification-time + row-count delta to prevent dashboard-layer false-Severity-1 alerts. Warn-only artifact.
- **Risk:** LOW (warn-only).
- **Tests:** Unit + workflow YAML.
- **Prereqs:** None.

#### B13 — Per-class HMM regime detection
- **Files:** `alpha_engine/risk/regime_filter.py` (uncommitted prototype), `audit_trail/quality_gates.py` (consume)
- **What:** Replace the CRYPTO-only proxy `_is_crypto_bull_regime` with per-asset-class Hidden Markov Model regime detection. Would catch failures like the goldmine_stocks EQUITY 13-LONG-picks-at-0%-WR pattern.
- **Risk:** HIGH (changes gating across all asset classes; default-OFF behind shadow flag for ≥7d mandatory).
- **Tests:** New `tests/test_regime_filter_per_class.py` + pre/post score-distribution capture.
- **Prereqs:** B12 (source-liveness watchdog) — need to detect silent failures before flipping any new gate on.

#### B14 — Liquidity / slippage stress test before any live flip
- **Files:** `tools/slippage_stress_test.py` (new), backtest harness extension
- **What:** Simulate 2× volume-spike scenarios on CRYPTO sidecars (#525, #527) before flipping to live. Currently zero slippage realism in the backtest.
- **Risk:** LOW (offline analysis tool).
- **Tests:** Tool tests + a sample stress run on existing data.
- **Prereqs:** None.

#### B15 — Cross-asset correlation monitor
- **Files:** new `audit_trail/cross_asset_correlation.py`, dashboard panel
- **What:** Daily monitor for cross-class beta shifts when SHORT regime-gate / vol-target sidecars flip on. Detects hedge leakage from CRYPTO into EQUITY/FX.
- **Risk:** LOW (read-only monitor).
- **Tests:** Unit tests for correlation math + Playwright snapshot.
- **Prereqs:** None.

### Gemma4-cloud cross-reference (received 2026-04-30 ~20:20 UTC) — empirical validation

Gemma4 ran a code-architecture review listing 11 specific module paths and
claiming they implement the documented hedge-fund pipeline. **All 11
verified to exist** (`audit_dashboard/ueps_section_renderer.py`,
`audit_trail/pead_strategy.py`, `audit_trail/non_crypto_smart_score.py`,
`alpha_engine/vol_targeted_sizer.py`, `audit_trail/hf_risk_management.py`,
`audit_dashboard/meta_model_trainer.py`,
`audit_dashboard/data/meta_model_weights.json`,
`audit_trail/forward_test_gates.py`, `audit_trail/hf_statistical_rigor.py`,
`audit_trail/auto_rollback_triggers.py`, `audit_trail/kill_list_audit.py`).

**Gemma4 verdict:** "implementation is mature and consistent with the
research summary." No new gaps surfaced beyond the items already in our
queue. The only "new" item (CFTC COT has no `cot_engine` directory) is a
misread — the scaffold is at `tools/cftc_cot_fetcher.py`, tracked here as
B7.

**Net additions from Gemma4 cross-reference: zero.** Confirmatory review.

### Updated authoritative queue (rows 18-22 appended; ordering by risk × prereq-readiness)

| Order | ID | Title | Risk | Prereqs | Status |
|------:|---|---|---|---|---|
| 18 | B11 | ETF source diversification | LOW | none | 🟢 ready |
| 19 | B12 | Source-liveness watchdog | LOW | none | 🟢 ready |
| 20 | B14 | Liquidity / slippage stress test | LOW | none | 🟢 ready |
| 21 | B15 | Cross-asset correlation monitor | LOW | none | 🟢 ready |
| 22 | B13 | Per-class HMM regime detection | HIGH | B12 ✓ + 7d soak | ⏳ blocked on B12 |

The hourly loop will pick these up in the same top-down walk after the
existing rows 1-17 settle. The HIGH-risk B13 (per-class HMM) is gated on
the source-liveness watchdog landing first per the Wire-Up Rule's risk-
ordering principle.

## 7. When to stop

The loop completes when:
- Every row in §6 is ✅ or 🛑 (escalated to operator with rationale).
- OR the operator pauses via `/loop` cancel.
- OR three consecutive iterations produce no progress (then escalate
  with a rationale doc and stop).
