# Look-Ahead Bias & Transaction Cost Audit

## 1. Pipelines Inspected

| File | Purpose |
|---|---|
| `alpha_engine/scanner.py:1491` | Live open-pick checker (`check_open_picks`) — exits picks using `df["Close"].iloc[-1]` |
| `alpha_engine/scanner.py:3450` | Live pick opener — applies cost-adjusted TP, calls `apply_costs` |
| `alpha_engine/crypto_strategies.py:132` | `_atr_tp_sl` — sets `entry_price = close.iloc[-1]` for every strategy signal |
| `alpha_engine/transaction_costs.py` | Cost model registry (crypto_spot, crypto_altcoin, meme, forex, stocks_etf) |
| `alpha_engine/walk_forward_backtester.py:453` | Walk-forward engine — signals at `closes[i]`, enters at `closes[i]` (same bar) |
| `alpha_engine/genome_evolution_v2.py:304` | Genome evolution backtest — includes `SLIPPAGE_PCT = 0.05` but not full fee model |
| `alpha_engine/genome_evolution.py` | Original genome evolution v1 — **zero transaction cost code found** |
| `alpha_engine/keltner_evolved.py:88` | Keltner Evolved — carries hardcoded `backtest_wr=98.6` as metadata string |
| `alpha_engine/forward_validator.py:226` | Forward validator — optionally uses `execution_cost.compute_net_edge` but wrapped in `try/except ImportError` (silently skips if module absent) |
| `alpha_engine/hf_backtest_pipeline.py:984` | HF pipeline — applies per-fill slippage buffers (TP_SLIPPAGE=0.05%, SL_SLIPPAGE=0.10%) but does **not** add exchange commission |
| `audit_dashboard/ml_pick_scorer.py:50` | `simulate_hindsight_win_prob` uses `np.random.randn()` — stochastic mock, not real history |

## 2. Look-Ahead Findings

### LA-1 — CRITICAL: Signal generated on bar[t] close; entry IS the close of bar[t]
**File:line:** `alpha_engine/crypto_strategies.py:132–147` and 21 call sites (lines 219, 294, 375, 448, 514, 594, 656, 790, 915, 992, 1112, 1224, 1329, 1511, 1606, 1713, 2039, 2152, 2245, 2297, 2410)

**Problem:** `_atr_tp_sl` returns `price = float(close.iloc[-1])` as the entry price. Signal conditions are also evaluated on `close.iloc[-1]`. Live, the signal only confirms at bar close — the trader cannot buy the closed bar at its close.

**Fix:** Entry should be `open[t+1]`. Minimum viable patch:
```python
signal_bar_close = float(close.iloc[-1])
ENTRY_OFFSET = 0.0005
entry_price = signal_bar_close * (1 + ENTRY_OFFSET)  # for BUY
```

### LA-2 — CRITICAL: Walk-forward backtester enters at signal bar's close
**File:line:** `alpha_engine/walk_forward_backtester.py:464–541`

Every signal function appends `{"price": closes[i]}`. Entry uses same bar.

**Fix:** `signals.append({"index": i + 1, "price": opens[i+1]})`.

### LA-3 — HIGH: Intrabar TP/SL inconsistency
`scanner.py:1506–1551` uses bar close for TP/SL trigger, ignoring wicks. `genome_evolution_v2.py:421` correctly uses `high` for wick detection. Live undercount vs backtest is a divergence source.

**Fix:** Use `high_price >= tp` and `low_price <= sl` for exit detection.

### LA-4 — HIGH: Hardcoded `backtest_wr=98.6` in keltner_evolved.py
**File:line:** `alpha_engine/keltner_evolved.py:18, 88, 226, 297–329`

In-sample figure carried as metadata, displayed as `bt_win_rate`. CONCERNS.md admits "G51883 collapsed 96% out-of-sample." Replace with OOS lookup from `walkforward_results.json`.

### LA-5 — MEDIUM: Stochastic mock in ml_pick_scorer
**File:line:** `audit_dashboard/ml_pick_scorer.py:43–57`

`simulate_hindsight_win_prob` returns `np.random.randn()`-based score, inflating `enhanced_score`. Replace with empirical Bayes lookup or `global_base_wr` constant.

## 3. Transaction Cost Findings

### TC-1 — CRITICAL: walk_forward_backtester applies zero costs
**File:line:** `alpha_engine/walk_forward_backtester.py:666–768` — no fee/slippage deduction.

For 47.4% WR system with +0.18% expectancy, subtracting 0.30% round-trip flips EV to **−0.12%/trade**.

**Fix:**
```python
ROUND_TRIP_COST_PCT = 0.30  # crypto altcoin conservative
pnl_pct -= ROUND_TRIP_COST_PCT
```

### TC-2 — HIGH: genome_evolution.py v1 has zero cost code
The engine that produced 98.6% WR for G51883 had no costs. v2 improved to `SLIPPAGE_PCT=0.05` but still omits maker/taker fees.

**Fix:**
```python
MAKER_FEE_PCT = 0.10
TAKER_FEE_PCT = 0.10
SLIPPAGE_PCT  = 0.05
ROUND_TRIP_COST_PCT = MAKER_FEE_PCT + TAKER_FEE_PCT + 2*SLIPPAGE_PCT  # 0.30%
```

### TC-3 — HIGH: forward_validator silent ImportError skip
**File:line:** `alpha_engine/forward_validator.py:225–228`

```python
try:
    from execution_cost import compute_net_edge
except ImportError:
    compute_net_edge = None  # silent degradation
```

`execution_cost.py` not found in repo — gate has likely never enforced costs.

**Fix:** Wire directly to `transaction_costs.net_expectancy` instead.

### TC-4 — MEDIUM: scanner.py applies costs at close but not at signal screening
`scanner.py:1563` correctly applies costs on close. `scanner.py:3492` adjusts TP for costs. But the net-edge filter at signal time depends on the absent execution_cost module.

**Recommended cost defaults:**
- Crypto majors: 0.35% round-trip (current model: 0.25% — too low)
- Crypto altcoins: 0.70% round-trip (current model matches)
- Equities: $0.005/share total

## 4. Walk-Forward Status

| Component | Status |
|---|---|
| `walk_forward_backtester.py` | Rolling windows. **No costs.** |
| `genome_evolution_v2.py` | 5-fold sequential. **Slippage only, no fee.** |
| `genome_evolution.py` v1 | No WF, no costs. Produced 98.6% WR figure. |
| `forward_validator.py` | Live forward test. Costs applied on close (line 1563). |

Default windows: train=60d, test=30d, step=15d for 4h crypto bars. 30-day OOS is borderline for low-frequency strategies.

## 5. Top 3 Patches

### Patch 1 — Fix same-bar entry in `_atr_tp_sl`
File: `alpha_engine/crypto_strategies.py:144`
Add ENTRY_OFFSET=0.0005 for next-bar-open proxy.
Test: `pytest tests/test_conviction_stack.py`; expect 2-5pp WR drop in walk-forward.

### Patch 2 — Add round-trip costs to walk_forward_backtester
File: `alpha_engine/walk_forward_backtester.py:666`
Add `ROUND_TRIP_COST_PCT=0.30` parameter to `_evaluate_signals`. Deduct from each trade pnl_pct.
Test: `aggregate_oos["avg_pnl_pct"]` should drop by ~0.30%.

### Patch 3 — Replace execution_cost optional import
File: `alpha_engine/forward_validator.py:225`
Direct shim using `transaction_costs.get_round_trip_cost`.
Test: gate now actually fires; signals with edge < 5bps get blocked.

## 6. Open Questions

1. **Daily-vs-intraday data:** Many strategies declare `timeframe=1d` but scanner runs every 30min — incomplete intraday bars feeding daily signals?
2. **keltner_evolved_v1 live status:** Is it still emitting picks despite 96% OOS collapse?
3. **execution_cost.py existence:** Confirm it has never existed in production.
4. **ml_pick_scorer.py production use:** Is the stochastic `simulate_hindsight_win_prob` live or prototype?
5. **Crypto futures vs spot cost model:** Binance futures is 0.04-0.05% taker, not 0.10%.
6. **Walk-forward window adequacy:** 30d OOS at 4h ≈ 180 candles → 4-5 trades for weekly strategies, insufficient.
7. **EOD-data driving intraday decisions:** Audit `data[symbol]` freshness in `check_open_picks`.
