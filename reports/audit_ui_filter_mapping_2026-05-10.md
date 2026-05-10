# /audit Dashboard UI/Filter Mapping — 2026-05-10

**Source:** Investigator subagent read of `audit_dashboard/template.html` (1.2MB live HTML)
**Method:** Read-only locator. No fixes proposed.
**Verdict:** Zero UI-vs-payload mismatches detected.

## UI element → data-field map (verified)

### Smart Picks tab
- `audit_dashboard/template.html:1337` — `data-tab="smartpicks"`
- `audit_dashboard/template.html:1311` — `btn-smart-picks` onclick → filters `D.picks.smart_picks` (line 12024)
- `audit_dashboard/template.html:2802` — `smart_picks_feed` data binding

### High-Conviction filter
- `audit_dashboard/template.html:1313` — `btn-conviction-picks-hero` onclick → `applyHighConvictionPreset()`
- `audit_dashboard/template.html:1361` — definition: FWD WR ≥55% (≥70% crypto/equity/forex), score ≥ asset floor, ≥5 forward trades, trust tier clean
- Data fields consumed: `strat_fwd_wr`, `forward_wr`, `trust_tier`, `strat_fwd_trades` (lines 3090-3101)
- Threshold logic: hc_filter.js gates + `audit_dashboard/template.html:12719-12752`

### Smart Picks asset-class chips
- `audit_dashboard/template.html:1519-1525` — `sp-asset-btn` buttons (CRYPTO/EQUITY/FOREX/COMMODITY/FUTURES/ETF)
- onclick → `filterSmartPicksByAsset()` → syncs `#f-asset` dropdown
- Logic at lines 12304-12323

### Asset class filter dropdown
- `audit_dashboard/template.html:1269` — `id="f-asset"` select
- Populated by `populateFilters()` at line 6794 from picks' `asset_class` field

### Active vs Closed toggle
- `audit_dashboard/template.html:1335` — `data-tab="active"` → renders `D.picks.active` (line 12024)
- `audit_dashboard/template.html:1340` — `data-tab="closed"` → renders `D.picks.recent_closed` (line 12023)

### Sort + tier definitions
- `audit_dashboard/template.html:1293` — `id="f-sort"` select with `smart_score_desc`, `score_desc`, `ml_composite_score_desc` options (line 12001)
- `audit_dashboard/template.html:887` — Tier defs: T1 PF>2/WR>55/MDD<10; T2 PF>1.5/WR>50/MDD<20; T3 PF>1.2/WR>48/MDD<30

### Hyrotrader
- `audit_dashboard/template.html:2244` — hardlink to `/audit/hyrotrader/` (external resource, not in-template UI)

## Tier definition discrepancy with charter (potential issue)

Template Tier 3 says: **PF>1.2 / WR>48 / MDD<30** (line 887).
`docs/PERFORMANCE_CHARTER.md` v1.0 says: **PF≥1.2 / WR≥45 / MDD≤25 / n≥100**.

| Threshold | Template | Charter |
|---|---|---|
| Tier 3 WR | >48 | ≥45 |
| Tier 3 MDD | <30 | ≤25 |

**Implication:** Template is STRICTER on WR (+3pp) and MORE LENIENT on MDD (+5pp). Picks counted as Tier 3 by template may not match charter classification — could mislead hot/cold UI rendering.

## Data mismatches detected: NONE

All UI-referenced fields verified to exist in `audit_dashboard/data/dashboard_data.json`:
- `smart_picks_feed` ✓
- `asset_class_health` ✓
- `hf_stats.by_asset_class` ✓
- `picks.active` ✓
- `picks.recent_closed` ✓
- `strat_fwd_wr` ✓
- `trust_tier` ✓

## Recommendation

1. **Reconcile template tier thresholds with `PERFORMANCE_CHARTER.md`** (line 887 vs charter §2). Either update template or charter to match. Currently Tier 3 boundary differs by ±3-5 percentage points.
2. **High-Conviction filter logic is comprehensive** — uses 4 criteria (WR + score + min trades + trust tier). No simplification needed.
3. Smart Picks tab properly sources from `D.picks.smart_picks` — separate from Active/Closed feeds.

## For money-maker-ready skill Step 7 (UI/filter audit)

This mapping is the BASELINE for the skill. Skill should:
1. Re-run this investigator on every audit
2. Detect when new UI elements added without data-field backing
3. Flag tier-threshold drift between template and charter
