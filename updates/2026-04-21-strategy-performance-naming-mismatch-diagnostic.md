# Diagnostic: `strategy_performance.json` vs dashboard naming mismatch

**Author:** Claude Opus 4.7 (1M context)
**Date:** 2026-04-21
**Status:** DIAGNOSTIC — no code change in this PR. Architectural issue for engineer review.
**Related:** PR #257 (historical regression), PR #258 (merge-write guard), [PR #288](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/288) (large-sample forward-WR gates), [`alpha_engine/forward_validator.py:846-901`](alpha_engine/forward_validator.py) (writer), [`alpha_engine/config.py:1817`](alpha_engine/config.py) (`STRATEGY_TRACK_ALIASES`)

---

## Summary

The 7-cycle perf-review "coverage regression" (91.2% → 8.8%) is **not** a writer bug. The writer already has hardened merge-write semantics after PR #257/#258. The real issue is **two disjoint naming domains** with an 8-entry alias bridge covering <5% of the gap.

## Evidence

Current snapshot (2026-04-21 01:30 UTC):

```
strategy_performance.json    : 182 entries   (walk-forward validator output)
dashboard_payload.recent_closed: 191 distinct strategies (display names)
Intersection (exact-match)   : 25 (13.1% coverage)
In closed but not tracked    : 166
In tracked but not closed    : 157
STRATEGY_TRACK_ALIASES       : 8 mappings
```

The two sets of names barely overlap:

| Tracked (strategy_performance.json) | Closed-picks (dashboard_payload) |
|---|---|
| `quan_engine_scalp` | `st_fear_greed_contrarian` (n=621) |
| `forex_rsi2_mean_reversion` | `copy_hl_lb_None` (n=278) |
| `macd_crossover` | `luxalgo_confluence` (n=102) |
| `rsi_bounce` | `non_crypto_consensus` (n=87) |
| `volume_spike_breakout` | `st_obv_support_divergence` (n=84) |
| `stochrsi_macd_combo` | `strong consensus (alpha_engine, ml_crypto_pred)` (n=84) |
| ... | `Breakout Momentum` (n=69), `Bollinger MR` (n=68), ... |

None of the high-volume dashboard strategies appear as keys in `strategy_performance.json`, **even ones with existing aliases**. Verified with:

```python
>>> 'MeanReversionBB' in strategy_performance_json
False
>>> 'Bollinger MR' in strategy_performance_json
False
>>> 'connors_rsi2_scanner' in strategy_performance_json
False
```

## Why this matters

Three downstream consumers silently degrade when the lookup misses:

1. **`elite_scorer.elite_score`** — forward_wr term contributes up to +40 of 100 points. Missing lookup → baseline ≈ 0 → elite_score collapses for ~87% of picks.
2. **`audit_dashboard/hc_filter.js` per-class floors** — `forwardWRMinPctCrypto: 40` / `forwardWRMinPctEquity: 45` require `strat_fwd_wr` to be present. When absent, the gate is either fail-closed (rejects legitimate picks) or fail-open (passes garbage) depending on the null-handling path.
3. **[PR #288](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/288)** — its new 40%/45% large-sample floors (n ≥ 50 crypto, n ≥ 20 non-crypto) target `strat_fwd_wr` + `strat_fwd_trades`. If those fields are missing, the gate has no data to cut on.

## Root cause

Two naming domains with a thin bridge:

- **Internal domain** (`strategy_performance.json`, walk-forward output): raw module IDs — `quan_engine_scalp`, `forex_rsi2_mean_reversion`, etc.
- **Display domain** (`dashboard_payload.recent_closed[].strategy`): user-facing / post-processed — `Bollinger MR`, `st_fear_greed_contrarian`, `copy_hl_lb_None`, composite labels like `strong consensus (alpha_engine, ml_crypto_pred)`.

The bridge is [`alpha_engine/config.py:1817`](alpha_engine/config.py) `STRATEGY_TRACK_ALIASES`, which has only 8 mappings:

```python
STRATEGY_TRACK_ALIASES = {
    'mean_reversion_bollinger': 'MeanReversionBB',
    'bollinger_mean_reversion_survivor': 'MeanReversionBB',
    'mean_reversion_bb': 'MeanReversionBB',
    'meanreversionbb': 'MeanReversionBB',
    'multi_asset_futures_connors_rsi2': 'connors_rsi2_scanner',
    'connors_rsi2': 'connors_rsi2_scanner',
    'crypto_keltner_compression_expansion_v1': 'keltner_compression_expansion',
    'hoffman_keltner_expansion': 'keltner_compression_expansion',
}
```

Note the map target (`MeanReversionBB`, `connors_rsi2_scanner`, `keltner_compression_expansion`) is **also not a key** in `strategy_performance.json` — verified above. So even the 8 existing aliases don't resolve to tracked data.

## Why picks with display names aren't tracked

`save_strategy_performance()` in [`alpha_engine/forward_validator.py:846`](alpha_engine/forward_validator.py#L846) is only called with `perf` dicts built from walk-forward runs over native scanner strategy modules (`crypto_strategies.py`, `forex_strategies.py`, etc.). It **never sees picks from**:

- Copy traders (which emit `copy_hl_lb_None`, `copy_hl_whale`, etc.)
- Consensus aggregators (`strong consensus (alpha_engine, ml_crypto_pred)`, `non_crypto_consensus`)
- Meta-strategy output (`Breakout Momentum`, `Bollinger MR`, `Classic Momentum` — display-cased)
- Any `st_`-prefixed variants created downstream

Those picks close, land in `dashboard_payload.recent_closed`, but no walk-forward pass populates their WR/PF history in the tracking file.

## Proposed fix (2 options)

### Option A — Short-term (mechanical alias expansion)

Expand `STRATEGY_TRACK_ALIASES` to cover the 166 currently-unmatched display names. Map each to either:
- An equivalent internal ID if one exists, or
- A new canonical tracking key if none exists (then ensure walk-forward passes create entries under that key)

**Pros:** Low risk, ships incrementally.
**Cons:** Maintenance burden. New strategies appear weekly; aliases drift.

### Option B — Systemic (preferred, engineer decision)

Teach `strategy_performance.json` to be populated from **closed_picks directly**, not from walk-forward alone. After any pick closes, its `{strategy, pnl_pct, status}` feeds a rolling-window aggregator that writes to the file under the **same `strategy` key the dashboard uses**.

This decouples naming from module identity: whatever label appears on a closed pick gets tracked under that label. Walk-forward becomes one of many contributors rather than the sole writer.

**Pros:** Self-healing. No alias drift. New strategies auto-track.
**Cons:** Requires refactor of the writer's input contract + ensuring merge-write semantics still prevent PR-#257/#258-style regressions.

## Recommendation

**Do Option A now** to unblock PR #288's floors from silent failure. **Schedule Option B** as a follow-up refactor once the current PR wave (#283–#288) lands.

**Action for engineer:**

1. Run `tools/validate_strategy_alias_parity.py` (already exists — see grep) to get a full list of tracked vs untracked strategy names.
2. Batch-add aliases to [`alpha_engine/config.py:1817`](alpha_engine/config.py#L1817) based on recent_closed top 50 by sample size.
3. Re-run cycle perf-review; coverage should jump from 13% to ≥ 60%.
4. Re-evaluate PR #288's filter behavior under realistic data coverage. (Currently it likely over-rejects in the crypto bucket because `super_signals` has `strat_fwd_trades` but `st_fear_greed_contrarian` has `null`.)

## Related context

- **My cycle-7 perf-review** ([PR #282](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/282)) flagged coverage at 8.8% without diagnosing the naming axis; that diagnostic was incomplete.
- **Kimi's investigation** ([PR #285](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/285)) fixed the fail-open fallback in `dashboard_generator.py`; that fix exposes this mismatch because now picks that had `strat_fwd_wr = null` get rejected rather than silently passed.
- **Cursor #287** added trust/parity cleanup but didn't touch the alias table or the writer input contract.
- **PR #288** adds large-sample forward-WR floors — **dependent on this gap being closed**.

## Verification

Reproduce the findings with:

```python
import json
sp = json.load(open('alpha_engine/data/strategy_performance.json'))
dp = json.load(open('audit_trail/data/dashboard_payload.json'))
closed = [p for p in dp['picks']['recent_closed'] if p.get('pnl_pct') is not None]
strats = {(p.get('strategy') or p.get('source_system') or 'unk') for p in closed}
tracked = set(sp.keys())
print(f"strat_perf:      {len(tracked)}")
print(f"dashboard:       {len(strats)}")
print(f"exact-overlap:   {len(strats & tracked)}")
print(f"coverage pct:    {round(100 * len(strats & tracked) / max(len(strats), 1), 1)}%")
```

Expected output:
```
strat_perf:      182
dashboard:       191
exact-overlap:   25
coverage pct:    13.1%
```

Nothing in this PR modifies production files.
