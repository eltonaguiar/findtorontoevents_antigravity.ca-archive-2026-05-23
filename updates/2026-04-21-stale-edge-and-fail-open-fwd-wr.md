# Stale documented edge + suspected fail-open fwd_wr default

**Author:** Claude Opus 4.7 (1M context)
**Date:** 2026-04-21
**Status:** DIAGNOSTIC — no production files changed.
**Snapshot:** `audit_trail/data/dashboard_payload.json` 02:30 UTC, n=3500 closed + 50 active.

---

## 1. The /audit HC panel's "verified edge" no longer holds

The HIGH CONVICTION FILTERS panel on /audit shows static numbers from 2026-04-15 calibration. Re-running the EXACT documented filters against the current `recent_closed` cohort:

| Class | Panel claim (2026-04-15) | Live re-run (2026-04-21) | Δ WR | Δ N |
|---|---|---|---|---|
| CRYPTO | N=562, **WR 60.3%** | N=**137**, **WR 35.0%**, PF 0.78 | **−25.3pp** | −425 |
| EQUITY | N=72, WR 68.1% | N=33, WR 63.6%, PF 4.23 | −4.5pp ✓ | −39 |
| FOREX | N=73, **WR 65.8%** | N=62, **WR 35.5%**, PF 5.02 | **−30.3pp** | −11 |
| COMMODITY | n=273, PF 1.28 | n=434, PF 1.31 | +0.03 ✓ | +161 |

**Critical:** the CRYPTO and FOREX edge gates are claiming WR 60-66% but the realized WR on the same filter is 35%. The panel is misleading operators.

**Why the N collapse on CRYPTO** (562 → 137): per [#289 naming-mismatch diagnostic](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/289), `strategy_performance.json` only contains 25 of 191 dashboard-displayed strategies. The gate filters on `strat_fwd_wr`; if the lookup misses, the value is unreliable. Fewer picks now have valid populated values → smaller eligible pool. The 425-pick drop is the writer-regression story made visible.

**Why FOREX PF 5.02 is misleading**: forex closed picks are 47% FLAT (FORCE_CLOSED with sub-pip movement, see [PR #291](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/291) §1). Of 62 picks passing the edge filter, ~30 are flats with ~0% pnl. The PF 5.02 is denominator collapse, not real edge. Same root cause as the COMMODITY PF 26.24 / dashboard's 260.34 finding from yesterday.

## 2. The "100% fwd_wr" mechanism — verified by reading source

**Initial hypothesis was wrong.** It's not a "default to 100" fail-open. The actual mechanism, traced through code:

### Lookup layer 1: symbol-level WR map ([`alpha_engine/production_scanner.py:4584`](alpha_engine/production_scanner.py#L4584))

```python
if _sym_stats and _sym_stats["total"] >= 3:
    _sym_wr = (_sym_stats["wins"] / _sym_stats["total"]) * 100
    _p["strat_fwd_wr"] = round(_sym_wr, 1)
    _p["strat_fwd_trades"] = _sym_stats["total"]
    _p["track_level"] = "symbol"
```

For `copy_pm_comtruise + BTCUSDT`, fwd_n=40 with 100% WR means there are 40 recorded trades for that strategy+symbol combo, all classified as wins, in the symbol-level WR map. That map is sourced from a different ledger than `recent_closed` (likely the copy-trader scraper ledger).

### Lookup layer 2: strategy-level fallback ([`production_scanner.py:4591`](alpha_engine/production_scanner.py#L4591))

If symbol-level n<3, falls through to `strategy_performance.json` lookup — this is where my [#289 naming-mismatch](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/289) bites. Most display names miss → fwd_wr = None.

### Lookup layer 3: system-level fallback ([`audit_trail/dashboard_generator.py:12000`](audit_trail/dashboard_generator.py#L12000))

```python
if pick.get("strat_fwd_wr") is None and (pick.get("forward_trades") or 0) >= 3:
    pick["strat_fwd_wr"] = pick.get("forward_wr", 0)
    pick["track_level"] = "strategy"  # system-level fallback
```

If strategy-level missed, fall back to system-wide `forward_wr`. **This propagates the system's overall WR to any pick from that system.** If a system has 70% overall WR (across many strategies) but a specific strategy is 30%, the pick still gets stamped 70%.

### So the real failure modes are:

1. **Layer 1 over-credits copy-trader sources.** `copy_pm_*` strategies get symbol-level WR from a separate ledger that may have data-quality issues (no slippage, no force-close, fills at exact entry). Realistic WR is likely lower than the 100% shown.

2. **Layer 3 system-fallback is too generous.** A pick from `super_signals` system inherits the 43.9% system WR (per #291 leaderboard), not the strategy's specific WR. So a junk strategy in a decent system passes the gate.

3. **Naming mismatch (#289) skips Layer 2 entirely** for most display names, sending picks straight to Layer 3 (system fallback) instead of using their actual tracked stats.

### Suggested fix (verified-applicable)

In [`audit_trail/dashboard_generator.py:12000`](audit_trail/dashboard_generator.py#L12000):

```python
# CURRENT (too generous — system WR inherited)
if pick.get("strat_fwd_wr") is None and (pick.get("forward_trades") or 0) >= 3:
    pick["strat_fwd_wr"] = pick.get("forward_wr", 0)

# PROPOSED (require AT LEAST a strategy-level lookup before falling back to system)
if pick.get("strat_fwd_wr") is None:
    if (pick.get("forward_trades") or 0) >= 10:  # raise threshold from 3
        pick["strat_fwd_wr"] = pick.get("forward_wr", 0)
        pick["track_level"] = "strategy_fallback_low_confidence"
    else:
        pick["strat_fwd_wr"] = None  # explicit None — let gate reject
        pick["track_level"] = "none"
```

In [`production_scanner.py:4584`](alpha_engine/production_scanner.py#L4584): require `_sym_stats["total"] >= 10` (was 3) for symbol-level WR to count, AND verify the source ledger has slippage/SL accounting.

### Distribution evidence

Pulled all 50 active picks. Distribution of claimed `strat_fwd_wr`:

```
[  0, 30): 13 picks
[ 30, 45): 15 picks
[ 45, 60): 14 picks
[ 60, 75):  2 picks
[ 75, 90):  2 picks
[ 90, 99):  0 picks
[ 99,101):  4 picks   ← suspicious cluster at exactly 100%
```

**4 active picks claim `fwd_wr = 100%` exactly**. Cross-referenced against `recent_closed`:

| Strategy | Symbol | claim trust | claim fwd_wr | claim N | actual closed_n | actual WR | verdict |
|---|---|---|---|---|---|---|---|
| `copy_pm_comtruise` | BTCUSDT | 8 | **100%** | 40 | **0** | n/a | FAIL-OPEN suspect |
| `copy_pm_elpolloloco` | ETHUSDT | 8 | **100%** | 9 | **0** | n/a | FAIL-OPEN suspect |
| `clone_hl_copy_pm_justdance` | BTCUSDT | 7 | **100%** | 37 | **0** | n/a | FAIL-OPEN suspect |
| `clone_hl_copy_pm_elpolloloco` | ETHUSDT | 7 | **100%** | 9 | **0** | n/a | FAIL-OPEN suspect |
| `AuditEnsemble_LONG` | BTCUSDT | 7 | 89% | 18 | 2 | **0%** | MISMATCH |
| `Multi-Timeframe Trend Alignment` | ETHUSDT | 7 | 80% | 44 | 3 | **0%** | MISMATCH |
| `drawdown_recovery_rsi_xrp` | XRPUSDT | 9 | 72% | 18 | 1 | **0%** | MISMATCH |

All 4 "100%" picks are `copy_pm_*` / `clone_hl_*` patterns with **zero closed-history** in this snapshot. They cannot have a real fwd_wr of 100% — the data isn't there. Most likely the lookup misses for these synthetic-label patterns and a default value (100%, or some constant) is being substituted, letting them pass any `forwardWRMinPct` floor.

The 3 "MISMATCH" picks claim 72-89% fwd_wr but have closed history showing 0% real WR. Either:
- Their tracked stat is from a tiny initial-test sample (n<5) that's no longer reflective
- OR the tracked stat is from a different time window than realized closed picks
- OR the stat is being computed wrong

## 3. 76% of active book has zero closed-history

| Active pick category | Count |
|---|---|
| With closed history (any n) | 12 / 50 |
| **With zero closed history** | **38 / 50** |

The 38 untracked active picks are mostly composite labels: `super signal (super) via kimi`, `prediction_market_consensus`, `kalshi_mtf_consensus`, `tsmom_volscaled`, etc. These have NO realized history. They're being emitted on the basis of:
- Strategy SCORE (which my [#291 deep investigation](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/291) showed is anti-predictive on crypto)
- Trust score (which here ranges 3-8 even with zero history)
- Synthesized fwd_wr (which is the suspected fail-open above)

**This is the inverse-allocation problem from yesterday's [elite-strategies-silent diagnostic](updates/2026-04-21-elite-strategies-silent-active-book-junk.md):** untracked composites get a free pass while elite-WR strategies (multi_period_rsi_confluence_eth 81% WR, claude_ml_moderate_mut 73% WR, etc.) emit nothing.

## 4. Where the EDGE actually lives (cross-validated)

Strategies with **REAL** ≥55% WR on n≥10 in `recent_closed`:

| Strategy | n | WR | mean PnL | active count | Tracked? |
|---|---|---|---|---|---|
| `vwap_deviation_reversion_eth_v1` | 11 | 81.8% | +0.58% | **0** | likely yes, name is internal |
| `multi_period_rsi_confluence_eth` | 11 | 81.8% | +0.82% | **0** | likely yes |
| `rs-breakout-scout` | 16 | 75.0% | +2.51% | **0** | display name, untracked |
| `claude_ml_moderate_mut` | 15 | 73.3% | +1.40% | **0** | likely yes |
| `keltner_compression_expansion_eth_v1` | 14 | 71.4% | +0.40% | **0** | likely yes |
| `vol-contraction-scout` | 12 | 66.7% | +1.95% | **0** | display name |
| `stocks_rsi2_pullback` | 18 | 61.1% | +0.72% | **0** | likely yes |
| `forex-rsi-ema-scout` | 15 | 60.0% | +0.33% | **0** | display name |
| `MeanReversionBB` | 16 | 56.2% | +0.78% | **0** | display name |

All 9 have ZERO active picks. The dispatcher is not routing them.

**Time-of-day still the largest unexploited edge** (per #291): 22:00-23:59 UTC crypto = 67% WR. **Equity** (50% WR baseline, 64% on documented filter) has 5 active picks.

## Recommended fixes (ordered)

### P0 — Find and fix the fail-open default

Grep `dashboard_generator.py` and `forward_validator.py` for where `strat_fwd_wr` is assigned. Verify what happens when the lookup misses. If it defaults to 100, 1.0, or any value ≥ the filter floor, that's the leak. **Should default to 0 or None with explicit reject.**

```bash
grep -rnE "strat_fwd_wr\s*=" alpha_engine/ audit_trail/ tools/
```

### P1 — Recompute the documented edge nightly

The HC panel shows static 2026-04-15 numbers. Add a job that re-validates each filter against the trailing 30d cohort:

- If realized WR drops below claimed WR by ≥5pp for 7 consecutive days → flag as `STALE — recalibrate`
- Display "WR (last 30d)" alongside "WR (calibrated)" so operators see both

### P2 — Reject untracked active picks (default-deny)

Block any active pick where:
- `strategy` field doesn't match a key in `strategy_performance.json`, AND
- No alias maps it to a tracked key, AND
- No closed history in `recent_closed` for that label

The exception path (currently passing untracked composites) is what's letting `tsmom_volscaled`, `kalshi_mtf_consensus`, etc. dominate the active book. Pair with [#289 backfill](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/289).

### P3 — Wire elite-strategy fast-path

For any strategy with closed WR ≥ 55% on n ≥ 10 within last 30d AND active count = 0 for ≥7 days, force-promote the next emission. This is a safety net while #289 backfill is in progress.

### P4 — Add "real PF" column

Per yesterday's PF audit, current PF is meaningless when flat-rate > 30%. Add a separate column:
- `PF (resolved)` = excludes FLATS from both numerator and denominator
- Cap displayed PF at 99.9 with "n/a (insufficient resolved trades)" when sum_losses < 0.5%

This stops operators from seeing PF 260.34 and assuming there's a real edge.

---

## Verification queries

Reproduce all findings with:

```python
import json
d = json.load(open("audit_trail/data/dashboard_payload.json"))
closed = [p for p in d["picks"]["recent_closed"] if p.get("pnl_pct") is not None]
active = d["picks"]["active"]

# Documented CRYPTO edge re-run
def fwr(p):
    v = float(p.get("strat_fwd_wr") or 0)
    return v * 100 if v <= 1.5 else v
def s(p): return float(p.get("score") or 0)
def t(p): return float(p.get("trust_score") or 0)

crypto_edge = [p for p in closed
    if (p.get("asset_class") or "").upper() == "CRYPTO"
    and fwr(p) >= 45 and s(p) >= 55 and t(p) >= 3]
pnls = [float(p["pnl_pct"]) for p in crypto_edge]
print(f"CRYPTO doc edge: n={len(crypto_edge)} WR={sum(1 for x in pnls if x>0.01)/len(crypto_edge)*100:.1f}%")
# Expected: n=137, WR≈35% (vs panel claim N=562, WR=60.3%)

# Fail-open scan
suspect = [p for p in active if fwr(p) == 100 and (p.get("strategy") or "").startswith(("copy_pm","clone_hl"))]
print(f"copy_pm/clone_hl with fwd_wr=100%: {len(suspect)}")
```

**Nothing in this PR modifies production files.**
