# /money-maker-readyv2 — Statistical Edge Audit 2026-05-17

Data: `dashboard_data.json` (gen 2026-05-17T21:41Z, age 0.5h — fresh) +
`closed_picks.json` (8,421 resolved) via `tools/asset_class_edge_report.py`.
Companion to the auto-generated `reports/weekly_filter_2026-05-17.md`.

## Verdict

**No asset class is class-aggregate money-ready.** Verdict-grade
`asset_class_health` PFs: COMMODITY 1.17 · CRYPTO 1.28 · FOREX 0.33 ·
EQUITY 0.72 · FUTURES 0.96 · BOND/PENNY n≤1. None clears PF≥1.5.

But class aggregates **bury two Tier-1-grade per-strategy edges.** The
money-ready path is *strategy isolation*, not class-wide sizing.

## The two real edges

### COMMODITY — `cot_positioning`  ·  WR 78.2% / PF 4.64 / n=133
Best edge in the entire book. COT commercial-positioning signal. LIVE, not
blocked. Class COMMODITY PF (1.17) is dragged down by everything *around* it
— `cot_positioning` alone is Renaissance-tier.
- ¼-Kelly ≈ 15% → cap at charter max **10%/pick**.
- Caveat: not present in the current OPEN-pick set — confirm the emitter still
  runs (`project_strategy_state_2026_05_03.md` flagged "top-winners-stopped-
  emitting").

### FOREX — `cta_cross_asset_tsmom` **SHORT**  ·  WR 65.8% / PF 2.89 / n=117
Direction-split (verified vs `closed_picks.json`):
- SHORT: n=117, WR 65.8%, PF 2.89 — **edge** (quality_gates autopsy: USDJPY
  SHORT n=109 WR 71% PF 3.61 = T1).
- LONG: n=60, WR 41.7%, PF 1.07 — already BLOCKED `("FOREX","cta_cross_asset_tsmom","LONG")`, correct.
Class FOREX aggregates to PF 0.33; this one direction-strategy pair is T1.
- ¼-Kelly ≈ 11% → cap **10%/pick**. Filter: `FOREX + cta_cross_asset_tsmom + SHORT`.

### CRYPTO — watch only
`macd_crossover` PF 4.09 / WR 68.8% / **n=16** — credible shape, sample too thin
to size. The headline `ml_enhanced_*_ensemble_stack` "edges" (PF 60.5 n=31,
PF 999 n=9) are **overfit-suspect** — single-symbol micro-samples. Do not size.
Grow `macd_crossover` to n≥50, re-test.

## Bug found + fixed this run — PR #1183

`tools/edge_filter_engine_v3.py` (auto-generates the weekly real-money filter)
had **zero blocklist awareness**. The 2026-05-17 auto-filter recommended
**`cftc_cot_commercial_signal`** (51.6% of COMMODITY picks + a live OPEN pick)
— a strategy **retired 2026-05-02** per `strategy_blocklist.py::_RETIRED_STRATEGIES`.
Fix: filter all pick lists through `is_blocked_pick()` before any metric. The
genuine `cot_positioning` edge is unaffected (not blocked).

## `cftc_cot_commercial_signal` mis-ban question — resolved

`asset_class_edge_report.py` flags `cftc_cot_commercial_signal` (WR 74.8% /
PF 4.52 / n=131) as a possible mis-ban. **It is not** — the strategy's gaudy
record is a COT-row-duplication artifact on CT=F/CL=F (per the 2026-05-16
COMMODITY Phase 2-D re-audit). The 2026-05-02 retirement stands. Use
`cot_positioning` (clean) as the COMMODITY edge, not the retired duplicate.

## Success criteria — 3 / 7 met

| # | Criterion | Status |
|---|-----------|--------|
| 1 | EQUITY filter ≥5 picks WR≥55% | ❌ n=31/44, PF 0.72 — no edge |
| 2 | CRYPTO sub-class WR≥50% PF≥1.5 n≥100 | ❌ overfit-suspect or n=16 |
| 3 | COMMODITY top strategy PF≥1.5 | ✅ `cot_positioning` PF 4.64 |
| 4 | ETF n≥150 PF≥1.3 | ❌ ETF absent from `asset_class_health` |
| 5 | FOREX directional filter WR≥50% | ✅ `cta_cross_asset_tsmom` SHORT |
| 6 | BOND top strategy n≥20 | ❌ n=1 |
| 7 | Kelly sizing computed | ✅ above |

The 4 unmet fail on **data reality** (thin samples / no edge), not analysis.

## Next actions (ranked)

1. **Confirm `cot_positioning` emitter is live** — if stopped, the #1 edge is
   stranded in history.
2. **Run `money_ready_verdict.py` on COMMODITY-`cot_positioning` and
   FOREX-`cta_cross_asset_tsmom`-SHORT in isolation** — DSR/PBO/SPA. If they
   clear, they are the first real-money sizing candidates.
3. Merge PR #1183 so the auto weekly-filter stops recommending retired strategies.
4. Grow CRYPTO `macd_crossover` to n≥50, re-test.
5. EQUITY/FUTURES/BOND — accrue closed picks; no edge to size today.
