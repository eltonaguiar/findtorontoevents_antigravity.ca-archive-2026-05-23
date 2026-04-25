# Thursday Events Analysis for FindTorontoEvents Database

## Overview

This analysis compares the events currently available on [Thursday's Toronto events page](https://events.getthursday.com/toronto/) with the events already stored in the FindTorontoEvents database.

## Current Database Status

- **Total events in database**: 4,330
- **Thursday events in database**: 4 events
- **Date of existing Thursday events**: All dated January 30, 2026 (appears to be outdated data)

## Currently Available Thursday Events (10 Events)

Based on scraping the live Thursday website, there are 10 current events available:

1. **First Dates: Theatre Experience I Second City** - 2026-04-25
2. **Thursday | Sunrise Forgives | Toronto** - 2026-04-30
3. **Thursday Presents: The Chase Run Club | Toronto** - 2026-05-03
4. **AI Matchbox Dating (35+) | Track & Field | Toronto** - 2026-05-05
5. **Thursday | Isabelle's | Toronto** - 2026-05-07
6. **Thursday | Cassius | Toronto** - 2026-05-14
7. **Thursday | Track & Field (2 Events In 1) | Toronto** - 2026-05-21
8. **Thursday | Bangarang (LGBTQ+) | Toronto** - 2026-05-21
9. **AI Matchbox Dating (25 – 35) | Sand Trap | Toronto** - 2026-05-26
10. **Thursday | Summer Yacht Party | Toronto** - 2026-07-23

## Comparison Analysis

### Missing Events (6 new events to add)
The following events are available on the Thursday website but are NOT in the current database:
1. First Dates: Theatre Experience I Second City
2. Thursday | Sunrise Forgives | Toronto
3. Thursday Presents: The Chase Run Club | Toronto
4. Thursday | Cassius | Toronto
5. AI Matchbox Dating (25 – 35) | Sand Trap | Toronto
6. Thursday | Summer Yacht Party | Toronto

### Updated Events (4 events with new dates)
The following events exist in both the database and website but with different dates:
1. Thursday | Isabelle's | Toronto
   - Database: 2026-01-30
   - Website: 2026-05-07
2. Thursday | Track & Field (2 Events In 1) | Toronto
   - Database: 2026-01-30
   - Website: 2026-05-21
3. Thursday | Bangarang (LGBTQ+) | Toronto
   - Database: 2026-01-30
   - Website: 2026-05-21

Note: The database shows these events with January 30, 2026 dates, which suggests they were previously scraped but the dates weren't updated properly.

### Obsolete Entry
The following event appears in the database but not on the current website:
- Thursday | National Bowling | VALENTINE'S SPECIAL | Toronto (dated 2026-01-30)

## Recommendations

1. **Update existing events**: The 4 events that exist in both sources should have their dates updated to match the current website dates.

2. **Add new events**: The 6 events that are on the website but missing from the database should be added.

3. **Investigate obsolete events**: Determine if the Valentine's bowling event should be removed or if it's a seasonal event that will return.

4. **Regular scraping**: Implement a regular scraping schedule to keep Thursday events current, as they appear to update frequently.

## Technical Notes

The Thursday scraper is functional and correctly extracts:
- Event titles
- Accurate dates and times
- Direct event URLs
- Proper categorization as "Dating" events
- Appropriate tagging with "Singles" and other relevant tags

The scraper uses appropriate date parsing for Thursday's specific date format and handles Unicode characters in event titles correctly.