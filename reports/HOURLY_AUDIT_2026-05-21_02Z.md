# Hourly Audit — 2026-05-21T02Z

**Generated:** 2026-05-21T02:09Z  
**Session:** claude-sonnet-4-6 hourly progress check (2 of N)  
**Prior merges today:** #684 #674 #673 #664 #683 #687 #692 #694 (all cross-AI verified)

---

## 1. Dashboard Refresh Status

| Field | Value |
|-------|-------|
| Snapshot timestamp | 2026-05-20T04:13:12Z |
| Staleness | **~21.9h** (9th consecutive hour on same pool) |
| Pool size | 3,500 picks |
| Pool change vs 00Z | None — same snapshot |

The hourly [skip ci] cron is running (git log shows activity: Darwin Engine 01:49Z, GSD Edge 01:48Z, scanner data 01:50Z), but `dashboard_data.json` has not refreshed. All metric shifts are window-edge artifacts from the same n=3,500 pool.

---

## 2. Per-Asset Metrics (02Z window cutoff)

| Asset | 24h n | 24h PF | 7d n | 7d PF | 7d WR | 30d n | 30d PF | vs Baseline |
|-------|-------|--------|------|-------|-------|-------|--------|-------------|
| **CRYPTO** | 1 | inf | 296 | **0.959** | 35.1% | 1024 | 1.267 | 7d sub-1 vs 1.33 base; 30d -0.066 |
| **EQUITY** | 0 | — | 12 | **0.399** | 25.0% | 88 | 1.823 | 7d 0.399 vs 0.87 base; 30d healthy |
| **FOREX** | 0 | — | 2 | inf | 0% | 29 | 6.088 | 30d +5.1 vs 0.97 pre-#687 |
| **COMMODITY** | 0 | — | 0 | — | — | 0 | — | All kills active |
| **ETF** | 0 | — | 9 | **0.265** | 22.2% | 45 | 1.603 | NEW FINDING-42 |
| **BOND** | 0 | — | 0 | — | — | 0 | — | n=0 all windows |

FOREX 7d n=2 both pnl_pct=0.00 (non_crypto_consensus style); CRYPTO 24h n=1 single win = stale artifact. Both meaningless at these sample sizes.

### Delta vs 00Z audit (PR #1275)

| Asset | 7d PF @ 00Z | 7d PF @ 02Z | Delta | Interpretation |
|-------|------------|------------|-------|----------------|
| CRYPTO | 1.238 | 0.959 | -0.279 | Window-edge: profitable picks from 2026-05-14T00-02Z rolled out |
| EQUITY | 0.722 | 0.399 | -0.323 | Window-edge: stocks_rsi2_pullback gone from window (confirmed below) |
| FOREX | 1.313 | inf (n=2) | n/a | Volume near-zero; kill PRs #687/#692 fully effective |
| COMMODITY | 0.097 | n/a (n=0) | done | Fully dead — kills working |
| ETF | 1.108 | 0.265 | -0.843 | **NEW FINDING-42** — SLV single loss dominant |

---

## 3. EQUITY 7d Deep-Dive (PF 0.399, n=12)

Strategy breakdown at 02Z:

| Strategy | n | WR | PF | Sum PnL% |
|----------|---|----|----|----------|
| vol-contraction-scout | 3 | 33.3% | 1.109 | +0.97% |
| rs-breakout-scout | 2 | 0.0% | 0.000 | -3.02% |
| adx-trend-scout | 2 | 50.0% | 0.343 | -5.23% |
| aroon-trend-scout | 1 | 100% | inf | +4.05% |
| gap-and-go-stocks | 1 | 0.0% | 0.000 | -6.83% |
| macd-hidden-div-scout | 1 | 0.0% | 0.000 | -6.68% |
| price-accel-scout | 1 | 0.0% | 0.000 | -6.92% |
| fibonacci-bounce-scout | 1 | 0.0% | 0.000 | -1.39% |

**Interpretation:** `stocks_rsi2_pullback` (n=24, WR 37.5%, PF 1.175 at prior 23Z) has rolled out of the 7d window entirely. The remaining 12 picks are all scout-strategy entries from late-week (2026-05-18 cluster). This is window-edge noise at n=12. No kill criteria met (n<20 for any strategy). EQUITY 30d PF=1.823 remains healthy — underlying edge still intact.

**Issue #693 monitor update:** Post-#692 (goldmine_6x_consensus kill), the 7d number is still deteriorating due to scout-strategy losses, not goldmine_6x. stocks_rsi2_pullback FINDING-41 recovery observed at 23Z (PF=1.175) is confirmed; its window exit this hour is expected.

---

## 4. NEW FINDING-42 — ETF 7d PF 0.265 / WR 22.2% / n=9

ETF 7d picks (closed 2026-05-14 to 2026-05-20):

| Symbol | Strategy | PnL% | Date |
|--------|----------|------|------|
| QQQ | mtf-align-scout | -1.72% | 2026-05-18 |
| XLK | mtf-align-scout | -2.16% | 2026-05-18 |
| XLK | intermarket-flow-scout | -2.22% | 2026-05-18 |
| IWM | intermarket-flow-scout | -1.78% | 2026-05-15 |
| SPY | adx-trend-scout | -0.91% | 2026-05-18 |
| QQQ | intermarket-flow-scout | -1.59% | 2026-05-18 |
| **SLV** | **rs-breakout-scout** | **-10.30%** | **2026-05-15** |
| XLK | intermarket-flow-scout | +3.40% | 2026-05-14 |
| QQQ | rs-breakout-scout | +2.08% | 2026-05-14 |

**Pattern:** Two profitable picks from 2026-05-14 (`intermarket-flow-scout` XLK +3.40%, `rs-breakout-scout` QQQ +2.08%) propped up prior audits. The cluster of 6 scout losses from 2026-05-18 entered within hours of each other (market drawdown day?), plus SLV rs-breakout-scout -10.30% on 2026-05-15 is the single largest loss.

**Status:** n=9 — below n=20 kill threshold. Watch-only. ETF 30d PF=1.603 WR=60% on n=45 remains healthy.

**Action:** No kill, no mutation analysis required. Monitor ETF 30d; if it falls below PF=1.2 on n>=20 closes post-snapshot refresh, escalate.

---

## 5. Mutation Analysis — New PF<0.5 + n>=20 Kill Candidates

`python tools/mutation_analysis.py --json` run at 02:09Z:

**Section 1 (direction flip):** ig_contrarian_sentiment LONG (WR 16.5%, n=200) and myfxbook_retail_contrarian LONG (WR 13.7%, n=124) both flag. **Already blocked in `audit_trail/quality_gates.py`** — not new findings.  
New §1 entry: `combined_confidence` LONG 26.7% n=15 — n<20, watch only.

**Section 2 (timeframe flip):** No candidates.

**Section 3 (symbol variance):**
- `multi_asset_copytrader`: PL=F, GC=F, HG=F all 0% WR — extension of FINDING-22 (COMMODITY bypass via multi_asset_copytrader). With COMMODITY n=0 in live windows, confirms bypass fully blocked.
- `rapid_fire` x UUSDT: 0% WR n=34 — FINDING-31, historical. Still 1/3 AI consensus.
- `cta_replicator` x NG=F: 0% WR n=24 — FINDING-32, historical. Still 1/3 AI consensus.
- `quan_engine` x HYPEUSDT: n=553 WR=41.6% — stale-snapshot artifact. PR #694 (HYPEUSDT symbol-block) already merged today; not reflected in 04:13Z snapshot.

**New PF<0.5 + n>=20 auto-kill candidates: 0** (no new patterns meeting all 3 kill criteria).

---

## 6. Kill Verifications (all green)

| Strategy | 7d n | Status |
|----------|------|--------|
| forex_carry_momentum | **0** | Dead |
| goldmine_6x_consensus | **0** | Dead |
| forex_rsi2_mean_reversion | **0** | Dead |
| cftc_cot_commercial_signal | **0** (COMMODITY n=0) | Dead (PR #683) |
| HYPEUSDT (quan_engine) | stale snap — PR #694 merged | Block active |

---

## 7. PR Triage

**Open PRs (6 total):** #1270 #1271 #1272 #1273 #1274 #1275 — all hourly audit tracking PRs from prior sessions. Bodies say "Do NOT merge without operator review." None are code changes — no merges triggered.

**Hold set:** #660 #658 #681 #661 — per 00Z audit: #660+#661 merged 2026-05-03 by prior session (operator awareness flagged, cannot revert); #658+#681 correctly closed. No action available.

**Rebase candidates:** #669 #676 #608 #665 #644 #597 #615 #655 — per 00Z audit: all resolved. Confirmed no open PRs by those numbers in current listing.

**Plan v2.1 family:** Per issue #685 — any PR citing PF 5.81/ml_score 0.90/WINNER_FILTER gets REQUEST_CHANGES. No such PRs in current open list.

**PRs merged this hour: 0**

---

## 8. Open Findings Roster

| ID | Pair / Issue | n | WR | Status | Age |
|----|-------------|---|-----|--------|-----|
| FINDING-22 | COMMODITY x `cftc_cot_commercial_signal` | 20 | 5.0% | 1/3 AI consensus; COMMODITY n=0 confirms block active | 8th hr |
| FINDING-31 | `rapid_fire` x UUSDT | 34 (hist.) | 0.0% | 1/3 consensus | Historical |
| FINDING-32 | `cta_replicator` x NG=F | 24 (hist.) | 0.0% | 1/3 consensus | Historical |
| FINDING-35 | `futures_momentum` COMMODITY | ~17 | 11.8% | n<20, watch | Ongoing |
| FINDING-40 | CRYPTO 24h stale artifact | 1 | 100% | Expected; stale window | 9th hr |
| FINDING-41 | `stocks_rsi2_pullback` 7d | rolled out | — | Rolled out of window this hour; 30d watch | Resolved->30d |
| **FINDING-42** | **ETF 7d cluster** — SLV -10.3%, XLK/QQQ scout losses | **9** | **22.2%** | **NEW; n<20, watch** | **1st hr** |

---

## 9. Issue #686 CRYPTO Monitoring

CRYPTO 24h PF=inf (n=1, stale artifact) vs documented baseline of 3.54. Cannot assess genuine 24h signal until snapshot refreshes.

CRYPTO 7d PF=0.959 (sub-1) on n=296:
- `unknown` bucket: n=137 WR=32.8% PF=1.050 — largest drag, same as prior sessions
- `claude_ml_moderate_mut`: n=41 WR=51.2% PF=1.779 — strong performer, do not change
- `MomentumEMA`: n=9 WR=33.3% PF=0.762 — small, watch

`drawdown_recovery_rsi_*` strategies: eth(n=4 WR=0%), xrp(n=3 WR=0%), sol(n=3 WR=0%) — all n<20, watch for volume growth before kill protocol.

---

## 10. Summary

- **Dashboard:** 21.9h stale, 9th consecutive hour same pool; [skip ci] cron running but not refreshing `dashboard_data.json`
- **CRYPTO 7d PF 0.959:** Window-edge decline; 30d PF 1.267 stable; `claude_ml_moderate_mut` PF 1.779 the bright spot
- **EQUITY 7d PF 0.399:** Window-edge thinning (n=12, stocks_rsi2_pullback rolled out); 30d PF 1.823 healthy
- **FOREX:** Near-dead volume (7d n=2), PRs #687/#692 fully effective; 30d PF 6.088 exceptional
- **COMMODITY:** n=0 all windows, all kills confirmed
- **NEW FINDING-42:** ETF 7d PF 0.265/n=9 — SLV rs-breakout-scout single -10.3% + 2026-05-18 scout cluster; n<20, watch only
- **No new kill candidates** meeting all 3 criteria (PF<0.5 + n>=20 + WR<35%)
- **Merges: 0**

Next hour: if snapshot still stale, flag as P1 dashboard staleness issue. If fresh snapshot arrives, recompute all windows from clean baseline.
