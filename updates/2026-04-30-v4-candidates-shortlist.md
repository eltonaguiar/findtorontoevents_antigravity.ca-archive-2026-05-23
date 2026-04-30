# HIGHFWWRABV55_SCOREABOVE50_V4 — Candidate Shortlist (3h Follow-up)
**Generated:** 2026-04-30 ~23:30 UTC  
**Account:** HIGHFWWRABV55_SCOREABOVE50_V4 | Balance: $1,001.56 | Active positions: 0  
**Session context:** BTC ~$75,866 (at 20:06 UTC session), FGI=29 (Fear)

---

## ⚡ VERDICT: PICKS_READY

3 smart_pick candidates pass all V4 gates; **LINKUSDT LONG + ETH-USD LONG recommended** (2-pick core, $175 nominal, 17.5% of balance). Optional third pick: BTC-USD LONG (brings total to $250, 25% limit).

---

## Data Freshness Flags

| File | Generated At | Age | Status |
|------|-------------|-----|--------|
| `alpha_engine/data/active_picks.json` | Latest pick: 2026-04-30T22:32 UTC | <1h | ✅ FRESH |
| `alpha_engine/data/smart_picks.json` | 2026-04-30T02:56 UTC | **20.4h** | ⚠️ STALE (>2h flag) |
| Live quote APIs (Binance/KuCoin/CoinGecko/CryptoCompare/Yahoo) | N/A | N/A | ❌ ALL 403-BLOCKED in this runtime |

> **Important:** "LiveQuote" values in the table below are from `smart_picks.json` generation time (02:56 UTC, ~20h ago). They are NOT real-time. Verify fresh prices before placing any trade.

---

## Top 5 Candidates Table

| # | Symbol | Dir | Signal Entry | LiveQuote† | TP | SL | R:R(sig) | R:R(live) | HistWR (N) | Strategy | Source | Signal Age | Verdict |
|---|--------|-----|-------------|-----------|----|----|----------|-----------|------------|----------|--------|------------|---------|
| 1 | LINKUSDT | LONG | 9.069 | 9.090 | 9.341 | 8.888 | 1.24 | 1.24 | 94.1% (n=17) | VWAP Deviation Scalp | smart_picks/ml_gatekeeper | ~25.8h | **OK TO TRADE** |
| 2 | ETH-USD | LONG | 2,234.50 | 2,245.36 | 2,301.54 | 2,189.81 | 1.01 | 1.01 | 59.7% (n=129) | MeanReversionBB | smart_picks/signal_validation | ~28h | **OK TO TRADE** ⚠️ marginal R:R |
| 3 | BTC-USD | LONG | 75,452.85 | 75,691.63 | 77,716.44 | 73,943.79 | 1.16 | 1.16 | 59.7% (n=129) | MeanReversionBB | smart_picks/signal_validation | ~28h | **OK TO TRADE** ⚠️ concentration×4 |
| 4 | WIFUSDT | SHORT | 0.1793 | 0.1780‡ | 0.1659 | 0.1874 | 1.67 | 1.29 | 0% (n=0) | regime_crash | active_picks/regime_terminal | 5d | **STALE** |
| 5 | ARBUSDT | BUY | 0.1311 | N/A | 0.1344 | 0.1298 | 2.50 | N/A | 100% (n=1) | ml_enhanced_ARBUSDT_1h_D | active_picks/ml_strategy_reviver | 3d | **R:R DEGRADED** (no live quote) |

†Live quote from smart_picks.json at generation (2026-04-30T02:56 UTC, ~20h old). All external APIs returned 403.  
‡WIFUSDT last_checked: 2026-04-25T05:39 UTC (5 days stale). Earlier session also flagged this as failed live revalidation.

**Re-rank by R:R(live) descending (then drop ≥3.0):**

| Re-rank | Symbol | R:R(live) | Actionable? |
|---------|--------|-----------|-------------|
| 1 | ARBUSDT BUY | N/A (2.50 signal only) | ❌ R:R DEGRADED |
| 2 | LINKUSDT LONG | 1.24 | ✅ |
| 3 | WIFUSDT SHORT | 1.29 (stale 5d) | ❌ STALE |
| 4 | BTC-USD LONG | 1.16 | ✅ (concentration caveat) |
| 5 | ETH-USD LONG | 1.01 | ✅ (marginal) |

---

## Candidate Notes

### ✅ LINKUSDT LONG — PRIMARY RECOMMENDATION
- **Best composite score:** 123.0 = elite(76) + 50×0.941×(n=17≥3)
- **Track record:** 94.1% forward WR from 17 trades (strategy: VWAP Deviation Scalp via ml_gatekeeper) — exceptional hit rate
- **PF=56.0** (strat_fwd_pf field in smart_picks) — remarkable profitability factor
- **MTF:** 2/3 aligned (MODERATE) — relatively best MTF among smart_picks
- **Price drift at generation:** +0.23% from entry (within 0.5% noise tolerance ✅)
- **Risk note:** SL 2.2% away. R:R=1.24 from entry; from last known live (9.09): reward=0.251 / risk=0.202 = 1.24
- **Caution:** smart_picks.json is 20.4h old; verify live LINK price > 8.888 (SL) before entry

### ✅ ETH-USD LONG — SECONDARY RECOMMENDATION
- **Composite score:** 110.8 = elite(81) + 50×0.597×(n=129≥3)
- **Track record:** 59.7% forward WR from **129 trades** — largest sample in the entire candidate pool, statistically robust
- **PF=2.25** — solid profitability factor
- **MTF:** 1/3 (WEAK) — a concern; partial confirmation only
- **R:R=1.01 is marginal** but EV positive: E = 0.597×1.01 − 0.403 = +0.200 per risk unit
- **Price drift at generation:** +0.49% from entry (within 0.5% noise tolerance ✅)
- **Already +0.49% in-the-money** at last known price (2245.36 vs entry 2234.50)
- **Caution:** real current ETH price unknown; R:R_live may have degraded further if ETH ran up

### ✅ BTC-USD LONG — OPTIONAL THIRD PICK
- **Composite score:** 100.8 = elite(71) + 50×0.597×(n=129≥3)
- **Same MeanReversionBB strategy as ETH** (fwd_wr=59.7%, n=129)
- **Already +0.32% in-the-money** at last known price (75,691 vs entry 75,452)
- ⚠️ **cross_portfolio_count=4**: this pick is already in 4 other live portfolios — real concentration risk
- ⚠️ **MTF WEAK** (1/3)
- Context: BTC was ~75,866 at earlier session (20:06 UTC), smart_picks BTC live was 75,691 at 02:56 UTC. Trajectory unclear.

### ❌ WIFUSDT SHORT — STALE
- Created 2026-04-25T05:27 (5 days ago); last_checked 2026-04-25T05:39 (no price updates since)
- No live price available; earlier session (20:06 UTC) independently flagged WIFUSDT as failed live R:R re-validation
- fwd_wr=0% (n=0) — zero historical forward-validated trades
- **Do not trade.**

### ❌ ARBUSDT BUY — R:R DEGRADED (no live quote)
- Signal entry=0.1311 with signal R:R=2.50 is the strongest R:R in active_picks pool
- BUT: no current_price in active_picks.json and no external API available to verify
- ARB at 0.1311 entry was from 2026-04-27T01:15 (3 days ago) — likely drifted
- hist WR=100% but n=1 (single closed trade, insufficient for statistical confidence)
- **Could be elevated to OK if user can independently verify live ARB > 0.1298 (SL) and R:R still ≥1.5**

---

## Excluded XRPUSDT (from smart_picks)
- XRPUSDT LONG | smart_score=84 | elite=100 | R:R=3.35 → **BLOCKED by Gate 4** (anti-predictive threshold ≥3.0)
- fwd_wr=57.1% (n=7) would have qualified on score/WR gates
- MTF WEAK (1/3); note for watchlist if R:R improves to <3.0

---

## Recommended Portfolio Mix

**2-pick core (recommended):**

| Pick | Direction | Nominal | % of V4 | Entry | TP | SL | ~Tokens |
|------|-----------|---------|---------|-------|----|----|---------|
| LINKUSDT | LONG | $100 | 10% | 9.069 | 9.341 | 8.888 | ~11 LINK |
| ETH-USD | LONG | $75 | 7.5% | 2234.50 | 2301.54 | 2189.81 | ~0.034 ETH |
| **Total** | | **$175** | **17.5%** | | | | |

**Optional 3-pick portfolio (at 25% limit):**

| Pick | Direction | Nominal | % of V4 | Notes |
|------|-----------|---------|---------|-------|
| LINKUSDT | LONG | $100 | 10% | Primary |
| ETH-USD | LONG | $75 | 7.5% | Secondary |
| BTC-USD | LONG | $75 | 7.5% | Concentration ×4 caveat |
| **Total** | | **$250** | **25.0%** | At hard cap |

**Sizing rationale:**
- 10% for LINKUSDT: highest composite score (123), best individual hit rate (94.1%)
- 7.5% each for ETH/BTC: statistically robust (n=129) but marginal R:R and stale live prices warrant reduced allocation
- No equity picks recommended: NVDA and LLY passed score gates but have no created_at timestamp, no forward_validated status, and no live price data

---

## Gate-by-Gate Exclusion Table

| Gate | Rule | Active excluded | Smart excluded | Remaining |
|------|------|----------------|----------------|-----------|
| Start | All candidates | — | — | 154 + 4 = **158** |
| Gate 1 | asset_class ∉ {CRYPTO, STOCKS, EQUITY} | **91** (incl. 48 clone_hl_copy_* at `asset_class=null`) | 0 | 67 |
| Gate 2 | strategy matches clone_hl_copy_\* or copy_hl_\* | 0 | 0 | 67 |
| Gate 3 | ml_enhanced_\* direction=SHORT | 0 | 0 | 67 |
| Gate 4 | R:R(signal) ≥ 3.0 (IC anti-predictive) | 0 | **1** (XRPUSDT 3.35) | 66 |
| Gate 5 | confidence ≥ 0.90 (DANGER zone) | **6** | 0 | 60 |
| Gate 6 | LONG ∧ confidence ≥ 0.80 (worst-combo) | **1** | 0 | 59 |
| Gate 7 | elite_score ≤ 50 ∧ (fwd_wr ≤ 55% ∨ n<3) | **43** | 0 | 16 |
| Gate 8 | created_at older than 7 days | **2** | 0 | 14 |
| **Final** | | **11 active** | **3 smart** | **14** |

**Gate 1 note:** All 48 `copy_trader_intel` picks (strategy prefix `clone_hl_copy_*`) are captured at Gate 1 because they have `asset_class=null`, not at Gate 2. The explicit clone filter at Gate 2 is a belt-and-suspenders check that correctly finds 0 additional entries here.

---

## Composite Score Ranking (all 14 survivors)

```
Rank | Composite | Symbol      | Dir   | Source       | elite | fwd_wr%  | n
  1  |  123.0    | LINKUSDT    | LONG  | smart_picks  |  76   | 94.1     | 17
  2  |  110.8    | ETH-USD     | LONG  | smart_picks  |  81   | 59.7     | 129
  3  |  100.8    | BTC-USD     | LONG  | smart_picks  |  71   | 59.7     | 129
  4  |   61.0    | WIFUSDT     | SHORT | active_picks |  61   |  0.0     |  0  [STALE]
  5  |   56.0    | LTCUSDT     | BUY   | active_picks |  56   |  0.0     |  0
  5  |   56.0    | ADAUSDT     | SELL  | active_picks |  56   |  0.0     |  0
  5  |   56.0    | ARBUSDT     | BUY   | active_picks |  56   |  0.0     |  1
  5  |   56.0    | APTUSDT     | BUY   | active_picks |  56   |  0.0     |  1
  5  |   56.0    | SUIUSDT     | BUY   | active_picks |  56   |  0.0     |  1
  5  |   56.0    | BTCUSDT     | SELL  | active_picks |  56   |  0.0     |  0
 11  |   55.0    | LINKUSDT    | BUY   | active_picks |  55   |  0.0     |  0  [duplicate, smart_pick preferred]
 12  |   52.0    | NVDA        | LONG  | active_picks |  52   |  0.0     |  0
 12  |   52.0    | LLY         | LONG  | active_picks |  52   |  0.0     |  0
 14  |   51.0    | NVDA (dup)  | LONG  | active_picks |  51   |  0.0     |  0
```

Picks ranked 5-14 from active_picks all have fwd_wr=0% (n=0 or n=1) — no meaningful forward-validated historical basis. The 3 smart_pick entries are the only candidates with statistically meaningful track records meeting V4's forward_validated WR > 55% AND score > 50 standard.

---

## Additional Context

- **smart_picks.json notes from generation (02:56 UTC):** regime=NEUTRAL, FGI=29 (Fear), BTC=75,741 at generation
- **MeanReversionBB strategy (ETH + BTC):** same underlying system, PF=2.25 confirmed across 129 trades — solid institutional-grade result. The key risk is that both picks share the same strategy; a strategy regime-shift would hurt both simultaneously.
- **VWAP Deviation Scalp (LINKUSDT):** PF=56.0 is extremely high for n=17 trades. Warrants scrutiny — could reflect small sample variance. The 94.1% WR with n=17 is notable but not yet the n≥100 threshold for "proven edge" per CLAUDE.md. Trade with the 10% ($100) sizing accordingly.
- **All active_pick crypto entries (ARBUSDT, APTUSDT, SUIUSDT, LTCUSDT, etc.):** come from `ml_strategy_reviver` / `ml_strategy_reviver_inverse` with 0-1 closed historical trades each. They pass the score gate via elite_score>50 but have no forward_validated WR data — unproven. R:R values are from signal entry only (no live price available in data).

---

## Pre-Trade Checklist (for user when returning)

Before executing ANY pick:
1. **Verify live prices** — all APIs were 403 in this runtime; smart_picks "live" prices are ~20h old
2. **LINKUSDT live price must be:** between 8.888 (SL) and 9.341 (TP) — ideally close to entry 9.069
3. **ETH-USD live price must be:** between 2189.81 (SL) and 2301.54 (TP) — ideally near 2234-2250
4. **BTC-USD live price must be:** between 73,943 (SL) and 77,716 (TP) — context: was ~75,866 at 20:06 UTC session
5. **Recalculate R:R from actual live price** before entry; drop any pick if R:R_live ≥ 3.0
6. **ARBUSDT BUY**: independently verify live ARB price vs signal entry 0.1311; if still within 0.5% noise and R:R > 1.5, can be elevated to OK

---

*Report generated 2026-04-30 by automated shortlist agent. Reproducible from: `alpha_engine/data/active_picks.json` + `alpha_engine/data/smart_picks.json` + `alpha_engine/data/closed_picks.json` at commit time.*
