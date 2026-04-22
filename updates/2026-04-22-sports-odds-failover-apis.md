# Sports Odds Failover APIs - 2026-04-22

## What Was Broken
- The sports betting odds pipeline depended primarily on The Odds API responses.
- When primary odds responses were empty or unavailable, resilience was limited and inconsistent.
- Credit accounting treated all fetch paths similarly, even when data came from non-billable fallback providers.

## What I Changed
- Added a unified failover fetch chain in `live-monitor/api/odds_api_fetch.php`:
  - Primary: The Odds API using the main key.
  - Secondary: The Odds API using optional secondary key (`ODDS_API_IO_KEY`) when configured.
  - Tertiary: ESPN scoreboard API normalization into Odds-style event/bookmaker/market payloads.
  - Quaternary (NBA only): local `nba_odds_scraper.py --predict` model fallback.
- Added provider/source metadata and error trail in failover results for observability.
- Updated `live-monitor/api/sports_odds.php` to consume the new failover helper instead of raw single-provider fetch logic.
- Preserved existing budget rotation and monthly budget guardrails.
- Updated credits accounting so credits are only consumed/recorded when The Odds API path is actually used.

## How It Was Verified
- Ran workspace diagnostics (`get_errors`) for:
  - `live-monitor/api/odds_api_fetch.php`
  - `live-monitor/api/sports_odds.php`
- Result: no reported errors in either file.

## Notes
- Fallback provider used for each sport is now visible in `sport_details.source` from the `action=fetch` response.
- Existing database write format for odds rows is unchanged.
