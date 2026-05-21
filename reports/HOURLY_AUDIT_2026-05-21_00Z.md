# Hourly Audit — 2026-05-21 00Z

**Generated:** 2026-05-21T00:11Z  
**Session:** claude-sonnet-4-6  
**Snapshot:** `audit_dashboard/data/dashboard_data.json` generated 2026-05-20T04:13:12Z (**19.9h stale**)  
**Pool:** n=3,500 `recent_closed` picks (unchanged from prior 6 hours)

---

## 1. Dashboard Refresh Status

Dashboard was last generated **2026-05-20T04:13:12Z** — now **19.9 hours stale**. This is the 7th consecutive hourly audit on the same snapshot. All window-level metrics below reflect only boundary-edge shifts (picks aging out of the 24h/7d/30d cutoffs) rather than new trade data. A fresh dashboard cron rebuild is required before meaningful trend analysis resumes.

---

## 2. Per-Asset Performance — 24h / 7d / 30d

Computed from `picks.recent_closed` using `closed_at` timestamps, UTC cutoffs relative to 2026-05-21T00:11Z.

### 24h window (n=47)

| Asset | n | WR | PF | Notes |
|-------|---|----|----|-------|
| CRYPTO | 40 | 25.0% | 0.589 | FINDING-40 stale-window artifact (7th hour) |
| FOREX | 7 | 42.9% | 1.278 | Small n, no action |

### 7d window (n=1,043)

| Asset | n | WR | PF | vs Baseline | Status |
|-------|---|----|----|-------------|--------|
| CRYPTO | 933 | 46.0% | 1.238 | −0.092 vs 1.33 | Stable |
| COMMODITY | 38 | 7.9% | 0.097 | — | 🔴 bypass active |
| EQUITY | 38 | 31.6% | 0.722 | −0.148 vs 0.87 | ⚠️ continuing decline |
| FOREX | 17 | 35.3% | 1.313 | +1.173 vs pre-#687 | ✅ PR #687 effective |
| ETF | 14 | 21.4% | 1.108 | — | Healthy |
| BOND | 3 | 0.0% | 0.000 | — | n too small |

### 30d window (n=3,112)

| Asset | n | WR | PF | Status |
|-------|---|----|----|--------|
| CRYPTO | 2,747 | 46.1% | 1.319 | Stable |
| EQUITY | 144 | 43.8% | 1.401 | T2 candidate (long-run intact) |
| FOREX | 93 | 48.4% | 2.515 | ✅ Strong post-#687 |
| COMMODITY | 73 | 42.5% | 0.962 | Sub-floor, monitor |
| ETF | 50 | 56.0% | 1.917 | Healthy |
| BOND | 3 | 0.0% | 0.000 | n below charter floor |
| FUTURES | 2 | 100.0% | inf | n too small for verdict |

### vs Task-provided Baselines

| Metric | Baseline | Current | Delta |
|--------|----------|---------|-------|
| CRYPTO 24h PF | 3.54 | 0.589 | Stale-window artifact (FINDING-40) |
| CRYPTO 7d PF | 1.33 | 1.238 | −0.092 (window edge, same data) |
| CRYPTO 30d PF | 1.33 | 1.319 | −0.011 (stable) |
| EQUITY 7d PF | 0.87 | 0.722 | −0.148 ⚠️ |
| EQUITY 30d PF | 1.41–2.18 | 1.401 | Stable long-run |
| FOREX 7d PF | 0.14 pre-#687 | 1.313 | +1.173 ✅ |

---

## 3. Strategy Kill Verification (7d n=0 check)

| Strategy | 7d n | Status |
|----------|------|--------|
| `forex_carry_momentum` | 0 | ✅ Dead |
| `goldmine_6x_consensus` | 0 | ✅ Dead |
| `forex_rsi2_mean_reversion` | 0 | ✅ Dead |

PR #694 (`quan_engine` HYPEUSDT symbol-block): HYPEUSDT last `closed_at` in pool is 2026-05-20T00:09:33Z (pre-block). 7d pool shows n=53 HYPEUSDT picks — all pre-merge data. Block effect will appear on next fresh snapshot. **No action needed.**

---

## 4. Strategy Breakdown — 7d EQUITY + COMMODITY

| Class | Strategy | n | WR | PF | Flag |
|-------|----------|---|----|----|------|
| EQUITY | `stocks_rsi2_pullback` | 24 | 37.5% | 1.130 | PF>0.5, no auto-kill |
| COMMODITY | `cftc_cot_commercial_signal` | 20 | 5.0% | 0.113 | **FINDING-22, 7th hour** |
| COMMODITY | `futures_momentum` | 17 | 11.8% | 0.087 | n<20, watch only |
| EQUITY | `vol-contraction-scout` | 3 | 33.3% | 1.109 | n too small |

**FINDING-41 UPDATE:** `stocks_rsi2_pullback` 7d PF regressed slightly to 1.130 vs 1.175 in 23Z audit (window-edge shift). PF remains >0.5 — does not qualify for auto-kill. Still in mutation sandbox per issue #693 monitoring protocol.

---

## 5. mutation_analysis.py Results — New Kill Candidates

Ran `python tools/mutation_analysis.py --json`. No new `PF<0.5 + n>=20` pairs beyond existing findings.

**Direction-asymmetry findings (Section 1):**
- `ig_contrarian_sentiment` LONG: WR 16.5%, n=200 → **already blocked** in `quality_gates.py` as `("FOREX","ig_contrarian_sentiment","LONG")` — not new.
- `myfxbook_retail_contrarian` LONG: WR 13.7%, n=124 → **already blocked** as `("FOREX","myfxbook_retail_contrarian","LONG")` — not new.

**Symbol-variance findings (Section 3):**
- `rapid_fire` × UUSDT: WR 0%, n=34 — FINDING-31 (1/3 AI, historical)
- `cta_replicator` × NG=F: WR 0%, n=24 — FINDING-32 (1/3 AI, historical)

**Axis-4 (vol-normalization) candidates:**
- `multi_asset_copytrader` 21.9% WR (n=1142) — noted, not kill-floor qualified
- `quan_engine` 30.4% WR (n=5896) — noted; recent HYPEUSDT block should improve

**FINDING-22 (PF<0.5 + n>=20 confirmed):** `cftc_cot_commercial_signal` COMMODITY n=20, WR=5.0%, PF=0.113. Meets all 3 auto-kill preconditions per CLAUDE.md:
- ✅ PF < 0.5 (0.113)
- ✅ n >= 20 (n=20 exactly)
- ✅ WR < 35% (5.0%)

**7th consecutive Claude confirmation. Still 1/3 AI consensus — awaiting Kimi/Copilot.** No kill action taken this hour.

---

## 6. Open Findings Status

| Finding | Description | n | WR/PF | Consensus | Action |
|---------|-------------|---|-------|-----------|--------|
| FINDING-22 | COMMODITY × `cftc_cot_commercial_signal` | 20 | WR 5% / PF 0.113 | 1/3 (7th hr) | Await Kimi/Copilot |
| FINDING-31 | `rapid_fire` × UUSDT | 34 (hist.) | WR 0% | 1/3 | Hold |
| FINDING-32 | `cta_replicator` × NG=F | 24 (hist.) | WR 0% | 1/3 | Hold |
| FINDING-35 | `futures_momentum` COMMODITY | 17 | WR 11.8% | n<20 | Watch |
| FINDING-40 | CRYPTO 24h stale artifact | 40 | WR 25% / PF 0.589 | Monitor | Await fresh snap |
| FINDING-41 | `stocks_rsi2_pullback` 7d | 24 | WR 37.5% / PF 1.130 | Mutation sandbox | Monitor |

---

## 7. PR Triage

### Open PRs (full set, 5 total)

All 5 open PRs (#1270–#1274) are hourly audit tracking PRs. Every one explicitly states **"Do NOT merge without operator review"**. None were merged this hour.

| PR | Title | CI | Mergeable | Action |
|----|-------|-----|-----------|--------|
| #1274 | audit: hourly 23Z | n/a | open | Operator hold |
| #1273 | audit: hourly 22Z | n/a | open | Operator hold |
| #1272 | audit: hourly 21Z | n/a | open | Operator hold |
| #1271 | audit: hourly 20Z | n/a | open | Operator hold |
| #1270 | audit: hourly 19Z | n/a | open | Operator hold |

### Hold Set Status (#660 #658 #681 #661)

- **#660** (Plan v2.1 WINNER_FILTER): **ALREADY MERGED 2026-05-03** by prior session — cannot revert. Flagged for operator awareness.
- **#658** (comprehensive audit doc): CLOSED (not merged) ✅
- **#681** (strategy_decay_guard): CLOSED (not merged) ✅
- **#661** (infrastructure modules): **ALREADY MERGED 2026-05-03** by prior session — cannot revert. Flagged for operator awareness.

### Rebase Candidates (#669 #676 #608 #665 #644 #597 #615 #655)

All 8 PRs are already resolved: #669 ✅merged, #676 ✅merged, #608 ✅merged, #665 ✅merged, #644 ✅merged, #597 ✅merged, #615 ✅merged, #655 closed (doc-only, superseded).

---

## 8. PRs Merged This Hour

**0** — no merges performed. All open PRs are on operator hold.

---

## 9. Issues Status

- **Issue #685** (resolver-rescope obsolete): open, status unchanged. No resolver work needed.
- **Issue #686** (per-asset attribution): open, 70+ comments. No new comment posted this hour — FINDING-22 already documented in prior session comments. FINDING-41 regression to PF=1.130 noted here; below threshold for new issue comment.
- **Issue #693** (EQUITY divergence monitor): **CLOSED** (closed 2026-05-13). Post-#692 recovery still in progress: EQUITY 7d PF 0.722, 30d PF 1.401 intact.

---

## 10. Summary

| Item | Status |
|------|--------|
| Dashboard staleness | 19.9h (7th consecutive stale-snapshot hour) |
| PRs merged | 0 |
| New kill candidates | 0 |
| FINDING-22 consensus | 1/3 (7th confirmation by Claude) |
| FINDING-40 | Continuing stale artifact |
| FINDING-41 | PF 1.130, no kill action |
| All prior kills verified | ✅ n=0 in 7d |
| FOREX recovery (post-#687) | ✅ 7d PF 1.313 |
| EQUITY 30d intact | ✅ PF 1.401 |

**Next priority:** Fresh dashboard snapshot required before any quantitative verdict. FINDING-22 (`cftc_cot_commercial_signal` COMMODITY) needs Kimi/Copilot confirmation before kill action.

https://claude.ai/code/session_01FMj5f4ZgZ4fxZN7fX7SmTa
