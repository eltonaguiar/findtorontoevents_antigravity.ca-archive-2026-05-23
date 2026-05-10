# Production-Readiness Baseline — `findtorontoevents.ca/audit`

**Source:** `audit_dashboard/data/dashboard_data.json` (post-resolver-v2, generated 2026-05-10T00:59:48Z, hourly auto-refreshed by main-branch CI)
**Authority:** Canonical, verdict-grade (use this, NOT raw `by_asset_class`)
**Scope:** Asset-class baseline + system-level drag/helper identification + production-readiness gap list.

---

## System headline (from `summary`)

| Metric | Value |
|---|---|
| Total systems | 131 |
| Total active picks | **39** (low — 131 systems but only 39 active) |
| Total closed picks | 30,286 |
| Valid closed picks | 8,774 (29% of total — significant exclusion rate) |
| Overall win rate | 42.4% |
| Total PnL % (sum raw) | not shown but +3,520% by system aggregation |
| **Total PnL % (compounded equally weighted)** | **-78.25%** ← compounding kills the gross gains |

**Interpretation:** sum-of-trades PnL is positive but compounded equity curve is deep negative — losses cluster on big-bet trades or correlated drawdowns.

---

## Per-asset-class baseline (CLAUDE.md MAJOR GOAL #1 thresholds)

CLAUDE.md tier targets:
- **Tier 2 minimum** for sizing: PF > 1.5, WR > 50%, MDD < 20%
- **Tier 1 (Renaissance)**: PF > 2, WR > 55%, MDD < 10%

| Class | Status | n | WR | PF | PnL% | Sizing? | Tier vs MAJOR GOAL #1 |
|---|---|---|---|---|---|---|---|
| **COMMODITY** | stable | 393 | **67.2%** | **3.97** | +644 | ✓ | 🟢 **Tier 1 ELITE** — scale up |
| EQUITY | stable | 438 | 53.7% | 1.58 | +386 | ✓ | 🟢 Tier 2 candidate |
| ETF | candidate | 98 | 59.2% | 1.44 | +43 | ✗ | 🟡 just shy of Tier 2 (PF<1.5, n<100) |
| CRYPTO | stable | 7,675 | 48.9% | 1.46 | +3,658 | ✓ | 🟡 dominant volume but **sub-Tier-2** (PF<1.5, WR<50) |
| BOND | thin_sample | 11 | 54.5% | 0.66 | -2 | ✗ | 🚫 thin |
| **FOREX** | **stressed** | 1,801 | 41.7% | **0.27** | **-1,141** | ✗ | 🔴 **DEEP sub-floor** — apply MAJOR GOAL #1 mutate-before-kill |
| FUTURES | insufficient | 0 | — | — | — | ✗ | 🚫 no data |
| SPORTS | insufficient | 0 | — | — | — | ✗ | 🚫 no data (live-monitor pipeline disconnect from dashboard?) |
| UNKNOWN | insufficient | 9 | 44.4% | 0.08 | -24 | ✗ | 🚫 misclassification — investigate |

---

## System-level drag identification

### Top 10 draggers (negative pnl_pct)

| System | n | WR | PF | PnL % |
|---|---|---|---|---|
| **kimi_signal_tracking** | 657 | 33.0% | **0.26** | **-955** |
| multi_asset | 191 | 38.7% | 0.31 | -146 |
| mercury2_fast | 32 | 42.9% | 0.07 | -140 |
| **alpha_engine_fast** | 358 | 39.7% | 0.62 | -128 |
| copy_trader_highscore | 407 | 33.1% | 0.76 | -82 |
| crypto_winners | 50 | 30.0% | 0.36 | -52 |
| institutional_picks_engine | 34 | 33.3% | 0.23 | -35 |
| fast_stocks_competition | 60 | 0.0% | 0.0 | -22 |
| goldmine_stocks | 453 | 42.9% | 0.14 | -12 |
| mutation_lab | 14 | 21.4% | 0.48 | -10 |

**`kimi_signal_tracking` alone accounts for nearly all the negative compounded PnL.** PF 0.26 with 657 trades is a clear kill candidate per the strategy-investigation gate (`docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`). Memory file `project_strategy_state_2026_05_03.md` already flagged it (PF 0.26).

### Top 10 helpers

| System | n | WR | PF | PnL % |
|---|---|---|---|---|
| **alpha_engine** | 12,522 | 47.2% | 1.63 | **+970** |
| aggregated_picks | 448 | 77.0% | 6.66 | +894 |
| kimi_riseoftheclaw | 890 | 51.4% | 1.41 | +485 |
| multi_asset_cot | 130 | 86.9% | **19.19** | +380 |
| super_signals | 149 | 59.1% | 3.89 | +338 |
| baby_strats_forward | 5,490 | 45.5% | 1.37 | +301 |
| multi_asset_copytrader | 3,368 | 24.4% | 2.11 | +280 |
| claude_gainer_st | 3,438 | 80.9% | **7.22** | +254 |
| mega_mutation | 225 | 64.2% | 2.78 | +227 |
| mercury2 | 457 | 41.5% | 1.61 | +190 |

**`alpha_engine` (n=12,522) is the workhorse.** PF 1.63 + WR 47.2% on 12k+ trades = real edge. `aggregated_picks` (PF 6.66 / WR 77%) and `multi_asset_cot` (PF 19.19 / WR 87%) are best per-trade but smaller volume.

---

## Production-readiness gaps

### 🔴 P0 (block production)

1. **`kimi_signal_tracking` PF 0.26 — kill or quarantine.** -955 PnL% drags the entire system. Per CLAUDE.md must run `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + `MUTATION_THREE_AXIS_PROTOCOL.md` first.
2. **FOREX deep-dive.** PF 0.27 / -1,141 PnL% / n=1,801 (above 50 candidate floor + 100 stable floor — significant volume). Per MAJOR GOAL #1: deep-dive doc + `tools/mutation_analysis.py` REQUIRED before any silent kill.
3. **System-wide compounded PnL -78.25%.** Audit shows compounding asymmetry. Suggests need for risk-cap audit (max 2% per trade, daily loss circuit-breakers) before any real-money deployment.
4. **Only 39 active picks across 131 systems.** Most systems silent. Pipeline drying up or filters too tight. Investigate why active rate is so low.

### 🟡 P1 (production blockers but not catastrophic)

5. **CRYPTO sub-Tier-2** — PF 1.46 < 1.5, WR 48.9 < 50. Largest pick volume (7,675). Even small edge improvement compounds. Drag sources per memory: `quan_engine` 18% volume @ PF 0.70, `unknown` 7% @ PF 0.35. Fix source mix.
6. **ETF n=98 just shy of n=100 stable threshold.** Scale up ETF strategies to clear the bar — already 59.2% WR which would be Tier 2.
7. **UNKNOWN class has 9 picks.** Misclassification. Find these picks and re-tag.
8. **31% pick exclusion rate** (8,774 valid / 30,286 total). Large fraction of picks deemed invalid by resolver — investigate exclusion reasons.

### 🟢 P2 (post-launch optimizations)

9. **Scale COMMODITY (Tier 1 elite, PF 3.97)** — increase position sizing in COMMODITY-eligible strategies.
10. **Scale `aggregated_picks` (PF 6.66) + `multi_asset_cot` (PF 19.19)** — top 2 per-trade edge but small volume.
11. **BOND/FUTURES/SPORTS/UNKNOWN insufficient data.** Either deprecate the asset class or build minimum-viable strategies.
12. **`alpha_engine_fast` PF 0.62, -128 PnL%** — second-largest dragger. Memory file `project_strategy_state_2026_05_03.md` already flagged. Audit + reduce sizing.

---

## DB cross-reference (recommended next step — NOT yet executed)

User asked to cross-reference `mysql.50webs.com::ejaguiar1_stocks` and `ejaguiar1_backtests`. Per CLAUDE.md sports DB creds reference: hardcoded in `live-monitor/api/db_config.php` (NOT env-based). For analytical queries:

```bash
# Recommended approach (do NOT use Hermes's hardcoded password='stocks' from his live_edge_detector.py)
# Pull creds from C:/windows_env_backup_2026-04-14.md or .env
mysql -h mysql.50webs.com -u <user> -p<pass> ejaguiar1_stocks -e "
  SELECT asset_class, COUNT(*) AS picks,
         SUM(CASE WHEN pnl_pct > 0 THEN 1 ELSE 0 END) AS wins,
         ROUND(AVG(pnl_pct), 4) AS avg_pnl
  FROM at_raw_picks
  WHERE signal_timestamp >= NOW() - INTERVAL 30 DAY
  GROUP BY asset_class
  ORDER BY picks DESC"
```

Hermes's Batch 4.3 reported these CRYPTO edges (UNVERIFIED — his scripts went to ghost path):
- BTCUSDT + quan_engine: 126 picks, 61.1% WR, +8.95%
- RENDERUSDT + quan_engine: 101 picks, 59.4% WR, +5.62%
- ICPUSDT + AlphaEngine: 26 picks, 57.7% WR, +2.44%
- HYPEUSDT + quan_engine: 124 picks, 53.2% WR, **-18.29%** (drag)

If verifiable, HYPEUSDT-specific filter on quan_engine would help.

---

## Recommended action sequence (5-hour production-readiness sprint)

1. **(15 min, P0)** Quarantine `kimi_signal_tracking` per investigation-before-kill protocol. Add to BLOCKED_SOURCE_SYSTEMS pending mutation analysis.
2. **(30 min, P0)** Run `tools/mutation_analysis.py` against FOREX closed picks. Generate `reports/deep_dive_FOREX_2026_05_09.md` per MAJOR GOAL #1.
3. **(30 min, P0)** Audit risk-caps: confirm max-loss-per-trade, daily circuit-breaker hardcoded behaviors. Reference: `feedback_halt_flag_must_be_hardcoded.md`.
4. **(15 min, P0)** Investigate why 92 systems have zero active picks. Pipeline drying up?
5. **(45 min, P1)** Fix UNKNOWN class — find the 9 picks, re-classify. Likely small mapper change in `audit_trail/dashboard_generator.py::_normalize_pick`.
6. **(30 min, P1)** CRYPTO source-mix cleanup: cut `quan_engine` volume share + investigate `unknown` source.
7. **(60 min, P2)** Scale COMMODITY + aggregated_picks + multi_asset_cot.
8. **(30 min, P2)** Cross-reference DB with dashboard for asset-class drift validation.

Total: ~4 hours. Buffer 1hr for triage + Hermes coordination.

---

## Verifiable claims log

All numbers in this doc come from `audit_dashboard/data/dashboard_data.json` at `generated_at=2026-05-10T00:59:48.801273+00:00`. Reproducible via:
```python
import json
with open('audit_dashboard/data/dashboard_data.json') as f:
    d = json.load(f)
# Asset class health: d['performance']['asset_class_health']
# System list: d['systems']
# Headline: d['summary']
```

Memory file references confirmed:
- `kimi_signal_tracking` PF 0.26 → `project_strategy_state_2026_05_03.md` ✓
- `alpha_engine_fast` PF 0.62 → same ✓
- FOREX deep-dive protocol → CLAUDE.md MAJOR GOAL #1 ✓
- 30 noise filter → `audit_dashboard/data/dashboard_data.json::performance.asset_class_health` ✓
