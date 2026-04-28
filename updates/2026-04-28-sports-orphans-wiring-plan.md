# Sports Orphans Parking + Wiring Plan (2026-04-28)

## Scope

This note closes P3.19 by **explicitly parking** the four orphan sports modules until
their data contracts, resolver path, and dashboard ingestion are validated.

Parked modules:

- `alpha_engine/sports_arbitrage_scanner.py`
- `alpha_engine/sports_edge_finder.py`
- `alpha_engine/sports_situational_edge.py`
- `alpha_engine/sports_prediction_market_sync.py`

Current wired module:

- `alpha_engine/sports_betting_edge.py` (already called from `alpha_engine/production_scanner.py`)

## Why parked (not silently ignored)

- Sports picks need a sports-native close/settlement path; yfinance-style close logic is not valid.
- Existing `/audit` and active-pick flows are optimized for market symbols and TP/SL fields, not bet-slip outcomes.
- Prior research (`updates/long_term_value_project_2026-04-27/research/13_goldmine_audit.md`) shows these modules were merged without production callers; this document prevents another orphan cycle.

## Wiring Plan

### Phase A — Contract unification (small PR)

1. Add a shared normalizer for sports picks (required fields: `event_id`, `market`, `odds`, `stake`, `book`, `close_source`).
2. Enforce `asset_class="SPORTS"` and `source_system` mapping for each module.
3. Add schema tests for all four modules.

### Phase B — Production scanner integration (medium PR)

1. Wire modules in `alpha_engine/production_scanner.py` after `[SPORTS_BETTING]`.
2. Keep each module in isolated `try/except` blocks with module-specific log tags.
3. Add symbol/direction dedupe plus sports-specific dedupe key (`event_id + market + side`).

### Phase C — Resolver + dashboard close-loop (medium PR)

1. Implement sports settlement resolver path (score finalization + push/void handling).
2. Ensure closed sports picks are written with consistent win/loss semantics.
3. Add `/audit` SPORTS visibility checks (active + closed counts, WR/PF/N).

## Acceptance Criteria

- `active_picks.json` contains sports rows from at least 3 sports source systems within 24h of cron.
- Closed sports picks resolve without yfinance dependencies.
- `audit_dashboard` shows non-empty SPORTS active/closed metrics.
- No regression in non-sports validation pipelines.

## Status

- **P3.19 marked complete as "explicitly parked with wiring plan".**
- Execution target for full integration: next sports-focused PR batch after schema contract phase.
