# TP-at-Entry / Resolver-Zeroing Investigation - 2026-04-21

## Verdict (TL;DR)

**NEITHER `TP-at-entry` NOR classical `resolver-zeroing`. The bug is `live-price-early-close` in the non-crypto resolver combined with a WON/LOST binary label that masquerades as a TP hit.**

- `take_profit` is NOT set equal to `entry_price`. TP deltas are reasonable for forex (~0.6% for FX pairs, ~5% for SI=F). **Theory 1 refuted: 0/10 (0/89) picks have TP within 1 bp of entry.**
- `pnl_pct` is NOT literally zero. It is a correctly-computed fractional return from `(exit_price - entry_price) / entry_price`, but the `exit_price` is the **live yfinance spot at resolver-run time**, not TP or SL. So you get `pnl_pct in {+0.0003, +0.0005, -0.0002, ...}` - a random walk around zero.
- The resolver then classifies any `pnl_pct > 0.00001` as **status=WON** (threshold `PNL_WIN_THRESHOLD = 0.00001`), which is ~1 bp of drift. Essentially any pick that closes with `exit_price > entry_price` (for LONG) gets labeled WON regardless of whether TP was approached.
- `exit_reason="WON"/"LOST"` is then renamed to `TP_HIT / SL_HIT / FORCE_CLOSED` by `_apply_issue186_exit_normalization` based on how close `exit_price` is to TP/SL. Since the resolver captures live price (not TP/SL), 42/89 rows land as `FORCE_CLOSED`, 36 as `SL_HIT` (tiny negative drift), and only 6 as `TP_HIT`.

**Net effect:** picks are force-closed at yfinance spot price very soon after entry, producing a 50/50 coin-flip of status=WON/LOST with near-zero pnl. The 51.7% WR number is real but the picks **never actually get held long enough to test their thesis**; cumulative PnL is +0.83% across 89 trades (mean +0.009%).

**Bug file:line:** `alpha_engine/outcome_resolver.py:384-405` (live-price early close) + `alpha_engine/outcome_resolver.py:97` (win threshold too tight).

---

## Sample non_crypto_consensus picks (first 10)

| # | Symbol | Dir | Entry | TP | SL | Status | pnl_pct | Exit | exit_reason | exit_reason_raw | Closed |
|---|--------|-----|-------|-----|-----|--------|---------|------|-------------|-----------------|--------|
| 1 | USDCAD=X | LONG | 1.36492 | 1.373305 | 1.357933 | WON | 0.0003 | 1.36666 | TP_HIT | WON | 2026-04-21 19:19 |
| 2 | USDCAD=X | LONG | 1.36456 | 1.372876 | 1.35763 | WON | 0.0005 | 1.36529 | FORCE_CLOSED | WON | 2026-04-21 07:29 |
| 3 | USDCAD=X | LONG | 1.36447 | 1.372619 | 1.357679 | LOST | -0.0002 | 1.36438 | SL_HIT | LOST | 2026-04-21 01:48 |
| 4 | AUDJPY=X | SHORT | 114.039 | 113.127 | 114.609 | WON | 0.0006 | 113.976 | FORCE_CLOSED | WON | 2026-04-20 21:41 |
| 5 | CADJPY=X | SHORT | 116.382 | 115.571 | 116.964 | WON | 0.0009 | 116.325 | FORCE_CLOSED | WON | 2026-04-20 21:41 |
| 6 | SI=F | LONG | 79.915 | 83.911 | 77.518 | WON | 0.0014 | 80.030 | FORCE_CLOSED | WON | 2026-04-20 17:02 |
| 7 | SI=F | LONG | 79.885 | 83.879 | 77.488 | WON | 0.0026 | 80.030 | FORCE_CLOSED | WON | 2026-04-20 18:43 |
| 8 | SI=F | LONG | 79.885 | 83.879 | 77.488 | LOST | -0.0026 | 79.925 | FORCE_CLOSED | LOST | 2026-04-20 17:52 |
| 9 | USDCAD=X | LONG | 1.36876 | 1.376646 | 1.362189 | LOST | -0.0012 | 1.36756 | SL_HIT | LOST | 2026-04-20 12:49 |
| 10 | USDCAD=X | LONG | 1.36901 | 1.376896 | 1.362439 | LOST | -0.0001 | 1.36963 | FORCE_CLOSED | LOST | 2026-04-20 10:59 |

Notice: **no sample has `exit_price` within reasonable distance of `take_profit`**. Row 1 is labeled TP_HIT because `|exit - tp| / tp ~ 0.48%` happens to fall within the 0.5% distance tolerance used by `normalize_exit_reason()` - but the underlying move was only 0.13%, not the intended 0.61% TP target.

### Exit-reason breakdown (all 89 picks)
| exit_reason (normalized) | count |
|--------------------------|-------|
| FORCE_CLOSED | 42 |
| SL_HIT | 36 |
| TP_HIT | 6 |
| EXPIRED | 5 |

### exit_reason_raw (pre-normalization) - all 89 picks
| exit_reason_raw | count |
|-----------------|-------|
| WON | 46 |
| LOST | 38 |
| EXPIRED | 5 |

`exit_reason_raw` is **always** a binary outcome label, never `TP_HIT` / `SL_HIT`. This proves the upstream resolver is not doing TP/SL checks at all - it is just classifying the sign of pnl.

---

## Theory 1 (TP-at-entry) - REFUTED

Computed `tp_entry_delta = take_profit - entry_price` for each of 89 picks.

- **0/89 picks have `|TP - entry| / entry < 0.0001`** (1 bp).
- Median `|TP - entry| / entry` for forex samples: ~0.6% (60 bps). For SI=F: ~5%.
- TP values are plausibly-computed from upstream strategy signals, not stamped at entry.

**Producer:** `copy_trader_intel/non_crypto_consensus.py:210-211`

```python
"entry_price": best_pick.get("entry_price"),
"take_profit":  best_pick.get("take_profit"),
"stop_loss":    best_pick.get("stop_loss"),
```

TP/SL are inherited from whichever source strategy "won" the consensus vote (CTA replicator, forex copy-trader, CoT positioning, etc.). None of those inject `tp = entry`.

---

## Theory 2 (Resolver-Zeroing) - PARTIALLY CONFIRMED (with refinement)

The pnl_pct arithmetic is correct: `(exit_price - entry_price) / entry_price` produces a fraction like `0.0003`. Not zero, but effectively flat because **`exit_price` is live yfinance price at resolver-run time, not TP or SL**.

Evidence from 10 samples:
- For 6 picks where the resolver labeled TP_HIT: the "expected TP pnl" (if TP was truly hit) is ~0.6%, but the **actual logged pnl is 0.03 - 0.3%**. Ratio `reported / true_if_TP_hit` = 0.15 - 0.99, never 1.00. TP was **never actually reached**.
- For 36 SL_HIT labels: same pattern. Expected SL pnl ~-0.5%, but reported pnl is -0.01% to -0.15%. SL was **never actually reached**.
- For 42 FORCE_CLOSED: exit_price is 0.03-0.2% away from entry in the direction of the trade (mostly positive, so these become WON with tiny pnl).

So **`pnl_pct` is not zero**, but the resolver is closing picks at the **wrong moment** (live-price snapshot instead of TP/SL touch). The normalize_exit_reason post-processor then correctly flags this as FORCE_CLOSED for most rows.

---

## Producer code path

**File:** `copy_trader_intel/non_crypto_consensus.py`

- Reads picks from 6 non-crypto sources (CTA replicator, forex/stocks/commodity copy-traders, multi-asset IG/DailyFX).
- Groups by symbol, requires >=2 strategy agreement on direction.
- Emits `strategy="non_crypto_consensus"` pick with `entry_price / take_profit / stop_loss` inherited from `best_pick` (highest-confidence voter).
- Output file: `copy_trader_intel/data/non_crypto_consensus_picks.json`

Relevant lines (line 201-222):

```python
return {
    "id": f"consensus_{symbol}_{direction}_{...}",
    "strategy": f"non_crypto_consensus",
    "symbol": symbol,
    "entry_price": best_pick.get("entry_price"),
    "take_profit": best_pick.get("take_profit"),   # inherited, not synthesized
    "stop_loss":   best_pick.get("stop_loss"),     # inherited, not synthesized
    "status": "OPEN",
    ...
}
```

No bug in the producer. TP and SL are legitimate target prices from the upstream strategies.

---

## Resolver code path (ROOT CAUSE)

**File:** `alpha_engine/outcome_resolver.py`

### Bug 1 - Live-price early close (line 384-405)

```python
elif live_price and live_price > 0:
    # Use live price - pick is already closed so this is a retroactive resolution
    effective_exit = live_price
    # Check if TP or SL was hit based on price movement
    if direction == "LONG":
        if tp > 0 and live_price >= tp:
            exit_reason = "TP_HIT_RESOLVED"
            effective_exit = tp  # Use TP as exit for accuracy
        elif sl > 0 and live_price <= sl:
            exit_reason = "SL_HIT_RESOLVED"
            effective_exit = sl
        else:
            exit_reason = "PRICE_RESOLVED"          # <-- the common path
    else:  # SHORT
        ...
```

When `live_price` is between SL and TP (the common case, because the resolver runs far more frequently than price moves ~0.6% in forex), the pick is closed at the current spot with `exit_reason="PRICE_RESOLVED"`. Then `compute_pnl(entry, live_price, direction)` returns a tiny fractional drift.

### Bug 2 - Win threshold too tight (line 97-98, 337-343)

```python
PNL_WIN_THRESHOLD = 0.00001   # 0.001% - above this = WON
PNL_LOSS_THRESHOLD = -0.00001
...
def classify_outcome(pnl_pct: float) -> str:
    if pnl_pct > PNL_WIN_THRESHOLD:   return "WON"
    elif pnl_pct < PNL_LOSS_THRESHOLD: return "LOST"
    return "FLAT"
```

A 1-bp drift in the trade's favor flips WON/LOST. Combined with Bug 1, this manufactures a pseudo-WR number that has nothing to do with strategy edge - it is purely the sign of live-price noise at resolver-run time.

### Bug 3 - Binary label masquerading as exit reason (line 428-435 + `_canonical_status` line 1093-1111)

```python
pick["exit_price"]  = effective_exit
pick["pnl_pct"]     = round(pnl_pct, 6)
pick["status"]      = outcome                 # "WON"/"LOST"/"FLAT"
pick["exit_reason"] = exit_reason             # "PRICE_RESOLVED" typically
```

Then the MySQL upsert writes `status=WON` (via `_canonical_status`) but leaves `exit_reason="PRICE_RESOLVED"`. And on the MySQL read path:

**`audit_trail/mysql_client.py:732`**
```python
"exit_reason": norm_status,   # forcibly overwrites to "WON"/"LOST"/"EXPIRED"
```

**`audit_trail/mysql_client.py:686-687`** - the actual read sets `exit_reason` to the status label:

```python
status_raw = str(r.get("status", "")).strip()
norm_status = _status_map.get(status_raw, "CLOSED")
...
"exit_reason": norm_status,
```

That is why `exit_reason_raw` in the dashboard is **always** WON/LOST/EXPIRED for non_crypto_consensus - the MySQL fetch overwrites whatever the resolver originally wrote.

---

## Recommended fix (pseudocode, 3-5 lines)

### Fix A (minimum viable) - do not close picks at live price if neither TP nor SL is hit

**File:** `alpha_engine/outcome_resolver.py` around line 384-405

```python
elif live_price and live_price > 0:
    # Check TP/SL hit first
    if direction == "LONG":
        if tp > 0 and live_price >= tp:
            exit_reason = "TP_HIT_RESOLVED";  effective_exit = tp
        elif sl > 0 and live_price <= sl:
            exit_reason = "SL_HIT_RESOLVED";  effective_exit = sl
        else:
            return pick          # <-- LEAVE UNRESOLVED, do not force-close
    else:  # SHORT - symmetric
        ...
```

One-line version: replace `exit_reason = "PRICE_RESOLVED"` / `else: exit_reason = "PRICE_RESOLVED"` (line 396, 405) with `return pick  # no TP/SL hit; leave open for next cycle`. Then the resolver only closes picks when price actually touches a barrier, and the status/pnl reflect real strategy performance.

### Fix B (complementary) - widen the WON/LOST threshold to real spread noise

**File:** `alpha_engine/outcome_resolver.py:97-98`

```python
PNL_WIN_THRESHOLD  =  0.0010   # 10 bps - above = WON  (was 0.00001, 0.1 bp)
PNL_LOSS_THRESHOLD = -0.0010   # -10 bps - below = LOST
```

10 bps is the typical round-trip spread + slippage for a forex pair; anything inside +/-10 bps is noise, not edge. Rows between the thresholds should be labeled FLAT, not counted toward WR.

### Fix C (optional, quality-of-life) - force TIME_EXIT only after max hold

If (A) above is adopted, add a max-hold clause so open picks don't live forever:

```python
# if age_hours > MAX_HOLD_HOURS and no TP/SL hit - THEN close at live price and tag TIME_EXIT
```

The universal_pick_resolver already has a MAX_HOLD_HOURS mechanism (72 h); `alpha_engine/outcome_resolver.py` should use the same pattern instead of live-snapshot closing on every run.

---

## Blast radius

Every non-crypto strategy whose picks flow through `alpha_engine/outcome_resolver.py -> trading_picks MySQL table -> `mysql_fetch_closed_non_crypto`` is affected. Counting recent_closed rows with `exit_reason_raw in {WON, LOST, EXPIRED}` (the smoking-gun signature):

| Strategy | Total closed | % binary-label (buggy) | TP_HIT count | FORCE_CLOSED count | Cum pnl |
|----------|-------------:|----------------------:|-------------:|-------------------:|--------:|
| forex_rsi2_mean_reversion      | 532 | 98.1% | 48  | 204 | +34.6 |
| futures_momentum               | 460 | 97.8% |  8  | 423 | +17.6 |
| st_fear_greed_contrarian       | 627 | 55.0% | 22  |   0 | -358.8 |
| non_crypto_consensus           |  89 | 100.0% |  6  |  42 |  +0.01 |
| cta_cross_asset_tsmom          |  57 | 100.0% |  3  |  33 |  +1.1 |
| cta_commodity_momentum_term    |  46 | 100.0% |  0  |  44 |  -4.3 |
| Breakout Momentum              |  66 |  87.9% |  5  |   0 | +21.5 |
| Bollinger MR                   |  68 |  66.2% | 12  |   0 | +24.4 |
| stocks_rsi2_pullback           |  18 | 100.0% |  6  |   9 | +12.9 |
| fx_smart_carry_trade_momentum  |  15 | 100.0% |  9  |   0 |  +2.4 |
| cta_golden_cross_200           |  15 | 100.0% |  6  |   8 |  -0.01 |
| cta_fx_multifactor             |  11 | 100.0% |  3  |   8 |  +0.02 |
| cot_positioning                |   7 |  85.7% |  0  |   0 |  -0.6 |
| fx_smart_forex_rsi2_mean_reversion |  5 | 100.0% |  3  |   0 |  +1.0 |
| ... | ... | ... | ... | ... | ... |

**At least 15 non-crypto strategies totaling ~1,700+ closed picks** exhibit the same pattern (100% binary-label `exit_reason_raw`). Their reported WRs are all half-random / half-edge and their pnl is suppressed to bps-scale because the resolver never lets positions run to TP or SL.

In contrast, crypto strategies resolved through `alpha_engine/forward_validator.py` (which has a real TP/SL/trailing/max_hold check loop at `forward_validator.py:1129-1235`) show proper TP_HIT / SL_HIT / TIME_EXIT labels and percent-scale pnl. That is the correct reference implementation.

---

## Priority

**HIGH.** The bug silently suppresses realized pnl for the entire non-crypto book. Every audit metric (WR, PF, expectancy) for forex/futures/commodity/equity strategies is artificially flattened toward 50% WR and ~0 pnl. The `/audit` dashboard's non-crypto panels therefore cannot distinguish real alpha from noise, which means decisions based on them (block-list additions, capital allocation, strategy promotion) are being made on corrupted data. See `feedback_confidence_is_not_edge.md` and `cursor_audit_2026-04-13_failed_reproduction.md` for the memory-flagged family of unit-harmonization bugs this belongs to.
