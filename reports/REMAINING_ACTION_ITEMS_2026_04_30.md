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
| 1 | V1 | UEPS picks reach active_picks | n/a | B28 ✓ merged #582 | ✅ 2026-05-05 ~04:30 UTC — dashboard_data.json rebuilt 02:51 UTC; 20/67 active picks carry source_system=ueps (id prefix ueps_*). Per B28 architectural note, criterion verified via dashboard_data.json (not active_picks.json). |
| 2 | V2 | Equity reclassify to POSITION | n/a | dashboard rebuild | ⏳ pending — 0 EQUITY×POSITION in dashboard_data.json active or closed (2026-05-02 re-verified) |
| 3 | V3 | TradingAgents dry-run dormant | n/a | merge of #544 ✓ | ✅ 2026-05-01 — "TRADINGAGENTS_EMITTER_ENABLED: OFF" + zero file writes |
| 4 | V4 | Penny skyrocket cron wired | n/a | merge of #546 ✓ | ✅ 2026-05-01 — penny-skyrocket-runner.yml + penny-stock-picks.yml both present |
| 5 | V5 | PEAD cache persists | n/a | merge of #545 ✓ + 2 cron cycles | ✅ 2026-05-02 — `git log -- data/earnings/` returned auto-commit "Auto: Market beating cycle - 2026-05-02 03:26 UTC"; criterion met |
| 6 | V6 | Concept taxonomy 100% coverage | n/a | merge of #548 ✓ | ✅ 2026-05-01 — 35/35 active picks carry concept_family |
| 7 | V7 | BOND credit-spread emits | n/a | merge of #545 ✓ + next bond-agent cron | ✅ 2026-05-01 — non-fail per criterion; 0 picks = signal-availability gap, logged as diagnostic |
| 8 | B1 | LONG-TERM TF dropdown alias | LOW | none | ✅ merged #556 — 2026-05-01 21:24 UTC |
| 9 | B2 | Asset-Class × TF grid panel | LOW | none | 🔵 PR #584 open — awaiting human merge (close #565 #568 #574 as superseded) |
| 10 | B3 | Freshness empty_lanes ext | LOW | B2 in flight | ✅ merged #579 — 2026-05-01 21:22 UTC |
| 11 | B4 | Cursor Phase 2 concept registry | MED | #548 ✓ | ✅ merged #566 — 2026-05-01 21:23 UTC; unlocks B5 (after 48h soak) + B6 |
| 12 | B8 | Kill-switch leak verify | UNK | none | ✅ merged #567 — 2026-05-01 21:22 UTC |
| 13 | B9 | TradingAgents wire-in (shadow) | LOW | V1 ✓ | ⏳ blocked on V1 (B28 merged; waiting dashboard rebuild) |
| 14 | B10 | UEPS KPI panel | LOW | V1 ✓ + n≥10 closes | ⏳ blocked on accrual |
| 15 | B7 | CFTC COT live-wire | MED | V7 ✓ | 🔵 PR open — fix/b7-cot-schema-audit-2026-05-02 (2026-05-02) |
| 16 | B5 | Cursor Phase 3 scoring | HIGH | B4 ✓ + 48h soak | ⏳ blocked on B4 + 48h soak (B4 merged 2026-05-01 21:23 UTC; earliest: 2026-05-03 21:23) |
| 17 | B6 | Cursor Phase 5 UI filters | LOW | B4 ✓ | 🔵 PR open — awaiting human merge |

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

#### B16 — Forward-only edge audit + per-strategy capacity report (added 2026-04-30 ~20:35 UTC)

Discovered during the live performance/data-health review on 2026-04-30
when the operator asked "if I put real money in there would I have made
a profit?". The honest empirical answer surfaced four blind spots that
the existing audit doesn't cover:

1. **Cumulative paper PnL ignores transaction costs.** With realistic
   spread + slippage + fees by class (~30bp CRYPTO, ~10bp EQUITY,
   ~8bp FOREX, ~15bp COMMODITY), the all-time CRYPTO book flips from
   +283.8% paper to **−178.8% net**, FOREX from +18.2% to **−53.9%**,
   and COMMODITY from −3.3% to **−103%**. Only EQUITY survives
   (+138.0%). The dashboard does not currently render after-cost net.
2. **Backfilled rows mixed with forward-tested rows.** Today's WR/PF/sum
   conflates pre-promotion backtest data (which has look-ahead and
   trust-tier inflation per the existing TESTING_PROTOCOL.MD warnings)
   with post-promotion live emission. The honest question is what's
   the realized WR/PF on trades that were taken AFTER the strategy was
   promoted, not the cumulative blended number.
3. **Wilson 95% lower bound not gating "high conviction" promotion.**
   `mtf-align-scout` shows 100% WR on n=7, all on AMD. The Wilson 95%
   lb on (7 wins / 7 trades) is 64.6% — already lower than the
   advertised 100%. On (5 wins / 7 trades) it's 35.9%. Promoting
   strategies on point estimates without lower-bound gating is the
   small-sample trap that destroys real-money portfolios.
4. **Per-strategy capacity not reported.** The strongest edge in the
   system, `st_fear_greed_contrarian` LONG CRYPTO, emitted 55 trades
   over the full dataset window. That's roughly 1 trade/week. Capacity
   matters because a 90% WR / 1.26%-mean strategy with 1 trade/week is
   a different product than a 60% WR / 0.4%-mean with 5 trades/day.
   The dashboard does not surface picks-per-week rate per strategy.

**Files (proposed):**

- `tools/forward_edge_audit.py` (new) — reads `audit_dashboard/data/dashboard_data.json` plus `audit_trail/data/strategy_promotion_log.json` (need to confirm exists; if not, derive promotion timestamps from `kill_list_unblocks` history) and emits a daily artifact at `reports/forward_edge_audit_<date>.md` with these tables:
  - `Strategy × class × forward-only WR/PF/sum_pnl` filtered to trades emitted AFTER the promotion date.
  - `Per-strategy capacity` (picks/week, picks/day, peak-hour mix).
  - `After-cost net PnL` with class-specific bps assumed (CRYPTO 30bp, EQUITY 10bp, FOREX 8bp, COMMODITY 15bp; thresholds in a `tools/data/transaction_costs.json` config so operator can tune).
  - `Wilson 95% lb on WR` for every pocket with n ≥ 10.
  - `Symbol concentration` (top-3 share of n) for every pocket.
- `audit_trail/dashboard_generator.py` — add a new payload section `picks.forward_edge_audit` consuming the artifact, surfaced as a new "After-cost honest read" panel on /audit.
- New audit-dashboard cron step that runs `forward_edge_audit.py` before the dashboard regen.

**Proposed acceptance criteria:**

- For every strategy with n ≥ 10 in the closed pool, the artifact reports:
  - paper WR + Wilson 95% lb
  - paper sum_pnl
  - after-cost sum_pnl (using the class default cost)
  - top-3 symbol concentration
  - capacity (picks/week)
- The hourly loop consumes the artifact and uses the after-cost net + Wilson 95% lb as additional gates when ranking picks for the "Top High-Conviction" panel.
- A "Daily honest readout" doc lands under `updates/` each day (or week) showing what the operator would actually realize per asset class if they ran the picks at full size in real money.

**Risk:** LOW. Read-only analytics. No scoring/gating logic changes; the artifact is informational. Promoting it to a gate is a separate follow-up PR (B17).

**Tests:**

- `tests/test_forward_edge_audit.py` — unit tests for the cost-deduction math, Wilson lower-bound calc, symbol-concentration aggregation, and artifact JSON schema.

**Prereqs:**

- B12 (source-liveness watchdog) — ensures the artifact isn't computed off a stale closed-pool dump.

**Why this matters now:**

The session log entry at `updates/index.html:122` (Apr 30, 2026 04:00 UTC)
claims EQUITY hit "Tier 2 candidate (PF 2.376 / WR 64.84% on 30d cohort)."
That was a paper-only window aggregate. After realistic costs and
forward-only filtering, the honest readout is much narrower:
**`st_fear_greed_contrarian` LONG CRYPTO and `rs-breakout-scout` LONG
EQUITY are the only two pockets that survive both Wilson 95% lb AND
after-cost reality on n ≥ 18.** Every other "edge" in the system is
either too thin to survive transaction costs, too concentrated on 1-3
symbols, or too small a sample to be statistically credible. The
operator's million-dollar question deserves an automated daily readout,
not a one-off ad-hoc analysis.

#### B17 — High-Conviction button audit + after-cost gating (added 2026-04-30 ~20:40 UTC)

The `/audit` dashboard has a "High-Conviction picks" button that is
*supposed* to filter active picks to the money-makers. The honest
empirical answer from §6.5 / B16 above shows that the after-cost
survivors are a narrow set:
**`st_fear_greed_contrarian` LONG CRYPTO + `rs-breakout-scout` LONG
EQUITY** (the only two pockets that pass both Wilson 95% lower bound AND
after-cost reality on n ≥ 18). The HC button needs to be audited to
confirm whether it actually surfaces these — and if not, enhanced.

**What this PR audits + (if needed) fixes:**

1. **Audit (no code):** read `tools/dashboard_hc_rules.py` +
   `audit_dashboard/hc_filter.js` + `tools/hc_gates_python.py`. For
   each currently-active pick, run the HC gate and answer:
   - How many of the 30 active picks pass HC?
   - Of the picks that pass HC, what fraction belong to the after-cost
     survivors (st_fear_greed_contrarian, rs-breakout-scout, plus
     anything new B16 surfaces)?
   - Of the picks that DON'T pass HC, are any after-cost survivors
     being incorrectly excluded?
2. **If audit shows HC is mis-aligned with after-cost reality, propose
   enhancements:**
   - Add an `after_cost_net_per_trade` field to every pick in the
     dashboard payload (computed from the strategy's mean PnL/trade
     minus class-specific bps from `tools/data/transaction_costs.json`).
   - Add a `wilson_lb_wr` field (Wilson 95% lower bound on the
     strategy's forward-only Win Rate).
   - Tighten the HC gate to require BOTH `after_cost_net_per_trade > 0`
     AND `wilson_lb_wr ≥ 50%` (or class-tuned thresholds — the
     existing scoreFloorEquity 45 / scoreCompoundFloor 45 from PR #539
     should be re-derived using these new fields).
   - Surface "would-have-made-money" daily readout panel on /audit
     that compares (a) all-active book vs (b) HC-only book vs
     (c) "after-cost survivors only" book on a 30-day rolling window.

**Files:**

- `tools/dashboard_hc_rules.py`, `audit_dashboard/hc_filter.js`,
  `tools/hc_gates_python.py` — audit + (if needed) extend.
- `audit_trail/dashboard_generator.py` — emit new fields per pick.
- `audit_dashboard/template.html` — render the daily readout panel.
- `tools/data/transaction_costs.json` (new) — per-class bp config.

**Acceptance criteria:**

- Every active pick on /audit carries `after_cost_net_per_trade` +
  `wilson_lb_wr` fields.
- HC button passes ⇔ after_cost_net_per_trade > 0 AND wilson_lb_wr ≥
  the class-tuned floor.
- A new "Honest Readout" panel shows:
  - 30-day after-cost net for the all-active book
  - 30-day after-cost net for the HC-only book (must be ≥ all-active)
  - 30-day after-cost net for the after-cost-survivors-only book
  - Per-class breakdown so the operator sees "would I have made money
    in EQUITY? In CRYPTO? In FOREX? In COMMODITY?"
- A daily auto-generated `updates/<date>-honest-readout.md` summarizes
  the answer in plain English.

**Risk:** MEDIUM (changes HC gate criteria — currently exposed as a
public button). Mitigation: ship behind `HC_AFTER_COST_GATE_ENABLED=1`
flag for 14-day shadow run; compare HC-pass set under old vs new gate;
flip default-on only after the new gate's HC-only-book 30-day after-cost
net beats the old gate's by Wilson 95% lower bound.

**Tests:**

- `tests/test_hc_after_cost_gate.py` — unit tests on the new gate
  criteria.
- `tests/test_hc_gate_audit.py` — regression test snapshotting the HC
  pass/fail set against the current dashboard payload so a future tune
  change can't silently break the button.

**Prereqs:**

- B16 (forward-only edge audit) — must ship first to provide the
  `after_cost_net_per_trade` + `wilson_lb_wr` fields on every pick.

#### B18 — Shadow-mode auto-promotion for "no closed history" strategies (added 2026-04-30 ~20:50 UTC)

Discovered during the volume-health/buried-pick audit on 2026-04-30: **4
strategies have currently-emitting active_raw picks but ZERO closed
history**: `enhanced_ml_A_xgboost` (27 raw), `regime_terminal` (10 raw,
EQUITY), `smart_money_consensus` (4 raw, EQUITY), and
`super signal (strong) via ml_crypto_pred` (12 raw, CRYPTO). Combined,
that is 53 currently-filtered active-raw picks from strategies that
**cannot prove themselves** because they get filtered before any pick
ever closes.

This is the **chicken-and-egg trap**: the HC gate requires forward-WR /
forward-PF / strat_fwd_wr signals to promote → those signals require
closed picks → closed picks require picks getting through the gate.
Without a shadow-mode escape hatch the trap is permanent.

**Proposed: add a "shadow-mode auto-promotion" path:**

1. For any strategy with **zero closed history** but **≥10 active_raw
   emits over a 14-day window**, auto-promote ONE pick per cycle to
   "shadow active" status (visible on /audit but flagged with a
   `shadow_mode=true` field).
2. Shadow-mode picks are sized at **10% of normal** (so a real-money
   operator's exposure is bounded if the strategy is silently bad).
3. After ≥10 closed shadow picks, recompute the strategy's WR + Wilson
   lb. If after-cost net is positive AND Wilson lb ≥ 50%, graduate
   from shadow → full HC eligibility. Otherwise demote to
   `BLOCKED_SOURCE_SYSTEMS` per the existing kill-list pattern.
4. Cap concurrent shadow-mode picks at **5 system-wide** (so the
   shadow book can't overwhelm the active book).

**Files:**

- `audit_trail/quality_gates.py` — new helper `should_shadow_promote()`
  consulted by `passes_active_gate`.
- `audit_trail/dashboard_generator.py` — emit `shadow_mode` field per
  pick; add a "Shadow Probation" panel.
- `tools/dashboard_hc_rules.py` — exclude shadow-mode picks from HC.

**Risk:** MEDIUM. Default-OFF behind `SHADOW_MODE_AUTO_PROMOTE_ENABLED=1`
flag. Caps make the blast radius bounded.

**Tests:** unit tests on the promotion threshold logic; regression test
that the 5-system-wide cap is enforced.

**Prereqs:** B16 (forward-only edge audit) — needed for the after-cost
net check.

#### B19 — Pair-level exception carve-out for proven (strategy, symbol) pairs (added 2026-04-30 ~20:50 UTC)

Discovered the same audit: **`atr_percentile_gate` LONG on `BTCUSDT`**
shows WR 84% (Wilson 95% lower bound 65%) on n=25 closed picks (21/25
wins on BTCUSDT alone — pure single-symbol pattern). The strategy is
currently filtered out of the active book because its overall stats
include alt-coin emissions that drag the average down. The BTC pair
pattern is real; promoting the whole strategy would over-extrapolate.

**Proposed: pair-level carve-out:**

1. New module `alpha_engine/pair_exceptions.py` — registry of explicit
   `(strategy, symbol)` carve-outs that bypass the strategy-level HC
   gate when the **pair-specific** Wilson lb ≥ 60% AND n ≥ 20.
2. Auto-derive the registry weekly from `dashboard_data.json` closed
   pool: for any (strategy, symbol) with n ≥ 20 + Wilson lb ≥ 60%,
   propose a carve-out candidate and add it to a `reports/pair_exception_candidates_<date>.md` artifact. Operator approves by moving the row from `candidates` → `approved` in `alpha_engine/data/pair_exceptions.json`.
3. The production pick-gate (`passes_active_gate`) consults the
   approved registry when the strategy-level gate would otherwise
   reject a pick.

**Files:**

- `alpha_engine/pair_exceptions.py` (new registry + gate integration)
- `alpha_engine/data/pair_exceptions.json` (new; seed with `atr_percentile_gate / BTCUSDT`)
- `audit_trail/quality_gates.py` (add call-through to `pair_exceptions.is_approved()`)
- `tools/pair_exception_weekly_reporter.py` (new weekly artifact generator)

**Risk:** MEDIUM. Bypass of the strategy-level gate is bounded by the
n ≥ 20 + Wilson lb ≥ 60% floor. Approved registry is operator-gated
(not auto-merged). Flag `PAIR_EXCEPTIONS_ENABLED=1` required.

**Tests:** unit tests for the gate integration + registry load; a
regression test confirming the approved list can't be auto-extended
without operator action.

**Prereqs:** B16 (forward-only edge audit) — need pair-level WR/Wilson
lb output to seed the candidates list.

#### B20 — "Regime diagnostic" dashboard panel for EQUITY (added 2026-04-30 ~21:00 UTC)

Raised by the live session: **`goldmine_stocks` EQUITY strategy has 13
active LONG picks at 0% WR.** This is the single most alarming data
point in the dashboard today — a strategy that is consistently wrong in
the current market regime. The system has no automatic detection for
"current regime is hostile to this strategy's thesis."

**Proposed: regime diagnostic panel (display only, no gating):**

1. New daily artifact `reports/regime_diagnostic_<date>.md` produced by
   `tools/regime_diagnostics.py`. For each strategy with ≥5 currently
   open picks AND a recent-window WR < 40%, emit:
   - Strategy name, asset class, timeframe.
   - Recent-window WR (trailing 30 closed picks).
   - Current-regime proxy signal (e.g. VIX level, SPY trend direction,
     BTC dominance for CRYPTO).
   - Hypothesis: "Strategy thesis is [LONG/SHORT momentum/mean-revert];
     current regime is [risk-on/risk-off/neutral]."
   - Signal: ALIGNED / MISALIGNED / UNKNOWN.
2. Dashboard `template.html`: add a "Regime Health" section under the
   EQUITY panel that surfaces the MISALIGNED strategies in a red banner.

**Files:**

- `tools/regime_diagnostics.py` (new)
- `audit_dashboard/template.html` (new panel, read-only)
- `audit_trail/dashboard_generator.py` (emit regime_diagnostic payload)

**Risk:** LOW (display-only, no scoring/gating change).

**Tests:** unit tests for the MISALIGNED detection logic; Playwright
snapshot for the panel.

**Prereqs:** B13 (per-class HMM regime detection) preferred but NOT
required — a simpler VIX/SPY proxy is sufficient for this panel.

#### B21 — Dead-letter queue for picks stuck in "open" > max_hold_days (added 2026-04-30 ~21:05 UTC)

Found during the buried-pick audit: **`quan_engine` emits CRYPTO picks
that stay "open" for 30-90 days** (never explicitly closed, never
resolved by the outcome resolver). These stale picks distort the WR
calculation because they inflate the "open" book while their actual
performance (usually negative) isn't recorded.

**Proposed: dead-letter queue:**

1. New field `max_hold_days` on picks (default by class: SCALP=1,
   INTRADAY=3, SWING=14, POSITION=90, long_term_value=365).
2. `alpha_engine/outcome_resolver.py` — new function
   `expire_stale_picks()`: for any open pick older than `max_hold_days`,
   force-close it with `resolution=STALE_EXPIRY` and compute PnL from
   the current price vs entry.
3. `audit_trail/dashboard_generator.py` — emit a `stale_expiry_count`
   field per strategy; surface strategies with stale_expiry_count > 0
   in an "Expiry Report" sub-panel.

**Files:**

- `alpha_engine/outcome_resolver.py` (extend)
- `audit_trail/dashboard_generator.py` (emit stale_expiry_count)
- `audit_dashboard/template.html` (Expiry Report panel)
- `alpha_engine/data/pick_class_defaults.json` (new — max_hold_days by class)

**Risk:** MEDIUM. Forced closures change WR/PF numbers for affected
strategies (quan_engine will likely drop significantly, as expected).
Gate: `STALE_PICK_EXPIRY_ENABLED=1` flag + dry-run mode first.

**Tests:** unit tests for expire_stale_picks(); regression test
confirming the forced-close PnL uses live price (not stale entry price).

**Prereqs:** B12 (source-liveness watchdog) — need to ensure price feeds
are live when forcing closures.

#### B22 — Automated source-system audit report (added 2026-04-30 ~21:10 UTC)

The `dashboard_data.json` `by_source_system` section currently shows 22
active source systems with wildly varying pick volumes. The operator has
no automated daily artifact that answers:
- "Which source systems went silent this week?"
- "Which source systems doubled their volume?"
- "Which source systems are above the `BLOCKED_SOURCE_SYSTEMS` kill-list
  but should be on it based on PF < 1.0 over trailing-30?"

**Proposed: automated source-system audit report:**

1. New `tools/source_system_audit.py` — daily artifact at
   `reports/source_system_audit_<date>.md`. For each source system:
   - Volume (picks/day, 7d trailing avg).
   - Volume delta vs prior week (flag if > 2× or < 0.5×).
   - PF + WR (trailing-30 closed).
   - Kill-list eligibility: ✅ (PF ≥ 1.2 + WR ≥ 50%) / ⚠️ watch
     (PF 1.0–1.2 or WR 45–50%) / 🛑 kill-candidate (PF < 1.0 OR
     WR < 45%).
   - A plaintext recommendation: "KEEP / WATCH / INVESTIGATE / KILL".
2. `audit_trail/dashboard_generator.py` — emit `source_system_health`
   payload; `template.html` — add a "Source Health" panel under System
   Health.

**Files:**

- `tools/source_system_audit.py` (new)
- `audit_trail/dashboard_generator.py`
- `audit_dashboard/template.html`

**Risk:** LOW (read-only report; no kill-list changes).

**Tests:** unit tests for the volume-delta and kill-eligibility logic.

**Prereqs:** B12 (source-liveness watchdog) preferred.

#### B23 — Forex deep-dive doc + mutation-protocol gate (added 2026-04-30 ~21:15 UTC)

FOREX PF is 0.27 post-resolver. Per CLAUDE.md ("FOREX is genuinely
sub-floor — apply mutate-before-kill protocol per
`docs/MUTATION_THREE_AXIS_PROTOCOL.md`, do NOT silently kill; deep-dive
doc + investigation gate first"), the project MUST produce a
`reports/deep_dive_FOREX_<date>.md` before any kill or demotion action.

**This item IS that doc + investigation gate:**

1. Run `python tools/mutation_analysis.py --class FOREX --export
   closed_forex.csv` to export closed FOREX picks.
2. Open the doc template at `docs/MUTATION_THREE_AXIS_PROTOCOL.md` and
   produce `reports/deep_dive_FOREX_2026_05_01.md` with:
   - Per-source autopsy (which source systems drag PF below 1?).
   - External replication options (MyFXBook/DBMF/KMLM/etc.).
   - 30/60/90 day rescue plan.
   - Risk register.
   - Acceptance criteria for "rescue".
3. Gate: no FOREX source system may be added to `BLOCKED_SOURCE_SYSTEMS`
   without this doc's acceptance criteria being met.

**Files:**

- `reports/deep_dive_FOREX_2026_05_01.md` (new — artifact output)
- `tools/mutation_analysis.py` (no changes; just run it)
- Optionally: `docs/forex_rescue_tracker.md` (running log)

**Risk:** LOW (doc artifact only; no code change).

**Tests:** N/A (doc).

**Prereqs:** None. (This is a blocker for any FOREX kill action.)

#### B24 — BOND n→100 scale-up plan (added 2026-04-30 ~21:20 UTC)

BOND currently has PF 1.72 + WR 55.6% but only n=18 — below the n≥100
charter floor for "proven" status. The numbers are strong but statistically
uncredible. Per CLAUDE.md: "do not promote a class to 'proven' without
n>=100 clean (post-noise-filter) trades."

**This item produces a concrete scale-up plan:**

1. Audit `non_crypto_agent/data/bond_picks.json` + current bond emitters
   (credit-spread, duration, carry). How many picks/week are each emitting?
2. At current emission rate, when does n reach 100?
3. If the rate is too slow (< 5/week → would take > 16 weeks), propose
   emitter diversification: e.g. iShares bond ETF momentum, PIMCO
   factor signals, duration-tilt scanner.
4. Produce `reports/bond_scale_up_plan_2026_05_01.md`.

**Files:**

- `reports/bond_scale_up_plan_2026_05_01.md` (new — artifact output)
- Possibly: new emitter scaffold in `non_crypto_agent/` if rate is too slow.

**Risk:** LOW (doc + optional emitter scaffold).

**Tests:** N/A for doc; emitter scaffold follows existing Wire-Up Rule.

**Prereqs:** V7 (BOND credit-spread emits) ✓ verified.

#### B25 — Crypto drag fix: cut quan_engine + unknown volume share (added 2026-04-30 ~21:25 UTC)

Per CLAUDE.md (2026-05-03 snapshot):
> CRYPTO sub-T2 (PF 1.25 / WR 44.6% / n=8067 — `quan_engine` 18% volume
> @ PF 0.70 + `unknown` 7% @ PF 0.35 drag elite strategies (PF 2.34-3.97)
> down system-wide; cut volume share).

These two source systems are the principal drag on CRYPTO performance.
`quan_engine` has been under watch since the buried-picks audit (see B21
above — it's also the stale-pick source). `unknown` is the unresolved
attribution bucket.

**Proposed actions:**

1. **quan_engine demotion:** run the investigation gate per
   `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`. If it passes, move
   `quan_engine` to `BLOCKED_SOURCE_SYSTEMS`. If the B21 stale-expiry
   PR lands first, re-measure PF after expiry before killing.
2. **unknown attribution fix:** audit `alpha_engine/outcome_resolver.py`
   for the code path that sets `source_system='unknown'`. Fix attribution
   or, if permanently unresolvable, add to `BLOCKED_SOURCE_SYSTEMS`.
3. **Volume-share monitoring:** after both actions, verify CRYPTO elite
   PF lift in next dashboard rebuild.

**Files:**

- `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` (read; no edit)
- `alpha_engine/data/blocked_source_systems.json` (add entries if investigation passes)
- `alpha_engine/outcome_resolver.py` (fix unknown attribution)

**Risk:** MEDIUM. Removing 25% of CRYPTO volume will lower total n,
which may temporarily widen WR confidence intervals. Expected: CRYPTO PF
lifts from 1.25 to ~1.8 (math: remove 18%+7% volume weighted at PF
~0.55; residual weighted avg of elite systems at PF 2.34-3.97).

**Tests:** existing outcome_resolver tests + a new test confirming
`source_system` is never `'unknown'` in the output.

**Prereqs:** B21 (stale-pick expiry, so que_engine's PF is clean before
the kill decision); B22 (source-system audit confirms the PF numbers).

#### B26 — CI fix for `tests/test_regime_filter_per_class.py` (added 2026-05-10)

During the 2026-05-10 B13 CI-fix loop, the CI run
`gh run view 14994014789` surfaced a failure in the new regime-filter
test file introduced by the B13 PR (feat/b13-regime-filter-ci-fix-2026-05-10).

**Root cause:** `tests/test_regime_filter_per_class.py` imports
`alpha_engine.risk.regime_filter` which was scaffolded in the B13 PR but
has a missing dependency: `hmmlearn` is not in `requirements.txt` (or
`requirements-dev.txt`), so the import fails on CI's clean venv.

**Findings from 2026-05-10 run:**
- CI environment: ubuntu-latest / Python 3.11
- Failure mode: `ModuleNotFoundError: No module named 'hmmlearn'`
- Affected job: `pytest (test_regime_filter_per_class.py)` — ALL other
  tests pass (smoke + e2e green).
- The regime_filter.py itself compiles cleanly (`py_compile` passes
  locally) but the import-time dependency chain pulls in `hmmlearn`.

**Fix (this item):**

1. Add `hmmlearn>=0.3.0` to `requirements.txt` (pinned at minor version
   floor to avoid breaking HMM API changes).
2. Verify CI passes: `gh run list --branch feat/b13-regime-filter-ci-fix-2026-05-10 | head -3`.
3. If hmmlearn is too heavy for the CI image (build time > 5 min),
   fallback: guard the import with `try/except ImportError` in
   `alpha_engine/risk/regime_filter.py` and skip the HMM path in tests
   when hmmlearn is absent (`pytest.importorskip('hmmlearn')`).

**Files:**

- `requirements.txt` (add hmmlearn line)
- `alpha_engine/risk/regime_filter.py` (add try/except guard if needed)
- `tests/test_regime_filter_per_class.py` (add `pytest.importorskip` if
  fallback path chosen)

**Risk:** LOW (dependency addition only; no logic change).

**Tests:** CI green on feat/b13-regime-filter-ci-fix-2026-05-10 is the
acceptance criterion.

**Prereqs:** B13 merged (or in-flight on the same branch).

**Status:** 🔵 In progress — branch `feat/b13-regime-filter-ci-fix-2026-05-10`
open; CI failure confirmed 2026-05-10; fix being applied this loop.

## 6.6. Extended queue (rows 18–35)

These rows extend the authoritative table at §6. The loop walks §6 first
(rows 1–17), then continues here top-down. Same rules apply (one Bucket
C item in flight, prerequisites must be ✅).

| Order | ID | Title | Risk | Prereqs (must be ✅) | Status |
|------:|---|---|---|---|---|
| 18 | B11 | ETF source diversification | LOW | none | 🟢 ready |
| 19 | B12 | Source-liveness watchdog | LOW | none | 🟢 ready |
| 20 | B13 | Per-class HMM regime detection | HIGH | B12 ✓ | 🔵 PR open — feat/b13-regime-filter-ci-fix-2026-05-10; CI fix in progress (B26) |
| 21 | B14 | Slippage stress test | LOW | none | 🟢 ready |
| 22 | B15 | Cross-asset correlation monitor | LOW | none | 🟢 ready |
| 23 | B16 | Forward-only edge audit | LOW | B12 ✓ | ⏳ blocked on B12 |
| 24 | B17 | HC button after-cost gating | MED | B16 ✓ | ⏳ blocked on B16 |
| 25 | B18 | Shadow-mode auto-promotion | MED | B16 ✓ | ⏳ blocked on B16 |
| 26 | B19 | Pair-level exception carve-out | MED | B16 ✓ | ⏳ blocked on B16 |
| 27 | B20 | Regime diagnostic dashboard panel | LOW | B13 preferred | 🟢 ready (B13 not required) |
| 28 | B21 | Dead-letter queue (stale picks) | MED | B12 ✓ | ⏳ blocked on B12 |
| 29 | B22 | Automated source-system audit | LOW | B12 preferred | 🟢 ready (B12 not required) |
| 30 | B23 | FOREX deep-dive + mutation gate | LOW | none | 🟢 ready |
| 31 | B24 | BOND n→100 scale-up plan | LOW | V7 ✓ | 🟢 ready |
| 32 | B25 | Crypto drag fix (quan_engine/unknown) | MED | B21 ✓ + B22 ✓ | ⏳ blocked on B21+B22 |
| 33 | B26 | CI fix: hmmlearn dep for B13 tests | LOW | B13 in-flight | 🔵 in progress 2026-05-10 |

## 7. Ownership and coordination

When multiple agents or tools are running simultaneously, use this
section to claim items. Add your name (or tool ID) + timestamp + item ID
when you start work. Clear the claim when done or blocked.

### Current claims

| Tool / Agent | Item | Claimed at | Status |
|---|---|---|---|
| Claude Code (session 2026-05-10) | B26 CI fix | 2026-05-10T~session-start UTC | 🔵 in progress |

### Claimed-by-AI-peer log (2026-04-30 ~21:30 UTC)

This section records claims made by peer AI tools during the 2026-04-30
session. These claims have NOT been verified by a human since then;
review before starting work on any claimed item.

**Cursor** owns:

- Phase 2 concept registry + feature flags (→ B4, ✅ merged #566)
- Phase 3 concept-aware scoring (→ B5, ⏳ waiting 48h soak)
- Phase 5 UI filter chips (→ B6, 🔵 PR open)
- TradingAgents production wire (→ B9, prerequisite path)
- Phase 4: Concept-level stats aggregation + dashboard surfacing (→
  separate item, not in this queue yet — Cursor's plan lists it between
  B5 and B6)

**Codebuff** owns:

- Commit 4 (B2 asset-class × timeframe grid) — 🔵 PR #584 open
- Commit 5 (B3 freshness watchdog extension) — ✅ merged #579

**Roocode / Grok** (cross-reference audit only; no code claims):

- Provided the external validation that seeded B11–B15.

**FreeBuff (GLM)** (no code claims from 2026-04-30; standby):

- Available for the multi-AI feedback prompt (§5) on any item.

**Gemma4-cloud** (confirmatory only):

- Validated 11 module paths exist. No new code claims.

### Conflict-avoidance rules

- **One agent per item.** If two agents accidentally start the same
  item, the one whose branch appears first in `git log` wins; the other
  must reset and pick the next unclaimed item.
- **B5 is Cursor's lane.** Do not touch `alpha_engine/concept_scorer.py`
  or `alpha_engine/elite_scorer.py` until Cursor completes Phase 3 or
  explicitly yields the item.
- **B9 / TradingAgents wire is Cursor's lane.** Do not touch
  `alpha_engine/long_term_pick_contract.py::emit_long_term_picks` or
  `alpha_engine/adversarial_debate.py` until Cursor completes their
  TradingAgents plan.
- **Notify before touching shared files** (`audit_trail/dashboard_generator.py`,
  `audit_dashboard/template.html`, `audit_trail/quality_gates.py`) —
  these are hot merge-conflict zones.

## 8. Detailed ownership breakdown

### Owned by Cursor (plan: `C:\Users\zerou\.cursor\plans\tradingagents_audit_integration_15719bdf.plan.md`)

Cursor's plan covers the full TradingAgents production wireup with 6
phases. Their todo `wire-workflow-and-resolver` is **in_progress** as
of 21:10 UTC. The remaining phases are queued in their plan but should
be considered "claimed":

- Phase 1: Make emitter production-live (workflow step + push paths +
  resolver SYSTEM_SOURCES entry).
- Phase 2: Concept registry (→ B4, ✅ merged #566).
- Phase 3: Concept-aware scoring (→ B5, ⏳ 48h soak after B4 merge).
- Phase 4: Concept-level stats aggregation.
- Phase 5: UI filter chips (→ B6, 🔵 PR open).
- Phase 6: Gate enforcement (→ future item, not yet queued — requires
  Phase 5 + 7-day live-shadow data).

### Owned by Codebuff

- B2 (Asset-Class × Timeframe grid panel): 🔵 PR #584 open.
- B3 (Freshness watchdog extension): ✅ merged #579.
- (All other Codebuff commits 1–3 from the 2026-04-30 session have
  landed in the earlier PRs #543–#548.)

### Unowned (available for any agent)

All items in §6 + §6.6 not listed above, except B5/B6/B9 (Cursor) and
B2 (Codebuff).

## 9. Acceptance gate for "loop complete"

The autonomous loop is complete when **one** of these is true:

- All rows in §6 + §6.6 are ✅ or 🛑 (escalated to operator with rationale).
- OR the operator pauses via `/loop` cancel.
- OR three consecutive iterations produce no progress (then escalate
  with a rationale doc and stop).
