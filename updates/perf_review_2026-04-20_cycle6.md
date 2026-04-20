# Strategy Performance Review — 2026-04-20 (cycle 6)

**Cycle:** 8h cron `870f36b0`, fired 12:13 UTC
**Inputs:** `audit_trail/data/dashboard_payload.json` (3,500 closed, 19 active, 9 high-conviction), `alpha_engine/data/strategy_performance.json` (178 entries)
**Previous cycles:** [#1](perf_review_2026-04-18.md) · [#2](perf_review_2026-04-19_cycle2.md) · [#3](perf_review_2026-04-19_cycle3.md) · [#4](perf_review_2026-04-19_cycle4.md) · [#5](perf_review_2026-04-20_cycle5.md)

---

## TL;DR — 3 findings

1. **HC flag regression RESOLVED, but cause is absent data, not fix.** 0 flagged HC picks this cycle vs 4 in cycle 5. `super_signal` strategy is no longer present in `recent_closed` — either emitter stopped or picks filtered out of payload. Symbol drains also vanished (0 vs 11 in cycle 5). This is a SNAPSHOT-WINDOW effect, not a structural fix. Re-verify next cycle.
2. **Track coverage REGRESSED 91.2% → 12.1%** (P0 reopened). `strategy_performance.json` now has 178 entries, 206 distinct strategies with closed history, but only ~25 overlap. Either the writer narrowed its source filter again, or normalization keys don't match the closed-pick `strategy` field. Same shape as cycle 1–2 regression.
3. **`copy_hl_lb_None` STILL emitting after 4 cycles of flagging.** n=279, WR 31.9%, PF 0.56, mean PnL −290%. 96+ distinct symbols, spread thin (no symbol has n≥10). This is a strategy-level bug not a symbol gate — `_None` in the key is the parameter-serialization smoking gun (lookback=None rendered to string). Needs emitter-side fix, not inverse or symbol-block.

---

## 1. Strategy Drain Candidates (n≥20, WR<35%)

| Strategy | n | WR | PF | mean PnL% | Action |
|---|---|---|---|---|---|
| `crypto_kalman_trend_residual_reversion_v1` | 22 | 31.8% | 0.40 | −31.4% | Mutation (single-symbol curve-fit risk per cycle 1) |
| `copy_hl_lb_None` | **279** | 31.9% | 0.56 | **−290%** | **EMITTER FIX** (see §3) |
| `cta_commodity_momentum_term` | 34 | 32.4% | **0.02** | −12.6% | Mutation (lookback window, per cycle 1) |
| `crypto_mtf_ema_slope_alignment_v1` | 29 | 34.5% | 0.85 | −6.1% | Mutation (regime gate) |

Down from 11 in cycle 5 (symbol rows removed). No new strategy-level drains introduced this cycle.

## 2. Symbol Drains (n≥30, WR<30%)

**Zero this cycle** (was 11 in cycle 5, including ARBUSDT n=42 mean −283% and UNIUSDT n=37 mean −128%).

Likely a rolling-window effect (old picks aged out of `recent_closed`). The symbol drains may reappear once more fresh closed picks accumulate — this is not evidence of a fix, just a snapshot gap.

## 3. Data-Flow Gap — P0 REGRESSED

| Cycle | Closed strats | Tracked | Coverage |
|---|---|---|---|
| 1 | 193 | 13 | 6.7% |
| 2 | 206 | 5 | 2.4% |
| 3 | 206 | 163 | **79.1%** |
| 4 | 208 | 173 | 83.2% |
| 5 | 206 | 188 | **91.2%** |
| **6** | **206** | **178** | **12.1%** |

Something regressed the writer between cycle 5 and cycle 6. Top missing strategies by sample size:

| Strategy | n closed |
|---|---|
| `copy_hl_lb_None` | 279 |
| `luxalgo_confluence` | 257 |
| `st_obv_support_divergence` | 189 |
| `non_crypto_consensus` | 80 |
| `Bollinger MR` | 69 |
| `Breakout Momentum` | 69 |
| `ensemble` | 62 |
| `st_atr_vol_breakout` | 62 |
| `kimi_signal_tracking` | 54 |
| `atr_regime_rsi` | 50 |

**Action:** Check whether the writer (likely `tools/per_strategy_scoring.py` or similar) was reverted between cycles 5 and 6. The fact that it briefly worked at 91.2% in cycle 5 means the code knows how; something changed it back.

## 4. High-Conviction Pick Health

- **Active picks:** 19 (was 13 cycle 5)
- **HC-tier (elite≥70 OR conf≥0.80):** 9
- **Flagged:** 0

Zero HC picks land on a drain strategy or drain symbol. Clean cycle — but see §5 for why this may be illusory.

## 5. Why cycle 6 looks "better" than cycle 5

Three simultaneous improvements (HC flags 4→0, symbol drains 11→0, no super_signal entries) combined with track coverage collapsing is suspicious. The most likely explanation: **the rolling `recent_closed` window is narrower this cycle** (old picks aged out, new picks haven't accumulated yet). The underlying strategies are not fixed; their exposure shrank.

- `super_signal` not appearing ≠ emitter off; could be none of its picks matured within window.
- `ARBUSDT`/`UNIUSDT` not appearing ≠ drains fixed; could be below n=30 in window.
- 0 HC flags ≠ symbol-quality guard landed; could be sample sparsity.

**Recommendation:** Do not declare victory until cycle 7 confirms the improvements hold on a fresh window.

---

## 6. DNA Mutation Proposals

### `copy_hl_lb_None` — EMITTER FIX first, not mutation

The `_None` suffix is a parameter-serialization artifact (python `None` stringified). Fix order:

1. **Find the emitter.** Grep `copy_hl_lb` across `tools/scrapers/` and `alpha_engine/`. Look for a format string like `f"copy_hl_lb_{lookback}"` where `lookback` can be `None`.
2. **Root-cause the `None`.** Either a default param is leaking through, or the lookback config is missing from the caller. Don't just filter "None" downstream — fix the caller.
3. **THEN** re-evaluate WR with proper lookback labels. The current −290% mean PnL may be concentrated in one mis-parameterized branch.

### `cta_commodity_momentum_term` — mutation (per cycle 1 proposal, still valid)

| Axis | Current | Proposed |
|---|---|---|
| Parameter sweep | likely short lookback | 6–12mo window (commodity momentum classical) |
| Regime gate | none | disable when DBC realized vol >20% |
| Symbol expansion | 2 commodities | +4–6 tickers; kill if WR<40% after n=50 |

### `crypto_kalman_trend_residual_reversion_v1` — inverse or kill

Single-symbol curve-fit risk per cycle 1. Run inverse first (68% would-be wins). If inverse <50%, kill.

### `crypto_mtf_ema_slope_alignment_v1` — regime gate

WR=34.5% with PF=0.85 is close to break-even. Add BTC 4H trend alignment filter (only take longs on green 4H, shorts on red) per [feedback_long_source_bias.md](../C:/Users/zerou/.claude/projects/e--findtorontoevents-antigravity-ca/memory/feedback_long_source_bias.md).

---

## Action Checklist

- [ ] **P0 — investigate strategy_performance.json writer regression** (cycle 5 → 6 dropped from 91.2% → 12.1%). Same writer file that fixed it between cycles 2–3.
- [ ] **P1 — find and fix `copy_hl_lb_None` emitter** (grep `copy_hl_lb`). The `_None` is the tell.
- [ ] **P2 — verify improvements on cycle 7** (symbol drains, HC flags, super_signal). If they stay at zero on a wider window, they are real.
- [ ] **P2 — propose mutations** for the 3 non-buggy drains (cta_commodity_momentum_term, crypto_kalman_*, crypto_mtf_ema_*).

---

## Methodology + provenance

- Closed-pick sample: `picks.recent_closed` from `audit_trail/data/dashboard_payload.json` (3,500 rows)
- Win definition: `pnl_pct > 0` OR `status == 'WON'`
- Mutation thresholds: per `docs/MUTATION_THREE_AXIS_PROTOCOL.md` (WR<35% & n≥20 for strategies; WR<30% & n≥30 for symbols)
- High-conviction filter: `elite_score >= 70` OR `confidence >= 0.80`
- **Nothing in this PR modifies production strategy files.** All changes require human review per `CLAUDE.md` mutation-before-kill rule.
