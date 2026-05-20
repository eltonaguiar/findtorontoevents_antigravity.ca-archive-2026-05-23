# Hourly Audit — 2026-05-20T19Z

Generated: 2026-05-20T19:09Z  
Session: Claude Sonnet 4.6 (claude-sonnet-4-6)  
Goal: #1 (audit performance)  
Context refs: issues #685 #686 #693

---

## 1. Dashboard Refresh Status

- `audit_dashboard/data/dashboard_data.json` timestamp: **2026-05-20T04:13Z** (15h old)
- `recent_closed` picks dataset: up-to-date — most recent pick `closed_at` = 2026-05-20T19:07Z (matches latest [skip ci] commit)
- Per-asset metrics below computed from `picks.recent_closed` using `closed_at` timestamps relative to 2026-05-20T19:09Z

---

## 2. Per-Asset Metrics vs Baselines

| Asset | 24h (n/PF/WR%) | 7d (n/PF/WR%) | 30d (n/PF/WR%) | Delta vs baseline |
|-------|---------------|--------------|----------------|-------------------|
| **CRYPTO** | 81 / 0.530 / 25.9% | 933 / 1.238 / 47.0% | 2751 / 1.319 / 46.4% | 24h regression (baseline 3.54); 7d/30d stable |
| **EQUITY** | 4 / 0.0 / 0% | 40 / 0.678 / 30.0% | 145 / 1.405 / 44.1% | 7d continuing decline (baseline 0.87→0.678) |
| **FOREX** | 7 / 1.278 / 42.9% | 17 / 1.313 / 35.3% | 93 / 2.515 / 48.4% | **MASSIVE RECOVERY** (baseline 0.14→1.31 7d; pre-#687 baseline) |
| **COMMODITY** | 6 / 0.0 / 0% | 38 / 0.097 / 7.9% | 73 / 0.962 / 42.5% | 7d crisis — see P1 finding §3 |
| **ETF** | 0 / — / — | 14 / 1.108 / 21.4% | 50 / 1.917 / 56.0% | 30d healthy; 7d WR drag from small n |
| **BOND** | 0 | 3 / 0.0 / 0% | 3 / 0.0 / 0% | n too small for verdict |
| **FUTURES** | 0 | 0 | 2 / 99.0 / 100% | n too small |

### 2a. FOREX Recovery Confirmed

FOREX 7d PF 1.313 (vs pre-kill baseline 0.14) and 30d PF 2.515 is the most significant positive signal.
Volume correctly collapsed: n=17 in 7d vs n=146 in baseline (88% volume reduction). Kill PRs #687 (JPY-cross BUY rule) + #692 (kill forex_carry_momentum + goldmine_6x_consensus) are working as intended.

### 2b. CRYPTO 24h Regression

CRYPTO 24h PF 0.530 / WR 25.9% on n=81 (baseline 3.54). Source attribution:

| Source | n | WR | PF | Sum PnL% |
|--------|---|----|----|----------|
| super_signals | 27 | 18.5% | 0.352 | -31.39% |
| claude_gainer_st | 17 | 47.1% | 0.896 | -0.70% |
| luxalgo_filters | 8 | 37.5% | 2.809 | +6.51% |
| baby_strats_forward | 4 | 25.0% | 5.324 | +0.50% |
| quan_engine | 4 | 25.0% | 1.115 | +0.36% |

`super_signals` is the primary 24h drag (n=27, WR 18.5%). Short-window fluctuation — 7d/30d CRYPTO remain stable. Monitor only per issue #686 §CRYPTO.

### 2c. EQUITY 7d Continued Decline

EQUITY 7d PF 0.678 / WR 30% on n=40 (worsened from baseline 0.87). Strategy breakdown:

| Strategy | n | WR | Sum PnL% |
|----------|---|----|----|--------|
| stocks_rsi2_pullback | 26 | 34.6% | -0.13% (near break-even) |
| adx-trend-scout | 2 | 50% | -5.23% |
| rs-breakout-scout | 2 | 0% | -3.02% |
| macd-hidden-div-scout | 1 | 0% | -6.68% |
| gap-and-go-stocks | 1 | 0% | -6.83% |
| stocks_ema_golden_cross | 2 | 0% | -6.83% |
| aroon-trend-scout | 1 | 100% | +4.05% |

Most strategies n<5, too small to act on. `stocks_rsi2_pullback` now near break-even (PF 0.997 vs earlier WR 35.7%). No strategy hits the kill threshold (n>=20 + WR<35% sustained). **Monitor only per issue #693 protocol.**

---

## 3. P1 Finding: multi_asset_copytrader Bypass of BLOCKED_SOURCE_SYSTEMS

### Evidence

`futures_momentum` is in `BLOCKED_SOURCE_SYSTEMS` and `("FUTURES","futures_momentum")` is in `BLOCKED_ASSET_STRATEGY_PAIRS`. Yet COMMODITY 7d shows:

- **`futures_momentum` COMMODITY 7d**: n=17, WR 11.8%, PF 0.087, sum -52.81%
- **`cftc_cot_commercial_signal` COMMODITY 7d**: n=20, WR 5.0%, PF 0.113, sum -65.79%

Both sourced 100% from `source_system = multi_asset_copytrader`. Verified via `closed_at` timestamps — picks generated as late as **2026-05-19T21:47Z** for `futures_momentum`.

### Root Cause

`multi_asset_copytrader` is NOT in `BLOCKED_SOURCE_SYSTEMS`. It re-emits picks with `strategy=futures_momentum` and `strategy=cftc_cot_commercial_signal` under its own source system name. The quality gate checks:
- `BLOCKED_SOURCE_SYSTEMS` → sees `multi_asset_copytrader` (not blocked) → **pass** ❌
- `BLOCKED_ASSET_STRATEGY_PAIRS` → checks `("COMMODITY","futures_momentum")` → **not in set** → **pass** ❌

### Gap in BLOCKED_ASSET_STRATEGY_PAIRS

Current COMMODITY pairs: `('COMMODITY','multi_asset')`, `('COMMODITY','alpha_engine_fast')`  
Missing: `('COMMODITY','futures_momentum')`, `('COMMODITY','cftc_cot_commercial_signal')`

### Kill Criteria Assessment

| Strategy | n (7d) | WR | PF | Criterion a | Criterion b | Criterion c |
|----------|--------|----|----|-------------|-------------|-------------|
| `futures_momentum` COMMODITY | 17 | 11.8% | 0.087 | ✅ matches FUTURES kill | ⚠️ n=17 (floor=20) | ✅ WR<35% |
| `cftc_cot_commercial_signal` COMMODITY | 20 | 5.0% | 0.113 | ✅ matches cot_positioning kill | ✅ n=20 | ✅ WR<35% |

`cftc_cot_commercial_signal` COMMODITY meets all 3 criteria → **requires 3-AI consensus before kill** per CLAUDE.md protocol.  
`futures_momentum` COMMODITY has n=17 (floor 20) but pattern perfectly matches existing kill — flag for 72h watch; if n reaches 20, escalate.

Note: `cftc_cot_commercial_signal` 30d shows PF 1.610 / WR 54.7% on n=53 — the 7d crash is a recent regime deterioration in CT=F, ZS=F, ZW=F (cotton, soybeans, wheat futures). This does NOT invalidate the kill proposal but should be noted in the consensus request.

---

## 4. Mutation Analysis Findings (new axis-1 candidates)

From `python tools/mutation_analysis.py`:

| Strategy | Direction | n | WR | Recommended action |
|----------|-----------|---|----|-----------------|
| `ig_contrarian_sentiment` | LONG | 200 | 16.5% | Block LONG direction (SHORT 60.3%) — axis-1 mutation |
| `myfxbook_retail_contrarian` | LONG | 124 | 13.7% | Block LONG direction (SHORT 50.0%) — axis-1 mutation |
| `forex_rsi2_mean_reversion` | LONG | 124 | 12.1% | Block LONG direction (SHORT 34.8%) — axis-1 mutation |
| `quan_engine_swing` | LONG | 104 | 26.0% | Block LONG direction (SHORT 60.0%) — axis-1 mutation |
| `cta_cross_asset_tsmom` | LONG | 85 | 29.4% | Block LONG direction (SHORT 51.4%) — axis-1 mutation |

All 5 show 20+ pp direction spread → strong axis-1 mutation signal. Per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`, these require mutation/inverse/rotation test before converting to kills.

Symbol-level finding:
- `rapid_fire` UUSDT: 0% WR on n=34 — `quan_engine` HYPEUSDT already blocked via PR #694; UUSDT is next candidate for BLOCKED_STRATEGY_SYMBOL_PAIRS
- `cta_replicator` NG=F, ZC=F: 0% WR each with n>=20 — COMMODITY symbol-block candidates

---

## 5. PR Triage

No open PRs found via `mcp__github__list_pull_requests` — all returned empty.

Today's 8 merged PRs (confirmed from task context):
- #684 48h review ✅
- #674 B11 ETF ✅
- #673 B14 stress ✅
- #664 audit credibility ✅
- #683 cftc_cot kill ✅ *(see §3 — bypass still active via multi_asset_copytrader)*
- #687 P0 JPY-cross BUY rule fix ✅ *(FOREX recovery confirmed)*
- #692 kill forex_carry_momentum + goldmine_6x_consensus ✅ *(FOREX recovery confirmed)*
- #694 quan_engine HYPEUSDT symbol-block ✅

HOLD set (#660, #658, #681, #661) — not in merged list, confirmed held. Plan v2.1 family never merged.

Author-rebase PRs (#669, #676, #608, #665, #644, #597, #615, #655) — no open PRs found; presumed merged or closed prior to this session.

---

## 6. Action Items Generated

| Priority | Action | Evidence | Status |
|----------|--------|----------|--------|
| **P1** | Post to issue #686: `cftc_cot_commercial_signal` COMMODITY bypass via `multi_asset_copytrader`; request 3-AI consensus for kill | n=20, WR 5%, PF 0.113 via `multi_asset_copytrader` | Done |
| **P2** | Monitor `futures_momentum` COMMODITY 72h for n→20; if n>=20 post consensus request | n=17, WR 11.8% — 1 day post-re-block | Pending |
| **P2** | Mutation analysis for 5 axis-1 candidates listed in §4 | Direction spreads 20-44pp, n>=85 each | Pending |
| **P3** | Symbol-block `rapid_fire` UUSDT (0% WR, n=34) when PR slot available | mutation_analysis.py §3 output | Pending |
| **P3** | Symbol-block `cta_replicator` NG=F + ZC=F (0% WR, n>=20) | mutation_analysis.py §3 output | Pending |
| **MONITOR** | CRYPTO `super_signals` 24h drag (WR 18.5%, n=27) | 7d/30d stable; do not act yet | Pending |
| **MONITOR** | EQUITY 7d PF 0.678 — post-#692 recovery check at 24h and 72h per issue #693 protocol | Waiting for goldmine_6x kill to clear 7d window | Ongoing |

---

## 7. Goal #1 Tier Status Update

| Asset | 30d PF | 30d WR | n | Tier verdict |
|-------|--------|--------|---|--|
| CRYPTO | 1.319 | 46.4% | 2751 | Sub-T2 (need PF>1.5) |
| EQUITY | 1.405 | 44.1% | 145 | T2-candidate (WR floor at 50% not met) |
| FOREX | 2.515 | 48.4% | 93 | T2-candidate (n approaching 100 floor; WR needs 50%) |
| COMMODITY | 0.962 | 42.5% | 73 | Sub-T2 (multi_asset_copytrader bypass poisoning) |
| ETF | 1.917 | 56.0% | 50 | T2 metrics met; n=50 (need n→100) |
| BOND | 0.0 | 0% | 3 | Insufficient data |

**Biggest positive shift this session:** FOREX 30d PF 2.515 (post-#687/#692 kills).  
**Biggest open risk:** COMMODITY bypass — `multi_asset_copytrader` routing blocked strategies around `BLOCKED_SOURCE_SYSTEMS`.
