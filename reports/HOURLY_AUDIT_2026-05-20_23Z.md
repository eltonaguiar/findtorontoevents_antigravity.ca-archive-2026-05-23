# Hourly Performance Audit — 2026-05-20T23Z

Generated: 2026-05-20T23:10Z  
Dashboard snapshot: **2026-05-20T04:13Z (18.9h stale)**  
Pool: 3,500 picks (n=3,500 cap)  
Prior slot: [22Z PR #1273](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/1273)

---

## 1. Dashboard Refresh Status

The `dashboard_data.json` snapshot remains at **04:13Z** — unchanged across all hourly slots today (19Z→23Z, 5 consecutive hours). The [skip ci] auto-refresh cron has not produced a new snapshot in 18.9 hours. All window-based metrics below derive from this single stale pool.

Impact: 24h window metrics are a stale-window artifact (shrinking n as older picks fall outside the 24h boundary without new picks entering). Class-level 7d/30d metrics are unaffected — the 30d window is fully populated and stable.

---

## 2. Per-Asset Metrics — 23Z

### Full table

| Asset | 24h n/PF/WR | 7d n/PF/WR | 30d n/PF/WR | Delta vs 22Z |
|-------|-------------|-----------|------------|-------------- |
| **CRYPTO** | n=42 PF=0.635 WR=28.6% | n=933 PF=1.226 WR=46.0% | n=2748 PF=1.314 WR=46.1% | 24h: n 52→42 (stale shrink); 7d: PF -0.014; 30d: PF -0.006 |
| **EQUITY** | n=0 | n=38 PF=0.722 WR=31.6% | n=144 PF=1.401 WR=43.8% | Unchanged — same snapshot |
| **FOREX** | n=7 PF=1.278 WR=42.9% | n=17 PF=1.313 WR=35.3% | n=93 PF=2.515 WR=48.4% | ✅ Stable |
| **COMMODITY** | n=0 | n=38 PF=0.097 WR=7.9% | n=73 PF=0.962 WR=42.5% | 🔴 Bypass unchanged |
| **ETF** | n=0 | n=14 PF=1.108 WR=21.4% | n=50 PF=1.917 WR=56.0% | Stable |
| **BOND** | n=0 | n=3 PF=0.0 WR=0.0% | n=3 PF=0.0 WR=0.0% | n=3 too small — watch |
| **FUTURES** | n=0 | n=0 | n=2 PF=inf | n<floor |

### Deltas vs documented baseline (issue #686 / task header)

| Asset | Baseline | 23Z | Delta | Status |
|-------|----------|-----|-------|--------|
| CRYPTO 24h PF | 3.54 | 0.635 | -82% | FINDING-40 stale artifact |
| CRYPTO 7d PF | 1.33 | 1.226 | -0.104 | Watch — within normal drift |
| CRYPTO 30d PF | 1.33 | 1.314 | -0.016 | Stable |
| EQUITY 7d PF | 0.87 | 0.722 | -0.148 | ⚠️ Continuing decline (issue #693) |
| EQUITY 30d PF | 1.41–2.18 | 1.401 | Stable | Supported |
| FOREX 7d PF | 0.14 (pre-#687) | 1.313 | +838% | ✅ PRs #687/#692 fully effective |
| FOREX 30d PF | 0.97 (pre-#687) | 2.515 | +159% | ✅ |
| COMMODITY 7d PF | 1.78 (pre-bypass) | 0.097 | -95% | 🔴 FINDING-22 bypass |

---

## 3. PR Triage

### Open PRs (4 total — all hourly audit)

| PR | Title | CI | Mergeable | Action |
|----|-------|----|-----------|-|
| #1273 | audit: 22Z | ✅ (3/3 green per prior slot) | CLEAN | **HOLD** — operator review required |
| #1272 | audit: 21Z | ✅ | — | **HOLD** |
| #1271 | audit: 20Z | ✅ | — | **HOLD** |
| #1270 | audit: 19Z | ✅ | — | **HOLD** |

No non-audit PRs open. All 4 are tracking/audit record PRs — operator must decide order of merge.

### Hold set verification (#660 #658 #681 #661)
- **#660**: Confirmed closed/merged 2026-05-03 — merged pre-hold-constraint. Plan v2.1 WINNER_FILTER claim refuted per issue #685.
- **#658, #681, #661**: Not in open PR list → closed. Plan v2.1 family effectively neutralised.

### Rebase check PRs (#669 #676 #608 #665 #644 #597 #615 #655)
- **#669**: Confirmed merged 2026-05-02 ✅
- **#676**: Confirmed merged 2026-05-03 ✅
- Remaining (#608, #665, #644, #597, #615, #655): not in open PR list → all closed/merged. No action needed.

**PRs merged this hour: 0**

---

## 4. New Kill Candidates (mutation_analysis.py scan)

Ran `python tools/mutation_analysis.py --json`. Kill criteria: PF<0.5 AND n>=20.

**Result: ZERO new PF<0.5 + n>=20 candidates in full pool.**

Consistent with recent kills removing the worst offenders.

### Mutation sandbox candidates (not kills — PF>0.5)

Axis-1 (directional split):

| Strategy | n | SHORT WR | LONG WR | Spread | Status |
|----------|---|---------|---------|--------|--------|
| `ig_contrarian_sentiment` | 258 | 60.3% | 16.5% | 44pp | Mutation sandbox |
| `myfxbook_retail_contrarian` | 138 | 50.0% | 13.7% | 36pp | Mutation sandbox |
| `quan_engine_swing` | 109 | 60.0% | 26.0% | 34pp | Mutation sandbox |
| `cta_cross_asset_tsmom` | 258 | 51.4% | 29.4% | 22pp | Mutation sandbox |

Per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`: run mutation/inverse/symbol-rotation before any direction block.

Axis-3 (symbol-variance):

| System | Worst symbol | Worst WR | n |
|--------|-------------|---------|---|
| `rapid_fire` | UUSDT | 0.0% | 34 (FINDING-31) |
| `cta_replicator` | NG=F | 0.0% | 24 (FINDING-32) |
| `multi_asset_copytrader` | PL=F/GC=F/HG=F | 0.0% | <20 each |

FINDING-31 and FINDING-32 dropped out of live 3500-pool but historical evidence valid. Still 1/3 AI consensus.

---

## 5. Open Findings Status

| Finding | Pair | n | WR | Criteria | Consensus | Action |
|---------|------|---|-----|----------|-----------|--------|
| FINDING-22 | COMMODITY × `cftc_cot_commercial_signal` | 20 | 5.0% PF=0.113 | ✅ all 3 met | **1/3** (5th consecutive Claude) | Awaiting Kimi/Copilot/Cursor |
| FINDING-31 | `rapid_fire` × UUSDT | 34 (hist.) | 0.0% | ✅ n≥20, WR<35% | 1/3 | Out of live pool |
| FINDING-32 | `cta_replicator` × NG=F | 24 (hist.) | 0.0% | ✅ n≥20, WR<35% | 1/3 | Out of live pool |
| FINDING-35 | `futures_momentum` COMMODITY | 17 | 11.8% PF=0.087 | n=17 (3 from floor) | Watch | window edge |
| FINDING-40 | CRYPTO 24h stale artifact | 42 | 28.6% | Stale-window only | Monitor | No action |
| **FINDING-41** | `stocks_rsi2_pullback` 30d | 47 | 36.2% PF=0.939 | 2/3 (PF>0.5 no kill) | PARTIAL RECOVERY | Mutation sandbox |

### FINDING-41 Update at 23Z

**7d recovered:** n=25, WR=40.0%, PF=1.175, sum=+7.87%  
**30d still sub-1:** n=47, WR=36.2%, PF=0.939, sum=-5.35%

7d recovery from 34.8% (22Z) to 40.0% (23Z) = window-edge normalization. 30d weakness meets 2/3 kill criteria but PF=0.939 > 0.5 floor → not a kill. Axis-1 mutation sandbox recommended.

---

## 6. Kill Verifications — All Green ✅

| Strategy | 7d n | Status |
|----------|------|--------|
| `forex_carry_momentum` | 0 | ✅ PR #692 effective |
| `goldmine_6x_consensus` | 0 | ✅ PR #692 effective |
| `cftc_cot` | 0 | ✅ PR #683 effective |
| `forex_rsi2_mean_reversion` | 0 | ✅ PR #692 effective |

---

## 7. FINDING-24 — HYPEUSDT Bypass

PR #694 (quan_engine HYPEUSDT symbol-block) merged today per session summary. Verification deferred until next fresh snapshot confirms 7d n drops from 53.

---

## 8. Issue #685 Resolver-Rescope Gate

No new PRs claiming "widen re-resolve scope". Resolver-rescope work DONE per issue #685.

---

## 9. Summary

| Item | Status |
|------|--------|
| Dashboard refresh | ❌ 18.9h stale — same 04:13Z snapshot all day |
| New PF<0.5+n≥20 kills | 0 |
| PRs merged this hour | 0 |
| EQUITY 7d | ⚠️ PF=0.722 (declining, #693 monitor) |
| FOREX recovery | ✅ 7d PF=1.313 vs 0.14 pre-#687 |
| COMMODITY bypass | 🔴 FINDING-22 at 1/3 consensus (5th hour) |
| All confirmed kills | ✅ 7d n=0 each |
| stocks_rsi2_pullback | ℹ️ 7d recovered; 30d PF=0.939 (mutation sandbox) |

**Next priority:** FINDING-22 needs 2nd+3rd AI confirmation to add `("COMMODITY", "cftc_cot_commercial_signal")` to `BLOCKED_ASSET_STRATEGY_PAIRS` in `audit_trail/quality_gates.py`.

---

_Generated by Claude Sonnet 4.6 — 2026-05-20T23:10Z_
