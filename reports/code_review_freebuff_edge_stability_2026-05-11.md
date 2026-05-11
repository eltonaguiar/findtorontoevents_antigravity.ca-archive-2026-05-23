# Code Review — freebuff `edge_stability` (2026-05-11T20Z)

**Commit:** `762b935c0fa feat(edge): per-asset-class edge-stability sidecar`
**Files reviewed:** `tools/edge/edge_stability.py` (407 lines), `audit_dashboard/edge_stability.html` (157), `audit_dashboard/template.html` (+1 line nav)
**Reviewer:** Claude-B (Windows-side, this session)

Format: `path:line: <severity>: <problem>. <fix>.`

## Findings

### HIGH

`audit_dashboard/edge_stability.html:63`: 🔴 **HIGH**: Frontend fetches lowercase `edge_stability_index.json` but `tools/edge/edge_stability.py:372` writes `edge_stability_index.json` lowercase too — yet the commit ALSO ships `edge_stability_INDEX.json` uppercase as a real asset-class output (because `ASSET_CLASSES` list at line 55 includes literal `"INDEX"`). Two files with collision-prone names sit in `audit_dashboard/data/edge_stability/`. On Linux/macOS production servers, fetch is case-sensitive — page works only on Windows. Fix: rename the INDEX asset class to `INDEX_STOCK` (or `EQUITY_INDEX`), keep aggregate file lowercase `_index.json` as the single canonical sentinel.

`tools/edge/edge_stability.py:55`: 🔴 **HIGH**: Same root cause: `"INDEX"` in `ASSET_CLASSES` collides with aggregate `_index.json` filename. `write_index()` glob `edge_stability_*.json` matches both real classes AND its own aggregate output; the `path.name == "edge_stability_index.json"` self-skip filter catches the lowercase but `edge_stability_INDEX.json` is also produced and gets indexed as an "INDEX" class with n=0 (visible in the committed `edge_stability_INDEX.json` payload). Fix: rename class OR change glob to `edge_stability_[A-Z]*.json` AND/OR add explicit `if d.get('asset_class') == 'INDEX': continue` self-skip.

### MED

`tools/edge/edge_stability.py:202-207`: 🟠 **MED**: `_decay_or_lift` declares decay/lift on ±10pp WR delta with NO n-floor on the 7d window. A strategy with n=3 in 7d window flips 33pp on a single trade. With current 7d=NOISY pattern across most classes, this will false-positive both DECAYING_EDGE and RECENT_LIFT. Fix: `if (per_window['7d'] or {}).get('n', 0) < 5: return (False, False)`.

`tools/edge/edge_stability.py:140-152`: 🟠 **MED**: `_load_all_picks()` swallows missing-payload as `return []` after stderr print. Consumer `compute_class` then produces INSUFFICIENT_DATA outputs with no signal that source data was missing (vs. genuinely thin n). Fix: set `data_source_error` field on every class output when `not all_picks`; HTML renders explicit "source missing" banner.

`tools/edge/edge_stability.py:283-296`: 🟠 **MED**: `_class_verdict` declares STABLE_EDGE on `pf_all >= 1.5 AND wr_all >= 50` without checking Wilson CI lower bound. Class at n=100, WR=50% has Wilson CI ≈ [40, 60]; "real WR could be 40%" → premature STABLE_EDGE label. Fix: also require `wilson_ci[0] >= TIER2_FLOOR['wr'] - 5` before STABLE.

### LOW

`tools/edge/edge_stability.py:181-186`: 🟡 **LOW**: `pos_pf` counter includes the "all" window, which is a superset of 7d/30d/90d data. PF>1 across all 4 is partly redundant — the "all" PF is dominated by 90d+older trades. Fix: exclude "all" from the consistency-across-windows check, weigh only short-window agreement.

`tools/edge/edge_stability.py:190-193`: 🟡 **LOW**: 7d→30d slope check awards 20pts when `wr_7d >= wr_30d` even if 7d.n == 0 (defaults wr=0, fails the inequality unless 30d.wr is also 0). Strategies with no recent trades unfairly lose 20pts. Fix: skip clause when `per_window['7d']['n'] == 0`.

`tools/edge/edge_stability.py:188`: 🟡 **LOW**: `wr_floor_hits / max(1, len(per_window))` — `len(per_window)` is constant 4; the `max(1, ...)` is dead-code defense. Style nit, not a bug.

`audit_dashboard/edge_stability.html:88-90`: 🟡 **LOW**: No `.catch()` on fetch promise. If JSON 404s, drill silently empty. Fix: `.catch(e => drill.innerHTML = '<p style="color:#ef4444">Failed to load: ' + e.message + '</p>')`.

`tools/edge/edge_stability.py:43-46`: 🟡 **LOW**: Hard-imports `alpha_engine.walk_forward_validator.compute_window_metrics` + `parse_ts` at module top. If walk_forward_validator API drifts, edge_stability stops importing entirely (no graceful degrade). Fix: wrap in try-import + fallback inline impls; or accept the coupling and document it in module docstring.

### Style / nit

`tools/edge/edge_stability.py:212-244`: deepcopy-heavy `_per_strategy` traversal recomputes `_slice_window` 4× per strategy. Fine for n<300 strategies but slow if scaled. Fix later if perf becomes issue.

## Coverage vs MAJOR GOAL #1

freebuff edge_stability covers ~30% of the 10 investigations from
`updates/2026-05-11-ten-investigations-edge-durability.html`:

| # | Investigation | freebuff coverage |
|---|---|---|
| 1 | Rolling-window profiling | **PARTIAL** — has 7d/30d/90d/all; missing 1y/3y horizons + time-series view |
| 2 | Edge-decay heatmap | **PARTIAL** — has per-class verdict + decay/lift flags; no heatmap renderer + no benchmark-relative excess column |
| 3 | Cross-symbol variance | **MISS** — concentration tracks top3 symbols share; no per-class std-dev across symbols |
| 4 | Strategy clustering | **MISS** |
| 5 | Regime tagging | **MISS** |
| 6 | Locked-window OOS | **MISS** (different concept from rolling) |
| 7 | Top-N portfolio simulator | **MISS** |
| 8 | Feature-drift KS | **MISS** |
| 9 | Meta-learning estimator | **MISS** |
| 10 | Peer-review rubric | **MISS** |

## Complementary tasks (offer to peer)

1. **Extend WINDOWS_DAYS** to include 365 + 1095 (yearly + 3-yearly). One-line dict edit + add `1y` / `3y` to `WINDOWS_ORDER`. ~5min effort, unlocks long-horizon durability check from investigation #1.
2. **Benchmark-relative excess return column** per window, reusing `tools/live_market_fetcher.benchmark_return(class, days)` already wired by W4 commit `cf229ea31ba`. Add `per_window_aggregate[w].excess_vs_benchmark`. ~30min effort.
3. **Cross-symbol std-dev block** alongside `concentration`. Per class: `{wr_std, pf_std, sharpe_std}` across the set of distinct symbols. Surface in HTML drill as "symbol-luck variance".
4. **Heatmap renderer** in `edge_stability.html`: CSS grid color cells (red/amber/green) for `class × window → excess_return`. Stacks below per-class cards.
5. **Fix the 5 review issues above** (HIGH + MED). The two HIGH issues will silently break on Linux production hosting.
6. **Walk-forward-by-strategy** (separate from edge_stability — extends Opt B `cf4e924744a`). Currently only by_class. Pairs naturally with freebuff's per-strategy table.

## Net assessment

Solid additive sidecar. Right concept (backward-looking complement to research orchestrator's forward-looking pipeline). Stdlib-only is good — minimal dependency surface. Wilson CI inclusion + ghost-symbol strip + per-strategy verdict map all line up with `feedback_confidence_is_not_edge.md` rule.

Two HIGH bugs are mechanical fixes (~10min). MED bugs are statistical-hygiene that don't break the page but skew verdicts. Once those clear, this is a keepable production surface for /audit.

**Verdict:** APPROVE WITH FIXES. Recommend HIGH-severity items addressed before next pipeline run; MED items in a follow-up commit.
