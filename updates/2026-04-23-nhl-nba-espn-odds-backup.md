# 2026-04-23 NHL/NBA picks missing from sports-betting.html — ESPN odds backup failover

## Symptom
`https://findtorontoevents.ca/live-monitor/sports-betting.html` was showing
stale picks (last generated **2026-04-17**, 6 days old) with zero NHL and zero
NBA recommendations even though ESPN shows **3 NHL games** and **3 NBA games**
scheduled for tonight (2026-04-23):

- NHL: Sabres @ Bruins, Hurricanes @ Senators, Avalanche @ Kings
- NBA: Knicks @ Hawks, Cavaliers @ Raptors, Nuggets @ Timberwolves

Live API probes confirmed the failure mode:

```bash
$ curl .../sports_picks.php?action=today
value_bet_count: 2 (both MLS, last_updated 2026-04-17)

$ curl .../sports_odds.php?action=get&hours=168&sport=all
total_events: 0   # Empty table
```

## Root Cause
The sports betting pipeline has a **single odds source** — The Odds API via
`sports_odds.php?action=fetch`. Every downstream step (value_bets →
daily_picks → dashboard) reads from `lm_sports_odds`, so when the primary
fetch produces zero rows for a sport, that sport silently disappears from the
dashboard.

Contributing factors:
1. **Budget rotation half-covers each run.** `budget_safe=1` alternates two
   groups (`[NBA, NCAAB, NHL]` vs `[NFL, MLB, MLS]`) on each invocation, so
   any sport is only refreshed every *other* cron. Combined with transient
   upstream failures (JSON decode, 5xx, empty responses), NHL/NBA can go
   multiple cycles with no new rows.
2. **No fallback source.** The existing "failover APIs" merged in PR #342
   cover *team stats* (ESPN v2, NBA CDN, BallDontLie, TheSportsDB) but **not
   odds**. If The Odds API returns empty, the pipeline just produces 0 picks
   with no alert.
3. **3-quote minimum** in `sports_value_analyze_lib.php` (`count($qs) < 3`)
   throws away any outcome where fewer than three books are quoted — fine for
   a full Odds-API payload, but fatal for any single-source backup feed.
4. **Monthly budget was healthy** (86/500 used, 414 remaining) so this is not
   a quota problem — it's a "no belt and no suspenders" architecture problem.

## What Changed

### 1. New backup ingestor: `live-monitor/api/sports_odds_espn_backup.php`
- Hits the **ESPN scoreboard v2 API** for each target sport
  (`basketball_nba`, `icehockey_nhl`, `americanfootball_nfl`, `baseball_mlb`,
  `basketball_ncaab`). These endpoints are free, unauthenticated, and expose
  spread, overUnder, and home/away moneyLine from 1–3 providers per game
  (DraftKings, ESPN BET, Caesars, etc.).
- Converts American moneylines to decimal, parses ESPN's free-form spread
  strings (`"NY -1.5"`) when numeric `spread` is absent, and inserts into
  `lm_sports_odds` with synthetic bookmaker keys prefixed `espn_` (e.g.
  `espn_draft_kings`, `espn_espn_bet`). Re-runs wipe prior ESPN rows per
  event before inserting so quotes don't stack.
- PHP 5.2 compatible (required by the hosting environment).
- `?action=fetch&key=livetrader2026[&sport=<short|slug>]`
- `?action=status` — cheap probe showing per-sport ESPN row counts for
  future games.

### 2. Unified failover entrypoint: `sports_odds.php?action=fetch_with_backup`
- Runs the primary `?action=fetch&budget_safe=1` pass.
- For **each** of the 6 SPORT_TARGETS, counts fresh future rows in
  `lm_sports_odds`. If zero **and** the sport is ESPN-eligible (NBA, NHL,
  NFL, MLB, NCAAB), invokes the ESPN backup via an internal HTTP hop.
- Returns a structured response showing `primary`, `primary_zero_sports`,
  `backup_sports_run`, `backup_rows_inserted`, and per-sport detail — so the
  CI workflow log tells you exactly which source filled each sport.

### 3. Relaxed quote minimum in `sports_value_analyze_lib.php`
- Default remains **3 quotes** per outcome (preserves devig quality when
  primary data is flowing).
- When *all* quotes on an outcome come from ESPN (bookmaker_key prefixed
  `espn_`), the threshold drops to **1** so single-provider ESPN lines can
  still produce picks. This is a strictly additive relaxation — primary-book
  rows go through the same logic as before.

### 4. Workflow update: `.github/workflows/sports-betting-refresh.yml`
- Replaced the "Fetch odds (budget-safe)" step with "Fetch odds (primary +
  ESPN backup failover)" that calls `action=fetch_with_backup` and logs
  both primary and backup stats.
- Added a "Backup status probe" step that pings
  `sports_odds_espn_backup.php?action=status` so we can see at a glance how
  many rows the backup is carrying in production.
- No new schedule changes — still runs 5×/day at 10am/1pm/4pm/7pm/10pm EST.

## How to Verify After Deploy

```bash
# 1. Manual trigger of the failover action:
curl "https://findtorontoevents.ca/live-monitor/api/sports_odds.php?action=fetch_with_backup&key=livetrader2026"
# Expect primary_zero_sports to list NBA/NHL (until primary fills them) and
# backup_rows_inserted > 0.

# 2. Confirm odds in DB for tonight:
curl "https://findtorontoevents.ca/live-monitor/api/sports_odds.php?action=get&hours=48&sport=NHL" | jq '.events | length'
curl "https://findtorontoevents.ca/live-monitor/api/sports_odds.php?action=get&hours=48&sport=NBA" | jq '.events | length'

# 3. Re-run value analysis and daily picks:
curl "https://findtorontoevents.ca/live-monitor/api/sports_picks.php?action=analyze&key=livetrader2026&min_ev=4"
curl "https://findtorontoevents.ca/live-monitor/api/sports_picks.php?action=daily_picks&key=livetrader2026"

# 4. Confirm dashboard shows NHL/NBA cards with recommendations:
curl "https://findtorontoevents.ca/live-monitor/api/sports_picks.php?action=today&sport=NHL"
curl "https://findtorontoevents.ca/live-monitor/api/sports_picks.php?action=today&sport=NBA"
```

## Risk & Rollback
- **Risk:** ESPN may change its scoreboard schema (unauthenticated API). The
  backup silently degrades to zero rows on schema change, which is the same
  failure mode we already tolerate for the primary API. Monitoring = the
  "Backup status probe" workflow step.
- **Risk:** Single-book ESPN quotes may produce less-accurate EV% than
  multi-book consensus. Picks generated purely from ESPN data are flagged in
  `best_book_key` (prefix `espn_`) so post-hoc analysis in
  `sports_forensics.php` can segment performance by source.
- **Rollback:** revert the three files
  (`live-monitor/api/sports_odds.php`,
  `live-monitor/api/sports_value_analyze_lib.php`,
  `.github/workflows/sports-betting-refresh.yml`) and delete
  `live-monitor/api/sports_odds_espn_backup.php`. The primary Odds API path
  is unchanged — this PR is strictly additive.

## Files Touched
- **NEW** `live-monitor/api/sports_odds_espn_backup.php`
- **MOD** `live-monitor/api/sports_odds.php` (added `fetch_with_backup` action)
- **MOD** `live-monitor/api/sports_value_analyze_lib.php` (ESPN single-book relaxation)
- **MOD** `.github/workflows/sports-betting-refresh.yml` (new failover step + status probe)
- **NEW** `updates/2026-04-23-nhl-nba-espn-odds-backup.md` (this file)
