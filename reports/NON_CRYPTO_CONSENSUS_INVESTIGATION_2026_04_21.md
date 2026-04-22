# non_crypto_consensus — Investigation before kill (2026-04-21)

## VERDICT: LEAVE (with caveat — the "0% WR" is a data artifact; true WR is 51.7%, cum PnL +0.83%)

The Ollama 9-model unanimous "kill" recommendation was based on a **corrupted metric in `.planning/cycle10/results.json`**. The real edge is marginal-positive, not catastrophic-negative. Do **NOT** add to `BLOCKED_SOURCE_SYSTEMS`.

---

## Protocol compliance checklist

| Required check | Status | Evidence |
|---|---|---|
| Investigate before kill (escalation Stage 0–1, not Stage 5) | OK | This report |
| Asset-class split across closed history | OK | FOREX 86 / COMMODITY 3 — see Symbol split below |
| 3-axis autopsy — direction | OK | LONG 55.0% / SHORT 50.7% — no flip needed |
| 3-axis autopsy — symbol | OK | USDCHF 85.7%, GBPUSD 83.3%, CADJPY 71.4%, EURJPY 63.6% (winners); AUDJPY 26.7%, USDCAD 33.3% (losers) |
| 3-axis autopsy — timeframe | N/A | Strategy does not emit a `timeframe`/`mode` field — consensus is on daily-horizon non-crypto picks |
| Loss-driver / exit-reason analysis (Kimi feedback) | OK | TP_HIT=6, SL_HIT=36, FORCE_CLOSED=42, EXPIRED=5 — **dominant exit is FORCE_CLOSED**, not SL hits; this is a TP/SL distance issue, not a directional issue |
| Cross-reference ledgers | OK | Dashboard `recent_closed` n=89; `alpha_engine/data/closed_picks.json` n=**0**; inflated-metric pattern per `cursor_audit_2026-04-13_failed_reproduction.md` |
| Deterministic-loss fast-path (WR=0% AND n>=20) | NOT MET | True WR is 51.7% (46 WON / 38 LOST / 5 EXPIRED), not 0% |
| Source file review | OK | `copy_trader_intel/non_crypto_consensus.py` — 2+ source agreement vote, already has a self-gating quality filter |

---

## What the strategy actually does

**File:** `copy_trader_intel/non_crypto_consensus.py`

Aggregates picks from 6 non-crypto sources (CTA replicator, forex copy-traders, multi-asset IG/DailyFX, commodity OKX, equity stocks, futures OKX) and emits a pick **only if ≥2 independent strategies agree on direction for the same symbol**. It already self-gates:

- `MIN_STRATEGY_TRADES=20, MIN_STRATEGY_WR=0.35`
- `MIN_SYMBOL_TRADES=30, MIN_SYMBOL_WR=0.30`

blocking strategies/symbols historically underperforming on the non-crypto ledger.

Output: `copy_trader_intel/data/non_crypto_consensus_picks.json`. Emitted picks carry `strategy = "non_crypto_consensus"` and `source_system = "non_crypto_consensus"`.

---

## Why mutation_analysis.py did not flag it

**Root cause:** `tools/mutation_analysis.py --json` defaults to reading `alpha_engine/data/closed_picks.json` — that file holds **5,705 picks but ZERO `non_crypto_consensus` entries**. The NCC closed history lives ONLY in the dashboard-side `audit_dashboard/data/dashboard_data.json → picks.recent_closed[]` (and its mirror `audit_trail/data/dashboard_payload.json`). The two ledgers are **not synchronized** for non-crypto strategies.

Secondary cause: even if NCC were in the alpha_engine ledger, `mutation_analysis.py` requires `min_trades >= 5` per bucket AND a **direction flip spread > 20pp**. NCC has LONG 55.0% vs SHORT 50.7% → spread 4.3pp → would not flag direction axis. And the strategy does not emit a `timeframe` → would not flag TF axis. Only the symbol axis would flag (USDCHF 85.7% vs AUDJPY 26.7% = 59pp spread on symbols with n<20 each — borderline).

**Action item (out of scope for this investigation):** sync NCC closed picks into `alpha_engine/data/closed_picks.json`, OR teach `mutation_analysis.py` to also load `recent_closed` from the dashboard payload.

---

## Closed-trades data summary (89 picks, dashboard `recent_closed`)

| Metric | Value |
|---|---|
| n | 89 |
| WR (status=WON) | **51.7%** (46 WON / 38 LOST / 5 EXPIRED) |
| WR (pnl_pct > 0) | **51.7%** (46/89) |
| cum_pnl | **+0.83%** (sum of pnl_pct fractions × 100) |
| mean_pnl per trade | +0.0094% |
| gross profit sum | +4.47% (46 winners) |
| gross loss sum | -3.64% (38 losers) |
| PF ≈ | **1.23** |
| max pnl per trade | +0.46% |
| min pnl per trade | -0.50% |

### Direction split

| Dir | n | WR | cum_pnl |
|---|---|---|---|
| LONG | 20 | 55.0% | +0.42% |
| SHORT | 69 | 50.7% | +0.41% |

Both sides profitable. **No inversion edge.**

### Symbol split (n ≥ 5)

| Symbol | n | WR | cum_pnl |
|---|---|---|---|
| USDCHF=X | 7 | **85.7%** | +0.54% |
| GBPUSD=X | 6 | **83.3%** | +0.20% |
| CADJPY=X | 7 | **71.4%** | +0.83% |
| EURUSD=X | 6 | **66.7%** | +0.05% |
| EURJPY=X | 11 | **63.6%** | +0.65% |
| AUDUSD=X | 9 | 55.6% | -0.68% |
| GBPJPY=X | 13 | 38.5% | +0.07% |
| USDCAD=X | 9 | 33.3% | -0.26% |
| **AUDJPY=X** | 15 | **26.7%** | -0.64% |

Natural allowlist candidate if we wanted to squeeze edge: USDCHF/GBPUSD/CADJPY/EURUSD/EURJPY (n=37, WR≈70%). Blocklist candidate: AUDJPY (26.7% on n=15, biggest drain). But with only ~0.83% total cum PnL, none of this is meaningful alpha — it's essentially a coin flip with slight positive drift.

### Asset class split

| AC | n | WR | cum_pnl |
|---|---|---|---|
| FOREX | 86 | 51.2% | +0.69% |
| COMMODITY | 3 | 66.7% | +0.14% |

### Exit reason split (loss-driver)

| Exit | n |
|---|---|
| FORCE_CLOSED | 42 |
| SL_HIT | 36 |
| TP_HIT | 6 |
| EXPIRED | 5 |

Only 6/89 closes hit TP. 42/89 are `FORCE_CLOSED` (pick timed-out or externally closed flat). The "wins" are mostly small positive drift on force-closed picks, not TP-hit wins. This means the TP/SL distances are mis-calibrated for the forex pip scale — the strategy is profitable but the execution model never lets it realize its thesis.

---

## Why the cycle10 "0% WR" number is wrong

Cycle10 analyzer used a **WR threshold incompatible with forex fractional pnl_pct units**:

- Dashboard stores forex `pnl_pct` as a **fraction** (e.g. 0.0003 = 0.03%, max observed 0.0046 = 0.46%).
- Cycle10's `cum_pnl: 0.01` ≈ our `sum(pnl_pct) = 0.0083` → confirms it's reading the fraction.
- But `WR: 0.0` only reproduces if the win threshold is `pnl_pct > 0.01` (i.e. treating the fraction as already-percent and requiring >1% per trade). Under that threshold, 0 of 89 forex picks qualify as wins — hence the spurious 0%.
- The correct threshold (`pnl_pct > 0`) gives **51.7% WR**, matching the dashboard's `status=WON` count exactly.

This is the same class of bug memory flags in `feedback_confidence_is_not_edge.md` and `cursor_audit_2026-04-13_failed_reproduction.md`: **dashboard_data.json / aggregator pipelines produce inflated or deflated metrics when unit conventions aren't harmonized across asset classes.**

---

## Recommended next action

1. **Do NOT kill.** Reject the Ollama consensus — it was acting on a corrupted metric. If you've already staged a `BLOCKED_SOURCE_SYSTEMS` diff for `non_crypto_consensus`, back it out.
2. **Fix the cycle10 aggregator** (the script that populates `mutation_candidates_strat` — not in the repo tree; likely an ad-hoc job tied to `auto: signal integrator report`) to normalize `pnl_pct` units by asset class before computing WR, OR use `status in (WON, WIN)` instead of a pnl threshold.
3. **Optional Stage-2 mutation:** Open a `non_crypto_consensus_fx5` variant with a symbol allowlist (USDCHF, GBPUSD, CADJPY, EURUSD, EURJPY) and a blocklist for AUDJPY, run SANDBOX for 20+ forward trades. Low priority — current strategy is ~break-even and not bleeding the book.
4. **Re-calibrate TP/SL distances** to match forex pip scale. 36/89 SL hits + only 6/89 TP hits + 42/89 force-closes suggests the SL is too tight and the TP is too far, relative to typical forex bar volatility.
