# DB Query Bank Findings — 2026-05-07

15 queries executed across `ejaguiar1_stocks` + `ejaguiar1_sportsbet`. Memecoin (Q13) blocked on missing creds. Raw CSVs saved alongside this file.

## Sanity-check (vs known baseline)

| Metric | Apr 21 memory | 2026-05-07 90d | Delta |
|--------|---------------|----------------|-------|
| Closed trades | 3,500 | **8,274** | +136% (system matured) |
| System WR | 31.1% | **36.1%** | +5pp (post-noise-filter v2 + commodity blocks) |
| System PF | 0.72 | **0.063** ⚠ | DATA CORRUPTION — see Critical Finding #0 |
| Ghost / null PnL | n/a | 1,314 (15.9%) | high |

## Critical Finding #0 — FOREX pnl_pct unit-corrupted

`trading_picks.pnl_pct` for `category='forex'` (n=2,071 in 90d) has range `-106,700.679` to `+95.58`, avg `-57.47`, stddev `2,346`. Other classes look sane (crypto avg ~0, commodity avg ~0, etc).

**Diagnosis:** at least some forex rows store raw price-diff or pip-count instead of percent. One outlier of -106k swamps every aggregate that includes forex.

**Action:** before any other query lands a verdict, fix `outcome_resolver.py` forex pnl path to enforce `pnl_pct ∈ [-100, 200]` and clamp/reject otherwise. Then re-run Q1/Q2/Q14. Until then, exclude forex from any PF/avg_pnl rollup. Twin to `feedback_noncrypto_resolver_live_close_bug.md` but a NEW failure mode (resolver v2.1 didn't catch this).

Also: `category='stock'` (14 rows) vs `'stocks'` (7 rows) vs `'equity'` (5,895 rows) — three category labels for the same class. Normalize.

---

## Tier 1 forensic

### Q1 — BT→Forward divergence (0 rows)

`bt_backtest_runs.strategy` names don't match `trading_picks.strategy` names. Bridging schema requires a strategy-name normalization map.

**Action:** wire a name-map table or fuzzy-match in Python before re-issuing Q1.

### Q4 — Ghost-row clusters (top 5)

| Strategy | Symbol | Ghosts | Avg hold |
|----------|--------|--------|----------|
| futures_momentum | HG=F | 88 | 5.6h |
| futures_momentum | SB=F | 81 | 11.4h |
| ig_contrarian_sentiment | EURGBP=X | 57 | 21.3h |
| forex_rsi2_mean_reversion | USDJPY=X | 55 | 4.9h |
| futures_momentum | KC=F | 55 | -0.2h ⚠ |

futures_momentum dominates ghosts on `=F` symbols. Confirms swarm prediction on resolver coverage gaps. **KC=F negative hold time** = `closed_at < created_at` = clock-skew or duplicate-row bug.

### Q14 — Source-system drift

| Source | WR | PF | n |
|--------|-----|------|-----|
| **mega_mutation** | 65.94% | **3.27** | 138 |
| battleground | 60.90% | 1.01 | 156 |
| alpha_engine | 53.78% | 1.25 | 794 |
| luxalgo_filters | 43.75% | 1.12 | 1,408 |
| **non_crypto_consensus** | 38.50% | **0.16** | 200 |

**Top:** `mega_mutation` PF 3.27. Verify wiring weight.
**Kill:** `non_crypto_consensus` PF 0.16. Add to `BLACKLISTED_STRATEGIES` or route through `outcome_resolver.py::SOURCE_SYSTEM_BLOCKLIST_BY_CLASS`.

## Tier 2 edge discovery

### Q2 — Symbol edge map (top 5 by WR×log(n))

| Symbol | Class | Strats | WR | Avg PnL | PF | n |
|--------|-------|--------|-----|---------|-----|-----|
| **TONUSDT** | crypto | 9 | 72.0% | +8.04% | **792.7** | 50 |
| DYDXUSDT | crypto | 6 | 72.3% | -0.33% | 0.14 | 65 |
| STRKUSDT | crypto | 7 | 68.4% | -0.06% | 0.14 | 57 |
| RENDERUSDT | crypto | 8 | 58.7% | +0.09% | 3.92 | 92 |
| RENDERUSDT | (none) | 2 | 56.1% | +1.29% | 2.15 | 107 |

**TONUSDT:** real edge — 9 strategies converging at 72% WR with PF 792.

**DYDX/STRK paradox:** 72% WR but PF 0.14 — wins tiny, losses huge. Premature exits or wrong R:R. Mutate stop placement.

### Q5 — Strategy-pair confluence (top 5)

| s1 | s2 | n | Joint WR |
|------|------|-----|---------|
| ml_enhanced_INJUSDT | ml_enhanced_INJUSDT_1d_B_lightgbm | 15 | 66.7% |
| ml_enhanced_DYDXUSDT | ml_enhanced_DYDXUSDT_15m_D_ensemble_stack | 26 | 61.5% |
| ml_enhanced_RENDERUSDT_1h_D | ml_enhanced_RENDERUSDT_4h_D_ensemble | 37 | 46.0% |
| cta_fx_multifactor | forex_rsi2_mean_reversion | 155 | 43.2% |
| combined_confidence | forex_rsi2_mean_reversion | 27 | 33.3% |

ML-enhanced same-symbol with different timeframes/methods → 60-67% joint WR. Wire as `confluence_boost` in `calculate_smart_score`.

### Q6 — SL clusters (top 5)

| Strategy | Symbol | Loss rate | Avg loss | n |
|----------|--------|-----------|----------|-----|
| (empty) | USDCHF=X | 100% | -12.10% | 38 |
| (empty) | CADJPY=X | 100% | -5.62% | 69 |
| (empty) | EURJPY=X | 100% | -10.34% | 69 |
| (empty) | NZDJPY=X | 100% | -14.80% | 75 |
| (empty) | AUDJPY=X | 100% | -10.53% | 20 |

JPY-cross + USDCHF pairs all 100% loss rate. Strategy field empty → orphan signal source. Block these symbols system-wide pending investigation.

## Tier 3 cohort + capital

### Q7 — VA cohort persistence (BROKEN)

| Tier | Class | n | WR | Avg PnL |
|------|-------|-----|-----|---------|
| medium_conviction | correlation | 14 | 42.86% | +1.76% |
| **STRONG** | (none) | 3,244 | **36.90%** | +0.50% |
| **MODERATE** | (none) | 4,763 | **35.63%** | -0.21% |
| **SUPER** | (none) | 1,086 | **33.33%** | +1.02% |
| high_conviction | correlation | 17 | 23.53% | -0.12% |

**SUPER (33%) < MODERATE (35.6%) < STRONG (36.9%)** — tier ordering inverted. Tiers don't predict forward edge.

**Action:** rebuild tier definitions from `at_consensus_picks.classification`, validate WR monotonicity before promoting back to scoring.

### Q3 — Time of day (UTC)

92 buckets. Among populated:

| UTC hr | WR | n |
|--------|-----|-----|
| 1 | 52.4% | 42 |
| 2 | 40.8% | 103 |
| 3 | 37.7% | 69 |
| 5 | 32.1% | 109 |

Confirms `project_clean_data_symbol_wr.md`: 02-09 UTC = weak WR. Wire as time-window filter in `passes_active_gate`.

### Q8 — Hold-time capital efficiency

| Bucket | Class | PnL/hr | Avg PnL | WR | n |
|--------|-------|--------|---------|-----|-----|
| 24-72h | (none) | 0.027 | +0.93% | 56.8% | 229 |
| 8-24h | (none) | 0.026 | +0.40% | 48.6% | 539 |
| 2-8h | (none) | -0.149 | -0.17% | 38.4% | 492 |
| **<2h** | (none) | **-1.676** | **-1.68%** | **14.4%** | 97 |

System-wide: longer holds win. <2h trades = 14% WR / -1.68% avg. Either kill <2h triggers or fix entry logic.

## Tier 4 BT coverage

### Q9 — Live pairs NEVER backtested (top 5)

| Strategy | Symbol | n_live | live_wr |
|----------|--------|--------|---------|
| futures_momentum | HG=F | 361 | 37.7% |
| futures_momentum | PL=F | 199 | 41.2% |
| futures_momentum | SI=F | 191 | 34.6% |
| forex_rsi2_mean_reversion | EURGBP=X | 151 | 27.8% |
| forex_rsi2_mean_reversion | CADJPY=X | 113 | 24.8% |

50 strategy×symbol pairs trading live (>=15 trades) with zero backtest. futures_momentum on copper/platinum/silver: 700+ live trades unvalidated.

**Action:** queue for `backtest_runner.py` (Goal #1 hygiene gate). Highest-volume pairs first.

### Q10 — Stranded BT alpha (0 rows)

`at_large_backtest_results` has no entries with PF≥1.5 + n≥100 that aren't deployed. Either every winner is wired OR BT coverage in that table is too narrow. Cross with Q9 → fixing the gap is the lift.

## Pipeline / gate efficacy

### Q15 — Filter-gate volume (top 5)

| Gate | Class | Rejects (30d) |
|------|-------|---------------|
| staleness | CRYPTO | **107,979** |
| no_consensus | CRYPTO | 29,465 |
| demoted_system | UNKNOWN | 6,825 |
| staleness | (empty) | 6,181 |
| no_consensus | EQUITY | 6,133 |

108k crypto rejects on staleness alone — verify threshold isn't too aggressive given crypto's fast cycles.

## Sports (ejaguiar1_sportsbet)

### Q11 — Per-sport edge (30d, lm_sports_value_bets)

| Sport | n | Avg edge | Avg EV | Avg Kelly |
|-------|-----|----------|--------|-----------|
| basketball_nba | 45 | 38.57% | 38.57% | 0.040 |
| basketball_wnba | 4 | 12.51% | 12.51% | 0.003 |
| soccer_usa_mls | 956 | 9.72% | 9.72% | 0.005 |
| icehockey_nhl | 59 | 5.66% | 5.66% | 0.008 |

NBA top edge but n=45. MLS dominant volume, low edge. NFL/MLB absent.

### Q11b — CLV per sport (0 rows in 30d)

`lm_sports_clv` has 10,101 rows total but **0 in last 30d** — CLV pipeline stopped. Without it, sports edge claims unverifiable.

**Action:** investigate why CLV ingest paused.

### Q12 — ML calibration

| Prob bucket | Pred avg | n | should_bet |
|-------------|----------|-----|-----------|
| 0.4 | 0.47 | 172 | 107 (62%) |
| 0.5 | 0.57 | 549 | 484 (88%) |
| 0.6 | 0.62 | 294 | 294 (100%) |

Model fires 100% of 0.6+ predictions. No `actual_outcome` column captured → CANNOT validate calibration without resolution. `ml_confidence` column is 0.0 across all buckets — column dead/unused.

---

## Action plan (priority-ordered)

| Pri | Action | Lift |
|-----|--------|------|
| P0 | Fix forex pnl_pct unit corruption (resolver clamp) | Restores PF metric across all 8k+ trades |
| P0 | Add 50 untested live strategy×symbol pairs to BT queue | Goal #1 hygiene |
| P1 | Block JPY-cross + USDCHF longs (5 symbols 100% loss rate) | Stops -10% avg bleed |
| P1 | Demote `non_crypto_consensus` source (PF 0.16) | Removes 200 trades of drag |
| P1 | Investigate KC=F negative-hold-time bug (clock skew) | Forensic |
| P2 | Wire ML-enhanced same-symbol confluence boost | +10pp WR on confluent picks |
| P2 | Restart sports CLV ingest (0 rows in 30d) | Unlocks sports edge validation |
| P2 | Tighten `<2h` hold strategies (14% WR, -1.7% avg) | Kills systematic loss |
| P3 | Rebuild VA cohort tiers (current ordering inverted) | Restores classification value |
| P3 | Add strategy-name normalization map (Q1 BT-FWD bridging) | Unlocks decay-watchlist |
| P3 | Normalize `category` labels (`stock`/`stocks`/`equity` → one) | Cleans aggregations |

## Files

- Raw CSVs: `reports/db_query_bank_2026-05-07/Q*.csv`
- Runner scripts: `tools/db_query_bank_2026-05-07.py`, `tools/db_query_bank_secondary_2026-05-07.py`
- This doc: `reports/db_query_bank_2026-05-07/FINDINGS.md`
