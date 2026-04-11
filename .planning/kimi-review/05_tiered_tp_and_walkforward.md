# Tiered TP + Walk-Forward Harness — Scoping Report

## Part A — Tiered TP

### A.1 Existing TP/SL Flow

**`.claude/skills/tv-paper-trade/SKILL.md`** — 6-step flow:
1. Account switch via DOM (mandatory verify L45)
2. `chart_set_symbol`
3. Set direction via `data-name="side-control-buy/sell"`
4. Set TP/SL via `ui_evaluate` JS — visible[1]=TP, visible[3]=SL — must return `"OK: TP=X SL=Y"` (L116)
5. **Side-Sanity Gate** (commit 6dc9d3a, L127): LONG → tp>entry>sl; SHORT → sl>entry>tp; ABORT if inverted
6. Execute market order — only if Step 4 + 4.5 passed
7. Post-execution audit — trigger "Protect Position" if TP/SL blank

**`tools/tv_paper_tpsl_audit.py`:**
- Reads `alpha_engine/data/tv_paper_positions_snapshot.json`
- `audit_positions()` L73 flags missing/inverted TP/SL
- Appends violators to `tv_paper_tpsl_violators.jsonl`
- Optional Redis broadcast on `bus:broadcast:log`
- Reads single `tp`/`sl` fields — **no concept of tiered TP**

### A.2 TV API Capabilities

`docs/TRADINGVIEW_MCP_GUIDE.md` and `.cursor/rules/tradingview-mcp.mdc`: ~78 tools but **no dedicated paper trading API tool**. All order placement is DOM automation via `ui_evaluate`/`ui_click`.

**Critical limitations:**
- No `place_order`, `close_partial`, `set_trailing_stop`, `set_multiple_tp` tools
- TV order panel has exactly **one TP input + one SL input** (visible[1], visible[3])
- "Close" button closes **entire position** (no qty field)
- "Protect Position" dialog edits single TP/SL pair
- `replay_trade` is bar-replay simulation only, not live paper

**TV paper trading does not natively support multiple TP levels per order.**

### A.3 Recommended Implementation

**Option (b): Split into 3 independent sub-positions.**

Reasoning:
1. Native partial close not exposed in MCP toolset
2. Three sub-positions are directly supported by existing skill flow
3. Side-Sanity Gate passes per-position independently
4. Watchdog requires zero changes — sees three clean records

**Mechanics:**
- Given entry E, R = |E−SL|:
  - Sub 1 (33%): TP₁ = E + 1R, SL₁ = SL
  - Sub 2 (33%): TP₂ = E + 2R, SL₂ = SL
  - Sub 3 (34%): TP₃ = E + 3R, SL₃ = SL (manually moved to BE after TP₁ fills)
- After TP₁ fill, agent edits Sub 2/3 SL to entry via Protect Position dialog
- Trailing on Sub 3 = periodic SL update via dialog

**Constraint:** 3× execution steps per trade. Practical for slow/high-conviction; impractical for fast scalps.

### A.4 Per-Portfolio Recommendation

| Portfolio | Balance | R:R | Tiered? | Reasoning |
|-----------|---------|-----|---------|-----------|
| SCALPER | ~$2K | 3:1 (0.5/1.5x ATR) | **No** | TP already at full target. Splitting reduces expectancy in fast moves. |
| TESTER | ~$3K | 1.5:1 | **No** | R:R too compressed for 3-tier split. |
| **TRUSTOURSCORE** | **~$90K** | **2:1 (1/2x ATR)** | **Yes** | Natural 1R/2R split. $4.5K-$9K per sub. Ideal candidate. |
| BROKIE | ~$1K | 2:1 (0.75/1.5x) | **No** | $17-$33 per sub too small to move balance. |
| **zerounderscore** | **~$100K** | **2:1** | **Yes** | Diversified book benefits from 3R+ runners. $2K-$5K per sub. |

### A.5 Smallest Patch (Concrete)

**Files to touch (3):**

1. **`.claude/skills/tv-paper-trade/SKILL.md`** — add "Tiered TP (TRUSTOURSCORE / zerounderscore only)" section (~40 lines):
   - Pre-compute SL, TP₁=E+1R, TP₂=E+2R, TP₃=E+3R
   - Execute 3 sequential market orders (33/33/34% qty)
   - Each independently passes Step 4 + 4.5
   - SL-to-breakeven edit after TP₁ confirmation

2. **`tools/tv_paper_tpsl_audit.py`** — no logic change. Optional cosmetic: add `tier` field to violation log.

3. **`alpha_engine/data/tv_paper_positions_snapshot.json` schema** — add `tier` field (1/2/3) for future progress monitoring.

**Watchdog integration:** Zero changes to `audit_positions()`. Each sub is an independent row.

**Estimated patch:** ~40 lines SKILL.md, 0 lines Python.

## Part B — Walk-Forward Harness

### B.1 Existing State

**Writer:** `alpha_engine/walkforward_validator.py:run_validation()` L273, dumps to `alpha_engine/data/walkforward_results.json` L386-387.

**Contents (read L0-80):**
- Generated 2026-04-10T21:40:07Z
- 55 strategies analyzed; 0 ELITE / 6 STRONG / 10 VIABLE / 8 MARGINAL / 31 FAILING
- Per strategy: trades, win_rate, profit_factor, sharpe, max_drawdown, p_value, sharpe_ci_low/high, wf_folds, wf_oos_wr, wf_oos_sharpe, wf_decay, wf_consistency, wf_worst_fold, perf_score, proof_score, final_score, verdict
- Example: `st_fear_greed_contrarian` 289 trades, 84.8% WR, 37 WF folds, OOS WR 82.1%, decay -0.5%, STRONG

**Consumer:** `audit_trail/dashboard_generator.py:10518-10527` loads via `_wf_lookup`, annotates picks with `wf_p_value/wf_final_score/wf_verdict/wf_oos_wr`. Template `_signalInsight` renders GOLDEN/OVERFIT badges.

**Source:** `audit_trail/data/dashboard_payload.json` → `picks.recent_closed` (L35,53 of validator).

### B.2 Gap vs True Walk-Forward

1. **Trade-count windows, not bar-count.** `train_size=20` means 20 trades, not 20 bars. Calendar-time mismatched across strategies.
2. **Dynamic window sizing.** L304: `train_size=max(10, n//4)`, `test_size=max(5, n//8)`. 37-trade strategy → train=10/test=5. Tiny variable folds overfit step parameter.
3. **No fixed 252/63 bar anchor.** Kimi spec needs calendar windows, not trade indices.
4. **PF/expectancy missing per fold.** Only at strategy level (L295-298). Per-fold has WR/sharpe/decay only.
5. **No OOS decay threshold gate.** Verdict thresholds blend perf+proof; decay alone doesn't flag.
6. **Data source mismatch.** Validator uses `dashboard_payload.json` (recent window). Kimi spec wants `dashboard_data.json` (17,014 picks, 10,825 valid).
7. **No IS-vs-OOS time-keyed table** for decay curve rendering.

### B.3 Proposed Harness Sketch

**New file:** `alpha_engine/walkforward_calendar.py` (~200 LOC)

```python
TRAIN_DAYS = 252
TEST_DAYS  = 63
STEP_DAYS  = 63   # non-overlapping
DECAY_FLAG_THRESHOLD = 0.30

def calendar_walk_forward(trades):
    """For each anchor: IS=[anchor, anchor+TRAIN], OOS=[+TRAIN, +TRAIN+TEST].
    Skip fold if <5 IS or <3 OOS trades.
    Per fold: is_wr/pf/exp, oos_wr/pf/exp, wr_decay, pf_decay.
    Slide anchor by STEP_DAYS.
    Return: folds, mean_oos_*, mean_*_decay, oos_decay_flagged, folds_detail (ISO dates)."""

def run(min_is=5, min_oos=3):
    picks = load(DASHBOARD_DATA_PATH)
    by_strat = group_by_strategy(picks)
    results = [{
        "strategy": s,
        "total_trades": len(t),
        "wf_folds": wf["folds"],
        "mean_oos_wr": wf["mean_oos_wr"],
        ...
        "oos_decay_flagged": wf["oos_decay_flagged"],
        "folds_detail": wf["folds_detail"],
    } for s,t in by_strat.items() for wf in [calendar_walk_forward(t)]]
    json.dump({...}, open(OUT_PATH, "w"))
```

Key diff: uses `datetime.fromisoformat(trade["timestamp"])` for true calendar windows.

### B.4 Integration with Dashboard

`audit_dashboard/template.html` already has `_signalInsight` tier system (L6862-6933) with GOLDEN/STRONG/WARNING/DANGER badges. The hard-coded `OVERFIT_STRATS` at L6874 is the plug-in point.

**Patch path (no new section needed):**

1. `audit_trail/dashboard_generator.py` (analogous to L10518-10527) — load `walkforward_calendar_results.json`, attach `wf_calendar_decay_flagged` and `wf_calendar_oos_wr` per pick.

2. `audit_dashboard/template.html` — add branch in `_signalInsight` (~L6908):
```javascript
} else if (p.wf_calendar_decay_flagged) {
  p._signalInsight = {tier:'WARNING', icon:'📉', label:'OOS Decay',
    detail:`Calendar walk-forward: IS WR decayed >30% out-of-sample. Mean OOS WR: ${(p.wf_calendar_oos_wr||0).toFixed(0)}%.`};
}
```

3. `audit_dashboard/hc_filter.js` — add `p.wf_calendar_decay_flagged` as filter option alongside existing `p.wf_verdict` (L328).

### B.5 Open Questions

1. **Canonical closed-pick source:** dashboard_payload.json (current) vs dashboard_data.json (Kimi spec, 17K picks)?
2. **Min folds for flagging:** Recommend ≥3 valid folds before setting `oos_decay_flagged`.
3. **Regime-conditioned decay:** Strategy decaying only in BEAR is different from universal decay. v2 scope.
4. **Replace or supplement existing validator?** Recommend parallel run for 30 days, then deprecate trade-count harness.
5. **CI scheduling:** Add to `.github/workflows/audit-dashboard.yml` alongside existing walkforward step.
