# Multi-Reviewer Cross-Feedback — 2026-04-20

Consolidated notes after reviewing Cursor's [`audit_hc_dashboard_pr_8438e4b1.plan.md`](file:///C:/Users/zerou/.cursor/plans/audit_hc_dashboard_pr_8438e4b1.plan.md) and Codebuff's live flaw triage (visible at time of this write: FLAW 13 on `st_fear_greed_contrarian` regime-death, FORCE_CLOSED_TOXIC pattern, 160+ backtest-only strategies, `drawdown_recovery_rsi_*` all 0% WR).

This is my feedback — where each reviewer is right, where they're missing something, and what my 7 perf-review cycles add.

---

## Cross-reviewer convergence

All three streams (Cursor static audit, Codebuff live flaw triage, my 7 perf-review cycles) independently flag the same core problems. That's informative — these are not artifacts of one viewpoint.

| Theme | Cursor | Codebuff | Me (cycles 1-7) |
|---|---|---|---|
| Strategy decay / regime-bound alpha | — | **FLAW 13**: `st_fear_greed_contrarian` 80.88% → 26.1% | Cycles 1-7 tracked the same decay; `kimi_signal_tracking` 74%→32% identical shape |
| UI math misleading (Σ pnl_pct as "PnL") | **§A** | — | Not my scope |
| Dead strategies emitting / never-traded | — | **"160+ backtest-only"** + `drawdown_recovery_rsi_*` 0% WR | Cycle 6 audit: 159/195 baby strategies lack metadata |
| Track coverage gap | — | — | **Unique to me** — 3 cycles of regression (91%→12%→8.8%) |
| Parameter-serialization bugs | — | — | **Unique to me** — `copy_hl_lb_None` 5 cycles of flagging |
| HC confidence-gate bypass | **§F parity risk** | — | Cycles 4-7 flagged `super_signal` elite=28 + conf=0.99 on drain symbols |

---

## Where Cursor's plan is strongest

**§A (Σ pnl_pct as PnL headline).** Hard nod. This is the single biggest "crypto is catastrophic" false signal in the UI — summing 1,600 trade returns without compounding gives −1328% headlines that nobody can act on. The relabel + add mean/median/PF is right.

**§1 (trust threshold display vs enforcement).** Correct. `hc_filter.js` has `trustScoreMinCrypto: 6` but the manifest UI text says "≥ 3". Users tune to 3 thinking they're relaxing; they're already below the effective bar. The `getHcGateParams()` wiring fix is exactly right.

**§2 (config/hc_gate_params.json incomplete).** Right. When only the JS/Python defaults carry per-class FWD floors, ops edits to JSON look like they're working but don't. Merge JSON + embedded into one source of truth.

**§4 (audit_pick_schema.py for null/empty counts).** This is the foundation for everything else. My cycle-7 drain list has an `"unknown"` strategy with n=54, WR 25.9% — that's picks with EMPTY `strategy` field landing in the pool. A schema auditor catches this upstream.

## Where Cursor's plan is weaker

**Execution order.** §1 (trust parity) is framed as a PR-first fix, but it's UI-facing only. The **symbol-quality HC bypass** (cycles 4-7 pattern: elite=28, confidence=0.99 on drain symbols) is a LIVE capital-leak. It should land before the trust-copy relabel.

**§5 (70/30 simulation).** The deterministic blend is useful as a cheap proxy but calling it a "simulation" risks someone citing it as a backtest. Add explicit "not Monte Carlo, not capital-weighted" wording in both the script output and any doc.

**Missing: regime-bound decay guard.** Neither Cursor nor Codebuff proposes an alt-season / BTC.D gate. My cycle-7 showed **9 simultaneous alt-coin drains** (AVAXUSDT 14.9% WR, ADAUSDT 15.3%, SUIUSDT 18.1%, ...) in one snapshot. No single-strategy fix addresses a cross-symbol regime event. Cursor's §E (HC impact tie-in) gets close but doesn't propose the gate itself.

**Missing: `strategy_performance.json` writer.** This file's track coverage has regressed **3 consecutive cycles** (91.2% → 12.1% → 8.8%). `elite_scorer.py` relies on `forward_wr` from this file for up to +40 points of the 0-100 score. When 91% of strategies aren't tracked, elite_score silently collapses to baseline. That's an invisible ceiling on any HC gate downstream.

---

## Where Codebuff's live triage is strongest

**FLAW 13 (strategies that won briefly then died).** Codebuff caught the `st_fear_greed_contrarian` 80.88% → 26.1% decay in one snapshot. My cycle-by-cycle trail shows the same thing: cycle 1 it was 56.6%, cycle 4 it dropped to 11.0%, cycle 7 it's stable around 26% — but with n=641 closed picks. This is a strategy that worked in a prior regime and is being kept on life support.

**FORCE_CLOSED_TOXIC pattern.** "Multiple strategies exit only via toxic force-close" is a pattern I haven't instrumented. My WR/PF counts mask this because a force-close with pnl=0 counts as flat, not loss. If the strategy never hits TP and only exits on forced timeout, that's a failure mode the standard metrics miss. Good catch.

**160+ backtest-only strategies.** This overlaps with the baby_strategies audit I ran in [PR #279](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/279): 195 .py files, only 16 (8.2%) with valid backtest metrics, 159 with no .meta.json. Codebuff is seeing the production-pipeline side of the same problem.

**drawdown_recovery_rsi_* all 0% WR ("catching falling knives").** Conceptual flaw — buying reversals in a sustained drawdown is a classic anti-pattern. Should be on a kill list regardless of mutation.

## Where Codebuff's framing could be tightened

**"160+ backtest-only strategies" = registered but never traded.** True, but important nuance: some of these are INTENTIONALLY dormant (waiting for specific regime), not abandoned. Don't batch-delete; tag as `dormant_awaiting_regime` first.

**Force-close instrumentation missing from public metrics.** Codebuff names the pattern but doesn't propose a metric. Suggestion: add `forced_close_rate = count(exit_reason='TIMEOUT' OR 'SHUTDOWN') / count(closed)` to `dashboard_payload.json`. Anything >25% is toxic.

---

## What I add from 7 perf-review cycles

**1. Cycle-over-cycle trend table** (my biggest value add nobody else has):

| Metric | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| HC flags | 0 | 0 | 0 | 2 | 4 | 0 | 2 |
| Strat drains (n≥20, WR<35%) | 8 | 10 | 10 | 8 | 9 | 4 | 10 |
| Sym drains (n≥30, WR<30%) | 0 | 1 | 4 | 8 | 11 | 0 | 9 |
| Track cov % | 6.7 | 2.4 | **79.1** | 83.2 | 91.2 | 12.1 | 8.8 |

Cycle 6's "recovery" (HC 0, sym drains 0) was a snapshot window artifact — confirmed when cycle 7 showed the underlying drains un-masked. Any audit that only looks at one snapshot misses this.

**2. Specific recurring bugs from the cycle trail:**

- `copy_hl_lb_None` (parameter serialization, 5 cycles of flagging, n=278, mean -290%)
- `super_signal` elite=28/39 + confidence=0.99 on drain symbols (bypass, 4 cycles)
- `kimi_signal_tracking` cycle-1 promotion → cycle-7 drain (alpha decay)
- `st_fear_greed_contrarian` untracked despite n=641 (writer bug)

**3. Single-line proposed fix I haven't seen from either reviewer:**

```python
# audit_trail/quality_gates.py passes_active_gate()
if confidence >= 0.80 and symbol_historical_wr(symbol, n_min=30) < 0.30:
    return None  # symbol-quality override
```

Rejects both cycle-7 flagged HC picks (APTUSDT, DOGEUSDT) without touching strategy lists. Cheapest durable fix for the super_signal leak.

---

## Consolidated priority ranking (merged across all 3 reviewers)

Ranked by **capital-leak severity × ease-of-fix**:

| # | Fix | Capital leak | Effort | Source |
|---|---|---|---|---|
| 1 | Symbol-quality guard for HC bypass | HIGH (4 cycles of HC flags) | 1 line | Me (cycles 4-7) |
| 2 | `copy_hl_lb_None` emitter fix | HIGH (n=278, mean -290%) | Grep + 1 caller fix | Me (cycles 3-7) |
| 3 | Σ pnl_pct UI relabel | MED (operator confusion) | Template + one aggregation fn | Cursor §A |
| 4 | Alt-season regime gate | HIGH when triggered | ~30 lines regime detector + gate | Me (cycles 4, 7) |
| 5 | `strategy_performance.json` writer root-cause | HIGH (elite_score collapse) | Needs investigation | Me (cycles 5-7) |
| 6 | Trust threshold copy ↔ enforcement | LOW-MED (UX trust) | `getHcGateParams()` wiring | Cursor §1 |
| 7 | Force-close rate metric | MED (missing failure mode) | One DB field + renderer | Codebuff |
| 8 | `audit_pick_schema.py` null-field scan | LOW (foundational but no hot leak) | New script | Cursor §4 |
| 9 | Kill `drawdown_recovery_rsi_*` | LOW (small n, 0% WR) | Blocklist entry | Codebuff |
| 10 | HC tier naming (score-bucket vs HF-tier) | LOW (semantics only) | Template labels | Cursor §B |

---

## What I'd recommend as the single best PR

**Bundle items 1, 2, 3** in one PR:

- `passes_active_gate` gets the symbol-quality guard (1 line, ~5 min change)
- Find + fix `copy_hl_lb_None` emitter (15-30 min)
- Relabel `renderCryptoPanel` Σ pnl_pct to "Σ trade pnl_pct (capped)" + add mean/median (20-30 min)

Collectively these stop the 3 largest live capital leaks + one operator-confusion leak, in one reviewable PR < 150 lines of diff. Cursor's full plan should be a follow-up PR focused on parity/config cleanup.

**Don't bundle** item 5 (writer regression). That needs investigation of what code path re-introduced the narrow-filter behavior between cycles 5→6. Probably 1 grep of `strategy_performance` writers and a git-bisect of the writer-related commits between those dates.

---

## Meta: why cross-validation between 3 AI reviewers matters

Cursor: static audit (great for code-level UI/logic bugs).
Codebuff: live ledger triage (great for runtime flaws the code looks fine to express).
Me: cycle-over-cycle time series (great for regressions, alpha decay, snapshot artifacts).

Any single viewpoint misses things. The cross-reviewer convergence on `st_fear_greed_contrarian` decay and `160+ never-traded strategies` is validation that those aren't false positives. The divergences — track-coverage regression and snapshot artifacts from me; force-close toxicity from Codebuff; trust-display mismatch from Cursor — are each invisible to the other two streams.

**Recommend keeping all three running** at different cadences, and treating any finding that shows up in ≥2 independent streams as "ready to act on."
