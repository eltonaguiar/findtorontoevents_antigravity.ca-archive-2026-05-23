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

## 6. Authoritative queue (loop walks this top-down)

| Order | ID | Title | Risk | Prereqs (must be ✅) | Status |
|------:|---|---|---|---|---|
| 1 | V1 | UEPS picks reach active_picks | n/a | merge of #547 ✓ | ❌ FAIL — race-overwrite; PR #573 (B28) fixes root cause |
| 2 | V2 | Equity reclassify to POSITION | n/a | dashboard rebuild | ⏳ pending next hourly rebuild (timeframe=None on all EQUITY picks) |
| 3 | V3 | TradingAgents dry-run dormant | n/a | merge of #544 ✓ | ✅ PASS (2026-05-01) |
| 4 | V4 | Penny skyrocket cron wired | n/a | merge of #546 ✓ | ✅ PASS (2026-05-01) |
| 5 | V5 | PEAD cache persists | n/a | merge of #545 ✓ + 2 cron cycles | ⏳ pending ≥4h (only 1 cron cycle observed) |
| 6 | V6 | Concept taxonomy 100% coverage | n/a | merge of #548 ✓ | ✅ PASS (32/32 — 2026-05-01) |
| 7 | V7 | BOND credit-spread emits | n/a | merge of #545 ✓ + next bond-agent cron | ⚠️ CONDITIONAL PASS — 0 picks (no signal available; doc allows this) |
| 8 | B28 | UEPS JSON_PICK_SOURCES race fix | LOW | none | 🔵 PR #573 open — awaiting human merge |
| 9 | B1 | LONG-TERM TF dropdown alias | LOW | none | 🟢 ready |
| 10 | B2 | Asset-Class × TF grid panel | LOW | none | 🟢 ready |
| 11 | B12 | Source-liveness watchdog | LOW | none | 🔵 PR #581 open — awaiting human merge (2026-05-01) |
| 12 | B3 | Freshness empty_lanes ext | LOW | B2 in flight | 🟢 ready (after B2 starts) |
| 13 | B4 | Cursor Phase 2 concept registry | MED | #548 ✓ | 🟢 ready |
| 14 | B8 | Kill-switch leak verify | UNK | none | 🟢 ready |
| 15 | B9 | TradingAgents wire-in (shadow) | LOW | V1 ✓ | ⏳ blocked on V1 (B28 must merge first) |
| 16 | B10 | UEPS KPI panel | LOW | V1 ✓ + n≥10 closes | ⏳ blocked on accrual |
| 17 | B7 | CFTC COT live-wire | MED | V7 ✓ | ⏳ blocked on V7 |
| 18 | B5 | Cursor Phase 3 scoring | HIGH | B4 ✓ + 48h soak | ⏳ blocked on B4 |
| 19 | B6 | Cursor Phase 5 UI filters | LOW | B4 ✓ | ⏳ blocked on B4 |
| 20 | B13 | Per-class HMM regime detection | HIGH | B12 ✓ + 7d soak | ⏳ blocked on B12 |

The loop walks rows 1-7 (verification) every iteration first, marks ✅
where applicable, then picks the highest-`Order` row whose status is
🟢 ready. One in-flight item from Bucket C at a time (rule §2.3).
