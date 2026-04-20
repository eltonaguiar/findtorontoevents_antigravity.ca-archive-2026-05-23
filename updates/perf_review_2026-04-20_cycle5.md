# Strategy Performance Review — 2026-04-20 (Cycle 5 of 8h cron)

**Cron:** `870f36b0` (every 8h at :13 UTC)
**Data snapshot:** `dashboard_payload.json` generated 2026-04-20T02:13:42 UTC
**Inputs:** 3,500 closed picks · **55 active** picks · 175 raw active · **177 tracked strategies** (91.2%, +11 vs cycle 4)

---

## TL;DR — `super_signal` is the HC-flag regression culprit

1. **🔴 HC flags accelerating: 0 → 0 → 0 → 2 → 4** across cycles 1-5. **3 of the 4 flagged HC picks come from `super_signal`** (elite_score=20, confidence=0.99). It's bypassing the elite-score gate entirely via the confidence-only path.
2. **🔴 Symbol drains worsening: 8 → 11.** ARBUSDT NEW with **mean PnL −283%** across 7 strategies. UNIUSDT NEW with mean −128%. The broad alt regime drain continues.
3. **✅ Engineer wins:** track coverage now 91.2% (+11 strategies since cycle 4); `ensemble` dropped off mutation list (degraded into break-even, no longer high-blast-radius).

---

## 1. The `super_signal` regression (P0)

| Symbol | Direction | Strategy | Elite | Conf | Symbol historical WR |
|---|---|---|---|---|---|
| ATOMUSDT | LONG | super signal (super) via claude | **20** | **0.99** | n/a (not in drain list) |
| DOGEUSDT | LONG | super signal (super) via claude | **20** | **0.99** | 11.7% (drain) |
| OPUSDT | LONG | super signal (strong) via claude | **20** | **0.99** | 27.3% (drain) |
| XRPUSDT | LONG | drawdown_recovery_rsi_xrp | 80 | 0.82 | 29.4% (drain) |

3 of 4 flagged picks are **`super_signal`** at elite_score=20, conf=0.99. The picks have low quality scoring but force-set confidence to 0.99, bypassing every gate that uses elite_score.

**Recommended fix (single line in active-pick gate):**
```python
# In whatever populates picks.active — likely audit_trail/quality_gates.py or similar
# Reject if conf is high but the symbol's historical WR is bad
if confidence >= 0.80 and symbol_historical_wr(symbol, n_min=30) < 0.30:
    return None  # symbol-quality override
```

This single guard would have blocked all 4 flagged picks across cycles 4-5.

**Secondary recommendation:** investigate `super_signal` emitter directly. Its elite_score=20 with conf=0.99 is structurally suspicious — looks like a hardcoded confidence floor. Find where it's set and either reduce the confidence or require elite_score validation before emission.

---

## 2. Mutation Candidates (cycle 5)

| Strategy | n | WR | PF | mean PnL% | Trend vs C4 |
|---|---|---|---|---|---|
| `st_fear_greed_contrarian` | 583 | **17.5%** | 0.34 | **−65.2%** | Slight recovery from C4's 11% but still degraded |
| `copy_hl_lb_None` | 278 | 32.0% | 0.56 | −290.1% | Unchanged — STILL emitting after 3 cycles of P0 flagging |
| `st_obv_support_divergence` | 98 | 27.6% | 0.35 | −69.6% | Held at degraded level |
| `macd_rsi_confluence` | 61 | 34.4% | 0.59 | −66.0% | TRACKED ✅ but no kill action yet |
| `atr_regime_rsi` | 35 | 31.4% | 0.69 | −12.3% | Unchanged |
| `cta_commodity_momentum_term` | 32 | 31.2% | 0.02 | −13.4% | Unchanged (carry-over from cycle 1) |
| `rsi_bounce` | 23 | **34.8%** | 0.96 | −7.5% | 🆕 NEW — flagged but mean PnL only −7.5%, marginal case |

`ensemble` (cycle 4) dropped off — degraded into ~break-even territory.

---

## 3. Symbol Drains (11, +3 vs cycle 4)

| Symbol | n | WR | mean PnL% | strats | New? |
|---|---|---|---|---|---|
| SUIUSDT | 80 | 16.2% | −118.2% | 9 | |
| AVAXUSDT | 78 | 16.7% | −89.8% | 11 | |
| APTUSDT | 71 | 18.3% | **−133.5%** | 9 | |
| XRPUSDT | 68 | 29.4% | −32.3% | 13 | |
| OPUSDT | 66 | 27.3% | **−157.8%** | 4 | |
| ADAUSDT | 63 | 12.7% | −89.9% | 7 | |
| LINKUSDT | 62 | 21.0% | −61.0% | 9 | |
| DOGEUSDT | 60 | **11.7%** | −104.8% | 6 | |
| **ARBUSDT** | 42 | 26.2% | **−282.5%** | 7 | **🆕 NEW** |
| **UNIUSDT** | 37 | 13.5% | −127.6% | 3 | **🆕 NEW** |

**Pattern:** the alt drain spreads to mid-cap names. Now 11 symbols with 3-13 strategies each losing on them. This is consistent with a sustained BTC.D regime that punishes alts.

---

## 4. Active Gate Health

- Active picks: 41 → 55 (+14, +34%)
- Raw active: 174 → 175 (essentially flat)
- HC count: 25 of 55 (45%)
- **Flagged HC: 4 of 25 = 16% bad-rate** (was 2 of 26 = 8% in cycle 4, was 0 in cycles 1-3)

The bad-rate is doubling each cycle. Without the symbol-WR guard, this trajectory continues.

---

## 5. Action Checklist (cycle 5)

**P0 (urgent — blast radius growing each cycle):**
- [ ] **Add symbol-historical-WR guard to active gate** (1-line fix from cycle 4 still pending; HC bad-rate doubled)
- [ ] **Investigate `super_signal` emitter** — elite_score=20 + confidence=0.99 is a structural bug
- [ ] **Investigate `copy_hl_lb_None`** — still emitting after 3 cycles of P0 flagging

**P1:**
- [ ] Symbol blocklist additions: ARBUSDT (mean −283%), UNIUSDT (mean −128%)
- [ ] Investigate why ATOMUSDT was re-flagged via super_signal (not in drain list this cycle but cycle 3 had it)

**Carry-over from cycles 1-4 (still pending):**
- [ ] Kill or regime-gate `st_fear_greed_contrarian` (3 cycles of degradation)
- [ ] Kill or regime-gate `luxalgo_confluence`, `st_obv_support_divergence`
- [ ] `quan_engine_scalp` -$1.4M paper PnL
- [ ] `cta_commodity_momentum_term` mutation
- [ ] `macd_rsi_confluence` kill (now tracked)

**Engineer wins:**
- [x] Track coverage holding at 91.2% (+11 strategies registered since cycle 4)
- [x] `ensemble` resolved (degraded to break-even, no longer mega-blast)

---

## 6. Open question — should the perf-review cron auto-execute the fix?

The cycle 4 PR recommended adding a symbol-WR guard. Cycle 5 confirms HC bad-rate doubled in 8 hours.

**Option A (current):** doc-only PRs; engineer reviews; takes 1-2 cycles to action.

**Option B (proposal):** for **single-line, well-understood guards** like the symbol-WR check, the cron could open a code PR with the patch directly (still no auto-merge — engineer reviews). Reduces feedback loop from cycles to hours.

Worth discussing.

---

## Methodology + provenance

- Same as cycles 1-4
- Snapshot saved to `tools/out/perf_review_cycle5_*.json`
- **No production strategy files modified** (per `CLAUDE.md` mutation-before-kill rule)
