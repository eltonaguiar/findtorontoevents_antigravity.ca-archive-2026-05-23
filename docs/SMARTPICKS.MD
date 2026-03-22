# Smart Picks System

## Overview

Smart Picks is the curation layer on top of the Alpha Engine's raw signal output.
The Alpha Engine produces 100+ active picks at any time from ~100 strategies across
crypto, forex, and equities. Most users cannot process that volume. Smart Picks
scores every open pick on five dimensions, filters out noise, and surfaces the top 10
actionable trades per batch. The goal: fewer picks, higher conviction, regime-aware.

## Scoring Methodology (0-100)

Each open pick is scored on five weighted dimensions:

| Dimension              | Max Pts | Logic                                                       |
|------------------------|---------|-------------------------------------------------------------|
| Direction matches regime | 40    | LONG in bull or SHORT in bear = 40. Neutral regime = 20. Opposing = 0. |
| Elite score quality    | 20      | `min(elite_score, 100) / 100 * 20`. Reflects strategy track record and forward-test strength. |
| Freshness              | 15      | <1h = 15, <4h = 12, <12h = 8, <24h = 4, >24h = 0.         |
| TP remaining upside    | 15      | >70% remaining = 15, 50-70% = 10, 30-50% = 5, <30% = 0.   |
| Currently winning      | 10      | Positive PnL = 10, flat = 5, negative = 0.                 |

Direction/regime alignment is deliberately the heaviest factor (40%). A great strategy
pointing the wrong way in a trending market loses money. The score was designed so that
a pick opposing the regime and scoring below 70 total is automatically excluded.

## Tiers (Planned)

Three hold-period tiers are defined for future implementation:

- **SCALP** -- 1-4 hour holds, targeting quick 1-2% moves.
- **SWING** -- 4-48 hour holds, targeting 2-5% moves.
- **POSITION** -- 2-7 day holds, targeting 5%+ moves with strongest regime confirmation.

Currently all picks are presented in a single ranked list sorted by smart score.
Tier classification will be derived from the strategy's typical hold time and
TP distance once enough closed-pick data is accumulated.

## Filters

Before scoring, picks pass through hard filters. If any filter triggers, the pick
is excluded entirely (not just scored low):

| Filter               | Rule                                                        |
|----------------------|-------------------------------------------------------------|
| No live price        | Cannot score without a current market price. Excluded.      |
| Stale (>48h)         | Picks older than 48 hours are dropped regardless of score.  |
| TP remaining <10%    | Almost at target -- no actionable upside left.              |
| Meme + LONG + bear   | Meme tokens (DOGE, SHIB, PEPE, FLOKI, BONK, WIF, etc.) going LONG in a bearish regime are excluded. |
| Direction opposes regime AND score <70 | Wrong-way trades need exceptional quality to survive. |

The engine logs exclusion counts per reason in the `excluded_reasons` field of
`smart_picks.json` for transparency.

## Versioning

Each batch of smart picks is assigned a sequential version tag:

```
SP-v001 (Mar 22, 2:30 AM EST)
SP-v002 (Mar 22, 3:10 AM EST)
```

A new version is created only when the set of picks changes (detected via MD5
fingerprint of symbol+entry pairs). If the same picks persist across runs, no
new batch is created -- the existing batch continues to be tracked.

Maximum 50 batches are retained in history. Older batches are pruned on save.

## Tracking

The tracker (`smart_picks_tracker.py`) runs every 20 minutes via GitHub Actions
(`smart-picks-tracker.yml`). On each run it:

1. Fetches live prices for all symbols in active (unresolved) batches.
2. Computes per-pick PnL and status (open / tp_hit / sl_hit).
3. Appends a snapshot to the batch with timestamp, age, BTC price, per-pick PnL, and per-pick status.
4. If a batch is older than 24 hours, it is **resolved**: final WR, average PnL, and profit factor are computed from the last snapshot and frozen.

Resolved batch fields:
- `final_wr` -- win rate (% of picks with positive PnL at resolution)
- `final_avg_pnl` -- mean PnL across all picks in the batch
- `final_pf` -- profit factor (gross profit / gross loss)
- `final_tp_hits` / `final_sl_hits` -- count of picks that reached TP or SL

## Variables and Data Sources

All variables that feed into the smart score:

| Variable         | Source                          | Used In           |
|------------------|---------------------------------|-------------------|
| `symbol`         | `active_picks.json`             | Regime lookup, price fetch |
| `direction`      | `active_picks.json`             | Regime alignment (40 pts) |
| `entry_price`    | `active_picks.json`             | PnL calc, TP remaining |
| `take_profit`    | `active_picks.json`             | TP remaining (15 pts) |
| `stop_loss`      | `active_picks.json`             | R:R ratio, risk note |
| `elite_score`    | `active_picks.json` (set by `elite_scorer.py`) | Quality (20 pts) |
| `open_time`      | `active_picks.json`             | Freshness (15 pts) |
| `status`         | `active_picks.json`             | Only OPEN picks scored |
| `strategy`       | `active_picks.json`             | Display / traceability |
| `kimi_regime`    | `data/hmm_regime.json` (per-symbol or aggregate) | Direction alignment (40 pts) |
| `market_regime`  | `data/hmm_regime.json` (aggregate) | Fallback regime |
| `fear_greed`     | `active_picks.json` → `enrichment.sentiment.fear_greed_index` | Display context (not scored) |
| `live_price`     | Binance (6 mirrors) → CoinGecko → KuCoin → CryptoCompare | PnL, TP remaining, winning check |

Price fetching follows the API failover rule: 6 Binance mirrors tried first, then
CoinGecko, KuCoin, and CryptoCompare as fallbacks.

## What Makes a Pick "Smart"

A pick earns a high smart score when:

1. **It trades with the regime, not against it.** A SHORT in a confirmed bear market
   starts at 40/100 before anything else is considered.
2. **The underlying strategy has a proven track record.** Elite scores come from
   forward-validated win rates and profit factors, not just backtests.
3. **It is fresh.** A signal generated 30 minutes ago is more actionable than one
   from 18 hours ago.
4. **There is meaningful upside remaining.** If price has already moved 90% to TP,
   the risk/reward no longer justifies entry.
5. **It is already working.** Positive PnL momentum (price moving in the predicted
   direction) is a weak but real positive signal.

Picks that only look good on backtests but have no forward validation will have low
elite scores and thus low smart scores. The system deliberately favors strategies
that have survived live market conditions.

## Historical Performance

Past batches are stored in `alpha_engine/data/smart_picks_history.json`.

To query resolved batches, filter for `"resolved": true`. Each resolved batch
contains `final_wr`, `final_avg_pnl`, `final_pf`, and the full snapshot history.

To export to CSV, iterate `history.batches` and flatten the fields. Each batch's
`picks` array contains symbol, direction, entry, tp, sl, smart_score, and strategy.
Each batch's `snapshots` array contains timestamped PnL arrays aligned to the picks
array by index.

There is no built-in CSV export command yet. Use any JSON-to-CSV tool or script.

## Architecture

```
active_picks.json ──┐
                    ├──► smart_picks_engine.py ──► smart_picks.json
hmm_regime.json ────┘         │
                              │ (scored + filtered top 10)
                              ▼
                    smart_picks_tracker.py ──► smart_picks_history.json
                              │
                              │ (20-min snapshots, 24h resolution)
                              ▼
                    audit_dashboard/template.html
                       └── "Smart Picks" tab
                           (fetches smart_picks.json + smart_picks_history.json
                            from GitHub raw content URL)
```

**Workflow:** `.github/workflows/smart-picks-tracker.yml`
- Runs every 20 minutes via cron.
- Executes `smart_picks_engine.py` (score + filter) then `smart_picks_tracker.py` (track + resolve).
- Commits updated JSON files to main branch with `[skip ci]` tag.

**Dashboard integration:** The audit dashboard (`template.html`) has a dedicated
"Smart Picks" tab that loads `smart_picks.json` from the GitHub raw URL and renders
the current batch with scores, explanations, and regime context. A button in the
header bar also filters the main picks table to show only smart-pick-eligible trades.

## File Paths

| File | Purpose |
|------|---------|
| `alpha_engine/smart_picks_engine.py` | Scoring engine (runs every 20 min) |
| `alpha_engine/smart_picks_tracker.py` | Batch versioning and PnL tracking |
| `alpha_engine/data/smart_picks.json` | Current batch output |
| `alpha_engine/data/smart_picks_history.json` | All tracked batches (max 50) |
| `alpha_engine/data/hmm_regime.json` | HMM regime detector output |
| `alpha_engine/data/active_picks.json` | Input: all open picks from all strategies |
| `.github/workflows/smart-picks-tracker.yml` | GitHub Actions workflow (*/20 cron) |
| `audit_dashboard/template.html` | Dashboard with Smart Picks tab |
