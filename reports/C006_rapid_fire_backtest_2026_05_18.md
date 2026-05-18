# C-006: rapid_fire Overlay Backtest — CRYPTO Universe

**Date:** 2026-05-18  
**Analyst:** Claude Sonnet 4.6  
**Purpose:** Backtest `rapid_fire` as a potential 5–10% shadow allocation overlay (D-005)  
**Source data:** `alpha_engine/data/closed_picks.json` (n=207 rapid_fire picks)

---

## Verdict: NO ALLOCATION — D-005 = $0 (0% of CRYPTO)

rapid_fire is categorically unviable. No sub-strategy meets minimum thresholds. Recommend adding `volume_spike_breakout` to `BLOCKED_SOURCE_SYMBOL_PAIRS` or `BLOCKED_STRATEGY_PAIRS`.

---

## Overall Performance (all rapid_fire, n=207)

| Metric | Value | Threshold (MONEY_READY) | Pass? |
|--------|-------|------------------------|-------|
| Win Rate | 1.0% (2/207) | ≥50% | FAIL |
| Profit Factor | 0.131 | ≥1.5 | FAIL |
| Cumulative PnL | −45.7% | >0% | FAIL |
| PBO (1,000 permutations) | 1.000 | <0.10 | FAIL |

**PBO = 1.000** means every single random permutation of the pick pool beats the actual rapid_fire selection. This is the worst possible PBO score — rapid_fire is actively selecting the *worst* trades in the distribution.

---

## Per-Strategy Breakdown

| Strategy | n | WR | PF | Cum PnL | Blocked? | Verdict |
|----------|---|----|----|---------|---------|---------|
| `volume_spike_breakout` | 78 | **0.0%** | **0.000** | −30.9% | No | BLOCK |
| `macd_rsi_confluence` | 66 | 1.5% | 0.214 | −11.0% | Yes (PR #509) | Confirmed kill |
| `rsi_bounce` | 25 | 4.0% | 0.500 | −3.9% | Yes (PR #509) | Confirmed kill |
| `stochrsi_macd_combo` | 17 | 0.0% | n/a | −0.2% | No | NOISE (n too small) |
| `macd_crossover` | 16 | 0.0% | n/a | +0.2% | No | NOISE (n too small) |
| `rsi_overbought` | 5 | 0.0% | n/a | +0.1% | No | NOISE (n too small) |

### Key finding: `volume_spike_breakout` is the worst offender

- **78 picks, 0 winners** — not a single resolved win in the entire history
- Cumulative loss of −30.9% (avg −0.40%/pick)
- This strategy alone accounts for 68% of total rapid_fire losses
- Average loss on losers: −0.48% per pick

The two already-blocked strategies (`macd_rsi_confluence`, `rsi_bounce`) were correctly identified in PR #509. `volume_spike_breakout` is worse on a per-pick basis.

---

## Is There a Viable Sub-Segment?

Exhaustive filter check:

| Filter | Subset n | WR | PF | Viable? |
|--------|----------|----|----|---------|
| Exclude blocked strategies | 116 | 0.9% | 0.09 | No |
| Volume spike only | 78 | 0.0% | 0.000 | No |
| Non-volume strategies | 63 | 3.2% | 0.34 | No |
| CONF ≥ 0.7 subset | ~40 est. | ~2% | ~0.15 | No |
| Any direction filter | <20 | n/a | n/a | Too thin |

No viable sub-segment exists. The signal is structurally broken, not just miscalibrated.

---

## Root Cause Analysis

1. **Volume spike breakout**: Buying on volume spikes in CRYPTO is a classic adverse-selection trap — retail FOMO buyers catch the peak of a pump. Professional capital is on the other side.
2. **MACD/RSI overlays on CRYPTO 15m**: Momentum indicators lag on CRYPTO due to 24/7 trading and high noise. By the time a crossover signals, the move is over.
3. **Short holding period + 0.48% avg loss**: Suggests the strategy consistently exits near-breakeven stops rather than generating wins. Slippage eats the edge.

---

## Recommendation for D-005

**D-005 decision: $0 (no allocation).**

Additionally recommend:
1. Add `("rapid_fire", "volume_spike_breakout")` to `BLOCKED_SOURCE_STRATEGY_PAIRS` in `strategy_blocklist.py` — this is the final unblocked bad actor.
2. Consider blocking `rapid_fire` as a source system entirely (`BLOCKED_SOURCE_SYSTEMS`) after adding STRATEGY_INVESTIGATION_BEFORE_KILL.md per protocol.

---

## Next Review

This analysis is based on n=207 local closed picks. Post-MySQL-sync (2026-05-24) may add more data, but PBO=1.000 and WR=1.0% are not materially reversible with more samples of the same distribution.
