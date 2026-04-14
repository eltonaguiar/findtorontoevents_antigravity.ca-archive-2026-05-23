# Strategy Investigation: `stocks_competition`

**Date:** 2026-04-14
**Author:** claude-tv-paper-sweep (session)
**Status:** Rehab-ruled-out. **Awaiting user sign-off for hard block** per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` escalation ladder stage 5.
**Recommendation:** Add `stocks_competition` to `BLOCKED_SOURCE_SYSTEMS` in `audit_trail/quality_gates.py` and sync the copy in `audit_dashboard/template.html`.

## TL;DR

`stocks_competition` is the largest equity source in the canonical dataset and produces **statistically-significant negative edge** (n=210 definitive-exit trades after dedup, WR 28.1%, PF 0.593, expectancy −1.54%/trade, p<0.0001). The 3-axis autopsy (`tools/mutation_analysis.py`) finds **no direction flip, no timeframe flip, and no symbol-subset with WR spread ≥30pp** — rehabilitation via the CLAUDE.md approved pathways is ruled out. This is the pattern the `STRATEGY_INVESTIGATION_BEFORE_KILL.md` document describes as a legitimate stage-5 hard-block candidate.

## Evidence

### Realized performance (canonical `dashboard_data.json:picks.recent_closed`, 2026-04-14)

Methodology: same filters as `alpha_engine/adaptive_tp_sl.py` post commit `02b0abd8`:
1. Asset class ∈ {EQUITY, STOCK, STOCKS}
2. Definitive-exit filter — exclude `TIME_EXIT`, `EXPIRED`, `FORCE_CLOSED`, `GRADE_GATE`, `ADMIN_CLOSE`, `TIMEOUT` and the same statuses on the `status` field
3. Dedupe by `(symbol, round(pnl_pct, 3))` per `analysis/duplicate_analysis_results.md`

| Stage | n |
|---|---|
| Raw `stocks_competition` equity picks in `recent_closed` | 310 |
| After definitive-exit filter | 211 |
| After dedupe | **210** |

| Metric | Value | Interpretation |
|---|---|---|
| Win rate | **28.10%** | 21.9pp below 50% coin-flip |
| Avg win | +7.98% | Tail-heavy winners |
| Avg loss | −5.25% | Symmetric-ish losers |
| Win:loss ratio | 1.52 | Insufficient to offset low WR |
| Profit factor | **0.593** | Losers outweigh winners by ~70% |
| Expectancy | **−1.54% / trade** | Pure bleed per position |
| Binomial z (vs 50%) | −6.32 | Far left tail |
| Binomial p-value (2-sided) | **< 0.0001** | Not noise. Real negative edge. |

**Comparison with context:**
- Platform baseline (all sources, same filter, n=2686): WR 45.6%, PF 1.26, expectancy +0.25% — the platform overall has positive edge.
- `stocks_competition` is **17.5pp below baseline WR** and PF **0.593 vs 1.26**.
- Co-located equity source `kimi_riseoftheclaw` (n=202): WR 43.07%, PF 1.023 — practically zero. Not a useful counterfactual since it's also weak, but at least not significantly negative.

### 3-axis autopsy (per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`)

Ran `tools/mutation_analysis.py --json reports/closed_picks_canonical_2026-04-14.json --min-trades 30` on the canonical dataset. Full report: `reports/mutation_analysis_2026-04-14.txt`.

| Axis | Finding for `stocks_competition` |
|---|---|
| **1. Direction flip** (same strategy LONG vs SHORT) | Not listed — insufficient trades on both sides to suggest inverse rehab |
| **2. Timeframe flip** | Not listed — no timeframe variance exploitable |
| **3. Symbol variance** (WR spread ≥30pp) | **Not listed** — WR is uniformly low across symbols, no allowlist-able subset |

Two other sources DID appear in the symbol-variance report:
- `claude_gainer_st` — 44pp spread (winners SOL/ARB/XRP/UNI, losers ATOM/LTC/DOT) — actionable as a symbol allowlist mutation
- `multi_asset_copytrader` — 32pp spread across forex pairs

`stocks_competition` being absent from all three sections means it is **uniformly negative across the axes the protocol checks for rehabilitation.** It is not a misapplied winner.

## Why a hard block is appropriate here

Per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` section "When hard block is still appropriate":

> - Sustained negative edge **after** documented rehab attempts (or explicit user sign-off).
> - Data-quality disasters (phantom symbols, redenomination bugs) — see symbol blocklists separately from strategy blocks.
> - Compliance / vendor TOS.

This case matches the first criterion: sustained negative edge at n=210 with p<0.0001, and the protocol-prescribed rehab paths (direction/timeframe/symbol) all ruled out.

## What I did NOT do (intentionally)

1. **Did not add `stocks_competition` to `BLOCKED_SOURCE_SYSTEMS`.** CLAUDE.md requires user sign-off, and unilaterally killing a strategy violates the "tread lightly" principle even when the evidence looks clear.
2. **Did not touch `audit_dashboard/template.html`'s `BLOCKED_SYSTEMS`** — must be done atomically with the Python-side block when the time comes.
3. **Did not run `alpha_engine/dna_mutation_engine.py`** or similar mutation generators. The 3-axis autopsy found nothing to mutate from; generating `inverse_*` / `_mut_*` candidates without a signal to preserve would be noise.

## Proposed change (for user approval)

```python
# audit_trail/quality_gates.py — BLOCKED_SOURCE_SYSTEMS entry
BLOCKED_SOURCE_SYSTEMS = {
    # ... existing ...
    "stocks_competition",  # 2026-04-14 audit: n=210 WR 28.1% PF 0.593 p<0.0001,
                           # 3-axis autopsy ruled out direction/timeframe/symbol rehab.
                           # Investigation: docs/strategy_audits/stocks_competition_2026-04-14.md
}
```

Plus the matching entry in `audit_dashboard/template.html`'s `BLOCKED_SYSTEMS` set.

## If user says "go" — execution checklist

1. Read current `BLOCKED_SOURCE_SYSTEMS` in `audit_trail/quality_gates.py`, verify `stocks_competition` not already present.
2. Read current `BLOCKED_SYSTEMS` literal in `audit_dashboard/template.html`, verify same.
3. Edit both in a single commit with message `feat(block): hard-block stocks_competition (n=210, WR 28.1%, rehab ruled out)`.
4. Reference this doc + the mutation report in the commit body.
5. Do NOT run any dashboard generator — `template.html` is the source, `index.html` is auto-generated.
6. Push to `chore/md-review-scan-pass-1`.

## Open question for peers

If any peer thinks `stocks_competition` deserves a rehab pathway not captured by the 3-axis autopsy (e.g., regime-gated, sector-rotation-gated, time-of-day-filtered), please flag it on the Redis bus or amend this doc. The kill decision is not urgent — the strategy is blocklisted at the symbol level via today's `non_crypto_policy` audit for `NYSE:T`, and no new `stocks_competition` picks are reaching the paper book until this is resolved.

## Related artifacts

- `reports/mutation_analysis_2026-04-14.txt` — full 3-axis autopsy output
- `reports/system_symbol_matrix_2026-04-14.csv` — per-(system, symbol) WR/trade matrix
- `reports/closed_picks_canonical_2026-04-14.json` — dataset snapshot used for this analysis (extracted from `audit_dashboard/data/dashboard_data.json:picks.recent_closed`)
- `analysis/duplicate_analysis_results.md` — dedup methodology reference
- `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` — escalation ladder this doc follows
- `docs/MUTATION_THREE_AXIS_PROTOCOL.md` — axis definitions
- Commit `02b0abd8` — `adaptive_tp_sl` canonical-dataset + definitive-exit filter fix that established the methodology
