# Top-Quality Picks Master Plan — 2026-05-03

**Goal:** Goal #1 from CLAUDE.md — phenomenal performance across all asset classes on `/audit`. Plus mobile dashboard reliable. Plus user-requested CRYPTO Overall tile.

## Three workstreams

### A. Mobile dashboard reliability (in flight)

| Status | Track | PR | Effect |
|---|---|---|---|
| ✅ MERGED | B-1: drop `_scoreBreakdown` duplicate | #717 | -4.4 MB raw |
| ✅ MERGED | A: Apache gzip via `.htaccess` | #718 | -80% wire (with B-1: 21.7 MB → ~2-3 MB) |
| 🔄 SCHEDULED | Verify post-CI | trig_017S21udszbns7J99jjdZ7UT | curl confirms `Content-Encoding: gzip` + payload size |
| ⏸ DEFERRED | B-2: paginate `recent_closed` 3500 → 1000 | TBD | -10 MB (only if mobile still slow after A+B-1 land) |
| ⏸ DEFERRED | C: mobile-lite + UA redirect | TBD | only if A+B-1+B-2 still leave mobile slow |

### B. Top-quality picks per asset class

Definition of "top quality": meets MAJOR GOAL #1 Tier 2 thresholds (PF>1.5 / WR>50 / MDD<20) on n≥100 noise-filtered closed trades, OR — when class is small-n — passes the documented hc_filter.js gates AND is on the live HC button output.

Live state per `asset_class_health` (from PR #714 banner refresh):

| Class | Live PF / WR / n | Verdict | Action |
|---|---|---|---|
| EQUITY | 1.41 / 52.7 / 421 | T2 candidate | already top of HC; surface in Overall tile-equivalent |
| CRYPTO | 1.25 / 44.6 / 8067 | sub-T2 | cut `quan_engine` (18% vol @ PF 0.70) + `unknown` (7% @ PF 0.35) volume share |
| ETF | 1.24 / 55.2 / 87 | borderline | n→100, then re-verify |
| COMMODITY | 1.78 / 46.9 / 750 | T2 PF | lift WR; verify post-resolver-v2 numbers stable |
| BOND | 1.72 / 55.6 / 18 | T2 thresholds met | n<100, ship as T2-pending tile |
| FOREX | 0.27 / 46.4 / 1169 | sub-floor | mutate-before-kill investigation per `MUTATION_THREE_AXIS_PROTOCOL` |
| FUTURES | ∞ / 100 / 22 (2W/0L) | degenerate | ignore (n too small) |
| SPORTS | n=0 | no track | wait for live closures |

Concrete shipped today:
- **A1 — CRYPTO Overall tile** (this PR): adds `__OVERALL__` category at the top of `_CRYPTO_SPLIT_MODE='score'` so users see aggregate CRYPTO PF/WR/PnL across ALL score bands in one tile. Matches every CRYPTO pick. 5 lines in `template.html`.

To-ship in followups:
- **B1 — Goal-#1 banner per-class tiles** (next PR after A1): repurpose Overall pattern across all classes — render an `__OVERALL__` tile at top of each asset-class section (NC panel + crypto panel) so user sees per-class aggregate stats next to the score-tier breakdown. 1 file change, no schema work.
- **B2 — `quan_engine` volume cap** (separate investigation PR): if dashboard data shows `quan_engine` is still 18% of CRYPTO volume after 7-day window, cap to 5%. Ship as a `BLOCKED_STRATEGY_SYMBOL_PAIRS` entry behind `STRATEGY_VOL_CAP_ENABLED` flag. Requires `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` walkthrough first.
- **B3 — FOREX deep-dive** (separate investigation): per CLAUDE.md, PF<1 + sub-30% WR triggers a deep-dive subagent producing `reports/deep_dive_FOREX_*.md`. FOREX is at PF 0.27. Spawn deep-dive doc first, do not gate-block until investigation complete.

### C. User-visible "top picks" surfaces

Already verified per session work:
- 🔥 **HIGH CONVICTION** button at `template.html:1130` is the canonical "RECOMMENDED" entry. Self-labeled by tooltip.
- One-line legend wording fix at `:1178` shipped via PR #712.
- HC gate definition matches `hc_filter.js:30-39` (FWD WR ≥55%/70% per-asset, n≥5, score floor, trust).

No additional UI-affordance surface needed. The HC button + Active Picks tab + Smart Picks tab cover the canonical paths. The B1 per-class Overall tiles will surface "this is what each asset class looks like in aggregate" next to the existing tier breakdown.

## Why not bigger UI rebuild

Per Wire-Up Rule and `feedback_no_abort_ideas`: small surgical PRs with explicit measurement post-merge beat big multi-component rebuilds. Each PR in this plan changes 1-2 files; verification command listed in body; CI runs prove the effect.

## Sequence

1. **Now:** Ship A1 CRYPTO Overall tile (this branch).
2. **30 min:** Wait for scheduled mobile verification agent (trig_017S21udszbns7J99jjdZ7UT) to confirm A+B-1 effect.
3. **After mobile verify:** Ship B1 if mobile gzip is live (otherwise pivot to mobile-lite path).
4. **After B1:** Spawn FOREX deep-dive subagent + `quan_engine` investigation.
5. **Continuous:** keep PRs <300 LOC, single-purpose, with rollback path documented.
