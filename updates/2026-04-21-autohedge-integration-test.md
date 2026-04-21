# AutoHedge-Style Committee Scorer — Offline Integration Test

**Author:** Claude Opus 4.7 (1M context)
**Date:** 2026-04-21
**Status:** EXPERIMENTAL — no production files changed.
**Upstream concepts:** [The-Swarm-Corporation/AutoHedge](https://github.com/The-Swarm-Corporation/AutoHedge) (1,352 stars, Python, MIT)

---

## Hypothesis

AutoHedge uses a 4-agent pipeline (Director → Quant → Risk → Execution) with each agent holding veto power before a trade executes. We currently gate with a single-stage aggregate filter (`audit_trail/quality_gates.py::passes_active_gate`). If we break our gate into independent role-based agents, we may catch failure modes that the aggregate gate misses — particularly on asset classes where the single-stage gate is poorly calibrated.

**Test:** build an offline committee scorer using only existing `dashboard_payload.json` fields (no LLM, no API calls) and backtest it against 3,500 closed picks. If committee-approved picks outperform the baseline on PF and WR, the pattern is worth production graduation.

## Implementation

`tools/autohedge_committee_scorer.py` — four pure-function agents:

| Agent | Pass criteria | Inputs |
|---|---|---|
| **Quant** | `score ≥ 50` AND composite ≥ 55 | `score`, `ml_composite_score`, `antigravity_score`, `elite_grade` |
| **Risk** | `R:R ≥ class_floor` AND `0.3% ≤ stop_dist ≤ 10%` | `risk_reward`, `entry_price`, `stop_loss`, `asset_class` |
| **Sentiment/Regime** | no direction-conflict, no RSI extreme on crypto, regime-aligned | `_direction_conflict`, `rsi_at_entry`, `regime`, `direction` |
| **Execution** | fresh pick, no degradation, conviction tier not D/E/F | `is_fresh`, `_degraded`, `hf_conviction_tier`, `_cross_feed_dup` |

Per-class R:R floors (asymmetric, matching our realized TP:SL skew):
- CRYPTO 1.8, COMMODITY 1.8, FOREX 1.5, EQUITY 1.5, FUTURES 1.5

Committee verdict: pick passes ONLY if all 4 agents pass (AutoHedge "all-or-nothing" handoff semantics).

**Unit tests:** `tests/test_autohedge_committee_scorer.py` — 21 tests, all passing (each agent tested for pass/fail, combined gate tested, backtest shape validated).

## Results — Backtest against 3,500 closed picks

### Aggregate

| Metric | Baseline (all picks) | Committee-approved | Delta |
|---|---|---|---|
| n closed | 3,500 | 341 | approval rate 9.74% |
| WR | 31.63% | **37.54%** | +5.9pp |
| PF | 0.74 | 0.59 | **−0.15** ⚠ |
| mean PnL% | −0.31% | −2.21% | worse |
| cum PnL% | −1,082% | −754% | +328pp (cut losses 30%) |

**Aggregate verdict:** mixed. WR up, but PF down because the committee over-includes high-R:R but low-probability crypto trades that compound when they lose. **Do not deploy the aggregate filter**.

### Per-asset class (the real story)

| Class | Baseline WR / PF | Committee WR / PF | Delta PF | Verdict |
|---|---|---|---|---|
| **EQUITY** | 49.85% / 1.43 | **60.87% / 2.73** (n=46) | **+1.30** | **GRADUATE** — clear edge |
| **ETF** | 48.65% / 1.03 | **66.67% / 3.69** (n=3) | **+2.66** | promising, tiny sample |
| **BOND** | 47.06% / 1.60 | (0 approved) | — | gate too restrictive |
| **CRYPTO** | 33.27% / 0.60 | 33.46% / 0.53 (n=257) | −0.07 | needs recalibration |
| **FOREX** | 25.59% / 0.93 | 34.29% / 0.38 (n=35) | **−0.55** ⚠ | actively harmful |
| **COMMODITY** | 21.44% / 0.80 | (0 approved) | — | gate too restrictive |

**Key finding:** The committee pattern genuinely surfaces alpha on equity/ETF (PF 2.73 / 3.69 on the approved subset vs. 1.43 / 1.03 baseline). This aligns with cycle-8 perf-review showing equity is the only consistently positive asset class in the pipeline.

The crypto/forex gate degrades PF because the R:R ≥ 1.8 crypto floor admits picks with wide stops that get hit by volatility before TP. **The sentiment agent's RSI-extreme and regime gates are not aggressive enough to offset this.**

## Recommendations

### P0 — Graduate EQUITY committee to production
- 46 out of 337 closed equity picks pass; those 46 have PF 2.73 (nearly 2x baseline) and WR 60.87%.
- Wire the same 4-agent gate into `audit_trail/quality_gates.py::passes_active_gate` **scoped to `asset_class == "EQUITY"`** behind an env flag `AUTOHEDGE_COMMITTEE_EQUITY_ENABLED=1`.
- Ship as shadow mode first (tags picks but doesn't reject) for 72 hours, then flip to enforce if shadow counts match backtest.

### P1 — Recalibrate CRYPTO committee before graduation
The current crypto R:R floor (1.8) + RSI-extreme gate (85/15) is too permissive. Candidate recalibrations:
- Tighten crypto R:R floor to 2.5 (filter wide-stop trap setups).
- Add time-of-day filter (drop 16-21 UTC per PR #294's extended TOD block).
- Require ML composite ≥ 50 AND elite_grade ∈ {S, A, B}.
- Re-backtest; if crypto committee PF ≥ 1.2, graduate.

### P2 — Block FOREX committee from production
Until we understand why the R:R ≥ 1.5 floor + no-RSI-extreme gate shows PF 0.38 on the approved subset (worse than baseline), the filter is actively harmful. Continue to use the existing single-stage gate on forex.

### P3 — Relax BOND and COMMODITY gates
Zero-approval rate on both is a gate-calibration bug, not a signal absence:
- Bonds have baseline PF 1.60 on n=17. Gate needs a bond-specific R:R floor (likely 1.2) because bond moves are smaller.
- Commodities have baseline PF 0.80 on n=541 but several symbols (GC=F, HG=F) are profitable — the 1.8 R:R floor kills everything. Drop commodity floor to 1.5.

### P4 — Revisit Risk-First principle
AutoHedge's architectural choice is Risk BEFORE Execution. Our committee runs Risk in parallel with Execution; we might get cleaner results (and be more faithful to the source pattern) by gating Risk first, then running the remaining 3 agents only on risk-approved picks. Follow-up test.

## Files in this PR

- `tools/autohedge_committee_scorer.py` — 200 LOC, four agents + aggregate backtester
- `tests/test_autohedge_committee_scorer.py` — 21 unit tests, all pass
- `updates/2026-04-21-autohedge-integration-test.md` — this report

**No production files modified. `audit_trail/quality_gates.py` untouched.**

## Reproduce

```bash
# Run unit tests
python -m unittest tests.test_autohedge_committee_scorer -v

# Run backtest over live dashboard payload
python tools/autohedge_committee_scorer.py audit_trail/data/dashboard_payload.json
```

Expected output: JSON with `aggregate` + `per_asset_class` sections; equity committee should show PF ≥ 2.5.

## What the AutoHedge pattern got right that we can steal

1. **Unbundled scores per dimension** — our `elite_score` collapses tech + ML + trust + confidence + forward_wr into one number. AutoHedge keeps them separate, which lets each agent independently veto. Lesson: break out `_scoreBreakdown` fields into first-class pass/fail gates.
2. **Structured JSON output** — each AutoHedge agent returns a typed record (ticker, technical_score, volume_score, trend_strength, volatility, probability_score, key_levels). Our active picks already have most of these fields but they're not gate-gated. Proposal: require each field to be non-null for production picks.
3. **Director-led handoff** — an explicit "thesis" stage before quant analysis is novel for us. We could prototype a `thesis_agent` that writes a structured rationale per pick and uses it as a sanity check (e.g., if the thesis says "breakout" but the technical score is mean-reversion, reject).

## What we're NOT copying

- **LLM-based agents at pick-emission time** — latency and cost. Offline committee pattern keeps the cost model flat.
- **Jupiter/Solana tooling** — we have our own data plumbing via Binance mirrors + CoinGecko + KuCoin + CryptoCompare per `feedback_api_failover.md`. No need to swap.
- **Exa-search sentiment** — we have LunarCrush + regime_terminal; adding another external dep is not justified.

**Nothing in this PR modifies production files.** Acceptance = engineer reviews the per-class verdicts and decides which committee variants to graduate behind env flags.
