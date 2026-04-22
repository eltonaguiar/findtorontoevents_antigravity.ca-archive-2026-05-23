# Sports betting failover APIs

## What was broken

- `live-monitor/api/sports_odds.php?action=fetch` relied on The Odds API only. When that request failed or returned no usable games, the sports betting monitor stopped refreshing odds entirely.
- The downstream settlement flow matched games only by external `event_id`, so fallback-fed odds from a second provider would have produced picks that could not settle later if the provider IDs differed.
- Both odds fetches and score fetches used raw `file_get_contents`, which is brittle on shared hosting when TLS or `allow_url_fopen` behaves badly.

## What changed

- Added `live-monitor/api/odds_api_fetch.php` with shared HTTP handling, The Odds API region taper (`us,us2,uk,eu` -> `us,us2` -> `us`), and ESPN scoreboard odds parsing as a provider fallback.
- Updated `sports_odds.php` to use that helper, report which source was used per sport, and only count Odds API credits when the vendor actually responded.
- Updated `sports_scores_settle_lib.php`, `sports_bets.php`, and `sports_picks.php` to resolve completed games by normalized matchup/date aliases when `event_id` differs across providers. That keeps fallback-generated picks gradeable later.

## How verified

- PHP syntax checks for `live-monitor/api/odds_api_fetch.php`, `live-monitor/api/sports_odds.php`, `live-monitor/api/sports_scores_settle_lib.php`, `live-monitor/api/sports_bets.php`, and `live-monitor/api/sports_picks.php`.
- Live parser smoke test against ESPN scoreboard JSON to confirm the fallback parser sees real `moneyline`, `pointSpread`, and `total` structures before insertion.
