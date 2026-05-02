# B20 — Wire penny_picks feed into JSON_PICK_SOURCES (2026-05-02)

## What

Registers `findstocks/portfolio2/data/penny_picks_latest.json` as a new
`penny_screener` source in `audit_trail/dashboard_generator.py`'s `JSON_PICK_SOURCES`.
Also extends `_extract_picks()` to recognise the `top_picks` key used by this file.

## Why

`penny_picks_latest.json` is emitted fresh daily (weekdays, 12:00 UTC) by
`.github/workflows/penny-stock-picks.yml` but was **not registered** in
`JSON_PICK_SOURCES` — meaning the 20 top penny-screener candidates never
reached the audit dashboard for track-record accrual.

This is a clean wiring opportunity identical in pattern to:
- PR #544 (tradingagents → `tradingagents_picks.json`)
- PR #546 (skyrocket_detector → `skyrocket_picks.json`)
- PR #582/B28 (ueps → `ueps_picks.json`)

## Changes

| File | Change |
|------|--------|
| `audit_trail/dashboard_generator.py` | Add `"top_picks"` to `_extract_picks()` key list; add `penny_screener` to `JSON_PICK_SOURCES` |
| `tests/test_penny_picks_wireup.py` | 14 new tests (registration, key extraction, field normalization) |
| `reports/feedback/B20-claude-sonnet-2026-05-02.md` | Multi-AI feedback (Claude Sonnet) |
| `reports/feedback/B20-self-review-codebuff-proxy-2026-05-02.md` | Multi-AI feedback (Codebuff proxy) |
| `reports/REMAINING_ACTION_ITEMS_2026_04_30.md` | Queue status updated; B20 added as row 32 |
| `updates/2026-05-02-b20-penny-picks-wireup.md` | This file |

## Schema mapping

`top_picks` entries are normalized as follows by `_normalize_pick()`:
- `price` → `entry_price`
- `rating` ("STRONG_BUY" / "BUY") → `direction` = "LONG"
- `stop_loss` → `sl`
- `take_profit` → `tp`
- `score` (0-100) → `confidence` proxy (normalized to 0-1 scale)

## Expected behaviour after merge

After the next dashboard cron:
- `penny_screener` appears in the source breakdown table on `/audit`
- 20 penny picks land in `active_raw` (pre-gate pool)
- Quality gates (`passes_active_gate`) filter them until track record accrues
- No behavior change to existing sources

## Tests

14/14 pass locally (`python tests/test_penny_picks_wireup.py -v`):
- 2 registration tests (source in JSON_PICK_SOURCES, correct path)
- 5 `_extract_picks()` tests (top_picks key, empty list, no regression)
- 7 `_normalize_pick()` tests (direction, entry_price, stop_loss, take_profit, symbol, source_system)

## Risk

LOW. Additive-only registration. No gate or scoring change. Mirrors three prior
wiring PRs. Rollback: remove the 12-line JSON_PICK_SOURCES block.
