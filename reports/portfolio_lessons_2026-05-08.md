# Portfolio Lessons Learned — 2026-05-08

Cycle-3 → Cycle-4 retrospective for V4 + zerounderscore (+ peripheral check on system-wide top movers).

## Cycle-3 → Cycle-4 portfolio outcomes

### zerounderscore (~$100K paper)

| Pick | Entry | Exit / State | Outcome | $ |
|------|-------|--------------|---------|---|
| LINKUSDT 156 | 9.11 | TP 9.34 | WIN | +$36 |
| AVAXUSDT 328 | 9.15 | TP 9.60 | WIN | +$148 |
| LTCUSDT 25.9 | 55.23 | TP 58.14 | WIN | +$75 |
| **JNJ 13** | 225.71 | SL 221.00 | LOSS | -$61 |
| **JPM 9** | 310.46 | SL 303.45 | LOSS | -$63 |
| NVDA 10 | 198.42 | TP 208.37 | WIN | +$99 |
| **XOM 10** | 152.69 | SL 148.17 | LOSS | -$45 |
| IONQ 20 | 46.09 | TP 49.55 | WIN | +$69 |
| LLY 1 | 958.45 | HOLD -0.93% | alive | -$8 |
| SPY LIMIT 5 @ 715 | -- | CANCELLED stale | -- | $0 |

**Net cycle-3→4:** 5W / 3L resolved + 1 alive = **+$258 / WR 62.5%**.

### V4 (~$1K paper)

| Pick | Entry | State | $ |
|------|-------|-------|---|
| KO 2 | 78.12 | HOLD +0.28% | +$0.44 |
| SLV LIMIT (cycle-3) | -- | REJECTED | $0 |

V4 was effectively idle 3 days (KO drift only). Underutilized capital.

## Symbol-by-symbol traceback (where did our wins/losses come from?)

### Winners (zero)

| Symbol | strategy that picked it | dashboard elite/trust | live tile WR (DB Q14) |
|--------|------------------------|------------------------|------------------------|
| LINKUSDT | VWAP Deviation Scalp / ml_gatekeeper | 79/76 (smart picks file 4/29) | mega_mutation 65.94% (PF 3.27) — strong source |
| AVAXUSDT | (cycle-3 file source unclear; took at $9.15 from TV history) | n/a | dashboard_data avg 0.25% / 47% WR |
| LTCUSDT | (cycle-2 holdover) | n/a | -- |
| NVDA | filled limit @ 198.45 | -- | -- |
| IONQ | filled limit @ 46.09 | -- | -- |

### Losers (zero)

| Symbol | Why it lost | Root cause |
|--------|-------------|------------|
| JNJ | Defensive healthcare sold off May 7 (broad de-risking pre-FOMC) | Macro event we didn't gate on |
| JPM | Same — financials drawdown alongside JNJ | Same |
| XOM | Energy followed crude weakness (CL=F PF tracking down) | Q14 finding: COMMODITY sources mostly bleeding |

**Pattern:** All 3 zero losers were EQUITY/COMMODITY-correlated to a macro de-risk event May 6-8. None of our crypto picks lost — crypto held independent of equity.

## What we MISSED — top movers our system tracked but didn't bet on

DB query (`trading_picks` Apr 25 - May 8, n>=5, pnl in [-50,50]):

| Symbol | n | WR | Avg PnL | Max PnL | Reason missed |
|--------|---|-----|---------|---------|---------------|
| **ENAUSDT** | 28 | 53.6% | **+2.09%** | +10.6% | **Currently SHORTED** by short_dominant_engine + luxalgo_filters; elite_score=NULL → invisible to our ranker |
| **JUPUSDT** | 46 | 58.7% | **+1.54%** | +5.38% | Same — also 2 SL_HITs in last 24h on SHORT signals (-5.6% each) |
| **RENDERUSDT** | 46 | 56.5% | +1.38% | +6.01% | Same — 3 SHORT signals active right now |
| **ADAUSDT** | 28 | **67.9%** | +0.91% | +3.94% | Same |
| TONUSDT | 20 OPEN | n/a (unresolved) | n/a | -- | **Being SHORTED** as price went $1.97→$2.76 in 6 days. Wrong side of pump. |

## ROOT CAUSE — why we missed them

**System-wide quality scoring is broken for 92% of crypto picks.**

Cross-DB query of last 14d:
- crypto picks total: **3,394**
- with elite_score populated: 266 (**7.8%**)
- with trust_score populated: **0 (0%)**

Source-system breakdown of unscored crypto:

| Source | Picks | Unscored | Shorts | Note |
|--------|-------|----------|--------|------|
| prediction_market_agents | 860 | 717 (83%) | 580 | Polymarket-driven, mostly SHORT |
| copy_trader_polymarket | 737 | 737 (100%) | 59 | Fully unscored |
| polymarket_whale_tracker | 536 | 536 (100%) | 36 | Fully unscored |
| **short_dominant_engine** | 485 | 485 (100%) | **485 (100% SHORTS)** | Hardwired short bias on crypto — wrong side of bull |
| ml_crypto_predictor | 323 | 280 (87%) | 0 | Unscored but at least LONG-only |
| polymarket_momentum | 198 | 198 (100%) | 94 | Unscored |
| ml_strategy_reviver_inverse | 37 | 32 (87%) | 37 | "Inverse" prefix = takes opposite of revived strat |

**Diagnosis:** `calculate_smart_score()` / `_enrich_va_cohort_fields()` only run for a narrow set of source_systems (`ml_gatekeeper`, `super_signals`, `dna_winner_picks`, etc.). Polymarket-derived + short-bias engines bypass entirely → escape ranking → invisible to our cycle picks workflow → we never bet them.

**Result:** the 92% unscored slice contains the actual market-moving signals, but our portfolio routing only sees the 7.8% sliver of trust-tier-classified picks (mostly EQUITY). Hence equity-heavy book + missed crypto pumps.

## Symbol universe diversity

Last 14d distinct symbols traded SYSTEM-WIDE (not portfolio-specific — that lives in TV history):

| Asset class | Distinct syms | Picks | Verdict |
|-------------|---------------|-------|---------|
| crypto | 87 | 3,280 | **Broad** — 87 different coins |
| forex | 12 | 7,574 | OK — limited by pair universe |
| commodity | 12 | 5,236 | OK |
| equity | 21 | 1,539 | **THIN** — 21 of 5,000+ NYSE/NASDAQ |
| futures | 4 | 174 | **TOO THIN** — only HG/PL/SI/CT |
| bond | 2 | 44 | thin |
| etf | 3 | 18 | thin |

**zerounderscore-actual universe last 30d (from TV history):** ~14 symbols (LINK, AVAX, LTC, JNJ, JPM, NVDA, XOM, IONQ, LLY, SPY, SOL, BTC, BNB, ZK, ETC, APT, XRP, ADA, AVAX, USDJPY, DOT, HYPE, PEP, CVX, KO, GOOGL, TLT, IWM, SOFI). About 25% of the system's tracked equity universe and 5% of the crypto universe. Concentrated in mega-caps + a few alts.

## Strategy gaps

System catches the breadth (87 crypto coins). Routing to portfolio narrows brutally because:

1. Elite_score gate cuts 92% of crypto picks (unscored = invisible).
2. Trust_score gate eliminates 100% of crypto picks (zero trust-scored crypto).
3. Hand-cycled picks files (TV_PICKS_*.md) bias toward equity because that's what the trust-filtered live dashboard surfaces.

## Action plan — close the gaps

| Pri | Action | Impact |
|-----|--------|--------|
| P0 | Wire `elite_scorer.py` + trust scoring across `prediction_market_agents`, `copy_trader_polymarket`, `polymarket_whale_tracker`, `polymarket_momentum` (1,936 picks/2wk currently invisible) | Unlocks 3.1k crypto picks for portfolio routing |
| P0 | Audit `short_dominant_engine` — 485 SHORTS in 14d during a bull regime is structural bias. Either (a) regime-gate it (kill in BULL regimes) OR (b) downsize position guidance. | Stops bleeding into pumps |
| P1 | Block `ml_strategy_reviver_inverse` from contributing portfolio picks until forward-validated (currently shorts everything an enabled strat goes long on — circularly bleeding) | Removes self-defeat |
| P1 | Add `regime_gate` filter: in BULL regimes (BTC 4h green) suppress source_systems with >70% SHORT bias | Aligns book with regime per `feedback_long_source_bias.md` |
| P2 | TONUSDT: cancel all 7 open SHORTs on it before they auto-resolve into SL_HITs (TON pumped 40% during the SHORTING window) | Forensic — verify OPEN status closes once price pulls back |
| P2 | Build a `top_movers_last_14d` aggregation table (Q2 from PR #862's query bank, materialized) to catch ENA/JUP/RENDER/ADA-class movers BEFORE the next pick cycle | Improves cycle-N+1 selection |
| P3 | Equity universe expansion: add Russell 1000 + sector breakout scanners to lift `distinct_syms=21` toward 100+ | Diversifies routing inventory |

## Comparing zero performance to top movers (counterfactual)

If we had taken **ENA / JUP / RENDER / ADA** instead of (or alongside) the equity book during cycle-3→4:

- Counterfactual EV: avg pnl 0.91%-2.09% per trade × $3K position = +$27 to +$63 per pick
- Win rates 53-68% vs zero's 62.5% (comparable)
- Crypto carries no overnight gap risk (24/7 market) → fewer surprise SL events like JNJ/JPM/XOM macro-driven losses

**Estimated cycle-3→4 lift if 4 of 8 picks rotated to top crypto movers:** +$100 to +$250 additional realized PnL, with 3 fewer macro-correlated losers.

## Files

- `TV_PICKS_2026-05-08_15-30.md` — cycle-4 picks (manual placement instructions)
- `tools/tv_cdp_runner.py` — TV CDP bridge (used to cancel stale SPY limit)
- `tools/_tv_full_state.js`, `tools/_tv_read_positions.js` — state-extraction helpers
- This doc: `reports/portfolio_lessons_2026-05-08.md`
- Backing data: `reports/db_query_bank_2026-05-07/FINDINGS.md` (PR #862)
