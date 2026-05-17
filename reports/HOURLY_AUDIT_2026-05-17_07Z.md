# Hourly Audit — 2026-05-17 07Z

**Generated:** 2026-05-17T07:13Z  
**Dashboard snapshot:** 2026-05-17T06:19:07Z  
**Previous audit:** `reports/HOURLY_AUDIT_2026-05-17_06Z.md` (06Z, CRYPTO 24h alert deepening)

---

## 1. Dashboard Refresh Status

Pull from origin/main: **SUCCESS** — fast-forward to `321eeb2f`.  
Files updated: `genome/data/` (picks), `reports/health/health_20260517_0709.json` (new).  
Dashboard `generated_at`: `2026-05-17T06:19:07Z` (hourly cron, as expected).

---

## 2. Asset Class Health — All-Time (post-resolver-v2)

| Class | n | WR% | PF | Status |
|-------|---|-----|----|--------|
| COMMODITY | 228 | 85.5% | **7.71** | T1 ✅ |
| ETF | 75 | 66.7% | **2.25** | T2 ✅ |
| EQUITY | 393 | 53.2% | **1.65** | T2 ✅ |
| CRYPTO | 7748 | 47.2% | **1.33** | watch |
| FOREX | 251 | 57.8% | **0.85** | recovering |
| BOND | 11 | 54.5% | 0.66 | thin (n<charter floor) |
| FUTURES | 2 | 100% | — | negligible n |

CRYPTO all-time n ticked up: 7563 (06Z) → 7748 (07Z), PF stable 1.32→1.33.

---

## 3. Per-Asset Metrics — Recency Windows

### 24h (cutoff 2026-05-16 07:10Z)

| Class | n | WR% | PF | Delta vs Baseline | Status |
|-------|---|-----|----|-------------------|--------|
| CRYPTO | 62 | 37.1% | **1.142** | 3.54→0.21(06Z)→**1.142** | ⬆ Recovering |

**Key delta:** CRYPTO 24h PF 0.21 (06Z nadir) → 1.142 (07Z). Alert is easing. Still well below 3.54 baseline but no longer catastrophic. Monitor next hour.

### 7d (cutoff 2026-05-10 07:10Z)

| Class | n | WR% | PF | Delta vs Baseline | Status |
|-------|---|-----|----|-------------------|--------|
| CRYPTO | 406 | 36.2% | **1.149** | baseline 1.33 | ⬇ Mild decline |
| EQUITY | 22 | 13.6% | **0.682** | was 0.87/41% (#693) | 🚨 Worsening |
| ETF | 13 | 46.2% | **0.656** | was 1.57 (#686) | ⚠ Weak |
| FOREX | 8 | 12.5% | 99.0 | n=8 artifact | — Insufficient n |

**EQUITY 7d strategy attribution (n=22):**

| Strategy | n | WR% | Sum PnL% | Note |
|----------|---|-----|----------|------|
| `stocksunify2_adversarial_trend_v2` | 8 | 0.0% | 0.0000 | ⚠ zero-pnl — unresolved? |
| `stocksunify2_vol_adjusted_momentum_v2` | 2 | 0.0% | 0.0000 | ⚠ zero-pnl |
| `stocksunify2_regime_aware_reversion_v2` | 1 | 0.0% | 0.0000 | ⚠ zero-pnl |
| `macd-hidden-div-scout` | 2 | 0.0% | -8.1351 | actual loser |
| `price-accel-scout` | 2 | 0.0% | -8.4531 | actual loser |
| `adx-trend-scout` | 2 | 50.0% | -3.0537 | loss > win |
| `golden-cross-stocks` | 1 | 0.0% | -3.0768 | actual loser |
| `gap-and-go-stocks` | 2 | 50.0% | +2.5993 | positive |
| `vol-contraction-scout` | 1 | 100% | +9.8819 | positive |
| `rs-breakout-scout` | 1 | 0.0% | -0.0449 | small loss |

**Root cause note:** 11 of 22 EQUITY 7d picks (all `stocksunify2_*`) show pnl=0. These are likely unresolved/open picks misclassified into `recent_closed`. If excluded, adjusted EQUITY 7d WR = 3/11 = 27.3% — still sub-T2 but less alarming than 13.6%. Real drag is `macd-hidden-div-scout` (-8.1%) and `price-accel-scout` (-8.5%). **No strategy meets n≥20 kill threshold in this window.**

**ETF 7d strategy attribution (n=13):**  
Multiple strategies (intermarket-flow-scout, rs-breakout-scout, adx-trend-scout) show PF=99 (winners, losses≈0). Losers: `macd-hidden-div-scout` and `mtf-align-scout` (n=1 each). ETF 7d PF=0.656 driven by loss concentration in n<20 strategies. **No kill action warranted.**

### 30d (cutoff 2026-04-17 07:10Z)

| Class | n | WR% | PF | Delta vs Baseline | Status |
|-------|---|-----|----|-------------------|--------|
| CRYPTO | 1135 | 38.3% | **1.208** | baseline 1.33 | ⬇ Mild |
| EQUITY | 87 | 55.2% | **2.701** | was 2.18 (#693 30d) | ✅ T1-grade |
| ETF | 48 | 70.8% | **2.482** | baseline ~2.25 | ✅ T2+ |
| FOREX | 29 | 34.5% | 6.088 | n=29 outlier artifact | — Small n |

**30d headline:** EQUITY and ETF are solid at 30d. The 7d degradation is a recent-window phenomenon, not structural decay.

---

## 4. PR Triage

### Open PRs (3 total — all new; hold-set #660/#658/#681/#661 and author-rebase PRs are already closed)

| PR | Title | CI Status | Merge Decision |
|----|-------|-----------|----------------|
| **#1137** | fix(requirements): declare 6 undeclared deps (yfinance, pymysql, redis…) | test(3.11)✅ test(3.12)✅ scan✅ Gitleaks⏳ pwd✅ | **HOLD** — Gitleaks in_progress |
| **#1134** | audit: hourly audit 06Z report | scan✅ Gitleaks✅ pwd✅ | **MERGED** ✅ (all CI green, no reviews) |
| **#1132** | fix(resolver+dashboard): C1 paths B/C + D2 systems[] dedup | audit✅ test(3.11)✅ test(3.12)✅ scan❌ gate⏳ Gitleaks⏳ | **HOLD** — scan=FAILURE |

**Hold set confirmed closed:**
- #660 (Plan v2.1 family): closed=merged 2026-05-03 (cannot undo)
- #658 (comprehensive audit): closed=not merged 2026-05-03 ✅
- #681 (strategy_decay_guard): closed=not merged 2026-05-03 ✅
- #661 (infrastructure modules): closed=merged 2026-05-03 (cannot undo)

**Author-rebase PRs (#669, #676, #608, #665, #644, #597, #615, #655):** All closed; #669 was merged 2026-05-02.

---

## 5. Mutation Analysis — New Kill Candidates

Running `python tools/mutation_analysis.py --json` (07Z).

### Already documented (06Z, posted to issue #686):
| Pair | n | WR% | Status |
|------|---|-----|--------|
| `rapid_fire` / UUSDT | 34 | 0.0% | Awaiting 3+ AI consensus |
| `cta_replicator` / NG=F | 24 | 0.0% | Awaiting 3+ AI consensus |
| `cta_replicator` / CL=F | 47 | 19.1% | Awaiting 3+ AI consensus |

### NEW this hour — Direction Asymmetry (Axis 1 mutations):

| Strategy | Direction | n | WR% | Opposite Dir WR% | Spread |
|----------|-----------|---|-----|------------------|--------|
| `ig_contrarian_sentiment` | LONG | 197 | **16.8%** | SHORT: 61.4% (n=57) | 45pp |
| `myfxbook_retail_contrarian` | LONG | 123 | **13.8%** | SHORT: 50.0% (n=14) | 36pp |
| `forex_rsi2_mean_reversion` | LONG | 108 | **7.4%** | SHORT: 34.8% (n=23) | 27pp |
| `quan_engine_swing` | LONG | 104 | **26.0%** | SHORT: 60.0% (n=5) | 34pp |
| `cta_cross_asset_tsmom` | LONG | 84 | **29.8%** | SHORT: 52.4% (n=164) | 23pp |

All meet n≥20 and WR<35%. Per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`: these are **Axis-1 mutation candidates** (LONG-side block, not full strategy kill). Proposed action: post to issue #686 for 3+ AI consensus. **No auto-block applied.**

**New Count: 5 direction-asymmetry findings (not yet in issue #686).**

### System-level Axis 4 candidates (vol-normalization):
`multi_asset_copytrader` (21.7% WR / n=1069), `rapid_fire` (29.0% / n=207), `quan_engine` (30.4% / n=5896) — large-n, low-WR systems. Vol-normalization redesign required (multi-week engineering). No short-term action.

---

## 6. Findings Summary

| Finding | Severity | Action |
|---------|----------|--------|
| CRYPTO 24h PF recovering: 0.21→1.142 | ℹ Easing | Monitor |
| CRYPTO 7d PF 1.149 below 1.33 baseline | ⚠ Watch | Monitor |
| EQUITY 7d PF 0.682/WR 13.6% — worsening post-#692 | ⚠ P2 | Investigate stocksunify2 zero-pnl picks |
| ETF 7d PF 0.656 — weak but small n | ⚠ Watch | Monitor |
| 5 new direction-asymmetry kill candidates | ⚠ P2 | Post to #686, await 3+ AI consensus |
| #1132 scan=FAILURE blocking merge | 🔴 | Author must fix; no auto-rebase |
| #1137 Gitleaks in_progress | ℹ | Re-check next hour |

**New findings vs 06Z: 1** (EQUITY 7d stocksunify2 zero-pnl investigation trigger) **+ 5 direction-asymmetry candidates.**

---

## 7. Actions Taken

- [x] `git pull origin main` — fast-forward to `321eeb2f`
- [x] Computed per-asset PF/WR for 24h/7d/30d windows
- [x] Read issues #685 / #686 / #693 for context
- [x] PR triage: confirmed hold-set all closed; checked #1137, #1132, #1134
- [x] **Merged #1134** (06Z audit report — all CI green, no reviews)
- [x] Ran `mutation_analysis.py --json`, found 5 new direction-asymmetry candidates
- [x] Will post new findings to issue #686
- [ ] #1137: HOLD pending Gitleaks completion
- [ ] #1132: HOLD pending scan failure fix by author
