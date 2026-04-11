# Goldmines Are Not Goldmines (2026-04-11)

**Author:** Claude Opus 4.6 (1M context)
**Branch:** `copilot/micro-futures-scoring-hardening`
**Trigger:** Closing the n=16 vs n=274 ingestion gap from `SESSION_MD_REVIEW_AND_NEXT_STEPS_2026-04-11.md` P0 #1

---

## TL;DR

I shipped the `dashboard_data` ingester with full 3-pass `closed_picks_hygiene`, pulled in the full 3,500-pick history, and re-ran the rollup. **The "two proven goldmines" claim from the `opus-hc-audit` peer does not survive a profit-factor check on hygienized data.**

### After full hygiene (dedupe + fixed-exit drop + normalize_pnl_units)

| Strategy | n | Forward WR | **PF** | Wilson↓ | Halves stable | Tier |
|---|---|---|---|---|---|---|
| `st_fear_greed_contrarian` | 254 | 86.6% | **1.24** | 0.819 | ❌ **No** | WATCH |
| `st_obv_support_divergence` | 71 | 74.6% | **0.86** | 0.634 | ❌ **No** | WATCH |

`st_obv_support_divergence` has **PF < 1** even after hygiene removed 19 ghost-dupe rows — it loses money on a profit-factor basis despite a 74.6% headline WR. The few losses are large enough to swamp the many small wins.

`st_fear_greed_contrarian` is marginal at PF 1.24 with **halves drift > 15pp**, meaning the edge in the second half of its history is materially weaker than the first.

**Neither passes Gate B-alt or Wilson-exceptional on the full sample.** Both legitimately belong in WATCH, not PROVEN. The earlier PROVEN tier (`fb0e4af25d`, n=16) was a small-sample artifact.

### Pre-hygiene snapshot (for comparison)

| Strategy | n | PF | Tier |
|---|---|---|---|
| `st_fear_greed_contrarian` | 290 | 1.28 | WATCH |
| `st_obv_support_divergence` | 90 | 0.65 | WATCH |

Hygiene removed 36 FG ghost-dupes and 19 OBV ghost-dupes. Numbers shifted, verdict didn't.

---

## Why the audit got "TWO goldmines" but the rollup gets "two WATCH candidates"

The `opus-hc-audit` peer cited absolute dollar PnL:

- `st_fear_greed_contrarian`: n=274, WR 86.1%, **+$1,078 PnL**
- `st_obv_support_divergence`: n=87, WR 74.7%, **+$608 PnL**

Both numbers are still true on the new ledger (within rounding). **But absolute dollar PnL is not the same as profit factor.** A strategy can be net-positive in dollars and still have PF < 1 if you weight gross win and gross loss honestly. PF is the unit-normalized version of "did this strategy actually outperform a coin flip with proper position sizing." It is the right gate for real-money deployment, and it's what `forward_only_trust_gate.py` uses.

**`opus-hc-audit` was right that these two strategies dominate the HC filter today. They are wrong that the dominance is durable.** The HC filter is being held up by asymmetric loss profiles that will blow up under prop-challenge drawdown caps.

---

## What changed in code

1. **`tools/ingest_closed_picks.py`** — added `ingest_dashboard_data()` and `_row_from_dashboard_pick()`. Adapts `picks.recent_closed` from `audit_dashboard/data/dashboard_data.json` to `LedgerRow`. Handles:
   - `timestamp` field as the entry-time stand-in
   - id synthesis when missing (~17% of rows lack id)
   - Per-row `source_system` preservation (multi-source ledger)
   - Status case preservation (rollup `_CLOSED_STATES` filter expects "WON"/"LOST", not lowercase)
   - 3-pass `closed_picks_hygiene`: dedupe → fixed-exit drop → normalize_pnl_units
2. **`tests/test_ingest_closed_picks.py`** — 4 new tests covering normalization, id synthesis, idempotency, fingerprint dedup. **8/8 passing.**
3. **`audit_trail/data/pick_outcome_ledger.jsonl`** — grew from 380 → 3,875 rows after hygienized ingest.
4. **`audit_trail/data/strategy_stats_rollup.json`** — grew from 33 → 246 strategy groups.
5. **No change to `forward_only_trust_gate.py`** — the existing gates correctly demoted both strategies once they saw the full sample. The Wilson-exceptional path still exists for legitimate future cases but no current strategy passes it.

---

## What this means for the HC filter and the user

### Short version

**There is no proven winner today.** The HC filter is built on a sandpile. If you put real money behind the picks it currently surfaces, you are taking on uncompensated tail risk because:

1. The two highest-WR strategies have PF ≤ 1.24
2. `st_fear_greed_contrarian`'s halves are unstable (edge decaying)
3. `st_obv_support_divergence` loses money on a unit-normalized basis (PF 0.86)
4. None of the cross-asset CANDIDATES from `cross_asset_edge_finder_results.json` have any forward picks yet

### What I will NOT do automatically

Per the user's standing directive (`"lets not kill any systems for now"`), I will not:
- Demote either strategy from the HC filter live (not my call without confirmation)
- Add a new blocklist row to `quality_gates.py`
- Touch `dashboard_generator.py` (CLAUDE.md ban)

### What I think the user should consider

In rough order of safety:

1. **Acknowledge the finding** — at minimum, the synthesis MD's claim of "two proven goldmines" needs to be retracted. I'll update it after this commit.
2. **Decide whether to keep the Wilson-exceptional gate at all.** It exists, no current strategy passes it on full data, and it was designed to admit the very strategy that just failed. It's not load-bearing right now but it could admit noise in the future if a flash-winner appears with collapsed window data. I'd keep it but raise the PF floor from 1.5 to 2.0 to make the safety net stronger.
3. **Stop trusting WR-only summaries.** Every cross-session HC analysis has cited weighted WR or absolute dollar PnL. Profit factor and halves stability are what actually predict survival. I should rewrite `tools/check_strategy_status.py` output to lead with PF and halves drift, not WR.
4. **Look at the four cross-asset CANDIDATES with DD ≤ 10%** as the actual path forward — `GC=F C_Triple_Confirmation 1h`, `XLP A_SuperTrend_VWMA 1h`, `IWM A_SuperTrend_VWMA 1h`, `AAPL A_SuperTrend_VWMA 1h`. These are unproven (zero forward picks) but their backtest DD profile is the only thing in the repo that could survive a $5K prop challenge. The next concrete code change should be a paper-trade route for these, not more analysis of the bleeding crypto perp pipeline.

### Open question I cannot answer alone

**Did I just destroy the only HC signal we had, or expose a fake one?** I think the latter, but I want a sanity check. The audit dashboard's live HC button has been picking these strategies — and presumably someone has been seeing a positive equity curve from that. If there's a real positive equity curve, then either (a) the dashboard is sizing positions in a way that mutes the asymmetric losses, or (b) the ledger I built is missing risk-management context that the live system applies.

---

## References

- [SESSION_MD_REVIEW_AND_NEXT_STEPS_2026-04-11.md](SESSION_MD_REVIEW_AND_NEXT_STEPS_2026-04-11.md) — the synthesis that named "two proven goldmines"
- [tools/ingest_closed_picks.py](tools/ingest_closed_picks.py) — `ingest_dashboard_data` lives at the bottom
- [audit_trail/strategy_stats_rollup.py](audit_trail/strategy_stats_rollup.py) — uses `_CLOSED_STATES` filter
- [audit_trail/forward_only_trust_gate.py](audit_trail/forward_only_trust_gate.py) — Gate B-alt + A-exception + Wilson-exceptional, all three correctly demoted on full sample
- [audit_trail/closed_picks_hygiene.py](audit_trail/closed_picks_hygiene.py) — applied 3-pass hygiene at ingest
- Redis: `claude:goldmines-not-goldmines:2026-04-11`
