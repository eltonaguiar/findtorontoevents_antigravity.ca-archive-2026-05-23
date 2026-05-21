# Homepage "Last updated: Jan 27" — stale metadata.json

**Date:** 2026-05-21  
**Surface:** https://findtorontoevents.ca/ (React events grid header)

## What was broken

The visible line **"Last updated: Jan 27, 3:38 PM EST • 1,084 events"** comes from live **`metadata.json`**, not from `TORONTOEVENTS_ANTIGRAVITY/index.html`. The React chunk loads `/metadata.json` (and fallbacks) for `lastUpdated` and `totalEvents`.

Live file was stuck at:

- `lastUpdated`: `2026-01-27T20:38:47.018Z`
- `totalEvents`: `1084`

Meanwhile `next/events.json` and `last_update.json` were current (~13k events, May 20 scrape). **Scrape events** and **deploy-fte-events-json** updated events data but never regenerated or FTP-uploaded `metadata.json`.

## Fix

1. **`tools/scrape_and_sync_events.py`** — after each scrape, `write_events_metadata()` writes `metadata.json` and `next/metadata.json` using `last_update.json` timestamp (or max event `lastUpdated`).
2. **`tools/regenerate_events_metadata.py`** — one-off regen from existing `next/events.json` without a full scrape.
3. **`.github/workflows/scrape-events.yml`** — validate and commit `metadata.json` / `next/metadata.json`.
4. **`.github/workflows/deploy-fte-events-json.yml`** — trigger on metadata paths; FTP upload to `/findtorontoevents.ca/metadata.json` and `/findtorontoevents.ca/next/metadata.json`.

## Verify

```bash
python3 tools/regenerate_events_metadata.py
python3 -m pytest tests/test_events_metadata.py -q
curl -sL "https://findtorontoevents.ca/metadata.json" | python3 -m json.tool
```

After deploy workflow succeeds, homepage header should show current `lastUpdated` and ~13k `totalEvents`.
