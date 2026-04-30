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

## 7. When to stop

The loop completes when:
- Every row in §6 is ✅ or 🛑 (escalated to operator with rationale).
- OR the operator pauses via `/loop` cancel.
- OR three consecutive iterations produce no progress (then escalate
  with a rationale doc and stop).
