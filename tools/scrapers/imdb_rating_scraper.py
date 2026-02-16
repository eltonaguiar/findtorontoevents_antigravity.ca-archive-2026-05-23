#!/usr/bin/env python3
"""
IMDB Rating Scraper - JSON-LD approach (no browser needed)

Fetches accurate IMDB ratings directly from IMDB pages by parsing
the JSON-LD structured data embedded in the HTML.

Can operate in two modes:
  1. Direct DB mode: Connect to database directly (for server-side use)
  2. API mode: Push updates via the batch-enrich API endpoint (for remote use)

Usage:
  python imdb_rating_scraper.py [limit] [offset]           # Direct DB mode
  python imdb_rating_scraper.py --api [limit] [offset]     # API mode (remote)
  python imdb_rating_scraper.py --test                      # Test scraping only
"""

import os
import sys
import time
import json
import re
import urllib.request
import urllib.error

MIN_VOTES_FOR_RATING = 10
BATCH_ENRICH_URL = "https://findtorontoevents.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/api/batch-enrich.php?key=ms2_enrich_2026"
TMDB_API_KEY = "b84ff7bfe35ffad8779b77bcbbda317f"


def scrape_imdb_rating(imdb_id):
    """Scrape IMDB rating from page JSON-LD structured data.

    Returns dict with 'rating' and 'vote_count' on success,
    None if page couldn't be fetched,
    False if no rating exists (unrated title).
    """
    url = f"https://www.imdb.com/title/{imdb_id}/"
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    })

    try:
        resp = urllib.request.urlopen(req, timeout=15)
        html = resp.read().decode('utf-8', errors='ignore')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        return None
    except Exception:
        return None

    # Extract JSON-LD structured data
    ld_match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL)
    if not ld_match:
        return None

    try:
        data = json.loads(ld_match.group(1))
    except json.JSONDecodeError:
        return None

    if 'aggregateRating' not in data:
        return False  # No rating (unrated title)

    agg = data['aggregateRating']
    rating = float(agg.get('ratingValue', 0))
    vote_count = int(agg.get('ratingCount', 0))

    if rating <= 0 or rating > 10:
        return False

    return {'rating': rating, 'vote_count': vote_count}


def resolve_imdb_id_from_tmdb(tmdb_id, media_type='movie'):
    """Look up IMDB ID from TMDB external_ids endpoint."""
    url = f"https://api.themoviedb.org/3/{media_type}/{tmdb_id}/external_ids?api_key={TMDB_API_KEY}"
    req = urllib.request.Request(url)

    try:
        resp = urllib.request.urlopen(req, timeout=10)
        data = json.loads(resp.read())
        return data.get('imdb_id')
    except Exception:
        return None


def test_mode():
    """Test scraping with a few known IMDB IDs."""
    test_ids = [
        ('tt0111161', 'The Shawshank Redemption'),
        ('tt1375666', 'Inception'),
        ('tt0903747', 'Breaking Bad'),
        ('tt13622776', 'Moana 2'),
        ('tt14688458', 'Oppenheimer'),
    ]

    print("\n=== IMDB Rating Scraper - Test Mode ===\n")

    success = 0
    for imdb_id, title in test_ids:
        print(f"[{imdb_id}] {title}... ", end='', flush=True)
        result = scrape_imdb_rating(imdb_id)

        if result is None:
            print("FAILED (network/parse error)")
        elif result is False:
            print("No rating (unrated)")
        else:
            r = result['rating']
            v = result['vote_count']
            status = "OK" if v >= MIN_VOTES_FOR_RATING else f"LOW VOTES ({v})"
            print(f"{r}/10 ({v:,} votes) - {status}")
            success += 1

        time.sleep(1)

    print(f"\nSuccess: {success}/{len(test_ids)}")


def direct_db_mode(limit, offset):
    """Connect to database directly and update ratings."""
    try:
        import mysql.connector
    except ImportError:
        print("ERROR: mysql-connector-python not installed")
        sys.exit(1)

    print(f"\n=== IMDB Rating Scraper (Direct DB) ===")
    print(f"Processing {limit} movies (offset {offset})\n")

    db = mysql.connector.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        user=os.getenv('DB_USER', 'ejaguiar1_tvmoviestrailers'),
        password=os.getenv('DB_PASS', 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD'),
        database=os.getenv('DB_NAME', 'ejaguiar1_tvmoviestrailers')
    )
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT id, title, imdb_id
        FROM movies
        WHERE imdb_id IS NOT NULL AND imdb_id != ''
        AND (imdb_rating IS NULL OR vote_count IS NULL OR vote_count = 0)
        ORDER BY created_at DESC
        LIMIT %s OFFSET %s
    """, (limit, offset))
    movies = cursor.fetchall()

    print(f"Found {len(movies)} movies needing ratings\n")

    updated = 0
    hidden = 0

    for movie in movies:
        print(f"[{movie['id']}] {movie['title']} ({movie['imdb_id']})... ", end='', flush=True)

        result = scrape_imdb_rating(movie['imdb_id'])

        if result is None:
            print("FAILED")
        elif result is False:
            print("No rating")
        elif result['vote_count'] >= MIN_VOTES_FOR_RATING:
            cursor.execute(
                "UPDATE movies SET imdb_rating = %s, vote_count = %s WHERE id = %s",
                (result['rating'], result['vote_count'], movie['id'])
            )
            db.commit()
            print(f"{result['rating']}/10 ({result['vote_count']:,} votes)")
            updated += 1
        else:
            cursor.execute(
                "UPDATE movies SET imdb_rating = NULL, vote_count = %s WHERE id = %s",
                (result['vote_count'], movie['id'])
            )
            db.commit()
            print(f"HIDDEN ({result['vote_count']} votes)")
            hidden += 1

        time.sleep(1.5)

    cursor.close()
    db.close()

    print(f"\n{'=' * 60}")
    print(f"Updated: {updated} | Hidden: {hidden}")
    print(f"Next batch: offset={offset + limit}")


def api_mode(limit, offset):
    """Fetch movies from API, scrape IMDB, push updates via batch-enrich."""
    print(f"\n=== IMDB Rating Scraper (API Mode) ===")
    print(f"Fetching movies from API...\n")

    # Fetch current movies from the get-movies endpoint
    movies_url = "https://findtorontoevents.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/api/get-movies.php"
    req = urllib.request.Request(movies_url)

    try:
        resp = urllib.request.urlopen(req, timeout=30)
        data = json.loads(resp.read())
    except Exception as e:
        print(f"ERROR fetching movies: {e}")
        sys.exit(1)

    if not data.get('success'):
        print(f"ERROR: API returned error: {data.get('error')}")
        sys.exit(1)

    all_movies = data.get('movies', [])
    print(f"Total movies from API: {len(all_movies)}")

    # Filter to movies needing ratings
    needs_rating = [m for m in all_movies if m.get('imdb_id') and (not m.get('imdb_rating') or not m.get('vote_count'))]
    batch = needs_rating[offset:offset + limit]

    print(f"Movies needing ratings: {len(needs_rating)}")
    print(f"Processing batch: {len(batch)} (offset {offset})\n")

    updates = []

    for movie in batch:
        print(f"[{movie['id']}] {movie['title']} ({movie['imdb_id']})... ", end='', flush=True)

        result = scrape_imdb_rating(movie['imdb_id'])

        if result is None:
            print("FAILED")
        elif result is False:
            print("No rating")
        elif result['vote_count'] >= MIN_VOTES_FOR_RATING:
            updates.append({
                'movie_id': int(movie['id']),
                'imdb_rating': result['rating'],
                'vote_count': result['vote_count']
            })
            print(f"{result['rating']}/10 ({result['vote_count']:,} votes)")
        else:
            print(f"LOW VOTES ({result['vote_count']})")

        time.sleep(1.5)

    # Push updates via batch-enrich
    if updates:
        print(f"\nPushing {len(updates)} updates via batch-enrich API...")
        payload = json.dumps({'updates': updates}).encode('utf-8')
        req = urllib.request.Request(BATCH_ENRICH_URL, data=payload, headers={
            'Content-Type': 'application/json'
        })

        try:
            resp = urllib.request.urlopen(req, timeout=30)
            result = json.loads(resp.read())
            print(f"API response: {json.dumps(result, indent=2)}")
        except Exception as e:
            print(f"ERROR pushing updates: {e}")
    else:
        print("\nNo updates to push.")

    print(f"\nNext batch: --api {limit} {offset + limit}")


if __name__ == '__main__':
    if '--test' in sys.argv:
        test_mode()
    elif '--api' in sys.argv:
        sys.argv.remove('--api')
        limit = int(sys.argv[1]) if len(sys.argv) > 1 else 50
        offset = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        api_mode(limit, offset)
    else:
        limit = int(sys.argv[1]) if len(sys.argv) > 1 else 50
        offset = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        direct_db_mode(limit, offset)
