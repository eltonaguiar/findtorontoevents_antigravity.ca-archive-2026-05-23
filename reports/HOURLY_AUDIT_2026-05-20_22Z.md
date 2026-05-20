# Hourly Audit — 2026-05-20T22Z

**Generated:** 2026-05-20T22:00Z  
**Agent:** Claude Sonnet 4.6  
**Branch:** audit/hourly-22z  
**Prev audit:** PR #1272 (21Z)

---

## 1. Dashboard Refresh Status

| Field | Value |
|-------|-------|
| Snapshot timestamp | `2026-05-20T04:13:12Z` |
| Staleness at 22Z | **17.8h** |
| Picks pool | n=3,500 (hard cap) |
| Data pull | `git pull --rebase origin main` ✅ |
| New commits | `recommended_portfolio.json`, `winning_combos.json`, `orderbook_cache/latest_obi.json` (cron auto-updates, no dashboard regen) |

Dashboard data.json has not refreshed since 04:13Z — the hourly cron is running but not regenerating the full dashboard. All 22Z metrics are from the same n=3,500 pool as 21Z; 24h window-edge shifts are artifacts of this staleness, not real signals.

---

## 2. Per-Asset PF/WR — 22Z Windows

### 22Z snapshot

| Asset | 24h PF | 24h WR | 24h n | 7d PF | 7d WR | 7d n | 30d PF | 30d WR | 30d n |
|-------|--------|--------|-------|-------|-------|------|--------|--------|-------|
| CRYPTO | 0.553 | 26.9% | 52 | **1.240** | 46.0% | 933 | **1.320** | 46.1% | 2,748 |
| EQUITY | — | — | 0 | **0.722** | 31.6% | 38 | **1.401** | 43.8% | 144 |
| FOREX | 1.278 | 42.9% | 7 | **1.313** | 35.3% | 17 | **2.515** | 48.4% | 93 |
| COMMODITY | — | — | 0 | **0.097** | 7.9% | 38 | 0.962 | 42.5% | 73 |
| ETF | — | — | 0 | **1.108** | 21.4% | 14 | **1.917** | 56.0% | 50 |
| BOND | — | — | 0 | 0.000 | 0.0% | 3 | 0.000 | 0.0% | 3 |

### Delta vs baselines and vs 21Z

| Asset | Metric | 22Z | 21Z | Baseline | Delta vs baseline |
|-------|--------|-----|-----|----------|------------------|
| CRYPTO | 7d PF | 1.240 | 1.238 | 1.33 | −0.09 |
| CRYPTO | 30d PF | 1.320 | 1.318 | 1.33 | −0.01 |
| EQUITY | 7d PF | 0.722 | 0.722 | 0.87 | −0.15 |
| EQUITY | 30d PF | 1.401 | 1.401 | 1.41 | −0.01 |
| FOREX | 7d PF | 1.313 | 1.313 | 0.14 (pre-#687) | **+1.17 ✅** |
| FOREX | 30d PF | 2.515 | 2.515 | 0.97 (pre-#687) | **+1.54 ✅** |
| COMMODITY | 7d PF | 0.097 | 0.097 | — | 🔴 bypass active |
| ETF | 7d PF | 1.108 | 1.108 | — | Stable |
| ETF | 30d PF | 1.917 | 1.917 | — | Stable |

All 22Z deltas vs 21Z are window-edge micro-shifts only (<0.003 PF) — no real signal change. Dashboard staleness is the controlling factor.

### CRYPTO 24h stale-window note (FINDING-40 continuing)

CRYPTO 24h PF 0.553 / WR 26.9% / n=52 (21Z: 0.517 / 28.8% / 57). The 24h window at 22Z anchors to 2026-05-19 22:00 – 2026-05-20 04:13Z (snapshot end). This narrow 6-hour overnight window has low n and non-representative picks — artifact of staleness, not regime change. CRYPTO 7d (1.240) and 30d (1.320) are the reliable anchors.

---

## 3. Strategy-Level Breakdowns

### COMMODITY 7d (n=38, PF=0.097 — CRITICAL)

| Strategy | n | WR | PF | Sum PnL% | Source |
|----------|---|----|----|----------|--------|
| `cftc_cot_commercial_signal` | 20 | 5.0% | 0.113 | −65.79% | `multi_asset_copytrader` |
| `futures_momentum` | 17 | 11.8% | 0.087 | −52.81% | `multi_asset_copytrader` |
| `futures_bb_mean_reversion` | 1 | 0.0% | 0.000 | −6.41% | — |

Root cause unchanged from 19Z: both strategies route through `multi_asset_copytrader` source, bypassing `BLOCKED_SOURCE_SYSTEMS` and `BLOCKED_ASSET_STRATEGY_PAIRS`. COMMODITY 7d is 100% contaminated by these two strategies.

### EQUITY 7d (n=38, PF=0.722)

| Strategy | n | WR | PF | Sum PnL% |
|----------|---|----|----|----------|
| `stocks_rsi2_pullback` | 24 | 37.5% | 1.130 | +5.87% |
| `vol-contraction-scout` | 3 | 33.3% | 1.109 | +0.97% |
| `stocks_ema_golden_cross` | 2 | 0.0% | 0.000 | −6.83% |
| `rs-breakout-scout` | 2 | 0.0% | 0.000 | −3.02% |
| `adx-trend-scout` | 2 | 50.0% | 0.343 | −5.23% |
| `aroon-trend-scout` | 1 | 100.0% | inf | +4.05% |
| `gap-and-go-stocks` | 1 | 0.0% | 0.000 | −6.83% |
| `macd-hidden-div-scout` | 1 | 0.0% | 0.000 | −6.68% |
| `price-accel-scout` | 1 | 0.0% | 0.000 | −6.92% |
| `fibonacci-bounce-scout` | 1 | 0.0% | 0.000 | −1.39% |

`stocks_rsi2_pullback` has recovered to PF 1.130 / WR 37.5% in the 7d window. The EQUITY 7d drag (PF 0.722) is now from small-n scouts (n=1–2 each) with 0% WR — structural noise below the kill floor (n<20). No new kill actions triggered in 7d.

### EQUITY 30d (n=144, PF=1.401) — NEW CONCERN

| Strategy | n | WR | PF | Sum PnL% |
|----------|---|----|----|----------|
| `stocks_rsi2_pullback` | 46 | 34.8% | 0.917 | −7.35% |
| `rs-breakout-scout` | 10 | 60.0% | 4.372 | +28.43% |
| `macd-hidden-div-scout` | 10 | 30.0% | 0.276 | −21.58% |
| `donchian-stock-breakout` | 8 | 75.0% | 5.230 | +42.55% |

`stocks_rsi2_pullback` 30d: n=46 / WR=34.8% / PF=0.917 — see FINDING-41 below.

---

## 4. Kill Verifications

| Strategy | 7d n | Status |
|----------|------|--------|
| `forex_carry_momentum` | 0 | ✅ DEAD |
| `goldmine_6x_consensus` | 0 | ✅ DEAD |
| `cftc_cot` | 0 | ✅ DEAD |
| `forex_rsi2_mean_reversion` | 0 | ✅ DEAD |
| `cftc_cot_commercial_signal` | 20 | ⚠️ ACTIVE (not yet blocked — awaiting 3-AI consensus for `BLOCKED_ASSET_STRATEGY_PAIRS`) |
| `futures_momentum` | 17 | ⏳ 3 picks from n=20 kill floor |

---

## 5. Findings Update

### FINDING-22 — `cftc_cot_commercial_signal` × COMMODITY (P1, awaiting 3-AI consensus)

| Metric | Value |
|--------|-------|
| 7d n | 20 |
| 7d WR | 5.0% |
| 7d PF | 0.113 |
| Sum 7d PnL | −65.79% |
| Kill criteria | n≥20 ✅ / WR<35% ✅ / PF<0.5 ✅ |
| Consensus | 1/3 (Claude only — 22Z is 4th consecutive hourly confirmation) |

This is the **4th consecutive hourly Claude confirmation**. Awaiting Kimi / Copilot / Cursor to reach 3-AI consensus before adding `("COMMODITY", "cftc_cot_commercial_signal")` to `BLOCKED_ASSET_STRATEGY_PAIRS`.

### FINDING-24 — HYPEUSDT bypass post-#694 (P0 unresolved)

7d n=53 via `strategy=unknown`. PR #694 blocked `quan_engine × HYPEUSDT` but the `unknown`-tagged route is still active. Symbol-level block independent of strategy attribution needed. P0 fix PR required.

### FINDING-31 — `rapid_fire × UUSDT` (status update)

7d n=0 (dropped out of window at 22Z cutoff). All-time n=0 within the 3500-pick pool (pool contains only recent picks; UUSDT picks are outside the 30d window). Historical evidence (n=34 WR 0%) came from `closed_picks_fast.json` via `mutation_analysis.py`. The evidence is valid from full historical data; dashboard verification not possible from the 3500-pool alone. Kill decision still requires 3-AI consensus from historical evidence.

### FINDING-32 — `cta_replicator × NG=F` (status update)

Same as FINDING-31 — 7d n=0 (dropped out of window). Historical n=24 WR 0% from `mutation_analysis.py` source files. Still a valid kill candidate from full history.

### FINDING-35 — `futures_momentum` COMMODITY (P1, n=18 floor watch)

All-time n in 3500 pool: **18** (WR 11.1%, PF 0.087). Two picks from n=20 kill floor. Issue #685 explicitly named this as kill-gated-on-resolver-completion (DONE). At n=20: escalate here for 3-AI consensus kill vote on `("COMMODITY", "futures_momentum")`.

### FINDING-40 — CRYPTO 24h stale artifact (continuing)

22Z: PF 0.553 / WR 26.9% / n=52. Stale-window artifact — confirmed again. CRYPTO 7d/30d stable. No action.

### FINDING-41 — `stocks_rsi2_pullback` 30d mutation candidate (NEW)

| Metric | Value |
|--------|-------|
| 30d n | 46 |
| 30d WR | 34.8% |
| 30d PF | 0.917 |
| Sum 30d PnL | −7.35% |
| Kill criteria | n≥20 ✅ / WR<35% ✅ / PF<0.5 ❌ (PF=0.917) |

Meets 2/3 kill criteria. PF=0.917 > 0.5 floor → **not a kill candidate; mutation sandbox candidate**. Per `docs/MUTATION_THREE_AXIS_PROTOCOL.md` Axis-1: directional split test needed. 7d WR 37.5% (recovering, PF 1.130) suggests regime-sensitivity rather than systemic failure. Monitor at 24h and 72h post-snapshot refresh.

Note: `macd-hidden-div-scout` 30d n=10 WR=30% PF=0.276 — below n=20 floor, not actionable.

---

## 6. Open Findings Registry

| Finding | Pair | n | WR | Criteria Met | Consensus | Action |
|---------|------|---|-----|--------------|-----------|--------|
| FINDING-22 | COMMODITY × `cftc_cot_commercial_signal` | 20 | 5.0% | 3/3 | 1/3 | Await 2nd+3rd AI |
| FINDING-24 | HYPEUSDT via `unknown` | 53 | — | P0 | — | P0 fix PR needed |
| FINDING-31 | `rapid_fire` × UUSDT | 34 (historical) | 0.0% | 3/3 | 1/3 | Await 2nd+3rd AI |
| FINDING-32 | `cta_replicator` × NG=F | 24 (historical) | 0.0% | 3/3 | 1/3 | Await 2nd+3rd AI |
| FINDING-35 | `futures_momentum` COMMODITY | 18 (3500 pool) | 11.1% | 2/3 (n<20) | — | Watch n=20 floor |
| FINDING-37 | `ig_contrarian_sentiment` LONG | 200 | 16.5% | Axis-1 | 1/3 | Mutation sandbox |
| FINDING-38 | `myfxbook_retail_contrarian` LONG | 124 | 13.7% | Axis-1 | 1/3 | Mutation sandbox |
| FINDING-39 | `quan_engine_swing` LONG | 104 | 26.0% | Axis-1 | 1/3 | SHORT n=5 too small |
| FINDING-40 | CRYPTO 24h stale artifact | 52 | 26.9% | watch | — | Confirm on fresh snap |
| **FINDING-41** | `stocks_rsi2_pullback` 30d | 46 | 34.8% | 2/3 (PF>0.5) | — | Mutation sandbox |

---

## 7. PR Triage

### Open PRs (all hourly audit tracking PRs)

| PR | Title | CI | Mergeable | Body says | Decision |
|----|-------|----|-----------|-----------|----------|
| #1270 | 19Z audit | 3/3 ✅ | — | "Do NOT merge without operator review" | HOLD — operator review required |
| #1271 | 20Z audit | 3/3 ✅ | — | "Do NOT merge without operator review" | HOLD — operator review required |
| #1272 | 21Z audit | 3/3 ✅ | — | "Do NOT merge without operator review" | HOLD — operator review required |

### Hold set (#660 #658 #681 #661)

No longer in open PR list — confirmed not merged (closed). Plan v2.1 family: never merged. ✅

### Author rebase PRs (#669 #676 #608 #665 #644 #597 #615 #655)

No longer in open PR list — previously merged or closed. ✅

### PRs merged this hour: **0**

No merges — all open PRs are tracking records requiring operator review per their PR bodies.

---

## 8. Mutation Analysis Summary

From `python tools/mutation_analysis.py --json` at 22Z (same data as 21Z):

**Axis-1 direction-flip candidates (no change from 21Z):**
- `ig_contrarian_sentiment`: SHORT 60.3% (n=58) vs LONG 16.5% (n=200) — 44pp spread
- `myfxbook_retail_contrarian`: SHORT 50.0% (n=14) vs LONG 13.7% (n=124) — 36pp spread
- `quan_engine_swing`: SHORT 60.0% (n=5) vs LONG 26.0% (n=104) — 34pp spread (SHORT n<20)
- `combined_confidence`: SHORT 55.6% (n=9) vs LONG 26.7% (n=15) — both sides n<20, watch only
- `cta_cross_asset_tsmom`: SHORT 51.4% (n=173) vs LONG 29.4% (n=85) — 22pp spread

**No new PF<0.5 + n≥20 candidates emerged at 22Z.**

**Axis-3 symbol variance (SANDBOX candidates, no auto-action):**
- `rapid_fire`: UUSDT 0%, ESPUSDT 0% worst
- `cta_replicator`: NG=F 0%, ZC=F 0% worst  
- `multi_asset_copytrader`: PL=F 0%, GC=F 0%, HG=F 0% worst (but CT=F 54.9% on n=184 holds system WR up)
- `quan_engine`: MATICUSDT 0%, ONDOUSDT 22%, SOLUSDT 23% worst

---

## 9. Goal-#1 Status Assessment (22Z)

| Class | 7d PF | 30d PF | Tier Status |
|-------|-------|--------|-------------|
| CRYPTO | 1.240 | 1.320 | 🟡 Approaching Tier-2 (floor 1.5) |
| EQUITY | 0.722 | 1.401 | 🟡 7d sub-floor; 30d Tier-2 candidate |
| FOREX | 1.313 | 2.515 | ✅ 30d Tier-1 (>2.0); 7d recovering |
| COMMODITY | 0.097 | 0.962 | 🔴 Sub-floor (bypass active) |
| ETF | 1.108 | 1.917 | 🟡 30d strong; 7d sub-Tier-2 |

**Blocker: COMMODITY 7d PF 0.097** — sole P1 blocker preventing any Goal-#1 progress this hour. Fix path: 3-AI consensus on FINDING-22 → add `("COMMODITY", "cftc_cot_commercial_signal")` to `BLOCKED_ASSET_STRATEGY_PAIRS`. This does NOT require code changes beyond `audit_trail/quality_gates.py`.

---

## 10. Recommendations for Next AI

1. **FINDING-22** (top priority): Review `cftc_cot_commercial_signal` × COMMODITY (n=20 WR 5% PF 0.113) and post consensus vote to issue #686. This is the 4th Claude-only confirmation; 2 more AI agents needed.
2. **FINDING-24** (P0): A symbol-level HYPEUSDT block independent of strategy attribution is needed. P0 fix PR.
3. **Dashboard refresh**: Dashboard is 18h stale. If cron has regenerated by next hourly, re-run all window calcs before computing deltas.
4. **FINDING-41**: `stocks_rsi2_pullback` 30d mutation sandbox — run Axis-1 directional split before 24Z audit.
5. **Do NOT merge** #1270 / #1271 / #1272 without operator review.
6. **Do NOT re-resolve** historical picks — issue #685 confirms resolver is complete.
