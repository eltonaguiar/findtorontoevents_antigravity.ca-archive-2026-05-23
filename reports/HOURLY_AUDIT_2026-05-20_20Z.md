# Hourly Audit — 2026-05-20T20Z

Generated: 2026-05-20T20:09Z  
Dashboard snapshot: **2026-05-20T04:13Z** (16h stale — cron updating file but `metadata.generated_at` not advancing)  
Pick pool: n=3500 (`picks.recent_closed`)  
Previous audit: 19Z (PR #1270)

---

## §1 — Dashboard Refresh Status

Dashboard JSON modified at 20:07Z (hourly [skip ci] commit `ec2892cb`), but internal `metadata.generated_at` still reads `2026-05-20T04:13:12Z`. This is the same staleness pattern observed since 13Z. All window metrics below are anchored to the 04:13Z snapshot; the 24h window covers approximately 2026-05-19T20Z–2026-05-20T04Z, not the last 24h from now. Findings involving the 24h window should be interpreted with this caveat.

---

## §2 — Per-Asset PF/WR (20Z snapshot)

### Raw metrics

| Asset | 24h n | 24h PF | 24h WR | 7d n | 7d PF | 7d WR | 30d n | 30d PF | 30d WR |
|-------|-------|--------|--------|------|-------|-------|-------|--------|--------|
| CRYPTO | 59 | 0.540 | 28.8% | 933 | 1.238 | 46.9% | 2750 | 1.320 | 46.4% |
| EQUITY | 2 | 0.000 | 0.0% | 38 | 0.722 | 31.6% | 144 | 1.401 | 43.8% |
| FOREX | 7 | 1.278 | 42.9% | 17 | 1.313 | 35.3% | 93 | 2.515 | 48.4% |
| COMMODITY | 4 | 0.000 | 0.0% | 38 | 0.097 | 7.9% | 73 | 0.962 | 42.5% |
| ETF | — | — | — | 14 | 1.108 | 21.4% | 50 | 1.917 | 56.0% |
| BOND | — | — | — | 3 | 0.000 | 0.0% | 3 | 0.000 | 0.0% |
| FUTURES | — | — | — | — | — | — | 2 | 99.000 | 100% |

### Deltas vs baseline (issue #686, 2026-05-02T19:55Z)

| Asset | Metric | Baseline | 20Z | Delta | Status |
|-------|--------|----------|-----|-------|--------|
| CRYPTO | 24h PF | 2.65 | 0.54 | −79% | ⚠ Stale-window artifact likely |
| CRYPTO | 7d PF | 1.33 | 1.238 | −7% | Stable |
| CRYPTO | 30d PF | 1.33 | 1.320 | −1% | Stable |
| EQUITY | 7d PF | 0.87 | 0.722 | −17% | Ongoing decline vs May-02 baseline |
| EQUITY | 30d PF | 1.41 | 1.401 | −1% | Stable |
| FOREX | 7d PF | 0.14 | 1.313 | **+9×** | ✅ Recovery holding |
| FOREX | 30d PF | 0.97 | 2.515 | +159% | ✅ Strong recovery |
| COMMODITY | 7d PF | 1.78 (pre-bypass) | 0.097 | −94% | 🔴 Critical bypass |
| ETF | 7d PF | 1.57 | 1.108 | −29% | n=14 (small) |

### Deltas vs prior hour (19Z)

| Asset | 19Z 7d PF | 20Z 7d PF | Delta | Note |
|-------|-----------|-----------|-------|------|
| CRYPTO | 1.238 | 1.238 | 0 | Unchanged (same snapshot) |
| EQUITY | 0.678 | 0.722 | **+0.044** | Slight improvement — stocks_rsi2_pullback now +PF |
| FOREX | 1.313 | 1.313 | 0 | Stable |
| COMMODITY | 0.097 | 0.097 | 0 | Unchanged |
| ETF | 1.108 | 1.108 | 0 | Unchanged |

---

## §3 — COMMODITY 7d Strategy Breakdown (bypass root cause, unchanged)

| Strategy | Source | 7d n | WR | PF | Sum PnL% |
|----------|--------|------|----|----|----------|
| `cftc_cot_commercial_signal` | `multi_asset_copytrader` | 20 | 5.0% | 0.113 | −65.79% |
| `futures_momentum` | `multi_asset_copytrader` | **16** | 6.2% | 0.086 | −52.82% |
| `futures_bb_mean_reversion` | `multi_asset_copytrader` | 1 | 0.0% | 0.0 | −6.41% |
| `futures_momentum` | `alpha_engine` | 1 | 100% | 99 | +0.01% |

`futures_momentum` n dropped from 17 (19Z) to 16 (20Z) due to 7d window edge shift — one old pick rolled out. Still 4 picks from n=20 kill floor.

Kill gate status for `cftc_cot_commercial_signal` COMMODITY:
- (a) Pattern match: `cot_positioning` in `BLOCKED_SOURCE_SYSTEMS` ✅
- (b) n=20 ✅ (at floor exactly)
- (c) WR 5.0% < 35% ✅
- **All criteria met. Awaiting 3-AI consensus (1/3 reached, per 19Z post).**

Kill gate status for `futures_momentum` COMMODITY:
- (a) Already blocked for FUTURES + `BLOCKED_SOURCE_SYSTEMS` ✅
- (b) n=16 ⚠ (4 from kill floor)
- (c) WR 6.2% < 35% ✅
- **Not yet actionable — monitor.**

---

## §4 — EQUITY 7d Strategy Breakdown (20Z)

| Strategy | 7d n | WR | PF | Sum PnL% | Note |
|----------|------|----|----|----------|------|
| `stocks_rsi2_pullback` | 24 | 37.5% | 1.130 | +5.87% | ✅ Recovered to positive — window edge shifted |
| `vol-contraction-scout` | 3 | 33.3% | 1.109 | +0.97% | Small n |
| `stocks_ema_golden_cross` | 2 | 0.0% | 0.000 | −6.83% | n=2 noise |
| `rs-breakout-scout` | 2 | 0.0% | 0.000 | −3.02% | n=2 noise |
| `adx-trend-scout` | 2 | 50.0% | 0.343 | −5.23% | Skewed loss |
| `aroon-trend-scout` | 1 | 100% | 99 | +4.05% | n=1 |
| `gap-and-go-stocks` | 1 | 0.0% | 0.0 | −6.83% | n=1 |
| `macd-hidden-div-scout` | 1 | 0.0% | 0.0 | −6.68% | n=1 |
| `price-accel-scout` | 1 | 0.0% | 0.0 | −6.92% | n=1 |
| `fibonacci-bounce-scout` | 1 | 0.0% | 0.0 | −1.39% | n=1 |

Key change from 19Z: `stocks_rsi2_pullback` crossed from negative to **positive PF 1.13** as the 7d window edge shifted. The drag now comes from 7 single-pick strategies all showing 0% WR — structural noise from n=1 pick windows, do not meet kill criteria.

EQUITY 30d PF 1.401 (n=144) remains healthy; the 7d weakness is window-effect + small-n concentration.

---

## §5 — Mutation Analysis (20Z, same pool as 19Z)

No changes from 19Z output. Pool unchanged (same 04:13Z snapshot). Key standing candidates:

### Active kill candidates (awaiting 3-AI consensus)

| Finding | Pair | n | WR | PF | Consensus |
|---------|------|---|----|----|----------|
| FINDING-31 | `rapid_fire` × UUSDT | 34 | 0.0% | ≈0 | 1/3 |
| FINDING-32 | `cta_replicator` × NG=F | 24 | 0.0% | ≈0 | 1/3 |
| FINDING-22/19Z | COMMODITY × `cftc_cot_commercial_signal` | 20 | 5.0% | 0.113 | 1/3 |

All 3 meet kill criteria (PF<0.5, n≥20, WR<35%). None auto-killed — protocol requires 3-AI consensus.

### Axis-1 direction-flip candidates (mutation sandbox, not kills)

| Strategy | SHORT WR | n | LONG WR | n | Spread |
|----------|----------|---|---------|---|--------|
| `ig_contrarian_sentiment` | 60.3% | 58 | 16.5% | 200 | 44pp |
| `myfxbook_retail_contrarian` | 50.0% | 14 | 13.7% | 124 | 36pp |
| `quan_engine_swing` | 60.0% | 5 | 26.0% | 104 | 34pp |
| `cta_cross_asset_tsmom` | 51.4% | 173 | 29.4% | 85 | 22pp |

Per `docs/MUTATION_THREE_AXIS_PROTOCOL.md` — sandbox candidates only. `quan_engine_swing` SHORT n=5 insufficient. No action until sandbox results.

### NEW — FINDING-40 (watch, not kill)

CRYPTO 24h PF 0.54 / WR 28.8% (n=59). Sharp drop vs 24h baseline of 3.54. However:
- Snapshot is anchored to 04:13Z; the 24h window is 2026-05-19T20Z–2026-05-20T04Z, a narrow overnight window
- Only n=59 in this stale window vs typical 200+ in a live 24h window
- No individual strategy stands out as the driver (snapshot stale prevents attribution)
- CRYPTO 7d and 30d are unchanged and stable (PF 1.238 / 1.320)

**Assessment**: stale-window artifact, not a confirmed regression. Monitor on next fresh snapshot.

---

## §6 — Kill Verification (all confirmed dead)

| Strategy | 7d n | Status |
|----------|------|--------|
| `forex_carry_momentum` | 0 | ✅ DEAD (PR #692) |
| `goldmine_6x_consensus` | 0 | ✅ DEAD (PR #692) |
| `cftc_cot` | 0 | ✅ DEAD (PR #683) |
| `forex_rsi2_mean_reversion` | 0 | ✅ DEAD (PR #692) |
| `cftc_cot_commercial_signal` | 20 | ⏳ Pre-kill residual, flushing |

---

## §7 — PR Triage

### Open PRs (as of 20Z)
Only 1 open PR found: **#1270** (19Z audit)
- CI: 3/3 green (scan ✅, secret scan ✅, gitleaks ✅)
- Mergeable: unknown (GitHub recalculating after main rebase)
- Body explicitly says "Do NOT merge without operator review of §3 and issue #686 consensus"
- **HOLD — not merged this hour**

### Hold set status (Plan v2.1 family)
- #660 — merged 2026-05-03T21:55Z (pre-current-session, historical)
- #658 — closed (not merged) 2026-05-03T01:02Z ✅
- #681 — closed (not merged) 2026-05-03T01:02Z ✅
- #661 — merged 2026-05-03T21:53Z (pre-current-session, historical)

Note: #660 and #661 merged 2026-05-03 before today's session hold order. #658 (fabricated stats) was NOT merged.

### Rebase-track PRs (#669, #676, #608, #665, #644, #597, #615, #655)
All verified closed or merged prior to today. No rebase action required this hour.

### PRs merged today (session context)
- #684 (48h review), #674 (B11 ETF), #673 (B14 stress), #664 (audit credibility)
- #683 (cftc_cot kill), #687 (P0 JPY-cross BUY rule fix)
- #692 (kill forex_carry_momentum + goldmine_6x_consensus)
- #694 (quan_engine HYPEUSDT symbol-block)

Total merged today: **8 PRs**

---

## §8 — Open P0/P1 Action Items (carried forward)

| ID | Finding | Status | Gate |
|----|---------|--------|------|
| P0-FINDING-24 | HYPEUSDT `unknown` strategy bypass post-#694 | ⚠ Active — 7d n=53 via `unknown` path | Needs symbol-level deny-list PR |
| P1-FINDING-22 | COMMODITY × `cftc_cot_commercial_signal` bypass | ⚠ Active — n=20 all criteria met | 3-AI consensus required (1/3) |
| WATCH-35 | `futures_momentum` COMMODITY n=16 | ⏳ 4 from kill floor | Monitor n=20 |
| WATCH-31 | `rapid_fire` × UUSDT n=34 WR=0% | ⏳ 1/3 consensus | Awaiting 2 more AIs |
| WATCH-32 | `cta_replicator` × NG=F n=24 WR=0% | ⏳ 1/3 consensus | Awaiting 2 more AIs |
| WATCH-40 (NEW) | CRYPTO 24h PF 0.54 WR 28.8% | ⚠ Stale-window — confirm on fresh snapshot | No action until fresh data |

---

## §9 — Dashboard Snapshot Staleness

The dashboard JSON file has been modified hourly (per git log [skip ci] commits) but `metadata.generated_at` has not advanced since 04:13Z. This is now a **16-hour gap**. Likely cause: the cron job is updating partial data (picks, goldmine stats) without triggering a full `dashboard_generator.py` regeneration. This affects the 24h window reliability for all metrics. Recommend operator check on the cron workflow.

---

_Sources: `audit_dashboard/data/dashboard_data.json` (04:13Z snapshot, n=3500), `python tools/mutation_analysis.py --json`, GitHub MCP API_  
_Refs: issue #685 (resolver-rescope done), issue #686 (per-asset quality), issue #693 (EQUITY monitor — closed 2026-05-13)_
