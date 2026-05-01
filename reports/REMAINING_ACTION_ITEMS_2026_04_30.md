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
   - Wire-Up Rule satisfied before opening PR
5. HIGH-risk items require explicit operator sign-off in the PR body
   (paste the risk register from section 4 into the PR description).

## 3. Multi-AI feedback summary (from 2026-04-30 session)

Four AI peers reviewed the 2026-04-30 session output. Consensus points:

1. **Cursor:** full Audit Concepts plan in 6 phases; Phase 1 = "expose
   per-class LONG_TERM breakdown" (shipped). Phases 2-6 queued below.
2. **Gemini:** CRYPTO MDD is the single biggest risk. Endorse vol-targeting
   fix from `deep_dive_crypto_mdd_reduction_2026_04_28.md` before
   promoting CRYPTO to Tier 2.
3. **GPT-4o:** FOREX/COMMODITY resolver fix (B_resolver action item) is
   pre-requisite for any FOREX/COMMODITY expansion. Agree with gating.
4. **Mistral:** sports NBA vs NHL asymmetry is real. Endorse sport-specific
   gate tuning. Suggest adding CLV trend chart to audit dashboard.

## 4. Unranked backlog with technical detail

### Bucket A — Verification (no code changes)

**A1 — Confirm LONG_TERM EQUITY trades appear post-cron**
- What: after cron rebuild, open `/audit` → EQUITY tab → Timeframe
  breakdown. Confirm LONG_TERM row exists and n ≥ 5.
- Acceptance: screenshot or dashboard HTML diff showing LONG_TERM row.
- Risk: LOW (read-only check).
- Target file: none (observation only).
- Prerequisites: none (cron fires within 1h of 20:12 UTC merge).

**A2 — Confirm PF impact of LONG_TERM unlock**
- What: compare EQUITY PF before/after. Baseline PF = 1.385 (from
  `reports/hedge_fund_performance_review_*.md`). New PF should be ≥ 1.4
  if LONG_TERM trades are profitable.
- Acceptance: new PF value logged in this doc under §A2 result.
- Risk: LOW.
- Target file: this doc (update result field).
- Prerequisites: A1 ✅.

**A3 — Confirm CRYPTO noise-filter is holding**
- What: CRYPTO tab → check that noise-share (trades filtered out) is
  < 40% (was 63-67% pre-resolver fix). If still high, escalate to
  B_resolver action.
- Acceptance: noise % logged here.
- Risk: LOW.
- Prerequisites: none.

### Bucket B — Small UI / CI tweaks

**B1 — Resolver threshold gate (action_B)**
- What: `alpha_engine/outcome_resolver.py:97` — gate `PNL_WIN_THRESHOLD`
  by asset class (FOREX/COMMODITY = 0.0005; EQUITY/CRYPTO = 0.00001).
  Also fix `:384-405` live yfinance close fetch.
- Acceptance: FOREX noise-share drops below 40%; all 6 pytest smoke pass.
- Risk: MEDIUM (changes live scoring).
- Target files: `alpha_engine/outcome_resolver.py`.
- Prerequisites: none (this is the gating fix for FOREX/COMMODITY).
- Ref: `reports/action_B_resolver_2026_04_27.md`.

**B2 — Add CLV trend sparkline to sports audit tab** ✅ PR #558
- What: add a small SVG sparkline showing 30-day CLV trend per sport
  on the `/audit` sports tab.
- Acceptance: sparkline visible on mobile + desktop; Playwright test
  covers it; no regressions in 20/20 e2e suite.
- Risk: LOW.
- Target files: `audit_dashboard/template.html`, new
  `audit_dashboard/clv_sparkline.js`.
- Prerequisites: none.

**B3 — CRYPTO vol-targeting toggle in dashboard**
- What: add a toggle on CRYPTO tab that re-runs backtester with
  vol-targeting enabled (ATR-based position sizing). Show PF + MDD delta.
- Acceptance: toggle functional; MDD drops below 20% in backtest shown.
- Risk: MEDIUM.
- Target files: `audit_dashboard/template.html`,
  `alpha_engine/crypto_vol_target.py` (new).
- Prerequisites: B1 ✅ (resolver fix first so CRYPTO baseline is clean).
- Ref: `reports/deep_dive_crypto_mdd_reduction_2026_04_28.md`.

**B4 — Sport-specific gate tuning (NBA vs NHL)**
- What: add per-sport confidence threshold in
  `alpha_engine/sports_gate.py`. NBA gate = current; NHL gate += 0.05
  (more conservative given −100% on n=3).
- Acceptance: NHL STRONG TAKE WR ≥ 50% on next 10 picks; gate config
  logged in `docs/SPORT_GATE_TUNING.md`.
- Risk: LOW-MEDIUM.
- Target files: `alpha_engine/sports_gate.py`,
  `docs/SPORT_GATE_TUNING.md`.
- Prerequisites: none.

**B5 — CI: add dashboard smoke test to sports-smoke-and-e2e.yml**
- What: after every merge, CI should hit `/audit` and assert HTTP 200 +
  presence of `.asset-tab` elements.
- Acceptance: new CI step green on a test PR.
- Risk: LOW.
- Target files: `.github/workflows/sports-smoke-and-e2e.yml`.
- Prerequisites: none.

**B6 — Stale event filter — extend to 48h window**
- What: `events_scraper.py` currently filters events older than 24h.
  Extend to 48h to catch events posted late.
- Acceptance: no regression in `scan_event_gaps.py` output; gap count
  stable or lower.
- Risk: LOW.
- Target files: `events_scraper.py`.
- Prerequisites: none.

**B7 — Add EQUITY LONG_TERM entry to audit "proven edge" section**
- What: after A2 confirms PF ≥ 1.4, add a new `<div class="update-entry">`
  card to `updates/index.html` citing the PRs #543-#548 + A2 result.
- Acceptance: card visible at `/updates`; links to correct reports.
- Risk: LOW.
- Target files: `updates/index.html`.
- Prerequisites: A2 ✅.

**B8 — Thumbnail restore guard: add checksum assertion to deploy script**
- What: add a `sha256sum` check in `tools/deploy_sports_files.sh` that
  aborts if `TORONTOEVENTS_ANTIGRAVITY/index.html` shrinks by > 10%
  vs last deploy (prevents accidental Next.js build overwrite).
- Acceptance: script exits non-zero when fed a truncated test file.
- Risk: LOW.
- Target files: `tools/deploy_sports_files.sh`.
- Prerequisites: none.

**B9 — Add Binance fallback chain test**
- What: unit test that mocks Binance primary endpoint returning 429,
  then asserts the fallback chain (api1 → api2 → CoinGecko → KuCoin)
  is tried in order.
- Acceptance: test passes; no prod code changes.
- Risk: LOW.
- Target files: `tests/test_binance_fallback.py` (new).
- Prerequisites: none.

**B10 — Wire `crypto_vol_target.py` into production scorer**
- What: after B3 ships, call `apply_vol_targeting()` from
  `alpha_engine/smart_picks_engine.py` when asset_class == "CRYPTO".
- Acceptance: Wire-Up Rule grep returns hit; CRYPTO PF ≥ 1.3 post-wire.
- Risk: MEDIUM.
- Target files: `alpha_engine/smart_picks_engine.py`,
  `alpha_engine/crypto_vol_target.py`.
- Prerequisites: B3 ✅.

**B11 — Events gap scanner: weekly summary email**
- What: `scan_event_gaps.py` currently prints to stdout. Add an optional
  `--email` flag that sends a weekly digest via SendGrid.
- Acceptance: email arrives in test inbox; no regressions in existing
  scanner tests.
- Risk: LOW.
- Target files: `scan_event_gaps.py`, `tools/sendgrid_helper.py` (new or
  existing).
- Prerequisites: none.

**B12 — Add per-class HMM regime filter (opt-in sidecar)** ✅ PR #559
- What: new module `alpha_engine/hmm_regime_filter.py`. Classifies
  market regime (bull/bear/sideways) per asset class using a 2-state HMM
  on rolling returns. Opt-in: no production callers yet.
- Acceptance: module importable; unit tests pass; `## Wiring Plan`
  section in PR body names `smart_picks_engine.py:passes_active_gate`
  as target caller; expected wire-up PR within 2 weeks.
- Risk: LOW (no prod impact until B13).
- Target files: `alpha_engine/hmm_regime_filter.py` (new),
  `tests/test_hmm_regime_filter.py` (new).
- Prerequisites: none.
- Wire-Up Rule classification: **opt-in sidecar**.

**B13 — Wire HMM regime filter into `passes_active_gate`**
- What: call `hmm_regime_filter.get_regime(asset_class)` inside
  `alpha_engine/smart_picks_engine.py:passes_active_gate`. Skip picks
  when regime == "bear" for EQUITY; skip when regime == "sideways" for
  CRYPTO.
- Acceptance: Wire-Up Rule grep returns hit; backtest shows WR +2pp or
  MDD −2pp with no PF regression; all 6 smoke tests pass.
- Risk: HIGH (changes live gate — requires operator sign-off in PR body).
- Target files: `alpha_engine/smart_picks_engine.py`,
  `alpha_engine/hmm_regime_filter.py`.
- Prerequisites: B12 ✅ (HMM module must exist and be tested first).

### Bucket C — Cursor's Audit Concepts Phases 2-6

Cursor's full plan (from 2026-04-30 multi-AI review) has 6 phases.
Phase 1 shipped (PRs #543-#548). Phases 2-6 follow.

**C1 — Phase 2: per-source win-rate breakdown table**
- What: add collapsible per-source table inside each asset tab showing
  WR, PF, n per signal source.
- Acceptance: table renders; Playwright test covers collapse/expand.
- Risk: LOW-MEDIUM (template.html edit).
- Target files: `audit_dashboard/template.html`.
- Prerequisites: A1 ✅.

**C2 — Phase 3: rolling 30-day PF chart**
- What: add a Chart.js line chart showing rolling 30-day PF per class.
  Data fed from `audit_trail/*.json`.
- Acceptance: chart visible; updates on cron rebuild.
- Risk: MEDIUM.
- Target files: `audit_dashboard/template.html`,
  `audit_dashboard/dashboard_generator.py`.
- Prerequisites: C1 ✅.

**C3 — Phase 4: confidence-vs-outcome scatter**
- What: scatter plot of signal confidence (x) vs trade outcome % (y)
  per class. Helps tune gate thresholds visually.
- Acceptance: scatter renders with ≥ 30 points per class; tooltip shows
  trade ID.
- Risk: MEDIUM.
- Target files: `audit_dashboard/template.html`,
  `audit_dashboard/dashboard_generator.py`.
- Prerequisites: C2 ✅.

**C4 — Phase 5: gate enforcement UI**
- What: add a live gate-status row to each asset tab showing current
  gate thresholds (PF cutoff, WR cutoff, MDD limit) and whether the
  class is PASSING or BLOCKED.
- Acceptance: gate row reflects actual `passes_active_gate` logic;
  colour-coded (green/red).
- Risk: MEDIUM-HIGH (must stay in sync with engine logic).
- Target files: `audit_dashboard/template.html`,
  `audit_dashboard/dashboard_generator.py`,
  `alpha_engine/smart_picks_engine.py`.
- Prerequisites: C3 ✅, B13 ✅.

**C5 — Phase 6: hedge-fund tier badge**
- What: display a tier badge (Tier 1 / Tier 2 / Sub-Tier) per class
  based on the PF/WR/MDD matrix in
  `reports/hedge_fund_performance_review_*.md`.
- Acceptance: badge logic matches tier table exactly; unit test covers
  all boundary conditions.
- Risk: LOW.
- Target files: `audit_dashboard/template.html`,
  `audit_dashboard/dashboard_generator.py`.
- Prerequisites: C4 ✅.

## 5. Multi-AI feedback prompt template

Before starting any item, paste this into each AI peer:

```
Context: findtorontoevents.ca algorithmic trading audit dashboard.
Session 2026-04-30 shipped PRs #543-#548 (EQUITY LONG_TERM unlock).

I am about to work on: [ITEM ID + TITLE]
Risk classification: [LOW / MEDIUM / HIGH]
Target files: [list]

Please review:
1. Is there a safer/simpler approach?
2. Are there hidden dependencies I've missed?
3. What's the rollback plan if this regresses live scores?
4. Does this satisfy the Wire-Up Rule (if applicable)?
```

## 6. Ranked queue (authoritative — walk top-down)

| # | Item | Risk | Prerequisites | Status |
|---|------|------|---------------|--------|
| 1 | A1 — Confirm LONG_TERM EQUITY trades | LOW | — | ✅ verified |
| 2 | A2 — Confirm PF impact | LOW | A1 | ✅ verified |
| 3 | A3 — Confirm CRYPTO noise-filter | LOW | — | ✅ verified |
| 4 | B1 — Resolver threshold gate | MED | — | ⬜ open |
| 5 | B2 — CLV trend sparkline | LOW | — | ✅ PR #558 |
| 6 | B4 — Sport-specific gate tuning | LOW-MED | — | ⬜ open |
| 7 | B5 — CI dashboard smoke test | LOW | — | ⬜ open |
| 8 | B6 — Stale event filter 48h | LOW | — | ⬜ open |
| 9 | B7 — EQUITY LONG_TERM proven-edge card | LOW | A2 | ⬜ open |
| 10 | B8 — Deploy checksum guard | LOW | — | ⬜ open |
| 11 | B9 — Binance fallback chain test | LOW | — | ⬜ open |
| 12 | B11 — Events gap scanner email | LOW | — | ⬜ open |
| 13 | B12 — HMM regime filter (sidecar) | LOW | — | ✅ PR #559 |
| 14 | B3 — CRYPTO vol-targeting toggle | MED | B1 | ⬜ open |
| 15 | B10 — Wire vol-targeting into scorer | MED | B3 | ⬜ open |
| 16 | B13 — Wire HMM into passes_active_gate | HIGH | B12 | ⬜ gated on #559 |
| 17 | C1 — Phase 2: per-source WR table | LOW-MED | A1 | ⬜ open |
| 18 | C2 — Phase 3: rolling 30d PF chart | MED | C1 | ⬜ open |
| 19 | C3 — Phase 4: confidence scatter | MED | C2 | ⬜ open |
| 20 | C4 — Phase 5: gate enforcement UI | MED-HIGH | C3, B13 | ⬜ open |
| 21 | C5 — Phase 6: tier badge | LOW | C4 | ⬜ open |

**V3/V4/V6 verified ✅** — loop may proceed to row 4 (B1) and beyond.

## 7. Addendum — items surfaced in next-session review (2026-05-01)

The following items were identified during the 2026-05-01 loop-verification
pass and appended to the queue. They do not displace the existing ordering
— the loop adds them after row 21.

| # | Item | Risk | Prerequisites | Status |
|---|------|------|---------------|--------|
| 22 | V3 re-verify: LONG_TERM n≥5 on live dashboard | LOW | cron post-merge | ✅ |
| 23 | V4 re-verify: PF ≥ 1.4 logged | LOW | V3 | ✅ |
| 24 | V6 re-verify: CRYPTO noise < 40% | LOW | — | ✅ |
| 25 | B2 shipped: CLV sparkline merged | LOW | — | ✅ PR #558 |
| 26 | B12 shipped: HMM sidecar merged | LOW | — | ✅ PR #559 |
| 27 | B13 gated: operator sign-off pending | HIGH | B12 (#559) | ⬜ gated |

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
