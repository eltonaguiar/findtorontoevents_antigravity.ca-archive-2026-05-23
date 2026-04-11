# Proven Winners & Prop-Challenge Gate — Design Spec

**Date:** 2026-04-11
**Author:** Claude Opus 4.6 (1M context)
**Status:** Draft — Section 2 Gate B pending peer `xrnfnhhp` finding validation
**Prior art:** `2026-03-16-proven-research-strategies-beta-score-design.md`
**Parent goal:** Make every pick on `findtorontoevents.ca/audit` real-money trustworthy across all asset classes, and harden hyrotrader picks to pass a prop challenge.

---

## 1. Motivation — Why This Spec Exists

On 2026-04-11 I audited all 10 active TradingView paper portfolios and found:

- **zerounderscore** unrealized −$52,819, margin buffer −49.99%, Available funds −$11,207. Account is in broker lockout. A single unprotected NYMEX:NG1! position (74 contracts) is −$35,400. A COMEX:GC1! position (4 contracts) is −$17,240.
- **TRUSTOURSCORE** — the *named* high-conviction account — holds NYMEX:NG1! 2 contracts −$760 *with no TP/SL set*. The "trust our score" label is actively wrong as of today.
- **NYSE:T (AT&T) appears in 7 of 10 portfolios, every one without TP/SL.** This is not seven trader mistakes. It is one systematic pipeline bug.
- ~43 of ~45 active positions are LONG. No hedges.

The user's own words: *"making picks based on our trust score, and other stuff failed."* Correct. The infrastructure stamps PROVEN labels on strategies whose forward performance does not deserve them, and the pick generator emits unprotected positions for low-priced dividend stocks.

**Two problems, one root cause:** the absence of a reliable closed-pick → forward-WR → trust-tier pipeline that every surface (audit dashboard, hyrotrader feeder) consumes. Build that pipeline, and both surfaces become honest.

### 1.1 Scope

- **In scope:** CRYPTO, FUTURES, MICRO_FUTURES, STOCKS / EQUITY, FOREX, COMMODITY, BOND, ETF, SPORTS, BETTING, OPTIONS (user chose "basically everything"). SPORTS / BETTING / OPTIONS start in UNKNOWN tier and earn proof as forward picks accumulate.
- **In scope:** Hyrotrader $5K 2-step prop challenge enforcement with hard runtime gate.
- **Out of scope:** New strategy development, new signal sources, dashboard cosmetic redesign beyond "Proven Only" filter extensions.

### 1.2 Non-goals

- Rebuilding `dashboard_generator.py` (too big, too shared; we inject into existing hooks).
- Replacing `conviction_stack.py` or `stamp_pick_quality.py` (we extend / reconcile).
- Auto-trading live money. Every consumer of this pipeline remains advisory to a human or to the paper broker.

---

## 2. Architecture

One pipeline, two surfaces.

```
Closed-pick sources (11 primary JSON/DB stores, ~7,058 closed picks total)
          │
          ▼
  ┌────────────────────┐
  │ pick_outcome_ledger│   append-only canonical store (JSONL or SQLite)
  │   (new module)     │   row per closed pick, normalized schema
  └────────────────────┘
          │
          ▼
  ┌────────────────────┐
  │ strategy_stats_    │   nightly aggregator (GitHub Action)
  │   rollup (new)     │   per (asset_class, strategy, timeframe):
  │                    │   fwd_trades, fwd_WR, fwd_PF, fwd_max_DD,
  └────────────────────┘   bt_trades, bt_WR, bt_PF, decay_pp
          │
          ▼
  ┌────────────────────┐
  │ trust_tier_engine  │   Gate ladder (Section 4)
  │   (extends         │   → {PROVEN, WATCH, MONITOR, AVOID, UNKNOWN}
  │  stamp_pick_quality│   + Earning-Proof badge for UNKNOWN with < 10 fwd
  └────────────────────┘
          │
          ├── consumes ──► /audit dashboard (template.html + generator hooks)
          │                  · Proven Only filter → all asset classes
          │                  · Earning-Proof badge for SPORTS / BETTING / OPTIONS
          │
          └── consumes ──► hyrotrader pipeline
                             · prop_challenge_gate() rejects picks that
                               would breach daily loss / trailing DD /
                               consistency rule / max risk per trade
                             · reads live hyrotrader_journal.json state
                             · emits Redis alert on breach
```

### 2.1 Ledger schema (`audit_trail/pick_outcome_ledger.py`)

Based on research across 11 primary sources (7,058 rows):

**Core (15, required):** `id, source_system, symbol, asset_class, entry_price, exit_price, direction, entry_time, closed_at, status, pnl_pct, confidence, exit_reason, strategy, signal_type`

**Extended (11, optional):** `take_profit, stop_loss, position_size, ml_score, hold_days, reason, created_at, current_price, funding_rate, cost_pct, risk_reward`

**Normalization rules:**
- `direction`: BUY/LONG → LONG, SELL/SHORT → SHORT
- `pnl_pct`: realized only (forward picks); synthetic backtest PnL stored in a separate backtest table
- `confidence`: scaled to [0, 1], default 0.5 if missing
- `asset_class`: inferred from symbol prefix if missing (`BINANCE:*` → crypto, `CME_*:*` → futures, `NYSE:*`/`NASDAQ:*`/`AMEX:*` → equity, `OANDA:*`/`FX:*` → forex, `NYMEX:*`/`COMEX:*` → commodity)
- `closed_at` priority chain: `closed_at > exit_time > resolved_at > computed`

**Storage:** append-only JSONL at `audit_trail/data/pick_outcome_ledger.jsonl` (rotates by year). No updates, no deletes — if a pick outcome changes, append a new row with `id` suffixed `-v2`. This keeps the ledger auditable and merge-conflict-free across parallel workers.

### 2.2 Strategy stats rollup (`audit_trail/strategy_stats_rollup.py`)

Nightly GitHub Action reads the ledger and writes `audit_trail/data/strategy_stats_rollup.json`:

```json
{
  "generated_at": "2026-04-11T07:00:00Z",
  "rows": [
    {
      "asset_class": "CRYPTO",
      "strategy": "fear_greed_contrarian",
      "timeframe": "4h",
      "fwd_trades": 142,
      "fwd_wins": 86,
      "fwd_losses": 56,
      "fwd_wr": 0.606,
      "fwd_pf": 1.82,
      "fwd_max_dd": 0.087,
      "fwd_first_pick": "2026-01-02",
      "fwd_last_pick": "2026-04-10",
      "bt_trades": 2400,
      "bt_wr": 0.547,
      "bt_pf": 1.61,
      "bt_max_dd": 0.14,
      "bt_years": 4.2,
      "decay_pp": 0.059,
      "tier": "PROVEN"
    }
  ]
}
```

`tier` is computed in `stamp_pick_quality.py` and written here for downstream consumption (dashboard and hyrotrader both read this file instead of recomputing).

### 2.3 Files touched

| Path | Action | Why |
|------|--------|-----|
| `audit_trail/pick_outcome_ledger.py` | NEW | Append-only ledger + query API |
| `audit_trail/strategy_stats_rollup.py` | NEW | Nightly aggregator |
| `audit_trail/stamp_pick_quality.py` | MODIFY §164-171 | New tier logic per Section 4 |
| `audit_trail/dashboard_generator.py` | MODIFY §4836-4851 + §3097-3373 | Consume rollup; add SPORTS / BETTING / OPTIONS to source list with UNKNOWN default |
| `audit_dashboard/template.html` | MODIFY §780 + §914 | Proven-Only filter buttons for all asset classes; Earning-Proof badge |
| `alpha_engine/prop_challenge_gate.py` | NEW | Hyrotrader runtime gate |
| `alpha_engine/hyrotrader_journal_writer.py` | NEW | Fills → journal append |
| `tools/hyro_filter_from_dashboard.py` | MODIFY §521 | Call `prop_challenge_gate()` before `json.dump` |
| `alpha_engine/non_crypto_policy.py` | ✅ FIXED 2026-04-11 | NYSE:T unprotected-picks bug (see §6) |
| `tests/test_non_crypto_tp_sl_clamp.py` | ✅ NEW 2026-04-11 | 7 regression tests, all passing |
| `.github/workflows/strategy-stats-rollup.yml` | NEW | Nightly cron |
| `.github/workflows/prop-challenge-audit.yml` | NEW | Every 5 min during market hours |

---

## 3. Data ingestion — closed-pick sources

Research identified 11 primary sources with row counts and complexity:

| Source | Rows | Asset class mix | Complexity |
|--------|------|-----------------|------------|
| `alpha_engine/data/closed_picks.json` | 3,091 | crypto 422, unknown 2,656 | HARD |
| `claude_gainer_ml/tracker/short_term_closed.json` | 2,000 | unknown 2,000 | EASY |
| `KIMI_RISEOFTHECLAW/data/closed_picks.json` | 939 | crypto 284, forex 655 | EASY |
| `rapid_fire_data/now_picks.json` | 500 | unknown 500 | EASY |
| `alpha_engine/data/closed_picks_fast.json` | 313 | crypto 220, meme 47, forex 22, stock 18 | HARD |
| `multi_asset/data/multi_asset_closed.json` | 105 | EQUITY 33, FUTURES 28, FOREX 31, ETF 12 | MEDIUM |
| `ml_battleground/*/closed_picks.json` | 65 | crypto 65 | MEDIUM |
| `copy_trader_intel/data/closed_trades.json` | 57 | crypto 51 | MEDIUM |

**Critical gap:** ~5,150 rows have `asset_class = unknown`. Ingestion MUST infer asset_class from symbol prefix (Section 2.1 rule) before writing to the ledger, otherwise the rollup cannot attribute stats to asset classes.

**Phased ingestion order (lowest complexity → highest):**
1. Easy sources (~3,439 rows, 2 days)
2. Medium sources (~227 rows, 7 days)
3. Hard alpha_engine sources (~3,404 rows, 5 days, nested ML metadata + dedup)

Total ingestion effort ~2 weeks. During this phase the ledger runs *alongside* existing sources; dashboard generator reads both. Cutover happens when rollup WR values match existing `forward_wr` fields on equivalent strategies (±2pp).

---

## 4. Trust-tier logic

> ⚠️ **OPEN QUESTION (blocking):** Peer `xrnfnhhp` is reporting
> **`r(BT, Fwd) = -0.91`** — i.e. backtest ranking is *inversely* predictive of
> forward performance in this repo. If that finding is robust (n large, stable
> across time splits, not a fluke of a single bad strategy family), then **Gate
> B as originally designed is wrong**: the backtest half of the two-gate would
> be a negative signal, not a confirming one. Until I have the peer's methodology
> and confidence interval, Section 4.2 (Gate B — Baseline) is marked PROVISIONAL.
> Section 4.3 (A-exception forward-only) is unaffected and can ship without the
> backtest gate if needed.

### 4.1 Tier ladder

```
UNKNOWN     fwd_trades < 5 AND no passing backtest
            → dashboard: grey, tooltip "Earning proof"

MONITOR     fwd_trades >= 3 OR fwd_wr >= 35%
            → dashboard: blue, advisory only

WATCH       fwd_trades >= 5 AND fwd_wr >= 45%
            → dashboard: orange

PROVEN      (Gate B — see §4.2) OR (Gate A-exception — see §4.3)
            → dashboard: green, eligible for Proven-Only filter
            → hyrotrader: eligible for prop_challenge_gate input

AVOID       fwd_trades >= 5 AND fwd_wr < 35%
            → dashboard: red strike-through, hidden from default view
```

### 4.2 Gate B — Two-gate baseline (PROVISIONAL pending peer finding)

Strategy earns PROVEN if ALL:

**Backtest half:**
- `bt_trades >= 200`
- `bt_wr >= 0.55`
- `bt_pf >= 1.5`
- `bt_max_dd <= 0.15`
- `bt_years >= 4`

**Forward half:**
- `fwd_trades >= 5`
- `fwd_wr >= 0.45` (looser because backtest is corroborating)
- `decay_pp >= -0.15` (reuses existing Gate A at `audit_trail/dashboard_generator.py:7586-7625` — `fwd_WR < bt_WR - 15pp` ⇒ fail)

If `r(BT, Fwd) = -0.91` holds, this section is replaced by 4.2-alt below.

### 4.2-alt — Forward-only baseline (if peer finding is valid)

Strategy earns PROVEN if ALL:
- `fwd_trades >= 15`
- `fwd_wr >= 0.52`
- `fwd_pf >= 1.3`
- `fwd_max_dd <= 0.15`
- `fwd_window_days >= 30` (to avoid regime-flash winners)

Backtest is stored in the rollup for reference but plays no role in the tier decision.

### 4.3 Gate A-exception — Forward-only exceptional

A strategy with no passing backtest can *still* earn PROVEN if its forward record alone is prop-firm grade:

- `fwd_trades >= 25`
- `fwd_wr >= 0.65`
- `fwd_pf >= 1.8`
- `fwd_max_dd <= 0.10`

Thresholds tuned so that getting here is rare and the evidence is strong enough that no corroborating backtest is needed.

### 4.4 Reconciliation with existing code

- **`audit_trail/stamp_pick_quality.py:164-171`** — current 5-tier thresholds stay as fallback path for sources that do not yet feed the rollup.
- **`alpha_engine/conviction_stack.py`** — S/A/B conviction is *orthogonal* (regime + symbol + confidence). Keep both; conviction gates pick selection, trust tier gates strategy eligibility.
- **`alpha_engine/tier1_criteria_validator_v2.py`** — reuse for Gate B backtest half; thresholds already parameterized.

---

## 5. Hyrotrader prop-challenge gate

### 5.1 Challenge rules ($5K 2-step)

| Rule | P1 | P2 | Source |
|------|----|----|--------|
| Profit target | +$500 (10%) | +$250 (5%) | `hyrotrader_picks.json` |
| Daily loss limit | $250 (5%) | $250 (5%) | `HYROTRADER_CHALLENGE_STRATEGY.md` |
| Max overall loss | $500 (10%) | $500 (10%) | ibid |
| Max risk per trade | $150 (3%) / conservative $37.50 (0.75%) | same | ibid |
| Min trading days | 10 | 10 | ibid |
| Consistency rule | no single day > $200 | no single day > $100 | ibid |
| Drawdown type | trailing tick-by-tick | trailing tick-by-tick | ibid |
| Stop loss | mandatory, ≤5 min from entry | mandatory | ibid |

### 5.2 `prop_challenge_gate(picks, account_state) -> GateResult`

Inputs:
- `picks: list[dict]` — candidate picks from `tools/hyro_filter_from_dashboard.py` (pre-write)
- `account_state: dict` — read from `hyrotrader_journal.json`:
  - `baseline_equity`, `current_equity`, `peak_equity`
  - `today_realized_pnl`, `today_unrealized_pnl`
  - `overall_drawdown_from_peak`
  - `trading_days_completed`
  - `open_positions: list[dict]`
  - `current_phase: "P1" | "P2"`

Per-pick checks (any fail ⇒ pick rejected with reason):

1. `pick_risk_usdt <= 150` (or 37.50 if conservative mode) — computed from `entry`, `stop_loss`, `position_size`
2. `pick_risk_usdt + today_realized_loss + today_unrealized_loss <= 250` (daily DD headroom)
3. `today_realized_pnl + expected_pick_pnl <= consistency_cap[phase]` (200 for P1, 100 for P2)
4. `current_equity - pick_risk_usdt >= baseline_equity - 500` (overall DD headroom)
5. `pick.stop_loss is not None and pick.stop_loss > 0` (mandatory SL)
6. `pick.strategy in proven_strategies` (trust tier ≥ PROVEN from §4)
7. Correlation filter: reject if same symbol or >0.8-correlated symbol is already open (reuses `audit_trail/portfolio_risk_governance.py:21-53`)

Output:
```python
GateResult(
    accepted=[...],      # picks that passed
    rejected=[            # picks that failed, with human-readable reason
        {"pick_id": "...", "reason": "daily_dd_would_exceed_250", "calc": {...}},
        ...
    ],
    breach_alerts=[...],  # list of Redis messages to emit
)
```

### 5.3 Injection point

`tools/hyro_filter_from_dashboard.py:521` — before `json.dump(out, f, indent=2, ensure_ascii=False)`:

```python
if args.save:
    from alpha_engine.prop_challenge_gate import prop_challenge_gate
    from alpha_engine.hyrotrader_journal_reader import read_account_state
    state = read_account_state(args.journal_path)
    result = prop_challenge_gate(out["picks"], state)
    out["picks"] = result.accepted
    out["gate_audit"] = {
        "rejected": result.rejected,
        "accepted_count": len(result.accepted),
        "rejected_count": len(result.rejected),
    }
    for alert in result.breach_alerts:
        redis_client.lpush(alert.key, alert.payload)
    # existing write
    out_path = Path(args.output)
    ...
```

### 5.4 Journal writer (`alpha_engine/hyrotrader_journal_writer.py`)

Reads live paper-broker fills (via TradingView MCP `data_get_trades` when accessible, else tail of fills file), appends to `hyrotrader_journal.json`:

```json
{
  "baseline_equity_usdt": 5000,
  "current_phase": "P1",
  "trades": [
    {
      "id": "hyro-trade-00001",
      "pick_id": "hyro-2026-04-11-btc-0001",
      "symbol": "BTCUSDT",
      "direction": "LONG",
      "entry_price": 65000.50,
      "entry_time": "2026-04-11T14:30:00Z",
      "stop_loss": 64000.00,
      "take_profit": 67000.00,
      "status": "open",
      "exit_price": null,
      "closed_at": null,
      "exit_reason": null,
      "pnl_usdt": null
    }
  ]
}
```

On close, the writer appends a new record with `status: "closed"` plus exit fields; open record is not mutated (append-only, same as ledger).

### 5.5 Redis keys for breach alerts

Following repo conventions (`redis_bus_tick.py`):

```
hyrotrader:breach:daily_loss        lpush JSON {pick_id, symbol, time, reason}
hyrotrader:breach:overall_loss      lpush
hyrotrader:breach:max_risk_per_trade  lpush
hyrotrader:breach:consistency       lpush
hyrotrader:breach:stop_loss_missing lpush
risk:hyrotrader:daily_used_pct      set   float, updated every gate call
risk:hyrotrader:overall_used_pct    set   float
risk:hyrotrader:active_picks_count  set   int
prop:gate:audit_trail               lpush full gate audit row
```

Dashboard reads `lrange hyrotrader:breach:* 0 50` for the violation feed.

---

## 6. Pre-existing bug fixes (already applied 2026-04-11)

### 6.1 NYSE:T unprotected-picks bug — `alpha_engine/non_crypto_policy.py`

**Symptom:** NYSE:T Long picks shipped to 7 paper accounts with no TP/SL. Same bug affected NYSE:F, NYSE:BAC, NASDAQ:INTC — any $20–30 dividend-paying stock whose upstream ATR calculation rounded to 0.

**Root cause:** Line 201 guard clause bailed early when `tp <= 0 or sl <= 0`, skipping the asset-class cap application entirely. Upstream generators occasionally wrote zero TP/SL on low-priced stocks (ATR fetch failure path), and the clamp function treated zero as "trust upstream" instead of "missing — apply defaults".

**Fix:** Guard now only bails on `entry <= 0`. When `tp <= 0` or `sl <= 0`, apply the asset-class cap as the default value instead of bailing. Pre-set values still clamp when they exceed caps (existing behaviour preserved).

**Tests:** `tests/test_non_crypto_tp_sl_clamp.py` — 7 cases, all passing:
- equity LONG zero → safe 8% / 5% caps applied
- equity SHORT zero → safe caps applied
- valid within caps → untouched
- over cap → clamped
- zero entry → bails early
- forex LONG zero → 0.5% / 0.4% tight caps
- futures LONG zero → 3% / 2% caps

---

## 7. Workflows

### 7.1 `.github/workflows/strategy-stats-rollup.yml`

- Trigger: nightly cron `0 7 * * *` (03:00 ET)
- Steps: read ledger → aggregate per (asset_class, strategy, timeframe) → compute gates → write `strategy_stats_rollup.json` → git-commit the rollup artifact

### 7.2 `.github/workflows/prop-challenge-audit.yml`

- Trigger: every 5 min, Mon–Fri 06:00–22:00 ET (crypto sessions)
- Steps: read `hyrotrader_journal.json` + `hyrotrader_picks.json` → recompute challenge headroom → if any Redis breach key has entries in last 15 min, open a GitHub issue with the breach details

---

## 8. Open questions

1. **Peer finding validation (BLOCKING Section 4.2):** Is `r(BT, Fwd) = -0.91` stable across time splits? What subset does it apply to? Without this, I cannot commit to Gate B vs Gate B-alt.
2. **zerounderscore resolution:** Account is in broker lockout with $52,819 unrealized. Does the user want to reset the paper account, or manually close the catastrophic positions first for history preservation?
3. **SPORTS / BETTING / OPTIONS closed-pick sources:** None exist today. Do we scaffold the ledger schema and wait, or scaffold a stub ingestion from a simple manual JSON the user can edit?
4. **Conservative vs full risk:** Hyrotrader rules allow up to 3% per trade but docs recommend 0.75% conservative. Which does the gate enforce by default?

---

## 9. Success criteria

1. `pick_outcome_ledger.jsonl` contains ≥ 6,000 normalized rows, every row has `asset_class` set (no "unknown").
2. `strategy_stats_rollup.json` generates nightly via GitHub Action, produces per-asset-class tier counts matching closed-pick reality.
3. `/audit` dashboard's "Proven Only" filter returns ≥ 1 pick for each of: CRYPTO, EQUITY, FUTURES, FOREX, COMMODITY, BOND, ETF. Coverage for SPORTS/BETTING/OPTIONS may be 0 at launch and grow over time with "Earning proof" badges.
4. A hyrotrader pick that would breach daily DD, trailing DD, max per-trade risk, or consistency rule is blocked by `prop_challenge_gate()` and logged to `prop:gate:audit_trail`. Verified with a fixture test in `tests/test_prop_challenge_gate.py`.
5. No paper position across any account is unprotected (no `take_profit=0` or `stop_loss=0`) 24 h after the NYSE:T fix is deployed. Verified by `tools/tv_paper_tpsl_audit.py`.
6. `peer xrnfnhhp` finding on `r(BT, Fwd)` is incorporated into Section 4.2 before the spec is considered complete.

---

## 10. Sequencing (execution order — for the follow-up implementation plan)

1. ✅ NYSE:T fix + tests (done today)
2. Peer sync on `r(BT, Fwd)` — unblock Section 4.2
3. `pick_outcome_ledger` schema + writer
4. Ingest easy sources (3,439 rows)
5. `strategy_stats_rollup` aggregator + nightly workflow
6. Extend `stamp_pick_quality.py` with Gate B / B-alt / A-exception
7. Dashboard hooks — Proven-Only filter on all asset classes
8. `prop_challenge_gate` + fixture tests
9. `hyrotrader_journal_writer` + reconciler
10. Inject gate at `tools/hyro_filter_from_dashboard.py:521`
11. Ingest medium + hard sources
12. SPORTS / BETTING / OPTIONS stub ingestion with UNKNOWN badges

This is the plan outline; full task decomposition belongs in the `writing-plans` follow-up.

---

## 11. Risks

- **Backtest inversion risk.** If peer finding is right, naive backtest-driven strategies currently marked PROVEN will be demoted. Dashboard will briefly look emptier than before. Acceptable — honest empty > dishonest full.
- **Ingestion data quality risk.** `asset_class = unknown` for ~5,150 rows. Symbol-prefix inference may mis-class edge cases (e.g., `BINANCE:BNBUSDT` → crypto ✓, but `COINBASE:BTC-USD` vs `BINANCE:BTCUSDT` must both normalize to same strategy key). Mitigation: normalization layer in ledger writer with a test suite covering 20 known edge cases.
- **Journal writer drift.** If fills are missed, `prop_challenge_gate` uses stale state and may approve breaching picks. Mitigation: reconciliation cron every 5 min that compares journal to broker state and flags divergence.
- **Peer coordination conflict.** Peer `xrnfnhhp` is actively doing statistical edge work that overlaps Section 4. Coordinate via `send_message` before writing any code in that area.
