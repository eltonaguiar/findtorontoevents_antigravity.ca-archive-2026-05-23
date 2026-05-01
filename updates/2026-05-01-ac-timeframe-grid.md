# Asset-Class × Timeframe Grid Panel (B2)

**Date:** 2026-05-01  
**PR:** feat/ac-timeframe-grid-2026-05-01  
**Risk:** LOW — additive panel, no scoring or gate logic changed

## What shipped

A new "Active Picks: Asset-Class × Timeframe" heatmap table on the `/audit`
dashboard that answers the question **"which (asset class, hold-duration) lanes
are covered right now?"**

### Columns

| Symbol | Meaning |
|---|---|
| SCALP | Hold < 4h |
| INTRA | Hold 4-24h |
| SWING | Hold 1-7d |
| POS | Hold 7d+ |
| ? | No timeframe classified yet |

### Empty-lane signalling

Zero-count cells render a red `⚠` with an accessible `aria-label` tooltip
("⚠ Empty lane: no active {CLASS} {TF} picks"). This immediately surfaces
coverage gaps without requiring manual inspection.

### UNKNOWN % banner

If >20% of active picks have no timeframe classification (expected while V2
verification is pending), a yellow info line explains the gap and notes it
will resolve on the next dashboard cron.

## Files changed

| File | Change |
|---|---|
| `audit_trail/dashboard_generator.py` | New `_compute_ac_timeframe_grid(active_picks)` helper (48 lines) + payload key `picks.ac_timeframe_grid` set just before JSON sanitization |
| `audit_dashboard/dashboard_enhancements.js` | New `renderACTimeframeGrid(D)` function (Feature 4); called from `initEnhancements()`; added to cleanup list |
| `tests/test_dashboard_asset_class_timeframe_grid.py` | 10 unit tests for the aggregation helper — all passing |

`template.html` is NOT modified — the enhancement JS injects the panel after
`enh-time-window-leaderboard` using the existing `insertAdjacentHTML` pattern.

## Verification

After the next dashboard cron rebuilds `audit_dashboard/data/dashboard_data.json`,
the `/audit` page will show the grid with live counts. With the current payload
(21 active picks: SWING×15, INTRADAY×4, POSITION×2, all CRYPTO or EQUITY), the
expected render is:

```
Asset Class | SCALP | INTRA | SWING | POS | ?  | Total
CRYPTO      |  ⚠   |   4   |  13  |  0  | ⚠  |  17
EQUITY      |  ⚠   |   0   |   2  |  2  | ⚠  |   4
```

(Exact numbers shift each hour as picks open/close.)

## Wire-Up Rule

B2 is a read-only dashboard panel. It reads `payload["picks"]["active"]` and
emits a new key `payload["picks"]["ac_timeframe_grid"]`. No new integration
module, no external-library binding. Wire-Up Rule does not apply.

## Source

Pre-implementation review: `reports/feedback/B2-claude-loop-2026-05-01.md`
and `reports/feedback/B2-self-review-codebuff-proxy-2026-05-01.md`
