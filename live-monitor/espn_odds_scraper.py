#!/usr/bin/env python3
"""
ESPN Odds API Scraper (Keyless / Free)
Fetches odds from ESPN's public API and injects into lm_sports_odds.

ESPN API endpoints:
  Scoreboard: https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard
  Odds: http://sports.core.api.espn.com/v2/sports/{sport}/leagues/{league}/events/{id}/competitions/{id}/odds

No API key required. Rate limit: be respectful (~1 req/sec).

Usage:
    python3 espn_odds_scraper.py --inject-api
    python3 espn_odds_scraper.py --sport baseball --league mlb --inject-api
"""
import argparse
import json
import os
import sys
import time
import urllib.request
import urllib.error


ESPN_SCOREBOARD_BASE = 'https://site.api.espn.com/apis/site/v2/sports'
ESPN_CORE_BASE = 'http://sports.core.api.espn.com/v2/sports'

# Map internal sport keys to ESPN sport/league
ESPN_SPORT_MAP = {
    'baseball_mlb':       {'sport': 'baseball',      'league': 'mlb'},
    'basketball_nba':     {'sport': 'basketball',    'league': 'nba'},
    'americanfootball_nfl': {'sport': 'football',    'league': 'nfl'},
    'icehockey_nhl':      {'sport': 'hockey',        'league': 'nhl'},
    'soccer_epl':         {'sport': 'soccer',        'league': 'eng.1'},
    'soccer_usa_mls':     {'sport': 'soccer',        'league': 'usa.1'},
    'mma_mixed_martial_arts': {'sport': 'mma',       'league': 'ufc'},
}


def fetch_json(url, timeout=30):
    req = urllib.request.Request(url, headers={
        'Accept': 'application/json',
        'User-Agent': 'Mozilla/5.0 (findtorontoevents-antigravity)',
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='ignore')[:200]
        print(f"HTTP {e.code}: {e.reason} -- {body}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"Error fetching {url}: {e}", file=sys.stderr)
        return None


def fetch_scoreboard(sport, league, dates=None):
    url = f"{ESPN_SCOREBOARD_BASE}/{sport}/{league}/scoreboard"
    params = []
    if dates:
        params.append(f"dates={dates}")
    params.append("limit=100")
    if params:
        url += "?" + "&".join(params)
    data = fetch_json(url)
    if not data:
        return []
    return data.get('events', [])


def fetch_event_odds(sport, league, event_id):
    url = f"{ESPN_CORE_BASE}/{sport}/leagues/{league}/events/{event_id}/competitions/{event_id}/odds"
    data = fetch_json(url)
    if not data:
        return []
    return data.get('items', [])


def american_to_decimal(american):
    if american is None:
        return None
    a = float(american)
    if a > 0:
        return round(1.0 + (a / 100.0), 4)
    else:
        return round(1.0 + (100.0 / abs(a)), 4)


def normalize_espn_odds(event, odds_items, sport_key):
    out = []
    competition = event.get('competitions', [{}])[0]
    competitors = competition.get('competitors', [])
    if len(competitors) < 2:
        return out

    home_team = ''
    away_team = ''
    for c in competitors:
        team = c.get('team', {})
        name = team.get('displayName', team.get('name', ''))
        if c.get('homeAway') == 'home':
            home_team = name
        else:
            away_team = name

    commence = event.get('date', '')
    event_id = str(event.get('id', ''))

    for item in odds_items:
        provider = item.get('provider', {})
        bk = str(provider.get('name', 'unknown')).lower().replace(' ', '')

        over_under = item.get('overUnder')
        spread = item.get('spread')

        # Moneyline
        away_odds = item.get('awayTeamOdds', {})
        home_odds = item.get('homeTeamOdds', {})

        away_ml = away_odds.get('moneyLine')
        home_ml = home_odds.get('moneyLine')

        if away_ml is not None and home_ml is not None:
            out.append({
                'sport': sport_key,
                'event_id': event_id,
                'home_team': home_team,
                'away_team': away_team,
                'commence_time': commence,
                'bookmaker': bk,
                'bookmaker_key': bk,
                'market': 'h2h',
                'outcome_name': away_team,
                'outcome_price': american_to_decimal(away_ml),
                'outcome_point': None,
                'source': 'espn',
            })
            out.append({
                'sport': sport_key,
                'event_id': event_id,
                'home_team': home_team,
                'away_team': away_team,
                'commence_time': commence,
                'bookmaker': bk,
                'bookmaker_key': bk,
                'market': 'h2h',
                'outcome_name': home_team,
                'outcome_price': american_to_decimal(home_ml),
                'outcome_point': None,
                'source': 'espn',
            })

        # Spread
        away_spread = away_odds.get('spread', {})
        home_spread = home_odds.get('spread', {})
        away_spread_american = away_spread.get('american') if isinstance(away_spread, dict) else None
        home_spread_american = home_spread.get('american') if isinstance(home_spread, dict) else None

        if spread is not None:
            # Away spread line
            out.append({
                'sport': sport_key,
                'event_id': event_id,
                'home_team': home_team,
                'away_team': away_team,
                'commence_time': commence,
                'bookmaker': bk,
                'bookmaker_key': bk,
                'market': 'spreads',
                'outcome_name': away_team,
                'outcome_price': american_to_decimal(away_spread_american) if away_spread_american else american_to_decimal(-110),
                'outcome_point': float(spread) * -1 if spread else None,
                'source': 'espn',
            })
            # Home spread line
            out.append({
                'sport': sport_key,
                'event_id': event_id,
                'home_team': home_team,
                'away_team': away_team,
                'commence_time': commence,
                'bookmaker': bk,
                'bookmaker_key': bk,
                'market': 'spreads',
                'outcome_name': home_team,
                'outcome_price': american_to_decimal(home_spread_american) if home_spread_american else american_to_decimal(-110),
                'outcome_point': float(spread) if spread else None,
                'source': 'espn',
            })

        # Totals
        if over_under is not None:
            over_odds = item.get('overOdds')
            under_odds = item.get('underOdds')
            out.append({
                'sport': sport_key,
                'event_id': event_id,
                'home_team': home_team,
                'away_team': away_team,
                'commence_time': commence,
                'bookmaker': bk,
                'bookmaker_key': bk,
                'market': 'totals',
                'outcome_name': 'Over',
                'outcome_price': american_to_decimal(over_odds) if over_odds else american_to_decimal(-110),
                'outcome_point': float(over_under),
                'source': 'espn',
            })
            out.append({
                'sport': sport_key,
                'event_id': event_id,
                'home_team': home_team,
                'away_team': away_team,
                'commence_time': commence,
                'bookmaker': bk,
                'bookmaker_key': bk,
                'market': 'totals',
                'outcome_name': 'Under',
                'outcome_price': american_to_decimal(under_odds) if under_odds else american_to_decimal(-110),
                'outcome_point': float(over_under),
                'source': 'espn',
            })

    return out


def inject_rows(rows, admin_key='livetrader2026'):
    if not rows:
        print("No rows to inject")
        return 0, 0
    url = f"https://findtorontoevents.ca/live-monitor/api/sports_odds.php?action=inject_fallback&key={admin_key}"
    payload = json.dumps({'rows': rows}).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            if data.get('ok'):
                inserted = int(data.get('inserted', 0))
                skipped = int(data.get('skipped', 0))
                print(f"Injected: {inserted}, Skipped: {skipped}")
                return inserted, skipped
            else:
                print(f"Inject failed: {data.get('error')}", file=sys.stderr)
                return 0, 0
    except Exception as e:
        print(f"Inject error: {e}", file=sys.stderr)
        return 0, 0


def save_json(rows, path='espn_odds.json'):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=2)
    print(f"Saved {len(rows)} rows to {path}")


def main():
    parser = argparse.ArgumentParser(description='ESPN odds scraper')
    parser.add_argument('--sports', default='baseball_mlb,basketball_nba,americanfootball_nfl,icehockey_nhl,soccer_epl,soccer_usa_mls',
                        help='Comma-separated sport keys')
    parser.add_argument('--dates', default=None, help='Date filter YYYYMMDD (default: today)')
    parser.add_argument('--save-json', action='store_true', help='Save to JSON file')
    parser.add_argument('--inject-api', action='store_true', help='Inject into DB via API')
    parser.add_argument('--output', default='espn_odds.json', help='JSON output path')
    args = parser.parse_args()

    sports = [s.strip() for s in args.sports.split(',') if s.strip()]
    all_rows = []
    total_inserted = 0
    total_skipped = 0

    for sport_key in sports:
        cfg = ESPN_SPORT_MAP.get(sport_key)
        if not cfg:
            print(f"Unknown sport key: {sport_key}")
            continue

        print(f"Fetching {sport_key}...")
        events = fetch_scoreboard(cfg['sport'], cfg['league'], args.dates)
        if not events:
            print(f"  No events for {sport_key}")
            continue

        print(f"  {len(events)} events found")
        for event in events:
            eid = event.get('id')
            if not eid:
                continue
            odds_items = fetch_event_odds(cfg['sport'], cfg['league'], eid)
            if not odds_items:
                continue
            rows = normalize_espn_odds(event, odds_items, sport_key)
            all_rows.extend(rows)
            time.sleep(0.5)

        print(f"  {len(all_rows)} total rows so far")
        time.sleep(1)

    print(f"\nTotal rows: {len(all_rows)}")
    if args.save_json:
        save_json(all_rows, args.output)
    if args.inject_api and all_rows:
        inserted, skipped = inject_rows(all_rows)
        total_inserted += inserted
        total_skipped += skipped
        print(f"Total injected: {total_inserted}, skipped: {total_skipped}")


if __name__ == '__main__':
    main()
