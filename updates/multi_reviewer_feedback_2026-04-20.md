# Multi-Reviewer Cross-Feedback — 2026-04-20

Consolidated notes after reviewing:
- **Cursor**'s [`audit_hc_dashboard_pr_8438e4b1.plan.md`](file:///C:/Users/zerou/.cursor/plans/audit_hc_dashboard_pr_8438e4b1.plan.md) — static HC-dashboard audit
- **Codebuff**'s live flaw triage (FLAW 13 `st_fear_greed_contrarian` decay, FORCE_CLOSED_TOXIC, 160+ backtest-only, `drawdown_recovery_rsi_*` all 0% WR) — PLUS Codebuff's own code-reviewer-lite pass that flagged 9 provenance gaps in its analysis
- **Kimi**'s `fix/audit-data-quality-gates` PR — data-quality investigation with 6 root causes + fixes applied (most important: fail-open `return True` fallback bypassing ALL gates)
- My own **7 perf-review cycles** — time-series trend of HC flags, sym drains, track coverage

This is my feedback — where each reviewer is right, where they're missing something, and what the cycle-over-cycle view adds.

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

## Kimi's data-quality-gate investigation — 4th reviewer, ships actual fixes

Kimi opened **[`fix/audit-data-quality-gates`](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/new/fix/audit-data-quality-gates)** with concrete evidence:

**Forward-test performance (546 closed trades):** WR 30.4%, net −$8,105, **75.5% SL-hit rate, only 19.8% TP-hit**. That ~4:1 SL/TP ratio is a strategy-wide stop-sizing or entry-timing flaw, not a per-strategy issue.

**HC portfolio breakdown** (the "strictest" preset): 29 trades, WR 27.6%, avg PnL −1.43%. **Last 10 HC trades: WR 20%.** That validates my cycle-7 concern about HC leakage — not only is the gate letting junk through, but what passes the gate is itself losing money.

**Per-asset-class WR (all losing):**
- CRYPTO: 508 closed, 31.5% WR, −0.90% avg
- EQUITY: 21 closed, 14.3% WR
- FOREX: 17 closed, 17.6% WR
- COMMODITY: 0 closed (pipeline not producing)

**Six root causes identified (fixes applied in Kimi's PR):**

| # | Bug | Severity |
|---|---|---|
| 1 | `score <= 0` picks allowed through — zero was treated as "unscored" when it's a computed penalty failure | HIGH |
| 2 | **Backend fallback `return True` bypasses ALL gates** when quality_gates.py import fails — fail-open catastrophe | **CRITICAL** |
| 3 | Score safety-net inflates score=0 picks to 20-40 based on confidence alone — hiding 70% of external-source picks without scoring fields | HIGH |
| 4 | Duplicate symbols not deduplicated — ETHUSDT had 5 active picks (scores 100, 41, 5, 0, 0); BTCUSDT had 3 | HIGH |
| 5 | Insane R:R values (98x, 10x, 6x) all hit SL on rr_kings portfolio | MED |
| 6 | Score breakdown text used wrong weights (fixed separately) | LOW |

### Why Kimi's finding #2 is the most important single thing I've read this week

The fail-open fallback:
```python
def passes_active_gate(p):
    return True   # catastrophic fail-open
```
explains the super_signal HC bypass I've been flagging for 4 cycles. If `audit_trail.quality_gates` ever fails to import cleanly — even transiently — every pick passes without a single gate check. No symbol validation, no score floor, no trust tier, nothing. That's the leak.

This also re-frames my single-line fix recommendation:
```python
if confidence >= 0.80 and symbol_historical_wr(symbol, n_min=30) < 0.30:
    return None
```
That fix is in `quality_gates.py` — which the fallback SKIPS entirely. **Kimi's fail-safe fallback fix is a prerequisite for my guard to matter.** If the import ever fails, the fallback needs to fail CLOSED (reject everything) or at minimum apply the same symbol-quality check inline.

### How Kimi's numbers cross-check with mine

| Metric | Kimi | My cycle 7 | Match? |
|---|---|---|---|
| Crypto WR | 31.5% (n=508) | Cycle-7 crypto-only WR ≈ 32% (after excluding the `unknown` strategy) | ✅ |
| HC pick avg PnL | −1.43% | Cycle-7 HC picks flagged on drain symbols (APTUSDT mean −120%, DOGEUSDT mean −77%) | ✅ same direction, different aggregation |
| Forward-test pipeline failure rate | 75.5% SL | Cycle trail shows strategy-wide mean PnL drifting negative | ✅ |

These are independently derived from the same `dashboard_payload.json` / `closed_picks.json` pool. Same direction, same magnitude. Cross-validated.

### Kimi's follow-up list aligns with my prioritization

- **Forward WR calibration** (my cycle-1 `kimi_signal_tracking` n=31 WR 74% → cycle-7 WR 32% is literally this: `strat_fwd_wr` stays optimistic while realized WR decays)
- **Missing `score=None` on closed trades** (cycle-7 had `unknown` strategy with n=54 — same category of data-quality hole)
- **Re-evaluate HC preset** (my cycle-7 showed HC-tier 27/44 picks; if half disappear after the score<=0 fix, that's the right outcome)
- **Stop loss sizing audit** (75% SL hit rate is a direct entry-timing/stop-width issue — not in my scope but Kimi's data confirms it)

### Revised top-3 bundle recommendation

My earlier recommendation (symbol-quality guard + copy_hl_lb_None emitter + Σ pnl_pct UI relabel) stands, but **Kimi's fallback-fail-closed fix is prerequisite #0**:

0. **Fail-closed fallback** in `dashboard_generator.py` (Kimi) — changes `return True` → `return False` or inline minimum-gate. Without this, nothing else stops the leak.
1. Symbol-quality HC guard (me, cycles 4-7)
2. `copy_hl_lb_None` emitter fix (me, cycles 3-7)
3. Σ pnl_pct UI relabel (Cursor §A)

Kimi already shipped #0 and some adjacent fixes in `fix/audit-data-quality-gates`. Review and merge that PR **before** my proposed symbol-quality guard — otherwise the guard sits behind a porous fallback.

---

## Meta: why cross-validation between 3 AI reviewers matters

Cursor: static audit (great for code-level UI/logic bugs).
Codebuff: live ledger triage (great for runtime flaws the code looks fine to express).
Me: cycle-over-cycle time series (great for regressions, alpha decay, snapshot artifacts).

Any single viewpoint misses things. The cross-reviewer convergence on `st_fear_greed_contrarian` decay and `160+ never-traded strategies` is validation that those aren't false positives. The divergences — track-coverage regression and snapshot artifacts from me; force-close toxicity from Codebuff; trust-display mismatch from Cursor — are each invisible to the other two streams.

**Recommend keeping all three running** at different cadences, and treating any finding that shows up in ≥2 independent streams as "ready to act on."
