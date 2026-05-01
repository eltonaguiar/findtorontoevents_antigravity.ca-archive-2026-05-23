# B2 Multi-AI Feedback — claude-internal — 2026-04-30

> Note: External AI review (FreeBuff/Codebuff/DeepSeek/Grok/Gemma4/Copilot) could not
> be performed in this sandboxed autonomous-loop environment. This document records
> an internal review using the same 5-question template from §5.

## A. Confirmed assumptions

1. **File paths correct.** `audit_trail/dashboard_generator.py` is the sole assembler of
   `payload` that gets serialized to `audit_dashboard/data/dashboard_data.json` and
   injected into `template.html`. Adding `payload["summary"]["class_tf_grid"]` here is
   the right hook. `audit_dashboard/dashboard_enhancements.js` is the right file for
   the render — it is explicitly never touched by the generator (see its own header
   comment: "NEVER touched by the generator, so everything here persists across deploys").
   Line 14363 (just before `_sanitize_for_json`) is the correct insertion point.

2. **`trade_timeframe` field is correct.** Active picks carry `trade_timeframe` (not
   `timeframe`) assigned by `cross_aggregation.timeframe_classifier.classify_timeframe`
   at pick-creation time (line 6628). Values confirmed from live data: SWING (30),
   INTRADAY (3), POSITION (2). SCALP picks exist in the classifier mapping.

3. **Asset class field is `asset_class`.** Active picks carry `asset_class` (CRYPTO,
   EQUITY, FOREX, confirmed from live `dashboard_data.json`). BOND picks exist per
   `_NC_ASSET_CLASSES` at line 4832.

4. **Wire-Up Rule check.** B2 adds `class_tf_grid` to the existing payload — it is
   wired into `payload["summary"]` which is already a production path. The JS reads
   from `window.DASHBOARD_DATA.summary.class_tf_grid` which is populated every time
   the generator runs. Wire-Up Rule: **satisfied** (production caller: the dashboard
   generator's own `generate()` function).

5. **Risk is LOW.** The aggregation is read-only (counts from active picks). The JS
   render is purely additive (injects new DOM after existing elements). No scoring,
   gating, or pick-path changes.

## B. Surfaced contradictions / blockers

1. **`timeframe` vs `trade_timeframe` field name.** Picks in `active_picks.json`
   (158 raw picks) have neither field set, but `dashboard_data.json` active picks
   (35 picks after scoring/quality gates) DO carry `trade_timeframe`. The grid function
   must use `trade_timeframe` (not `timeframe`) and fall back to `SWING` when absent.
   This is safe — `SWING` is the existing `tier` default at line 2291.

2. **No `BOND` asset class in current active picks.** Live data shows only CRYPTO,
   EQUITY, FOREX in active picks. The grid must handle empty rows gracefully — showing
   0 in all BOND cells with the `⚠ empty lane` indicator. This is the correct behavior.

3. **B3 dependency.** B3 (freshness watchdog `empty_timeframe_lanes`) needs the
   `empty_lanes` list that B2 computes. The B2 implementation should export
   `empty_lanes` in the `class_tf_grid` payload key so B3 can consume it without
   recomputing. This is a pre-emptive wiring that B3 will rely on — no action needed
   in B2 beyond including `empty_lanes` in the payload dict.

4. **Playwright test note.** A full Playwright snapshot requires a running browser
   with a rendered dashboard. In this autonomous-loop environment, Playwright cannot
   run. The PR should ship a pytest unit test for the aggregation (runnable offline)
   and reference the existing `tests/audit_dashboard_quality.spec.ts` as the
   integration test surface that a human reviewer can run against staging.

## C. Recommended deltas

- Include `empty_lanes` in the `class_tf_grid` payload dict (list of
  `{asset_class, timeframe}` dicts for cells with 0 active picks). This pre-wires
  the B3 interface.
- The JS render should use `htmlEscape()` on all user-data values (already available
  in `dashboard_enhancements.js` at line ~26).
- Order asset-class rows as CRYPTO → EQUITY → FOREX → BOND (descending current
  activity) for best UX.
- Zero cells: use a ⚠ unicode char + `title` attribute tooltip reading
  "Empty lane: no active {asset_class} {timeframe} picks". No external tooltip
  library needed.

## D. Net verdict

**Ready to ship.** All file paths confirmed. Wire-Up Rule satisfied. Risk confirmed LOW.
Test plan: pytest unit test for aggregation + existing Playwright spec for human
staging smoke. No blockers.
