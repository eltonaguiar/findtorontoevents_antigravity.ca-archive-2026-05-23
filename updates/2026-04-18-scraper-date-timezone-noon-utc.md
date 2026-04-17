# Fix: Scraper Date Timezone — Use Noon UTC for Date-Only Values

**Date:** 2026-04-18  
**Branch:** `fix/scraper-date-timezone-noon-utc`

## What Was Broken

Events on findtorontoevents.ca were appearing on the **wrong calendar day** when viewed in the EST/EDT timezone. For example, events for April 17, 2026 were showing up under April 16 instead.

### Root Cause

When scrapers parse a date string without a time component (e.g., "April 17, 2026" or "2026-04-17"), Python's `datetime.strptime()` defaults to **midnight** (00:00:00). The scrapers then appended `"Z"` to make it UTC:

```
"2026-04-17" → datetime(2026, 4, 17, 0, 0, 0) → "2026-04-17T00:00:00Z"
```

The frontend uses `Intl.DateTimeFormat("en-CA", {timeZone: "America/Toronto"})` to convert UTC timestamps to local dates. Midnight UTC in Toronto's timezone is:

- **EDT (UTC-4):** April 16 at 8:00 PM — **previous day**
- **EST (UTC-5):** April 16 at 7:00 PM — **previous day**

So an event meant for April 17 was displayed as an April 16 event.

### Impact

Any scraper producing date-only timestamps with `T00:00:00Z` caused events to land on the wrong date in the frontend's "Today" filter and date grouping.

## What Was Changed

### 1. `tools/scrapers/base_scraper.py` — `parse_date()` method
- All date-only formats now produce **noon UTC** (`T12:00:00Z`) instead of midnight
- Noon UTC (8:00 AM EDT / 7:00 AM EST) is always the same calendar day in Toronto
- This is the base method used by many scrapers

### 2. `tools/scrapers/harbourfront_scraper.py` — text date format handlers
- Long-month and no-year format handlers now use noon UTC
- (ISO date-only handler was already fixed)

### 3. `tools/scrapers/major_venues_scraper.py` — text date format handlers
- Long-month and no-year format handlers now use noon UTC
- (ISO date-only handler was already fixed)

### 4. `tools/scrapers/blogto_scraper.py` — text date format handlers  
- Long-month format handler now uses noon UTC
- (ISO date-only handler was already fixed)

### 5. `tools/scrapers/unified_scraper.py` — safety net `fix_midnight_utc()`
- Added a `fix_midnight_utc()` static method that replaces `T00:00:00Z` with `T12:00:00Z` on `date`, `end_date`, and `endDate` fields
- Called in the `scrape_all()` processing loop as a belt-and-suspenders safety net
- Catches any scraper (current or future) that still emits midnight-UTC for date-only values

## How It Was Verified

- All modified files pass `py_compile` syntax checks
- The fix pattern (`T12:00:00Z` for date-only values) was already proven in production by the Eventbrite and Harbourfront scrapers, which had independently fixed this same issue

## Note on Stale Deployment

The live site's `events.json` had only 2,928 events (10 for April 17) vs the local file with 3,198+ events (54 for April 17). This is a separate deployment issue — the scraper CI job needs to run successfully to update the live data. This PR fixes the root cause so future scrapes produce correct timestamps.
