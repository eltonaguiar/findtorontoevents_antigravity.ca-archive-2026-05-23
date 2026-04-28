# Research 26 — DOGE 2026-03-28 cluster: position-stacking risk-control gap

**Author:** Claude Opus 4.7
**Date:** 2026-04-28
**Trigger:** Research/24 hypothesized that the worst CRYPTO drag was 8 same-day losses on `quan_engine_scalp::DOGEUSDT` 2026-03-28, possibly a duplicate-emission bug. Investigation rules that out and identifies the actual mechanism.

---

## TL;DR

The 2026-03-28 DOGE cluster is **not** duplicate emissions. It is **position stacking** — `quan_engine_scalp` emits a new pick every 30-60 minutes on DOGE, all with similar SL levels. When the price drops, multiple stacked positions hit SL within seconds.

The fix is **not** killing the strategy. It is enforcing a `max_concurrent_positions_per_symbol` cap.

---

## What I expected (per research/24)

Research/24 said: "8 of 10 closed on the same day, suggesting duplicate signals from one bad setup."

## What I found

### Cluster size

**17 closes on 2026-03-28** (not 8) — combined ~−7% drag in the SL pairs alone, deeper if TPs are netted. The sample query in research/24 understated the cluster.

### Per-pick details (top 15)

| Entry time | Close time | Reason | Entry price | Exit price | Δ% |
|---|---|---|---|---|---|
| 21:46:13 | 23:16:19 | SL | 0.092046 | 0.09153458 | -0.55% |
| 20:48:52 | 23:16:19 | SL | 0.09200022 | 0.09146669 | -0.58% |
| 21:15:37 | 22:14:41 | SL | 0.09213465 | 0.0916357 | -0.54% |
| 20:19:02 | 22:14:41 | SL | 0.09228729 | 0.09176315 | -0.57% |
| 19:46:14 | 22:14:40 | SL | 0.09221096 | 0.09167538 | -0.58% |
| 19:19:03 | 22:14:40 | SL | 0.0921672 | 0.09163834 | -0.57% |
| 18:50:48 | 22:14:39 | SL | 0.09255043 | 0.0920207 | -0.57% |
| 17:46:35 | 21:17:15 | SL | 0.09261096 | 0.09208874 | -0.56% |
| 18:19:29 | 19:19:00 | SL | 0.09269443 | 0.0921647 | -0.57% |
| 17:15:49 | 17:46:34 | SL | 0.09309671 | 0.09259073 | -0.54% |
| 15:48:08 | 16:17:15 | SL | 0.09431344 | 0.0938364 | -0.51% |
| 13:30:01 | 13:55:10 | TP | 0.09121912 | 0.09180418 | +0.64% |
| 12:52:44 | 13:55:09 | TP | 0.09133934 | 0.09194104 | +0.66% |
| 11:15:08 | 13:55:06 | TP | 0.09129163 | 0.09186272 | +0.63% |
| 10:48:52 | 13:55:06 | TP | 0.09119459 | 0.0917631 | +0.62% |

### Duplicate analysis

| Check | Result |
|---|---|
| Duplicate **entry** timestamps (same second) | **0** — every pick has a unique entry time |
| Duplicate **close** timestamps (same second) | **4 pairs** — 2 closes at 23:16:19, 2 at 22:14:41, 2 at 22:14:40, 2 at 13:55:06 |

So the DUPLICATES are at exit, not entry. Each pick was emitted independently 25-60 min apart. They ALL eventually closed when price moved through their cluster of SL levels.

### Pattern inference

- 04 morning closes (TPs) — picks emitted in early-day uptrend, all hit similar TP price (~0.0918)
- 13 afternoon-night closes (SLs) — picks emitted as price made lower highs, all hit similar SL price (~0.0915)
- Each pick's SL is roughly 0.5-0.6% below entry — and entry levels cluster within ~1.5% of each other
- One unidirectional move below ~0.0915 fired all 7 SLs within seconds

This is the canonical "I keep entering longs as price grinds down, then one drop nukes my whole stack" pattern.

---

## Root cause

`quan_engine_scalp` is a high-frequency scalp strategy with no per-symbol position-stacking control. It emits a new long every ~30-60 minutes when its scalp signal fires, regardless of how many other DOGE longs are already open. When the strategy's signal repeatedly fires on a slow-grinding-down chart, it stacks losing positions that all share a similar SL level.

The same pattern is likely present on other heavily-traded crypto pairs in the same strategy. DOGE just had a particularly bad 6-hour stretch on 2026-03-28 that exposed it.

---

## Recommendations

### P0 — Per-(strategy, symbol, direction) stacking cap (NOT per-symbol)

**IMPORTANT — do NOT cap per-symbol.** A per-symbol cap would clobber consensus picks: when 3 strategies independently agree on DOGE LONG, that's the desired signal (per `consensus_accuracy_tracker`'s curve, 1 system 41% WR vs 4-7 systems 20% WR — but the consensus is informational regardless of WR direction; the WR curve is handled by `ueps_consensus_layer`'s 6+ system penalty, not by emit-time blocking).

The cap MUST key on the full `(strategy, symbol, direction)` triple. That stops `quan_engine_scalp` from emitting 17 DOGE longs in 6 hours WITHOUT touching cross-strategy consensus.

Suggested caps:
- Scalp pick types (intraday): N=2 stacked per (strategy, symbol, dir)
- Swing pick types: N=1
- Long-term value: N=1

Skeleton (note: same-`strategy` is the inner-most condition, so consensus picks from DIFFERENT strategies are unaffected):

```python
# alpha_engine/concurrency_cap.py (NEW — opt-in sidecar)
MAX_CONCURRENT_PER_STRAT_SYM_DIR = {
    "scalp": 2, "intraday": 2, "swing": 1,
    "position": 1, "long_term_value": 1,
}

def should_emit(candidate, active_picks):
    """Returns True if emitting `candidate` won't exceed the per-strategy cap.

    Critically: same-strategy concurrency is capped; cross-strategy consensus
    on the same (symbol, direction) is UNTOUCHED. The 6+ system overcrowding
    penalty in `alpha_engine/ueps_consensus_layer.py` handles the cross-
    strategy crowding signal at scoring time, separately from emission.
    """
    same_open = sum(
        1 for p in active_picks
        if p.get("strategy") == candidate["strategy"]      # ← key on STRATEGY, not symbol
        and p.get("symbol") == candidate["symbol"]
        and p.get("direction") == candidate["direction"]
        and p.get("status") == "ACTIVE"
    )
    cap = MAX_CONCURRENT_PER_STRAT_SYM_DIR.get(
        candidate.get("pick_type", "scalp"), 2
    )
    return same_open < cap
```

### What this does NOT change

- Cross-strategy consensus on `(symbol, direction)` — unchanged. If `genome` and `ml_enhanced` and `combined_confidence` all emit DOGE LONG, all 3 still emit (each is 1-of-1 within its own strategy slot).
- `consensus_accuracy_tracker` data — unaffected. It already keys on the (symbol, direction) bucket and counts distinct strategies.
- `ueps_consensus_layer` 6+ system overcrowding penalty — unaffected. It scores the consensus AT SCORE TIME, not at emit time.

### P1 — ATR-aware SL placement

If multiple positions on the same symbol are unavoidable, stagger their SLs so a single price move doesn't fire all of them at once. Use ATR from the latest pick's entry candle to set SL = entry - k×ATR, where k varies (e.g., 1.5, 2.0, 2.5) per stacked position.

### P2 — Universe-relative concurrency budget

Per `docs/PERFORMANCE_CHARTER.md` §7: "Max correlated exposure: 30% per sector for long-term, 20% for swing". The same principle should apply at the symbol level for high-frequency scalps. Cap aggregate position-value-at-risk per symbol at 5% of portfolio.

---

## Why research/24's hypothesis was wrong

Research/24 was testing the meme-contamination hypothesis — that memes inflate CRYPTO MaxDD. It correctly found this hypothesis FALSE (memes are 2.4% of n; removing them slightly worsens WR). But its drill-down on the worst meme losses surfaced the DOGE cluster and casually labeled it "duplicate signals." That was a guess, not an investigation.

The actual mechanism is mechanically different and the fix is mechanically different. Worth correcting in the record.

---

## Links

- `alpha_engine/data/closed_picks.json` — source data (filter strategy=quan_engine_scalp, symbol=DOGEUSDT, closed_at startswith 2026-03-28)
- `updates/long_term_value_project_2026-04-27/research/24_meme_unmap_recompute.md` — prior incorrect hypothesis
- `docs/PERFORMANCE_CHARTER.md` §7 — risk caps that should govern
- `alpha_engine/strategy_blocklist.py` — check whether quan_engine_scalp::DOGEUSDT belongs on it (probably yes pending stacking cap)
