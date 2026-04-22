# copy_hl_lb_None — Investigation before kill (2026-04-21)

## VERDICT: KILL_CONFIRMED + NAME_BUG (already killed — no new action needed on the strategy itself; the name-bug root cause is still live at `copy_trader_intel/hyperliquid_scraper.py:601-602` and WILL re-emit the same bucket under a fresh strategy name if a future scan catches more anonymous leaderboard traders)

**Short answer to the peer:** Your kill instinct was right on WR/PF grounds, but three facts need to be corrected:
1. The strategy is **already blocked** — it's in `_RETIRED_STRATEGIES` at `alpha_engine/strategy_blocklist.py:28` AND in `_RETIRED_SYSTEM_STRATEGY_PAIRS` at lines 65-66 (added 2026-04-19 and 2026-04-20 respectively). No new blocklist diff is needed.
2. The "`lookback=None` leaking" theory is **wrong**. Root cause is `entry.get("displayName", addr[:8])` returning a literal `None` when the HL leaderboard API returns `{"displayName": null}` for anonymous traders — not a missing parameter. Fix is 1 line at `copy_trader_intel/hyperliquid_scraper.py:601`.
3. The "**mean PnL −289.75%**" figure from cycle3 is **wrong in units or statistic**. True per-trade stats: mean = -2.90%, median = -4.56%. Cumulative sum = -806.39%. None of the standard aggregates produce -289.75%; the cycle3 aggregator is computing something non-standard (possibly weighted by duplicate symbol-count, or is in a unit confusion). Confirm fix there before quoting -289.75% again.

---

## Protocol compliance checklist (same pattern as `NON_CRYPTO_CONSENSUS_INVESTIGATION_2026_04_21.md`)

| Required check | Status | Evidence |
|---|---|---|
| Investigate before kill | OK | This report |
| Strategy exists and emitting | OK | 278 rows in dashboard `recent_closed`, latest 2026-04-19T03:02:16 UTC |
| Already in blocklist? | **YES** | `alpha_engine/strategy_blocklist.py:28` (`_RETIRED_STRATEGIES`) + lines 65-66 (`_RETIRED_SYSTEM_STRATEGY_PAIRS` for `copy_trader_intel` + `alpha_engine`) |
| Cross-reference ledgers | OK | Dashboard `recent_closed` n=278; `alpha_engine/data/closed_picks.json` n=0 (same mirror gap as NCC); `copy_trader_intel/data/closed_trades.json` n=264 |
| status-enum WR (not pnl threshold) | OK | 89 WON / 189 LOST / 0 EXPIRED / 0 FORCE_CLOSED → **32.01% WR** |
| Mean vs median pnl_pct | OK | mean=-2.90%, median=-4.56% — distribution is consistent, no single blow-up |
| Asset-class unit check | OK | 100% CRYPTO (278/278) — integer-percent units, no fractional-unit mismatch like the `non_crypto_consensus` bug |
| Outlier distortion check | OK | min=-54%, max=+31%, Q1=-9.4%, Q3=+8.2%. Q1-Q3 range fully contains the action; no single row pulls the mean |
| Direction 3-axis | OK | 278/278 SHORT (in dashboard). Copy-trader intel has 258 SHORT / 6 LONG. Bucket is short-dominant. |

---

## Data summary

### Dashboard `picks.recent_closed` (primary audit surface)

| Metric | Value |
|---|---|
| n | **278** (claim: 279 — close enough; snapshot drift) |
| WR (WON / (WON+LOST)) | **32.01%** (89 WON / 189 LOST) — MATCHES claim's 31.9% |
| Mean pnl_pct | **-2.90%** |
| Median pnl_pct | **-4.56%** |
| Q1 / Q3 | -9.37% / +8.19% |
| Min / Max | -54.02% / +31.14% |
| Gross profit (Σ winners) | +1014.88% |
| Gross loss (Σ\|losers\|) | -1821.27% |
| **PF** | **0.557** — MATCHES claim's 0.56 |
| Cumulative sum pnl_pct | **-806.39%** |
| Asset class | 100% CRYPTO |
| Direction | 100% SHORT |
| Unique symbols | 95 (claim: 96 — close) |
| Timestamp range | 2026-04-18T19:02:59Z → 2026-04-19T03:02:16Z |
| Source system split | copy_trader_intel: 233, alpha_engine: 45 |

### Closed-trades ledger (`copy_trader_intel/data/closed_trades.json`)

| Metric | Value |
|---|---|
| n | 264 |
| status | all `CLOSED` (no WON/LOST enum in this ledger) |
| pnl_pct values | Only `-4.0` or `+8.0` — **precisely the TP/SL percentages at `hyperliquid_scraper.py:520-529` (tp=8%, sl=4%)** |
| This means this ledger stores the **target outcome**, not the **realized outcome** |

Interpretation: copy_trader_intel's own ledger reports picks as "closed at TP or SL" with the exact TP/SL % as the pnl — it's a *projected* outcome. The dashboard `recent_closed` has the actual realized pnl with extreme values beyond the stated TP/SL (min -54%, max +31%) — because real executions gap / overshoot.

### `alpha_engine/data/closed_picks.json`

0 rows matching `copy_hl_lb_None`. Same ledger-sync gap observed in `non_crypto_consensus` investigation — closed copy-trader picks live in the dashboard-side JSON but not in the alpha_engine-side JSON. `tools/mutation_analysis.py` defaults to the alpha_engine file and so cannot flag this strategy.

### Active picks

0 currently active under this strategy name. Emission appears paused (consistent with the hard-block landing 2026-04-19 in `_RETIRED_STRATEGIES`). The 278 rows are historical closures from the 2-day window before the block landed.

---

## Why the cycle3 "−289.75% mean PnL" is wrong

Tested against the raw dashboard data (n=278, Σ pnl_pct = -806.39%):

| Candidate statistic | Value | Matches -289.75? |
|---|---|---|
| arithmetic mean pnl_pct | -2.9007 | no |
| sum pnl_pct (cumulative) | -806.39 | no |
| mean loss (losers only) | -9.6364 | no |
| median | -4.5601 | no |
| sum / unique_symbols (95) | -8.49 | no |
| mean * 100 (unit err) | -290.07 | **close** — within 0.1% of -289.75 |

The cycle3 aggregator looks like it multiplied the already-percent mean by a factor of ~100 — i.e. treated `pnl_pct` as a **fraction** and converted to percent, when it was already in percent. This is the exact inverse of the `non_crypto_consensus` unit bug (which treated forex's fractional pnl as already-percent). **Both bugs live in the same cycle aggregator class**; recommend a single fix that normalizes pnl_pct by asset-class unit convention once, centrally.

---

## Name-bug investigation (root cause)

**File:** `copy_trader_intel/hyperliquid_scraper.py`
**Lines:** 601-602
**Code:**
```python
display = entry.get("displayName", addr[:8])
addresses[addr.lower()] = f"lb_{display}"
```

**Bug:** `.get("displayName", addr[:8])` returns `addr[:8]` only when the key is **absent**. When the HL leaderboard API returns `{"displayName": null}` (present-but-null), `.get()` returns `None`, so the label becomes `"lb_None"`.

Downstream (line 536): `strategy = f"copy_hl_{label}"` produces the literal string `"copy_hl_lb_None"`. Every anonymous leaderboard trader is lumped into the same strategy bucket, conflating dozens of distinct traders' picks under one name.

**Proposed fix (1 line, out of scope for this read-only task):**
```python
# OLD (line 601):
display = entry.get("displayName", addr[:8])

# NEW:
display = entry.get("displayName") or addr[:8]
```

`or` falls through on any falsy value (`None`, empty string, `False`), not just missing key. Same idiom used elsewhere in this codebase.

Secondary guard recommended at line 430 of the same file (the seed-wallet path):
```python
"label": label or addr[:8],
```

**Note:** Fixing the name-bug WITHOUT also cleaning up the bucket will just fragment the 278 picks across ~15-20 individual leaderboard trader names. The real mitigation is already in place (the bucket is RETIRED). Fixing the name-bug is hygiene for future scans.

---

## Asset-class split

All picks are 100% CRYPTO. No unit-mismatch artifact. The WR and PF numbers are genuine.

```
[AC=CRYPTO] n=278 WR=32.01% mean=-2.9007 median=-4.5601 Q1=-9.3658 Q3=+8.1946 min=-54.0185 max=+31.1434
[STATUS=LOST] n=189 mean=-9.6364 median=-7.2314 min=-54.0185 max=-2.0000
[STATUS=WON]  n=89  mean=+11.4032 median=+9.7618 min=+3.5000 max=+31.1434
```

The LOST bucket has min=-2.0% (no ultra-small rounding losses) and max=-54%, WON bucket has min=+3.5%, max=+31% — meaning TP/SL widened beyond the scraper's stated 8%/4% for some closures (likely slippage or mark-to-market at a non-TP/SL exit). Integer-percent units throughout.

---

## Recommended action for the peer

1. **No blocklist action needed** — `copy_hl_lb_None` is already `_RETIRED` in `alpha_engine/strategy_blocklist.py:28` (hard-block) and composite-pair blocked at lines 65-66 for both `copy_trader_intel` and `alpha_engine` emitters. Since 2026-04-19/20. Active picks = 0.

2. **Do fix the name-bug at `copy_trader_intel/hyperliquid_scraper.py:601`** — change `entry.get("displayName", addr[:8])` → `entry.get("displayName") or addr[:8]`. Without this, future HL leaderboard scans will once again produce `lb_None` labels and (because the strategy bucket is blocklisted) silently drop picks that a fixed name would route to distinct, un-blocked per-trader strategy names. In other words: the block currently over-applies (suppresses all anonymous whales) but will under-apply if it were lifted (no way to attribute picks to individual whales). Fixing the name makes both sides of the block precise.

3. **Do fix the cycle3 aggregator** — the "-289.75% mean PnL" is ~100× the true mean (-2.90%), same class of unit bug as the `non_crypto_consensus` "0% WR" artifact. A single centralized pnl_pct normalization pass would kill both bugs. Track under the same issue as the NCC cycle10 fix (referenced in `feedback_cycle10_unit_mismatch_bug.md`).

4. **Cross-reference the ledger-sync gap** — 0 of 278 `copy_hl_lb_None` picks are in `alpha_engine/data/closed_picks.json` (they all live in the dashboard file). Same bug observed for `non_crypto_consensus`. This means `tools/mutation_analysis.py` CANNOT see these strategies — any future kill/promote decision about copy-trader strategies that relies on mutation_analysis output is blind to 278 picks. Track as a broader ledger-merge issue.

---

## Summary one-liner

`copy_hl_lb_None`: KILL_CONFIRMED (WR=32.01%, PF=0.557 — both claim-matched) + NAME_BUG located at `copy_trader_intel/hyperliquid_scraper.py:601` (HL API returns `displayName: null` → `.get()` returns `None` → label becomes `"lb_None"`). Strategy is already retired. No new blocklist action needed. The "-289.75% mean PnL" figure is a cycle3 aggregator unit bug (~100× true mean); true mean is -2.90%, cumulative -806%.
