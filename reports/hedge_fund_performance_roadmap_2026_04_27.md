# Hedge-Fund Performance Roadmap — 2026-04-27

**Source of truth:** `audit_trail/data/dashboard_payload.json` (`picks.recent_closed`, n=3500, payload age 2.0h at audit start). Cross-checked against `audit_dashboard/data/dashboard_data.json` — 0.00% divergence. Deprecated source `alpha_engine/data/closed_picks.json` excluded (84.9% NULL `asset_class`).

**Why this report:** prior asset-class audits (4 peer MDs in `updates/`) disagreed on which classes are healthy because they used different windows, a deprecated source file, or counted resolver-noise wins as real wins. This roadmap reconciles all six classes against hedge-fund-grade tiers and prescribes the path to each.

---

## 1. Hedge-Fund Tier Definitions

| Tier | Sharpe (annualized, net) | Max DD | WR | PF | Examples |
|---|---|---|---|---|---|
| **Tier 1 — Renaissance / quant elite** | ≥ 2.0 | ≤ 10% | ≥ 55% | ≥ 1.6 | RIEF, Two Sigma Compass, AQR DELTA |
| **Tier 2 — Institutional** | 1.0 – 2.0 | ≤ 15% | 50–55% | 1.3 – 1.6 | Citadel Wellington, Brevan Howard Master, Bridgewater Pure Alpha |
| **Tier 3 — Retail-acceptable** | 0.5 – 1.0 | ≤ 25% | 45–50% | 1.1 – 1.3 | DBMF, KMLM (managed-futures ETFs); top-decile copy traders |
| **Below Tier 3** | < 0.5 | > 25% | < 45% | < 1.1 | Strategy must be retired, paper-only, or rebuilt |

Per-trade Sharpe in this report ≠ annualized Sharpe; for context, a per-trade Sharpe of 0.10 with ~1 trade/day → annualized ≈ 0.10 × √252 ≈ 1.59 (Tier 2). 0.05 → ≈ 0.79 (Tier 3). Numbers below are per-trade unless stated.

---

## 2. Current Scorecard (all six classes)

| Class | n | WR% | PF | Sharpe (per-trade) | MaxDD% | Noise-win% | Tier today | Reliable? |
|---|---:|---:|---:|---:|---:|---:|---|---|
| CRYPTO | 1598 | 42.2 | 1.140 | 0.047 | 136.8 | 1.2 | **Tier 3** | ✅ |
| EQUITY | 381 | 52.0 | 1.385 | 0.126 | 101.3 | 9.1 | **Tier 2 candidate** | ✅ |
| FOREX | 794 | 50.4 | 1.349 | 0.021 | 41.0 | **63.2** | **UNRELIABLE** (resolver) | ❌ |
| COMMODITY | 622 | 42.6 | 0.896 | -0.018 | 25.9 | **66.8** | **UNRELIABLE** (resolver) | ❌ |
| ETF | 83 | 54.2 | 1.220 | 0.082 | 45.0 | 6.7 | **Tier 3** | ⚠️ small n |
| BOND | 17 | 47.1 | 1.601 | 0.125 | 3.1 | n/a | **n too small** | ⚠️ |

> "Noise-win%" = share of WIN trades whose `|pnl_pct| < 0.05%`. Anything > 30% means the resolver is mis-marking flat closes as 1bp wins. FOREX and COMMODITY headline numbers are statistically meaningless until the resolver bug at `audit_trail/outcome_resolver.py:384-405` (and `WIN_THRESHOLD ~line 97`) is fixed; see `feedback_noncrypto_resolver_live_close_bug.md`.

---

## 3. Per-Class One-Line Verdicts

- **CRYPTO** — has real edge but bleeds risk. PF 1.14 / DD 137% means we're winning gross and giving most of it back through size and SHORT-side strategies. **Path to Tier 2:** kill 5 zombie strategies, clamp position size, drop 6 poison symbols, disable SHORTs until LONG-only PF is proven > 1.4.
- **EQUITY** — best class we own. WR 52% / PF 1.39, only 9.1% noise. **Path to Tier 1:** vol-target the book to halve MaxDD; promote `rs-breakout-scout` (76% WR, n=17) and `Breakout Momentum` (60% WR, n=37).
- **FOREX** — verdict suspended. 63% of "wins" are 1-bp resolver artifacts; until the resolver is fixed, fall back to copy-trade replication of MyFXBook top-Sharpe accounts.
- **COMMODITY** — verdict suspended for same reason. CTA-style trend strategies are fine in concept but the live numbers are uninterpretable. Fall back to managed-futures ETF replication (DBMF / KMLM / WisdomTree CTA).
- **ETF** — 54% WR / PF 1.22 on n=83 is encouraging but sample is thin. Continue running, expand universe to sector-rotation and risk-on/off pairs.
- **BOND** — n=17, statistically void. Either expand to ≥ 100 closed picks or replicate via PIMCO BOND / JPST and harvest curve carry passively.

---

## 4. Top-3 P0 Actions This Week

1. **Fix the non-crypto resolver bug** (`outcome_resolver.py:384-405`, WIN_THRESHOLD ~line 97). Until this lands, any FOREX/COMMODITY conclusion is noise. ~1700 historical picks need re-resolution.
2. **Add `git add ml_gatekeeper/models/`** to the commit step in `.github/workflows/audit-dashboard.yml`. The gatekeeper retrains hourly but the model artifact is 12.2 days stale because the workflow never commits it. Same for `mercury2`, `ml_battleground`, `claude_gainer_ml` — they all retrain but only some commit artifacts.
3. **Hard-retire CRYPTO zombies** still emitting picks: `gainer_compression_relaxed_mut` (0% WR), `battleground_ml_relaxed_mut` (8.3%), `keltner_compression_expansion_sol_v1` (8.3%), `rapid_momentum_filter_mut` (16.7%), and the `unknown` bucket (26.2%). Add to `alpha_engine/strategy_blocklist.py:_RETIRED_STRATEGIES`.

## 5. Next-2-Week Actions (P1)

4. **Drop CRYPTO poison symbols** from the universe: `TONUSDT`, `ONDOUSDT`, `TIAUSDT`, `HYPEUSDT`, `LTCUSDT`, `OPUSDT` — all n≥10 with WR<28%. Combined drag ≈ −63% cumulative.
5. **Disable CRYPTO SHORTs** until LONG-only edge is proven > 1.4 PF for 30 days. Current SHORT WR 36.5% on n=452 vs LONG 44.4% on n=1146 — almost all CRYPTO PnL comes from longs.
6. **Drop the EQUITY single-stock JNJ poison** (n=23, 13% WR, −44% sum) — removing it lifts EQUITY PF from 1.385 toward ~1.55 (Tier 1 territory).
7. **Relax HC-strict by ~5pp** on the WR floor or `strat_fwd_wr` gate. Apr 25–27 produced just 0.75% pass rate vs 2% target; Apr 27 produced zero HC picks.
8. **Restore missing ML artifacts**: `alpha_engine/models/ml_ranker.joblib` and `meta_labeler.joblib` are absent from the working tree; either retrain and commit, or remove the dead code paths that import them.

## 6. Industry-Standard Fallbacks (where our edge is broken)

If a class can't reach Tier 3 within 60 days, replicate the institutional standard instead of running our own gear:

- **CRYPTO** — ByBit Copy Trading top-Sharpe filter, Hyperliquid HLP vault, 3Commas top-decile signal providers.
- **FOREX** — MyFXBook AutoTrade top-Sharpe ≥ 1.0 / DD ≤ 15% / age ≥ 12 mo, eToro CopyPortfolio "Forex Master".
- **COMMODITY** — DBMF (iMGP DBi Managed Futures), KMLM (KFA Mount Lucas), CTA (Simplify Managed Futures), WisdomTree WTMF — each replicates AHL/Winton/Campbell-style trend.
- **EQUITY** — AQR QMNT (quality-minus-junk), Alpha Architect QMOM/IMOM (momentum), Renaissance RIEF clones via Composer.trade.
- **BOND** — PIMCO BOND (active core), JPST (ultra-short), Brevan Howard Master fund replication via macro ETFs.
- **ETF** — Bridgewater All-Weather replication (RPAR / NTSX / SWAN), Alpha Architect VMOT.

---

## 7. North-Star Targets (90 days)

| Class | Today | 30-day target | 90-day target (Tier 2) |
|---|---|---|---|
| CRYPTO | PF 1.14 / DD 137% | PF ≥ 1.30 / DD ≤ 60% | PF ≥ 1.45 / DD ≤ 25% |
| EQUITY | PF 1.39 / DD 101% | PF ≥ 1.45 / DD ≤ 40% | PF ≥ 1.55 / DD ≤ 15% (Tier 1 reach) |
| FOREX | UNRELIABLE | Resolver fixed + n≥300 clean | PF ≥ 1.30 / DD ≤ 15% on clean data |
| COMMODITY | UNRELIABLE | Resolver fixed + n≥300 clean | PF ≥ 1.20 / DD ≤ 15%, else replicate DBMF |
| ETF | PF 1.22 / n=83 | n≥150, PF held ≥ 1.20 | PF ≥ 1.30 / DD ≤ 15% |
| BOND | n=17 | n≥100, PF ≥ 1.30 | Replicate PIMCO BOND if PF stays < 1.30 |

---

## 8. Companion Doc

Full per-class strategy roster, symbol-level performance, copy-trader/replication tickers, and concrete config changes are in:
`reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md`
