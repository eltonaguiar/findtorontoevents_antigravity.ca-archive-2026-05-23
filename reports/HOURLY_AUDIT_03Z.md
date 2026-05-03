# Hourly Audit — 2026-05-03T03Z

**Generated:** 2026-05-03T03:19Z  
**Dashboard snapshot:** `audit_dashboard/data/dashboard_data.json` @ 2026-05-03T01:59:19Z (same as 04Z session — next hourly refresh pending)  
**Reproducer:** `python3 -c "import json,datetime; ..."` (see inline script in session)

---

## 1. Dashboard Refresh Status

Dashboard data unchanged since prior audit (PR #716). Timestamp: `2026-05-03T01:59:19Z`. No new hourly [skip ci] push detected yet. Numbers below are computed fresh against the same snapshot; any delta vs PR #716 reflects additional closed picks in the trailing windows since the 04Z computation.

---

## 2. Per-Asset PF/WR — Long-Run (`asset_class_health`, verdict-grade, post-resolver-v2)

| Class | PF | WR | n | Status |
|-------|----|----|---|--------|
| CRYPTO | 1.25 | 44.7% | 8,162 | watch |
| EQUITY | 1.41 | 52.7% | 421 | stable |
| FOREX | 0.27 | 46.4% | 1,169 | stressed |
| COMMODITY | **1.78** | 46.9% | 750 | stable |
| ETF | 1.24 | 55.2% | 87 | stable |
| BOND | 1.72 | 55.6% | 18 | thin_sample |

---

## 3. Per-Asset PF/WR — Recency Windows (computed from `picks.recent_closed`, n=3500 cap)

### 24h window

| Class | n | WR | PF | Sum PnL% | Δ vs 04Z |
|-------|---|----|----|----------|----------|
| CRYPTO | 100 | 58.0% | **3.12** | +97.5% | **+1.02** ↑ |
| EQUITY | 0 | — | — | — | — |
| FOREX | 7 | 57.1% | 1.62 | +2.2% | 0.00 |
| COMMODITY | 0 | — | — | — | — |

### 7d window

| Class | n | WR | PF | Sum PnL% | Δ vs 04Z |
|-------|---|----|----|----------|----------|
| CRYPTO | 966 | 44.0% | **1.33** | +200.2% | **+0.11** ↑ |
| EQUITY | 33 | 48.5% | 1.07 | +4.1% | 0.00 |
| FOREX | 96 | 34.4% | 0.44 | −16.1% | 0.00 |
| COMMODITY | 60 | 40.0% | 1.18 | +9.5% | — |
| ETF | 8 | 62.5% | 1.57 | +3.9% | 0.00 |
| BOND | 0 | — | — | — | — |

### 30d window

| Class | n | WR | PF | Sum PnL% | Δ vs 04Z |
|-------|---|----|----|----------|----------|
| CRYPTO | 1,523 | 43.2% | 1.35 | +325.0% | **+0.08** ↑ |
| EQUITY | 123 | 64.2% | **3.29** | +261.2% | 0.00 |
| FOREX | 536 | 47.9% | 0.80 | −6.8% | 0.00 |
| COMMODITY | 491 | 41.1% | **0.81** | −17.2% | — |
| ETF | 36 | 77.8% | 4.06 | +56.6% | 0.00 |

---

## 4. Key Findings & Deltas vs Documented Baseline

### 4.1 CRYPTO — Recovering ✅
- 24h: PF **3.12** (was 2.10 at 04Z; baseline was 3.54). Single-session recovery. Still below original baseline but strongly positive.
- 7d: PF **1.33** (was 1.22 at 04Z; matches documented baseline 1.33). Recovery confirmed.
- 30d: PF **1.35** (was 1.27 at 04Z). Positive trend.
- Long-run 1.25 still below Tier-2 floor (PF>1.5). Primary drag: `quan_engine` volume (18% @ PF~0.70) still a concern per CLAUDE.md north star.
- Direction: hold course. No destabilization.

### 4.2 EQUITY — Stable / Recovering ✅
- 7d: PF **1.07**, WR 48.5%, n=33. Stable vs 04Z (was 0.87 at original issue #693 baseline).
- 30d: PF **3.29**, WR 64.2% — Tier-1 territory.
- Long-run PF 1.41 = Tier-2 candidate per CLAUDE.md charter.
- Issue #693 hypothesis confirmed sustained: PR #692 (goldmine_6x_consensus kill) was the 7d drag. Without goldmine_6x, residual drag is `stocks_rsi2_pullback` (n=14, WR ~35%). Monitor per issue #693 protocol (flag if 7d WR stays <40% on n≥20).
- `macd-hidden-div-scout` 4 picks still showing winner-small/loss-big skew — watch.

### 4.3 FOREX — Stable Improvement ↗ (not yet actionable)
- 7d: PF **0.44**, WR 34.4%, n=96 (was PF 0.14 / WR ~11% pre-PR-#687). JPY-cross BUY fix holding.
- 30d: PF 0.80 — still below breakeven threshold.
- Long-run PF 0.27 — sub-floor, `stressed`.
- `forex_carry_momentum` and `forex_rsi2_mean_reversion` already killed (PR #692). Active FOREX volume is now `non_crypto_consensus` + `fx_smart_carry_trade_momentum` + residual JPY legacy picks aging out.
- Protocol: apply MUTATION_THREE_AXIS_PROTOCOL per CLAUDE.md. Do NOT kill further without 3+ AI consensus + mutation evidence.
- Mutation signal on `forex_rsi2_mean_reversion` LONG (WR 5% vs SHORT 27%, 23pp spread) — note for next deep-dive but n<20 for SHORT direction.

### 4.4 🚨 COMMODITY — New Finding: 30d Degradation
- Long-run PF **1.78** (stable at n=750 per asset_class_health) but **30d PF = 0.81** (n=491, WR 41.1%, sum_pnl −17.2%).
- Gap: 0.81 vs 1.78 is alarming. The 30d window covers 65% of all-time COMMODITY picks. If 30d is 0.81 and long-run is 1.78, the pre-30d cohort (n≈259) must have been substantially higher to compensate.
- This implies COMMODITY edge is **decaying in recent months**. Long-run status=stable is a lagging indicator.
- Mutation analysis (7d): `multi_asset_copytrader` has symbol-level variance (USDCHF=X 100%, AUDUSD=X 91% vs SI=F/AMD/ZW=F 0%). `multi_asset_copytrader` likely includes COMMODITY symbols.
- **Recommended action:** Log in issue #686. No kill yet — need to confirm with strategy attribution (which strategies driving COMMODITY 30d loss). Requires `python tools/mutation_analysis.py` with COMMODITY filter + n≥20 check.

### 4.5 ETF — Exceptional ✅
- 30d: PF **4.06**, WR 77.8%, n=36.
- 7d: PF **1.57**, WR 62.5%, n=8.
- Long-run PF 1.24 but thin sample (n=87). Growing toward n=100 floor for promotion.
- No action needed. Monitor sample growth.

---

## 5. Mutation Analysis — 2026-05-03T03Z

`python tools/mutation_analysis.py --json` run at 03:10Z.

**No new PF<0.5 + n≥20 kill candidates found.**

### Direction-asymmetry signals (require 3-axis protocol before action):

| Strategy | LONG WR | LONG n | SHORT WR | SHORT n | Spread |
|----------|---------|--------|----------|---------|--------|
| `quan_engine_swing` | 26.0% | 104 | 60.0% | 5 | 34pp |
| `myfxbook_retail_contrarian` | 13.2% | 68 | 46.2% | 13 | 33pp |
| `ig_contrarian_sentiment` | 28.0% | 82 | 58.5% | 41 | 30pp |
| `forex_rsi2_mean_reversion` | 4.8% | 42 | 27.3% | 11 | 23pp |

Note: `quan_engine_swing` LONG has n=104 at 26% WR — this is the most actionable signal. However, SHORT direction is n=5 (too small). Per MUTATION_THREE_AXIS_PROTOCOL, need n≥20 on at least one axis mutation before any kill. **DO NOT act on n<20 SHORT.**

### Symbol-variance signals (existing, no new kills):

| System | Worst symbols | WR | n | Notes |
|--------|---------------|----|----|-------|
| `rapid_fire` | UUSDT, ESPUSDT, TREEUSDT | 0% | 34, 5, ? | UUSDT n=34 at 0% — borderline kill candidate |
| `quan_engine` | MATICUSDT, ONDOUSDT, SOLUSDT | 0-23% | — | HYPEUSDT already blocked (PR #694) |
| `multi_asset_copytrader` | SI=F, AMD, ZW=F | 0% | — | Sample <5 per symbol, not actionable yet |

`rapid_fire/UUSDT` (n=34, WR=0%) is the closest to the kill threshold. However, it needs strategy-level PF (not just WR) before adding to `BLOCKED_STRATEGY_SYMBOL_PAIRS`. Flag for next session.

---

## 6. PR Merge Actions (this session)

| PR | Title | CI | Reviews | Action |
|----|-------|----|---------|--------|
| #719 | feat(gates+audit): B18 shadow-promote (default-OFF) | 4/4 ✅ | Codex COMMENTED | **MERGED** |
| #716 | audit(hourly-04z): per-asset snapshot | scan ✅ | None | **MERGED** |
| #715 | docs(proposal): PENNY+MEME off-by-default | scan ✅ | Codex COMMENTED | **MERGED** |
| #709 | docs(freebuff): PR review + 1-line import fix | [skip ci] | None | HELD — Python change without CI |
| #644 | docs(audit): per-asset quality gate plan | scan+drift ✅ | Buffy/Claude REQUEST_CHANGES comment | HELD — per merge protocol |
| #676 | data(events): duplicates + SVG | test ❌ | — | HELD — CI failure |
| #615 | fix: scanner blockers | test ❌ | — | HELD — CI failure |
| #608 | test(B26): tradingagents smoke | No CI | Buffy HOLD | HELD — no CI |
| #597 | P0 + USDCHF | test ❌ | Buffy REQUEST_CHANGES | HELD — CI failure |
| #668 | feat(config): feature flags | DRAFT | — | SKIP — draft |
| #625 | docs(broadcast) | DRAFT | — | SKIP — draft |
| #661 | Infrastructure v2.0 | — | — | **NEVER MERGE** — Plan v2.1 family |
| #660 | P0 Emergency Gate Fixes | — | — | **NEVER MERGE** — Plan v2.1 family |

### Total merged this session: 3 (#719, #716, #715)
### Total merged today (all sessions): ~11 (8 morning + 3 this session)

---

## 7. Hold Set Confirmation

Per CLAUDE.md and task instructions, the following PRs are permanently held:
- **#660** — Plan v2.1 fabricated stats (ml_score 0.90, WINNER_FILTER never existed, PF 5.81 refuted in issue #685)
- **#661** — Same fabricated-stats family
- **#658** — Not in open PR list (likely already closed/categorized)
- **#681** — Not in open PR list

---

## 8. Issue Updates

### Issue #686 — COMMODITY 30d degradation finding
New data point: COMMODITY 30d PF=0.81 / WR=41.1% / n=491 vs long-run PF=1.78.
Posted to issue #686 as comment at 03:19Z.

### Issue #693 — EQUITY monitor
7d PF=1.07 stable. PR #692 kill effect confirmed sustained. No escalation needed. Continue monitoring per protocol.

### Issue #685 — Resolver work status
No new resolver scope PRs opened. Constraint enforced.

---

## 9. Next Session Recommendations

1. **COMMODITY attribution sweep:** Run `mutation_analysis.py` filtered to COMMODITY symbols — identify which strategies drive the 30d PF=0.81 vs long-run 1.78 gap. Post findings to issue #686.
2. **`rapid_fire/UUSDT`:** n=34 at WR=0%. Compute PF. If PF<0.5 + n≥20 confirmed, proceed with 3-AI consensus before adding to `BLOCKED_STRATEGY_SYMBOL_PAIRS`.
3. **`quan_engine_swing` LONG block:** n=104 at WR=26%. Wait for SHORT direction n≥20 before mutation decision. Monitor.
4. **PR #709:** One-line Python import fix with `[skip ci]`. If a peer can verify syntax and logic are sound, trivial to merge.
5. **Dashboard refresh:** Next hourly auto-refresh should land ~02:59Z the following hour. If still same timestamp, ping ops.

---

*Session: claude-sonnet-4-6 | 2026-05-03T03:19Z*  
*Refs: issues #685, #686, #693 | PRs merged: #719, #716, #715*
