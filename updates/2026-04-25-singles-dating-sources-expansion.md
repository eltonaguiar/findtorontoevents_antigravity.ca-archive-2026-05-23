# Toronto Singles & Dating Events: Source Expansion

**Date:** 2026-04-25
**Files changed:**
- `tools/scrapers/dating_events_scraper.py`
- `tools/scrapers/manual_curated_scraper.py`

## Investigation

The events database for findtorontoevents.ca is `events.json` at the repo
root (mirrored to `next/events.json`), synced into the MySQL database on
50webs via `https://findtorontoevents.ca/fc/api/events_sync.php` by
`tools/scrape_and_sync_events.py`.

A spot check (4,409 events total) shows current singles/dating coverage
of 284 events across 8 sources:

| Source         | Count |
| -------------- | ----- |
| Dating Events  | 156   |
| Meetup         | 57    |
| NOW Toronto    | 30    |
| Eventbrite     | 23    |
| Thursday       | 8     |
| CitySwoon      | 5     |
| ToDoCanada     | 3     |
| Manual Curated | 2     |

The user-supplied example URL (`vip-singles-party-tickets-1984810351190`)
**is** already captured by `DatingEventsScraper`, so the framework works.
Real gaps:

- **FastLife** (Toronto's largest speed-dating brand): **0 events**.
  Root cause: `FASTLIFE_URL = "https://fastlife.ca/toronto/"` was defined
  in `dating_events_scraper.py` but **never referenced** anywhere — dead
  code from an earlier draft.
- **Tabletalk Dating**: 0 events.
- **We Just Click**: 0 events.
- **Plenty of Fish events / Toronto Singles Society**: not surfaced as
  brand-level entries when no specific date is currently on offer.

## Changes

### 1. `dating_events_scraper.py`

- Renamed `FASTLIFE_URL` → `FASTLIFE_URLS` (list) and added
  `https://fastlife.ca/toronto/events/` as a secondary endpoint.
- Added `_scrape_fastlife()` method — JSON-LD-first with HTML-card
  fallback, mirroring the existing `_scrape_25dates()` structure. Forces
  `source = "FastLife"` so dedup + UI labelling stay stable.
- Wired `_scrape_fastlife()` into `scrape()` between the 25dates pass and
  the Eventbrite pagination pass, with the same `seen_ids` dedup guard.
- Expanded `EVENTBRITE_DATING_URLS` from 4 → 10 category/keyword pages:
  - `mingle--events/`
  - `matchmaking--events/`
  - `single--events/` (singular variant)
  - `lgbt-singles--events/`
  - `queer-singles--events/`
  - `date-night--events/`
  These broaden recall against Eventbrite's looser tagging — many
  singles mixers are filed only under "mingle" or "date night".

### 2. `manual_curated_scraper.py`

Added 5 new TBD/recurring brand entries for hosts that don't always
publish fixed dates:

- **CitySwoon** — algorithm-matched singles events
- **FastLife** — brand-level entry (in addition to per-event scraping
  added above; useful when the page lists no dates)
- **Tabletalk Dating** — small-group singles dinners
- **We Just Click** — in-person singles mixers
- **Toronto Singles Society** — large local Meetup group

These render only when the visitor toggles "Show TBD Events" on the site.

## Duplicate avoidance

No new dedup logic was introduced — the existing two layers are
sufficient:

1. **Within `DatingEventsScraper`**: `seen_ids` set on
   `md5(title + date + source)` prevents the same event being added
   twice from overlapping Eventbrite category/search URLs.
2. **Across sources in `UnifiedTorontoScraper.is_duplicate()`**:
   exact-match on (normalized title, date) **plus** an 80%-word-overlap
   fuzzy match on same date. This already collapses, e.g., a FastLife
   event that also surfaces via Eventbrite's `speed-dating--events`
   category.

Manual-curated entries use `date=""` (TBD), so they never collide with
dated events emitted by the live scrapers.

## Verification

Per AGENTS.md, scrapers are not run locally (they would overwrite the
live `events.json`). Validation done:

- `python3 -c "import py_compile; py_compile.compile(...)"` — both files
  compile clean.
- `ManualCuratedScraper().scrape_to_json()` returns 7 entries with all
  unique IDs (was 2 before; +5 new).
- `DatingEventsScraper` imports cleanly, has `_scrape_fastlife`, and
  `EVENTBRITE_DATING_URLS` is now length 10 (was 4).

The hourly `scrape_and_sync_events.py` job will pick up the new sources
and entries on its next run; the duplicate-finder pass that follows
sync (`events_find_duplicates.php`) provides one more safety net for
any title-date collision that slips past the in-process dedup.
