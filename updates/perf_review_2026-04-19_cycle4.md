# Strategy Performance Review — 2026-04-19 (Cycle 4 of 8h cron)

**Cron:** `870f36b0` (every 8h at :13 UTC)
**Data snapshot:** `dashboard_payload.json` generated 2026-04-19T19:12:31 UTC
**Inputs:** 3,500 closed picks · 41 active picks · 174 raw active · **166 tracked strategies** (92.7% coverage, +3 vs cycle 3)

---

## TL;DR — broad degradation across strategies AND symbols

1. **🔴 Mutation candidates EXPLODED 5 → 8** (+3 new). Two previously high-performing strategies have COLLAPSED:
   - `st_fear_greed_contrarian`: WR **56.6% → 26.5% → 11.0%** across cycles 2/3/4 (continuing arc)
   - `luxalgo_confluence`: WR ~50% (cycle 2) → **29.4%** (cycle 4), mean −49% across 14 symbols
   - `st_obv_support_divergence`: WR 58.9% (cycle 1) → **17.0%** (cycle 4), mean **−110%**

2. **🔴 Symbol drains EXPLODED 5 → 8.** Cross-strategy alt-coin weakness:
   - **AVAXUSDT** WR **8.9%** mean −112%
   - **ADAUSDT** WR **6.1%** mean −117%
   - SUIUSDT WR 13.0% mean −138%
   - APTUSDT WR 18.2% mean −154%
   - DOGEUSDT, XRPUSDT, OPUSDT, LINKUSDT all <25% WR

3. **🔴 FIRST flagged HC picks across all 4 cycles:** 2 on DOGEUSDT (one LONG, one SHORT) — `kalshi_mtf_consensus` SHORT (conf 0.81) and `super_signal LONG` (conf 0.99). Both fail the symbol-quality gate.

4. **✅ macd_rsi_confluence now TRACKED** (was UNTRACKED in cycles 2-3) — engineer is actioning the previously-flagged drains.

---

## 1. Strategy degradation arcs — alarming

### `st_fear_greed_contrarian` (n=408 in cycle-4 sample)

| Cycle | n | WR | mean PnL% |
|---|---|---|---|
| Cycle 2 | 454 | 56.6% | +77.1% |
| Cycle 3 | 533 | 26.5% | −37.5% |
| **Cycle 4** | **408** | **11.0%** | **−92.2%** |

This is no longer plausibly explained by sample-window shift. **Real strategy degradation.** Likely a regime shift this contrarian strategy can't navigate.

### `luxalgo_confluence` & `st_obv_support_divergence`

Both were **promotion candidates** in cycles 1-2 (top untracked high-performers). Cycle 4 reveals they've collapsed. The `recent_closed` window may be revealing a recent bad streak that was masked in earlier cycles' sample mixes.

### `copy_hl_lb_None` (the mega-drain)

Still firing: n=278, WR 32%, mean **−290%** across 95 symbols. **No engineer action yet on the `_None` serialization bug from cycle 3.** Each cycle = more catastrophic emissions.

---

## 2. Symbol drains — broad alt weakness

| Symbol | n | WR | mean PnL% | strats firing on it |
|---|---|---|---|---|
| **AVAXUSDT** | 56 | **8.9%** | **−112%** | 10 |
| **ADAUSDT** | 49 | **6.1%** | **−117%** | 9 |
| SUIUSDT | 54 | 13.0% | −138% | 7 |
| APTUSDT | 55 | 18.2% | −154% | 6 |
| LINKUSDT | 44 | 13.6% | −96% | 9 |
| OPUSDT | 46 | 23.9% | **−219%** | 4 |
| DOGEUSDT | 57 | 21.1% | −72% | 7 |
| XRPUSDT | 53 | 24.5% | −64% | 10 |

**Interpretation:** broad-based alt-coin weakness across 8 major symbols, with 4-10 strategies losing on EACH. This is a regime signal, not 8 independent symbol problems. Either:
- BTC-dominance regime that punishes alts (most strategies are LONG-biased)
- A specific time window (last few days) of alt drawdown that the rolling closed_picks sample now captures

**Recommendation:** symbol blocklist for the 4 worst (AVAXUSDT, ADAUSDT, SUIUSDT, APTUSDT) for ≥2 cycles; verify regime via BTC dominance check before lifting.

---

## 3. NEW Tracked Drain — `macd_rsi_confluence`

Cycle 2 flagged this UNTRACKED at n=59 mean −80% across 31 symbols.
Cycle 4 it's now TRACKED — sample shifted to n=49, WR 32.7%, mean −83.6% across 26 symbols.

**Engineer status:** track writer is now capturing it ✅ but no kill/mutation action has been taken. Carry-over P0 from cycle 2.

---

## 4. First Flagged High-Conviction Picks (4-cycle first)

| Symbol | Strategy | Direction | Elite | Conf | Why flagged |
|---|---|---|---|---|---|
| DOGEUSDT | kalshi_mtf_consensus | SHORT | 32 | **0.81** | Symbol WR 21% (drain) |
| DOGEUSDT | super signal (super) via claude | LONG | 20 | **0.99** | Symbol WR 21% (drain) |

**Two contradictory directions on the same drain symbol** — both with HC confidence. These are confidence-only HC (elite_score is low at 20-32), so they likely came through a confidence-floor gate without elite_score sanity check.

**Recommendation:** the active gate should now ALSO enforce a symbol-historical-WR check, not just elite_score + confidence. Specifically: if `confidence ≥ 0.80` BUT `symbol_historical_WR < 30%` (n≥30), reject. This is a single-line guard that would have blocked both these picks.

---

## 5. High-Conviction & Untracked HP Status

- HC count: **26 of 41** active (was 10 of 13 in cycle 3) — sample tripled, still 63% HC-rate
- **Untracked high-performers: 0** (was 6→2→0 across cycles). All previous high-performers have either been promoted to track OR degraded into mutation candidates.

---

## 6. Action Checklist (cycle 4)

**P0 (urgent):**
- [ ] **Investigate `copy_hl_lb_None`** — STILL EMITTING after 2 cycles of flagging. 95 symbols × −290% mean. Root-cause the `_None` parameter bug.
- [ ] **Add symbol-historical-WR guard to active gate** — first HC flag in 4 cycles is a regression (both DOGEUSDT picks)
- [ ] **Verify regime shift** — 8 symbols simultaneously drained suggests regime change, not strategy bugs. Check BTC.D, BTC 4H trend. Per `feedback_long_source_bias.md`, LONG-biased sources should auto-disable in red regimes.

**P1:**
- [ ] Symbol blocklist (≥2 cycles): AVAXUSDT, ADAUSDT, SUIUSDT, APTUSDT
- [ ] Investigate `st_fear_greed_contrarian` 56.6% → 11.0% degradation arc — kill or regime-gate
- [ ] Kill or mutate `luxalgo_confluence`, `st_obv_support_divergence` (former promotion candidates that flipped)

**Carry-over from cycles 1-3 (still pending):**
- [ ] `quan_engine_scalp` -$1.4M paper PnL
- [ ] `cta_commodity_momentum_term`, `crypto_kalman_trend_residual_reversion_v1` mutations
- [ ] `macd_rsi_confluence` mutation/kill (now tracked)

**Engineer wins:**
- [x] Track coverage maintained at 92.7% (was P0 in cycles 1-2)
- [x] `macd_rsi_confluence` now tracked

---

## Methodology + provenance

- Same as cycles 1-3
- This cycle's degradations are the FIRST evidence of broad-based market regression in this monitoring chain — worth treating as a regime signal, not just "more strategies failing"
- Snapshot saved to `tools/out/perf_review_cycle4_*.json`
- **No production strategy files modified.** Engineer review per `CLAUDE.md` mutation-before-kill rule.
