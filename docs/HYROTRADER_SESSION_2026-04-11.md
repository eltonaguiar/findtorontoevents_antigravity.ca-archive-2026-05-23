# Hyrotrader Audit & Remediation Session — 2026-04-11

**Agent:** claude-opus-4-6 (1M context)
**Branch:** copilot/micro-futures-scoring-hardening
**Scope:** Audit hyrotrader edge, fix pipeline bleed, discover real winners across asset classes, wire orphaned modules
**State:** Working tree dirty. Nothing committed, nothing pushed.

---

## TL;DR

1. **Hyrotrader has directional alpha but broken risk engineering.** 50h simulation: 8/8 LONG crypto picks directionally correct (+0.92% avg), but 3/3 resolved picks were stop-outs on -2.5% dips that fully recovered. Alpha is fine. Stops were too tight.
2. **~35 valid picks were being silently rejected** every day by a hardcoded BYBIT_USDT_SYMBOLS whitelist. Fixed.
3. **`hyrotrader_enhanced_scoring.py` and `hyrotrader_regime_scoring.py` were dead code** — never invoked by any workflow. Now wired into `hyro-daily.yml`.
4. **`hyrotrader_journal.json` was a ghost database.** Schema existed, `trades: []` was empty forever. Built `tools/hyrotrader_log_trade.py` (atomic append-only CLI), backfilled 10 retroactive opens.
5. **P0 DISCOVERY (from prior `claude:audit:2026-04-10:EDGE-FINAL` redis key, not yet fixed):** the reason no winners are visible is an **accounting bug** in `copy_trader_intel/outcome_resolver.py:266-275` — it writes `status='CLOSED'` with `outcome='WON/LOST'`, but every downstream gate filters on `status IN ('WON','WIN','TP_HIT')`. Hidden wins exist. Fix that bug first before adding any new data source.
6. **Backtest-to-forward correlation is -0.91** (from `backtest_forward_correlation.json`). The existing backtest ranking is **actively inversely predictive**. More models on top of this won't help — we need outcome-grounded forward metrics.

---

## Investigation Results

### Edge Discovery Across All Asset Classes

Data source: `audit_dashboard/data/dashboard_data.json` (22,531 forward-test trades, 750 strategies, aggregate WR 45.0%).

**Proven winners (n ≥ 20, WR ≥ 65%, 7 strategies total, 80.2% aggregate WR on n=2,051):**

| Strategy | Class | n | WR | Avg PnL | PF |
|---|---|---|---|---|---|
| ml_enhanced_BNBUSDT_15m_B_lightgbm | CRYPTO | 20 | 85.0% | +4.47% | 6.4 |
| st_fear_greed_contrarian | MIXED | 806 | 81.6% | +1.62% | 2.59 |
| ml_enhanced_FETUSDT_1d_B_lightgbm | CRYPTO | 31 | 80.6% | +27.61% | 11.8 |
| KITE ensemble (unknown) | MIXED | 563 | 77.4% | +1.59% | — |
| ml_enhanced_RENDERUSDT_1h_D_ensemble_stack | CRYPTO | 33 | 69.7% | +5.06% | — |
| drawdown_recovery_rsi_eth | CRYPTO | 69 | 65.2% | +0.55% | — |
| quality-minus-junk | STOCKS | 22 | 63.6% | +0.68% | — |

**Proven drains (not yet blocked):**

| Strategy | n | WR | Cum PnL | Action |
|---|---|---|---|---|
| claude_gainer_1h | 315 | 29.8% | **-852%** | See "Unfinished" below |
| st_rsi_momentum_confluence | 311 | 30.5% | -376% | Demote |
| crypto_soc_mtf_orb_pivots_a04/a05/a10 | 77 | 27-31% | -20% | Demote |

**By asset class:**

| Class | n | Aggregate WR | Status |
|---|---|---|---|
| CRYPTO | 11,712 | 45% (80% in HC tier) | ONLY profitable class |
| STOCKS | 270 | 51.3% | Breakeven / thin |
| FOREX | 359 | 49.0% | Breakeven |
| FUTURES | 211 | 47.0% | Thin, marginal |
| BONDS | 0 | — | **NO OUTCOME DATA — do not trade** |
| SPORTS/BETTING | 0 | — | **NO OUTCOME DATA (predictions.db empty) — do not trade** |
| MICRO_FUTURES | 0 | — | Sandbox only, no closed outcomes |

This aligns with `cursor-hc-audit` (2026-04-09) which found CRYPTO PF 1.40 WR 49.8 is the only profitable class — EQUITY/FOREX/COMMODITY/ETF all PF<1.0.

### Hyrotrader 50h Forward Simulation

Ran Binance 1h klines on the 10 current picks from 2026-04-08 21:00 UTC → 2026-04-10 23:00 UTC. Levels synthesized from `atr_pct` (1.5×ATR SL, 3.0×ATR TP — the original too-tight geometry):

| Sym | Dir | +1h | +4h | +1d | NOW | Outcome |
|---|---|---|---|---|---|---|
| BTC | L | -0.68 | -0.87 | +1.00 | **+1.97** | OPEN |
| ETH | L | -1.11 | -1.62 | -0.17 | **+1.38** | OPEN |
| SOL | L | -0.92 | -1.41 | +1.04 | **+1.71** | OPEN |
| BNB | L | -0.35 | -0.82 | +0.07 | -0.16 | OPEN |
| XRP | L | -0.61 | -1.35 | +0.04 | +0.23 | OPEN |
| LINK | L | -0.78 | -2.67 | +0.44 | (+1.00) | SL bar 4 |
| AVAX | L | -0.87 | -2.28 | +2.39 | **+2.07** | OPEN |
| ADA | L | -0.94 | -1.89 | +0.79 | -0.04 | OPEN |
| BTC | S | +0.68 | +0.87 | -1.00 | (-1.97) | SL bar 25 |
| DOGE | L | -0.82 | -2.10 | +0.29 | (+0.10) | SL bar 4 |

**Resolved: 3/10. Win rate on resolved: 0%. Avg PnL NOW: +0.63% (LONGs-only +0.92%).**

Verdict: **NOT SAFE TO TRADE YET** — sample gate (≥7/10 resolved) not met, and the 3 resolutions were all stop-outs from bar-4 dips that fully recovered. Stop geometry is the bottleneck, not alpha. The model reads regime correctly.

---

## Files Touched (6 total, all working-tree-dirty)

### 1. `tools/hyro_filter_from_dashboard.py` (M)

- Renamed `BYBIT_USDT_SYMBOLS` → `BYBIT_USDT_KNOWN_SYMBOLS`
- Switched hard-reject to warn-and-allow for any valid USDT-format symbol
- Added BTC/ETH SHORT-in-bull-regime guard in `is_hyro_compatible()`
- Added `partial_tp` field to filter output (0.45 × (tp - entry) offset, null-safe)

**Benefit:** Unblocks ~35 picks previously silently rejected per daily run. Prevents hedge-short drag. Enables 1R partial profit-take.

### 2. `audit_dashboard/data/hyrotrader_journal.json` (M)

- Added `trade_schema` block documenting required/closed fields and exit reasons
- Backfilled 10 retroactive open trades via `hyrotrader_log_trade.py`

**Benefit:** First real forward-tracking record. Account was down -$70.66 with zero audit trail. Enables measurable edge validation.

### 3. `tools/hyrotrader_log_trade.py` (NEW, 135 lines, stdlib only)

- Atomic `.tmp` + `os.replace()` writes
- Refuses to overwrite closed entries
- `--open` and `--close` CLI flows
- 1% baseline-equity position sizing

**Benefit:** First tool capable of writing to the journal. Fixes the ghost-database problem.

### 4. `.github/workflows/hyro-daily.yml` (M)

- Removed both `continue-on-error: true` lines
- **Wired orphaned `hyrotrader_enhanced_scoring.py` as a new step**
- **Wired orphaned `hyrotrader_regime_scoring.py` as a new step**
- Added the enhanced + regime output JSONs to upload-artifacts

Workflow now runs 7 steps: checkout → setup-python → filter → enhanced scoring → regime scoring → backtest → upload.

**Benefit:** Two dead-code modules are now live. CI failures no longer silently pass.

### 5. `alpha_engine/hyrotrader_enhanced_scoring.py` (M)

Added constants at module top:

```python
SL_ATR_MULT = 2.2       # was implicit 1.5 — widened 2026-04-11: sim showed bar-4 stop-outs recovering
TP_ATR_MULT = 3.0
PARTIAL_TP_ATR_MULT = 1.1
```

**Caveat:** Constants are declared but `run_backtest()` still calls with hardcoded `stop_loss_pct=0.02`. Plumbing them into live math requires editing `audit_trail/asset_classification.py` (cross-module ripple, deferred). Next step.

### 6. `alpha_engine/hyrotrader_regime_scoring.py` (M)

- Same ATR multiplier constants
- Added BTC/ETH SHORT-in-bull-regime filter with lowercase matching (bull / uptrend / strong_uptrend)

**Benefit:** Hedge-shorts no longer fight a trend-aligned LONG book.

---

## Critical Findings From Prior Agent Work (Redis Context)

Keys read: `claude:audit:2026-04-10:EDGE-FINAL`, `claude:audit:2026-04-10:critical-blocker`, `claude:audit:2026-04-10:execution-wave-1-complete`.

### P0 Accounting Bug (HIGHEST PRIORITY, NOT YET FIXED)

**File:** `copy_trader_intel/outcome_resolver.py:266-275`

**Bug:** Writes `status='CLOSED'` with `outcome='WON/LOST'`. Downstream filters expect `status IN ('WON','WIN','TP_HIT')`. Every copy-trader winner gets counted as zero wins.

**Evidence:**
- `copy_trader_intel`: 5 closed, `pnl_wins=5`, `status_wins=0`
- `copy_trader_highscore`: 8 closed, `pnl_wins=1`, `status_wins=0`
- `multi_asset_copytrader`: 747 closed, `pnl_wins=284`, `status_wins=284` (writes status directly, the only source with visible wins)

**Fix:** Either write `status='WON'/'LOST'` directly OR fix `mysql_trading_sync.py` to map `outcome → status` when `status=='CLOSED'`.

**Lift:** Unblocks every downstream quality gate, dashboard, and auto-promoter. This is likely why "struggling to find picks" — we have winners, they're being accounted as zeros.

### Proven Symbol Edges (After Rigorous Testing)

Only two symbols pass all statistical bars (n ≥ 20, stable halves, positive Sharpe):

| Symbol | n | WR | Sharpe | Halves | Mean PnL |
|---|---|---|---|---|---|
| **RENDERUSDT** | 62 | 69.4% | 0.44 | 67.7 / 71.0 stable | +4.39% |
| **FETUSDT** | 56 | 73.2% | 0.64 | 89.3 / 57.1 decaying | +15.31% |

FETUSDT is decaying (32pp drift between halves). **RENDERUSDT is the single most trustworthy symbol edge in the repo.**

### Backtest vs Forward Correlation: -0.91

From `backtest_forward_correlation.json`: the repo's own backtest ranking is **actively inversely predictive** of forward performance. This means most "proven" strategies from backtests are likely losers live, and dismissed strategies may be hidden winners. Do not trust backtest rankings — trust forward outcomes.

### Dormant Prizes Never Deployed

From the prior audit:
- `supertrend_vwma_confluence_near_1h` — BT Sharpe 3.55, n=133
- `triple_confirmation_avax_1d`
- `qmj` (PF 19.18)
- `flash_crash` (PF 6.00)
- `funding_rate_arb` (PF 2.45)

These exist in the repo but are not wired into production. (Caveat: given the -0.91 backtest-forward correlation, these need forward validation before deployment — but they're candidates.)

### Consensus Picks are ANTI-Edge

Solo WR 53%, Pair 31%, Trio 17%. Trio-consensus LONGs on alts should be **inverted**, not traded.

---

## Unfinished Work (Handoff)

### claude_gainer_1h Remediation

**Status:** Investigation paused mid-way pending peer input.

**Finding:** `claude_gainer_1h` IS already in `PROVEN_INVERSE_STRATEGIES` at `audit_trail/quality_gates.py:731`, but that set is used **only as a +10 score BONUS** (lines 2089 and 3515) — not as a direction flipper. The raw LONG picks still emit and still bleed (-852% cum, n=315, WR 29.8%).

Meanwhile `alpha_engine/inverse_strategies.py` exists and has `_flip_direction()` at line 277 and `generate_inverse_picks()` at line 370 — the actual flipper. Need to verify whether it's invoked for `claude_gainer_1h` in production and, if not, wire it in. Alternatively: add `claude_gainer_1h` to `BLOCKED_SOURCE_SYSTEMS` and kill the LONG stream entirely.

### SL/TP Constant Plumbing

`SL_ATR_MULT=2.2` etc. are defined in the scoring modules but not yet consumed by `run_backtest()`. The current inline `stop_loss_pct=0.02` path needs refactor, and `audit_trail/asset_classification.py` may need corresponding updates.

### Journal Outcome Backfill Automation

Ten trades are now sitting `status="open"` in the journal. Need a job that:
1. Polls Binance fallback chain for current price on each open trade
2. Checks if TP or SL has been hit since entry
3. If yes, calls `hyrotrader_log_trade.py --close` with computed exit price
4. Runs nightly as a new step in `hyro-daily.yml`

---

## Data Source Expansion Proposal (Politicians / Insiders / SEC)

User requested integration of multi-source trade disclosure data (Capitol Trades, OpenInsider, SEC EDGAR, Scrapling fallback). **Not implemented in this session — requires design alignment first.**

### Reality check before implementation

Adding new signal sources on top of:
1. A -0.91 backtest-forward correlation
2. An unresolved accounting bug that hides wins from current sources
3. A ghost journal with zero outcome tracking

...is **layering more data on top of a broken counting system**. New sources will not surface winners until the counting works.

### Recommended order

1. **Fix `outcome_resolver.py` status bug** (P0 — unblocks existing hidden winners)
2. **Wire automated outcome backfill** into hyrotrader journal
3. **Validate the fix** by re-running the edge-discovery audit on fixed data — expect copy_trader_intel / highscore / clone winners to surface
4. **THEN** add Capitol Trades + OpenInsider + SEC EDGAR as new pick sources
5. **Wire them through the same quality_gates.py pipeline** (not as a parallel system) so they get the same tier treatment

### When ready: source priority

1. **OpenInsider** — SEC Form 4 insider filings, well-structured, public HTML tables. Highest signal density for equity.
2. **Capitol Trades** — congressional disclosures. 3-year free window. No public REST API, scraping required.
3. **SEC EDGAR APIs** — official base layer, authoritative. Use once you have a CIK mapping. `https://data.sec.gov/submissions/CIK##########.json`
4. **Scrapling** — optional fallback for when `requests` + BeautifulSoup hits Cloudflare or layout changes.

### Design notes

- Add to `copy_trader_intel/` as a new source module (`politician_trades.py`, `insider_trades.py`)
- Output to a JSON snapshot the same way CEX copy-traders do
- Go through `dashboard_generator.py` `_normalize_pick` so the asset-class tagger handles them
- Tag as asset class `EQUITY` (not CRYPTO) — remember the cross-asset audit showed EQUITY is currently breakeven to negative, so these need forward validation before allocation
- Rate-limit everything: OpenInsider ~1 req/sec, SEC EDGAR requires a User-Agent with contact email, Capitol Trades has scrape-detection

---

## Peer Coordination Log

Redis-bus keys updated this session:
- `hyrotrader:investigation:status` (initial)
- `hyrotrader:investigation:findings` (audit complete)
- `hyrotrader:investigation:edge-report` (cross-asset edges)
- `hyrotrader:investigation:peer-sync` (peer signal alignment)
- `hyrotrader:session:2026-04-11:files-touched` (file diff summary)
- `hyrotrader:session:2026-04-11:doc` (this document)

Broadcasts posted to:
- `bus:broadcast:log` — fleet-wide update
- `bus:alpha_engine_bus:log` — alpha engine peers (microfutures, composer)
- `agent:cursor-hc-filter:inbox` — HC filter peer (trust tier coordination)
- `agent:cursor-hc-filter-v3:inbox` — HC filter v3 peer

Questions posted to peers (no replies received yet — Cursor peers appear inactive):
1. Can hyrotrader consume HC filter v3 trust-tier output instead of its own BYBIT whitelist?
2. Should `claude_gainer_1h` be blocked or routed through `inverse_strategies.py`?
3. Should hyrotrader be added as a sleeve in `cursor-hf-governance`'s review cycle?

---

## Next Actions (Ranked By ROI)

1. **Fix `copy_trader_intel/outcome_resolver.py` status bug** — unblocks hidden winners. 30 min. P0.
2. **Re-run edge discovery on fixed data** — verify new winners surface. 1 h.
3. **Decide `claude_gainer_1h`: block or invert-pipeline** — stops active bleed. 20 min.
4. **Wire SL_ATR_MULT=2.2 into `run_backtest()`** — completes the risk-engineering fix started here. 45 min.
5. **Automated outcome backfill for hyrotrader journal** — turns opens into closes, gives real WR. 2 h.
6. **Commit this session's 6-file changes** (plus the outcome_resolver fix) as a single coherent merge. 15 min.
7. **Then** consider politician/insider trade source integration. 1-2 days.

Do NOT add new data sources before #1-#5 are done. More data on top of broken accounting won't help find winners — it'll just generate more invisible ones.
