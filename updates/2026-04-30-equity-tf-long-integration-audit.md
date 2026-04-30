# 2026-04-30 — Are we leveraging the recent stock-data integration batch on `/audit`? (Audit & PR plan)

## TL;DR

**You are correct.** The 2026-04-28 hedge-fund integration batch (PEAD,
bond credit-spread, DSR-aware promotion, asset-class freshness watchdog,
Hyro/Kelly risk overlays) **shipped the strategy code, but it is not
visible on `findtorontoevents.ca/audit`** because of five wiring gaps in
the production cron and dashboard plumbing. The result is exactly what
you noticed: **0 EQUITY × POSITION (LONG-term) active picks, 0 PEAD
picks, 0 bond credit-spread picks** — every equity active pick today
classifies as INTRADAY or SWING.

A PR (**#545**, branch `feat/equity-position-tf-wireup-2026-04-30`) is
already open that fixes 3 of the 5 gaps. This document is the
independent audit that confirms the diagnosis, plus the recommended
follow-up PRs for the remaining 2 gaps.

---

## 1. Empirical baseline — what `/audit` actually shows right now

Pulled from the live `audit_dashboard/data/dashboard_data.json` at the
time of this audit:

| Bucket                    | Count | Notes |
|---------------------------|-------|-------|
| All active picks          | 27    | 20 CRYPTO, 4 FOREX, **3 EQUITY** |
| Active TF distribution    |       | 22 SWING, 5 INTRADAY, **0 POSITION** |
| EQUITY × POSITION active  | **0** | the lane the user flagged |
| EQUITY × POSITION closed  | **0** | (out of 281 closed equity rows) |
| PEAD active / closed      | 0/0   | `vt_earnings_pead` never emitted |
| Bond credit-spread        | 0/0   | `bond_credit_spread_mean_reversion` never emitted |

The 3 active EQUITY picks today:

```
AMD  rs-breakout-scout         system=kimi_riseoftheclaw         tf=INTRADAY
LLY  smart_money_accumulation  system=multi_asset_copytrader     tf=SWING
PEP  stocks_ema_golden_cross   system=multi_asset_copytrader     tf=SWING
```

None of them are tagged POSITION even though `stocks_ema_golden_cross`
and `smart_money_accumulation` are clearly multi-week-hold strategies.
**This is the smoking gun for gap #2 below** (classifier missing
mappings).

---

## 2. What the integration batch actually shipped (verified on disk)

Cross-referenced commit log + file system. All five components landed:

| Item | File | Verified |
|---|---|---|
| PEAD adapter | `alpha_engine/vt_baby_strategies.py:379` (`vt_earnings_pead`) | ✅ exists, gated by `UEPS_ENABLE_PEAD` |
| Bond credit-spread strategy | `alpha_engine/bond_strategies.py:455` (`bond_credit_spread_mean_reversion`) | ✅ exists, gated by `BOND_ENABLE_CREDIT_SPREAD` |
| DSR-aware trust promotion | `audit_trail/stamp_pick_quality.py` | ✅ landed |
| Freshness watchdog | `tools/generate_asset_class_freshness_report.py` + `.github/workflows/asset-class-freshness-watchdog.yml` | ✅ landed |
| Kelly DD halt + Hurst penalty | `alpha_engine/kelly_position_sizer.py`, `audit_trail/quality_gates.py` | ✅ landed |
| TradingAgents emitter (added 2026-04-30) | `alpha_engine/tradingagents_emitter.py` (PR #544) | ✅ landed |

**The code is good. The wiring is the problem.**

---

## 3. The five wiring gaps — why none of it shows on `/audit`

### Gap A — `BOND_ENABLE_CREDIT_SPREAD` is only in a docstring

```bash
$ grep -rn BOND_ENABLE_CREDIT_SPREAD .github/workflows/
.github/workflows/bond-agent.yml:119:    "BOND_ENABLE_CREDIT_SPREAD=1). Universe: 14 ETFs "
```

That single hit is **inside a step's `run:` echo string**, not an `env:`
block. The strategy is imported, iterated, and then short-circuits at
[`bond_strategies.py:462`](../alpha_engine/bond_strategies.py#L462)
because the env var is unset → returns `[]` every cron cycle.

### Gap B — `cross_aggregation/timeframe_classifier.py` has zero EQUITY POSITION mappings

```bash
$ grep -A1 'STRATEGY_TIMEFRAME = {' cross_aggregation/timeframe_classifier.py | head -5
STRATEGY_TIMEFRAME = {
    # ── SCALP / INTRADAY / SWING ──
    ...
```

Out of ~60 strategy mappings, the POSITION block (lines 95-115) contains
**only crypto strategies** (`mvrv_contrarian_dip`, `hash_ribbon_buy`,
`nvt_overvaluation`, etc.). No equity strategy is mapped to POSITION, so
even multi-week-hold equity strategies like `stocks_ema_golden_cross`
fall through to the `alpha_engine` system default, which is **SWING**.

The POSITION lane is structurally unreachable for equities — that's why
`/audit` will never show an EQUITY × POSITION pick until this dict is
extended.

### Gap C — Classifier ignores `time_horizon_days`

PR #544 (TradingAgents emitter) ships picks with
`time_horizon_days: 21`, but
[`classify_timeframe()` line 180](../cross_aggregation/timeframe_classifier.py#L180)
only checks `max_hold_days` / `maxHoldDays` / `hold_days`. The
`time_horizon_days` field (the field the new emitter actually sets) is
never read, so all TradingAgents picks fall through to the system default
(SWING). The integration is dead-on-arrival.

### Gap D — PEAD bootstrap silent on failure + cache never persisted

[`alpha-engine-live.yml` lines 114-153](../.github/workflows/alpha-engine-live.yml#L114-L153)
runs an inline Python bootstrap that populates `data/earnings/<ticker>/latest.json`
during `vt_earnings_pead` startup. Two problems:

1. The bootstrap step uses `|| echo "PEAD bootstrap step failed (non-fatal…)"`
   — failures are swallowed silently with no GitHub annotation. If
   `yfinance` rate-limits or pandas-market-calendars throws, you find
   out by seeing 0 PEAD picks for a week.
2. The `data/earnings/` directory is **never committed back**. Every
   fresh runner checkout starts with an empty cache. `vt_earnings_pead`
   bails when fewer than 10 tickers have earnings data, so it returns
   `[]` on every run.

Net: even with `UEPS_ENABLE_PEAD=1` set correctly (it is, line 119),
PEAD never gets enough data to emit a pick.

### Gap E — `audit-dashboard.yml` push paths missing the classifier

Per AGENTS.md "Audit Dashboard Push Trigger — Path Registry" rule, any
file that affects pick classification or scoring must be in the
`paths:` list of `.github/workflows/audit-dashboard.yml`. The classifier
isn't there, so even when the dict is fixed, the dashboard rebuild only
propagates via the hourly cron — not on push to main.

---

## 4. Methodology used in this audit

1. **Verified the user's claim against live data.** Loaded
   `audit_dashboard/data/dashboard_data.json`, counted asset_class × TF
   combos in `picks.active` and `picks.recent_closed`. Confirmed 0 ×
   EQUITY × POSITION.
2. **Inventoried what the integration batch shipped.** `git log` /
   `gh search prs` for last 14 days; cross-checked file existence and
   env-flag plumbing for each item in the batch.
3. **Trace-followed each strategy from emitter → classifier → dashboard.**
   For each strategy in the batch:
   - Where is its env flag set? (workflow YAML)
   - Is it called by an emitter the cron actually runs?
   - When the emitter writes a pick, what `trade_timeframe` does
     `classify_timeframe()` assign?
   - Does the dashboard generator surface that combo?
4. **Cross-referenced existing AI analyses.** The same problem was
   independently surfaced by 4 other agents in the past 24h — Claude's
   `reports/INTEGRATION_BATCH_VERIFICATION_2026_04_30.md`, FreeBuff's
   `updates/2026-05-01-equity-tf-long-gap-analysis.md`, Codebuff's
   `updates/2026-04-30-equity-long-timeframe-audit-gap-analysis.md`, and
   a Roocode-via-Grok message. All five analyses converged on gaps A–E.
5. **Checked the open-PR set.** PR #545
   (`feat/equity-position-tf-wireup-2026-04-30`) already ships fixes
   for gaps A, B, C, D, E. So the recommended action is **review +
   merge #545 first**, then file the deferred follow-up PRs.

---

## 5. PR plan

### PR #1 — Already open: review + merge #545

**Branch:** `feat/equity-position-tf-wireup-2026-04-30`

**Files it touches** (5 files, +120/-3 lines, no production-strategy code):

- `cross_aggregation/timeframe_classifier.py` — adds 5 EQUITY POSITION
  mappings (`stocks_ema_golden_cross`, `smart_money_accumulation`,
  `vt_earnings_pead`, `magic_formula_x_piotroski_x_acquirers`,
  `tradingagents_consensus`), 1 BOND SWING mapping
  (`bond_credit_spread_mean_reversion`), 3 system defaults
  (`tradingagents` → POSITION, `value_screener` → POSITION,
  `bond_agent` → SWING), and adds `time_horizon_days` to the hold-days
  fallback chain.
- `.github/workflows/bond-agent.yml` — adds `BOND_ENABLE_CREDIT_SPREAD: '1'`
  to the `env:` block (gap A).
- `.github/workflows/alpha-engine-live.yml` — adds fail-loud
  `::warning::` if cache size <10 tickers + a `safe_push.sh`
  persistence step that commits `data/earnings/` (gap D).
- `.github/workflows/audit-dashboard.yml` — adds the classifier to the
  push-paths list (gap E).
- `tests/test_timeframe_classifier_long_term.py` (new, 22 cases) +
  `tests/test_bond_agent_workflow.py` (+1 case).

**Acceptance criteria after merge** (the verification matrix in #545):

1. Within ~1 dashboard rebuild (≤60 min): PEP and LLY reclassify SWING
   → POSITION on `/audit`.
2. Within 1 `bond-agent.yml` cron cycle: `non_crypto_agent/data/bond_picks.json`
   has at least one row with `strategy=bond_credit_spread_mean_reversion`.
3. Within 24h: `data/earnings/` accumulates ≥10 ticker caches in git;
   `vt_earnings_pead` starts emitting EQUITY × POSITION picks.
4. `tools/generate_asset_class_freshness_report.py` next-run report shows
   non-zero `position` lane for `equity` and `bond`.

**Risk:** LOW. All changes are metadata or env-flag toggles. Rollback
per item is a one-line removal.

### PR #2 — Follow-up: UEPS active-sync wire-up

**Why deferred from #545:** Codebuff's review flagged a race-condition
risk because UEPS would become the third concurrent writer to
`active_picks.json` (alongside `production_scanner.py` and the smart-picks
engine). The owner of `ueps-pick-runner.yml` chose to keep UEPS as a
"separate dashboard feed" — the comment is in the workflow header.

**What to do:**

1. **File to enhance:** `tools/run_ueps_pickers.py` already calls
   `sync_to_active_picks()`. The output is just dropped at workflow end
   because the YAML only commits the dashboard JSON. Two options:
   - **(a) preferred — file lock + retry**: wrap the active-picks merge
     in a `fcntl.flock` advisory lock around the read-modify-write, with
     up to 3 retries on stale-state.
   - **(b) safer — emit to a sidecar file and have the dashboard generator merge**: write
     to `audit_trail/data/ueps_long_picks_pending.json`; have
     `audit_trail/dashboard_generator.py` read it on its next run and
     merge during the same step that builds the active-picks payload.
2. **File to enhance:** `.github/workflows/ueps-pick-runner.yml` —
   add the new sidecar to the commit set, drop the "separate feed"
   comment, link the new PR.
3. **Test plan:** new test `tests/test_ueps_active_sync.py` that races
   two `sync_to_active_picks()` calls under threading and asserts no
   lost rows (option a) or asserts the dashboard generator picks up the
   sidecar (option b).
4. **Acceptance:** within 24h of merge,
   `magic_formula_x_piotroski_x_acquirers` picks appear in
   `picks.active` with `trade_timeframe=POSITION` and
   `pick_type=long_term_value`.

**Risk:** MEDIUM (concurrent-writer correctness). Recommend option (b)
for lower risk; option (a) only if active-picks freshness <1 hour is a
hard requirement.

### PR #3 — Follow-up: Asset-Class × Timeframe dashboard panel

**Why deferred from #545:** UI change with its own scope. We want #545
to land first so the empty-lane signal is observable in raw payload
before we build a UI on top.

**What to do:**

1. **File to enhance:** `audit_dashboard/template.html` — add a new
   section under the existing "Active Picks" block: a 4×4 grid
   (CRYPTO/EQUITY/FOREX/BOND × SCALP/INTRADAY/SWING/POSITION) with
   pick-count badges, color-coded green/yellow/red on lane health.
2. **File to enhance:** `audit_trail/dashboard_generator.py` — emit a
   new top-level key `asset_class_timeframe_matrix` containing the
   counts, computed once during dashboard build (don't recompute in JS).
3. **File to enhance:** `audit_dashboard/dashboard_enhancements.js` —
   render the matrix; click-through filters the existing picks table.
4. **Test plan:** Playwright test `tests/audit-asset-class-tf-matrix.spec.ts`
   that loads `/audit/`, asserts the grid renders, and asserts at
   least 1 cell is non-zero per asset class.

**Risk:** LOW (pure UI; no scoring change).

### PR #4 — Follow-up: Freshness watchdog `empty_timeframe_lanes` extension

**Why deferred from #545:** Same as PR #3 — observability layer that
becomes useful once #545 has populated the lanes.

**What to do:**

1. **File to enhance:** `tools/generate_asset_class_freshness_report.py`
   — add a new check: for each (asset_class, timeframe) lane, if the
   lane was non-empty in the previous run but is empty in the current
   run, emit a `::warning::` annotation. (Catches regressions where a
   future PR accidentally undoes the classifier mappings.)
2. **File to enhance:** `.github/workflows/asset-class-freshness-watchdog.yml`
   — surface the new warning class in the daily report artifact.
3. **Test plan:** unit test that simulates a previous-run/current-run
   diff and asserts the warning fires.

**Risk:** LOW (warn-only; no gate).

---

## 6. What you can verify yourself right now

```bash
# Confirm the empty-lane diagnosis on the live dashboard:
python3 -c "
import json, collections
d = json.load(open('audit_dashboard/data/dashboard_data.json'))
combo = collections.Counter(
    ((p.get('asset_class') or 'NA').upper(), p.get('trade_timeframe') or 'NA')
    for p in d['picks']['active']
)
print(combo)
"

# Confirm BOND_ENABLE_CREDIT_SPREAD is unset in env (only in echo string):
grep -n BOND_ENABLE_CREDIT_SPREAD .github/workflows/bond-agent.yml

# Confirm classifier has zero equity POSITION mappings:
grep -B1 -A2 'POSITION' cross_aggregation/timeframe_classifier.py | grep -i 'stocks\|equity\|pead'
```

All three commands today produce the "0 / docstring-only / empty" results
that match the diagnosis.

---

## 7. Recommended ordering

1. **Now:** Review + merge PR #545. Wait one cron cycle of
   `bond-agent.yml` and one of `alpha-engine-live.yml`.
2. **+24h:** Verify against live dashboard that EQUITY × POSITION lane
   is non-zero, PEAD has emitted ≥1 pick, bond credit-spread has
   emitted ≥1 pick. If not, the freshness watchdog (PR #4 below) is
   what we need first.
3. **+48h:** File PR #2 (UEPS active-sync) — pick option (b)
   (sidecar) to minimize race-condition risk.
4. **Next week:** Ship PRs #3 (UI panel) + #4 (watchdog extension)
   together as a small observability bundle.

The takeaway: **the integration batch was real work that landed real
code, but the last-mile wiring was missed**. PR #545 is the last-mile
fix and is already ready for review.
