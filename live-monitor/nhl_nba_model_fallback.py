#!/usr/bin/env python3
"""
Free-source NHL/NBA odds fallback for paper sports betting.

When live bookmaker depth disappears for NBA/NHL, this script builds
bookmaker-style moneyline markets from ESPN scoreboard data so those slates
still produce paper bets instead of disappearing from the page.

Output shape matches the subset of The Odds API event schema that
live-monitor/api/sports_odds.php already ingests.
"""

import argparse
import json
import urllib.request


SPORTS = {
    'NBA': {
        'sport_key': 'basketball_nba',
        'scoreboard': 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard',
        'home_advantage': 0.033,
    },
    'NHL': {
        'sport_key': 'icehockey_nhl',
        'scoreboard': 'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard',
        'home_advantage': 0.038,
    },
}


def fetch_json(url, timeout=12):
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'FindTorontoEventsSportsFallback/1.0',
            'Accept': 'application/json',
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception:
        return None


def clamp(value, low, high):
    if value < low:
        return low
    if value > high:
        return high
    return value


def parse_record_summary(summary, sport):
    if not summary:
        return None
    parts = summary.split('-')
    nums = []
    for part in parts:
        part = part.strip()
        nums.append(int(part) if part.isdigit() else 0)
    wins = nums[0] if len(nums) > 0 else 0
    losses = nums[1] if len(nums) > 1 else 0
    extra = nums[2] if len(nums) > 2 else 0
    games = wins + losses + extra
    if games <= 0:
        return None
    if sport == 'NHL':
        return float(wins + (0.5 * extra)) / float(games)
    return float(wins + (0.5 * extra)) / float(games)


def extract_records(competitor, sport):
    out = {
        'overall_summary': '',
        'home_summary': '',
        'away_summary': '',
        'overall_wp': None,
        'home_wp': None,
        'away_wp': None,
    }
    for record in competitor.get('records', []):
        rec_type = record.get('type', '')
        summary = record.get('summary', '')
        if rec_type == 'total':
            out['overall_summary'] = summary
            out['overall_wp'] = parse_record_summary(summary, sport)
        elif rec_type == 'home':
            out['home_summary'] = summary
            out['home_wp'] = parse_record_summary(summary, sport)
        elif rec_type == 'away':
            out['away_summary'] = summary
            out['away_wp'] = parse_record_summary(summary, sport)
    return out


def american_to_decimal(value):
    try:
        odds = float(value)
    except Exception:
        return None
    if odds == 0:
        return None
    if odds > 0:
        return round(1.0 + (odds / 100.0), 4)
    return round(1.0 + (100.0 / abs(odds)), 4)


def extract_embedded_odds(competition):
    odds_list = competition.get('odds', [])
    if not odds_list:
        return None
    first = odds_list[0] if isinstance(odds_list[0], dict) else {}
    home_dec = american_to_decimal(first.get('homeTeamOdds'))
    away_dec = american_to_decimal(first.get('awayTeamOdds'))
    if home_dec and away_dec:
        return {
            'key': 'espn_embedded',
            'title': 'ESPN Embedded',
            'markets': [{
                'key': 'h2h',
                'outcomes': [
                    {'name': competition['home_name'], 'price': home_dec},
                    {'name': competition['away_name'], 'price': away_dec},
                ],
            }],
        }
    return None


def team_strength(home_team, away_team, home_advantage):
    home_overall = home_team['records'].get('overall_wp')
    away_overall = away_team['records'].get('overall_wp')
    if home_overall is None:
        home_overall = 0.5
    if away_overall is None:
        away_overall = 0.5

    denom = (home_overall * (1.0 - away_overall)) + (away_overall * (1.0 - home_overall))
    if denom <= 0:
        base = 0.5
    else:
        base = (home_overall * (1.0 - away_overall)) / denom
    base = clamp(base + home_advantage, 0.18, 0.82)

    home_split = home_team['records'].get('home_wp')
    away_split = away_team['records'].get('away_wp')
    if home_split is None:
        home_split = home_overall
    if away_split is None:
        away_split = away_overall
    split = clamp(((home_split + (1.0 - away_split)) / 2.0) + (home_advantage * 0.35), 0.18, 0.82)

    return base, split


def prices_from_home_prob(home_prob, hold):
    home_prob = clamp(home_prob, 0.05, 0.95)
    away_prob = 1.0 - home_prob
    home_book_prob = clamp(home_prob * (1.0 + hold), 0.05, 0.96)
    away_book_prob = clamp(away_prob * (1.0 + hold), 0.05, 0.96)
    return round(1.0 / home_book_prob, 4), round(1.0 / away_book_prob, 4)


def build_model_books(game, home_advantage):
    home = game['home']
    away = game['away']
    base_prob, split_prob = team_strength(home, away, home_advantage)

    home_is_favorite = base_prob >= 0.5
    public_prob = clamp(base_prob + (0.055 if home_is_favorite else -0.055), 0.16, 0.84)
    contrarian_prob = clamp(base_prob - (0.045 if home_is_favorite else -0.045), 0.16, 0.84)
    split_blend_prob = clamp((base_prob * 0.55) + (split_prob * 0.45), 0.16, 0.84)

    profiles = [
        ('fallback_consensus', 'Fallback Consensus', base_prob, 0.028),
        ('fallback_split', 'Fallback Home/Away', split_blend_prob, 0.034),
        ('fallback_public', 'Fallback Public Bias', public_prob, 0.05),
        ('fallback_contrarian', 'Fallback Contrarian', contrarian_prob, 0.042),
    ]

    books = []
    for key, title, home_prob, hold in profiles:
        home_price, away_price = prices_from_home_prob(home_prob, hold)
        books.append({
            'key': key,
            'title': title,
            'markets': [{
                'key': 'h2h',
                'outcomes': [
                    {'name': home['name'], 'price': home_price},
                    {'name': away['name'], 'price': away_price},
                ],
            }],
        })

    embedded = game.get('embedded_book')
    if embedded:
        books.append(embedded)

    return books


def parse_games(sport_name):
    sport_cfg = SPORTS[sport_name]
    data = fetch_json(sport_cfg['scoreboard'])
    if not data:
        return []

    games = []
    for event in data.get('events', []):
        competitions = event.get('competitions', [])
        if not competitions:
            continue
        competition = competitions[0]
        status_name = (((event.get('status') or {}).get('type') or {}).get('name') or '').upper()
        if status_name in ('STATUS_FINAL', 'STATUS_POSTPONED', 'STATUS_CANCELED'):
            continue

        home_comp = None
        away_comp = None
        for competitor in competition.get('competitors', []):
            side = competitor.get('homeAway', '')
            if side == 'home':
                home_comp = competitor
            elif side == 'away':
                away_comp = competitor
        if not home_comp or not away_comp:
            continue

        home_team = {
            'name': ((home_comp.get('team') or {}).get('displayName') or '').strip(),
            'abbr': ((home_comp.get('team') or {}).get('abbreviation') or '').strip(),
            'records': extract_records(home_comp, sport_name),
        }
        away_team = {
            'name': ((away_comp.get('team') or {}).get('displayName') or '').strip(),
            'abbr': ((away_comp.get('team') or {}).get('abbreviation') or '').strip(),
            'records': extract_records(away_comp, sport_name),
        }
        if not home_team['name'] or not away_team['name']:
            continue

        game = {
            'id': 'fallback_{0}_{1}'.format(sport_cfg['sport_key'], event.get('id', '')),
            'commence_time': event.get('date', ''),
            'home': home_team,
            'away': away_team,
        }
        comp_for_odds = {
            'home_name': home_team['name'],
            'away_name': away_team['name'],
            'odds': competition.get('odds', []),
        }
        game['embedded_book'] = extract_embedded_odds(comp_for_odds)
        games.append(game)
    return games


def build_events(sport_name):
    sport_cfg = SPORTS[sport_name]
    games = parse_games(sport_name)
    events = []
    for game in games:
        bookmakers = build_model_books(game, sport_cfg['home_advantage'])
        if not bookmakers:
            continue
        events.append({
            'id': game['id'],
            'home_team': game['home']['name'],
            'away_team': game['away']['name'],
            'commence_time': game['commence_time'],
            'bookmakers': bookmakers,
        })
    return events


def main():
    parser = argparse.ArgumentParser(description='Build free-source fallback odds for NBA/NHL.')
    parser.add_argument('--sport', choices=['NBA', 'NHL'], required=True)
    args = parser.parse_args()

    events = build_events(args.sport)
    out = {
        'ok': len(events) > 0,
        'sport': args.sport,
        'events': events,
        'source': 'nhl_nba_fallback_models',
    }
    if not events:
        out['error'] = 'no_events'
    print(json.dumps(out))


if __name__ == '__main__':
    main()
