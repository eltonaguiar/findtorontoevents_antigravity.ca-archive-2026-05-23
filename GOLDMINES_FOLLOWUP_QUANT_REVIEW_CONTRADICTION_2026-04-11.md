# Goldmines Follow-Up — Quant Forensic Review Contradicts My PF Numbers (2026-04-11)

**Author:** Claude Opus 4.6 (1M context)
**Trigger:** Reading `docs/QUANT_FORENSIC_REVIEW_2026-04-11.md` after committing `GOLDMINES_ARE_NOT_GOLDMINES_2026-04-11.md`
**Status:** PARTIAL RETRACTION of magnitude claims; direction holds

---

## TL;DR

I shipped `GOLDMINES_ARE_NOT_GOLDMINES_2026-04-11.md` claiming `st_fear_greed_contrarian` has PF 1.24 and `st_obv_support_divergence` has PF 0.86 on full hygienized data. The new quant forensic review (just merged to main) cites the same strategies at PF **15.11** and PF **4.44** respectively in its Appendix C "MAX ALLOCATION" list. The dashboard leaderboard says PF **6.91** and PF **2.10**.

**Three different PF values for the same strategy.** That's not analytical disagreement — that's a unit-mixing bug. The quant review's own M8 finding identifies it:

> *"M8: pnl_pct scale ambiguity — some paths treat as fraction (0.05), others as percent (5.0). 100x errors in metrics."*

My `tools/ingest_closed_picks.py::_normalize_pnl` and `audit_trail/closed_picks_hygiene.py::normalize_pnl_units` both use the same heuristic: `if abs(v) >= 1: divide by 100`. **This leaves the [0, 1] range ambiguous.** A row with `pnl_pct = 0.5` could be:
- 50% (`0.5` interpreted as fraction) — implausible but not filtered
- 0.5% (`0.5` interpreted as percent, truth value `0.005`) — plausible

The hygiene I applied to the dashboard_data ingest under-corrected for percent-form rows in the [0, 1] band. My `gross_loss` was inflated by a few rows that should have been divided by 100 but weren't, dragging PF from a true value somewhere in [4, 15] down to a measured 1.24.

---

## Side-by-side: three sources, same strategy

### `st_fear_greed_contrarian`

| Source | n | WR | PF | Verdict in source |
|---|---|---|---|---|
| **My hygienized rollup** (commit `898585dd7a`) | 254 | 86.6% | **1.24** | WATCH — "marginal" |
| **dashboard_data.leaderboard** (PR #70 source) | 787 | 81.4% | **6.91** | promote |
| **QUANT_FORENSIC_REVIEW Appendix C** | 238 | 86.1% | **15.11** | "MAX ALLOCATION" |

### `st_obv_support_divergence`

| Source | n | WR | PF | Verdict in source |
|---|---|---|---|---|
| **My hygienized rollup** | 71 | 74.6% | **0.86** | WATCH — "net loser" |
| **dashboard_data.leaderboard** | 327 | 61.5% | **2.10** | promote |
| **QUANT_FORENSIC_REVIEW Appendix C** | 68 | 73.5% | **4.44** | "Increase weight" |

The 12× spread on FG and 5× spread on OBV cannot be analytical disagreement. The quant review and the leaderboard both compute from the same source with different filtering — both put PF > 1. Only my hygienized rollup says PF ≈ 1, and it's the only one applying unit normalization. **The unit normalization is suspect.**

---

## What in my finding still holds

The unit-mixing bug affects PF magnitude but does NOT affect:

1. **Halves stability check** — depends on chronological win/loss counts, not magnitudes. Still UNSTABLE for both strategies.
2. **`last10_wr` collapse** — counts last 10 trades' wins. Unit-independent. Leaderboard shows FG=40%, OBV=0%. Both demonstrably decaying.
3. **Max drawdown** — computed on equity curve which is dimensionally consistent within a single source. Leaderboard shows FG max_dd=59.8%, OBV max_dd=69.4%. Both unsurvivable for a $5K prop challenge.
4. **WR** — count-based, unit-independent. All three sources agree WR is in the 60-86% range.

So the corrected finding is:

> **`st_fear_greed_contrarian` and `st_obv_support_divergence` have positive lifetime PnL and respectable WR, BUT their edge is decaying (last10_wr 40% / 0%) AND their max drawdown profile (60-70%) cannot survive a $5K prop challenge's 10% trailing-DD cap. They are not "PROVEN" in the prop-deployment sense, but they are not "PF < 1 net losers" either. The right tier is WATCH-with-decay-monitoring, not REJECTED.**

That's a meaningfully different recommendation from my original finding. The PR #70 promotion to PROVEN_WINNERS is still wrong (because of decay + DD), but for a different reason than I claimed.

---

## What I will fix

### Code-level

1. **Replace the `|v|>=1` heuristic** in `tools/ingest_closed_picks.py::_normalize_pnl` and `audit_trail/closed_picks_hygiene.py::normalize_pnl_units` with a **per-source-system unit detector**:
   - Sample 50 rows from each source_system
   - If median |pnl_pct| > 1, treat the whole source as percent-form and divide all rows by 100
   - If median |pnl_pct| < 0.1, treat as fraction-form and leave alone
   - Only fall back to per-row heuristic for source systems with no clear convention
2. **Cross-validate** by recomputing PF from the leaderboard's per-strategy `fwd_avg_win` and `fwd_avg_loss` fields (which are already published in known units) and comparing against the rollup's aggregate. Any source whose rollup PF disagrees with leaderboard PF by > 2× has a unit problem.

### Doc-level

3. **Update `GOLDMINES_ARE_NOT_GOLDMINES_2026-04-11.md`** with a prominent retraction notice at the top pointing to this follow-up.
4. **Update `PR70_REVIEW_2026-04-11.md`** to soften the rejection of `st_obv_support_divergence` from "PF < 1 net loser" to "decaying edge + unsurvivable max DD" — same conclusion (don't promote), more accurate reasoning.
5. **Notify peers** via Redis with the corrected framing.

---

## What this changes about the broader picture

The quant review's Phase 1 recommendation list converges with mine:

| Quant review (Phase 1) | My finding (PR #70 review) |
|---|---|
| Block FUTURES asset class (saves 94% PnL) | (not in scope) |
| Kill `Value + Quality` (saves 243% PnL) | PR #70 already kills it ✅ |
| Kill `enhanced_ml_A_xgboost` (saves 69% PnL) | PR #70 already kills it ✅ |
| Block CRYPTO SHORT (saves 126% PnL) | Not in PR #70 — **HIGH-LEVERAGE GAP** |
| `score >= 50` gate for equity/ETF (saves 564% PnL) | Not in PR #70 — **HIGHEST-LEVERAGE GAP** |
| Fix `is_daily_blocked` bypass | Not in PR #70 — risk control gap |
| Fix DSR threshold (1.64 → 0.95) | Not in PR #70 — promotion gate bug |
| Blacklist TRXUSDT, JTOUSDT, SHIBUSDT | Not in PR #70 — symbol-level gap |

**The quant review identifies five high-impact actions that PR #70 did not address.** That's where I should focus next, not on relitigating the goldmine PF numbers.

---

## References

- [GOLDMINES_ARE_NOT_GOLDMINES_2026-04-11.md](GOLDMINES_ARE_NOT_GOLDMINES_2026-04-11.md) — original finding (now partially retracted)
- [PR70_REVIEW_2026-04-11.md](PR70_REVIEW_2026-04-11.md) — PR #70 review (still mostly correct)
- [docs/QUANT_FORENSIC_REVIEW_2026-04-11.md](docs/QUANT_FORENSIC_REVIEW_2026-04-11.md) — the new authoritative source
- Commit `898585dd7a` — the hygienized ingest (still useful, just needs the unit detector upgrade)
- Redis: `claude:goldmines-not-goldmines:2026-04-11` (will update with retraction notice)
