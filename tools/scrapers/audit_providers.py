#!/usr/bin/env python3
"""
Provider Audit Script - Check current database state and coverage.
Reports on IMDB ratings, provider tags, and identifies gaps.
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import requests
import json

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://findtorontoevents.ca/',
}

def fetch_movies():
    url = 'https://findtorontoevents.ca/MOVIESHOWS3/api/get-movies.php'
    r = requests.get(url, headers=HEADERS, timeout=30)
    data = r.json()
    if not data.get('success'):
        print(f"API error: {data.get('error')}")
        return []
    return data['movies']

def main():
    print("=" * 70)
    print("  MOVIESHOWS3 DATABASE AUDIT")
    print("=" * 70)
    print()

    movies_raw = fetch_movies()
    print(f"Total rows from API: {len(movies_raw)}")

    # Deduplicate
    seen = set()
    movies = []
    for m in movies_raw:
        mid = m.get('id')
        if mid not in seen:
            seen.add(mid)
            movies.append(m)

    total = len(movies)
    print(f"Unique movies/shows: {total}")
    print()

    # Type breakdown
    type_counts = {}
    for m in movies:
        t = m.get('type', 'unknown')
        type_counts[t] = type_counts.get(t, 0) + 1
    print(f"Types: {type_counts}")
    print()

    # Rating stats
    with_rating = sum(1 for m in movies if m.get('imdb_rating'))
    without_rating = total - with_rating
    print(f"With IMDB rating:    {with_rating} / {total} ({100*with_rating//total}%)")
    print(f"Without rating:      {without_rating}")

    # IMDB ID stats
    with_imdb_id = sum(1 for m in movies if m.get('imdb_id'))
    print(f"With IMDB ID:        {with_imdb_id} / {total} ({100*with_imdb_id//total}%)")
    print()

    # Provider stats
    with_providers = 0
    without_providers = 0
    provider_counts = {}
    multi_provider = 0

    for m in movies:
        provs = m.get('providers', [])
        if provs:
            with_providers += 1
            if len(provs) > 1:
                multi_provider += 1
            for p in provs:
                name = p.get('name', '?')
                provider_counts[name] = provider_counts.get(name, 0) + 1
        else:
            without_providers += 1

    print(f"With providers:      {with_providers} / {total} ({100*with_providers//total}%)")
    print(f"Without providers:   {without_providers} / {total} ({100*without_providers//total}%)")
    print(f"Multi-provider:      {multi_provider}")
    print()

    print("Provider distribution:")
    for name, count in sorted(provider_counts.items(), key=lambda x: -x[1]):
        pct = 100 * count / total
        bar = '#' * int(pct)
        print(f"  {name:30s} {count:5d}  ({pct:4.1f}%) {bar}")
    print()

    # Show movies WITHOUT providers that have trailers (candidates for YouTube scraping)
    no_prov_with_trailer = [m for m in movies if not m.get('providers') and m.get('trailer_id')]
    print(f"Movies WITHOUT providers but WITH trailers: {len(no_prov_with_trailer)}")
    print("  (These are candidates for YouTube channel-based provider detection)")
    print()

    # Show first 20 untagged movies
    print("--- First 20 UNTAGGED movies (no providers) ---")
    for m in no_prov_with_trailer[:20]:
        title = m.get('title', '?')
        mtype = m.get('type', '?')
        rating = m.get('imdb_rating', 'N/A')
        trailer = m.get('trailer_id', '')
        yt_url = f"https://youtube.com/watch?v={trailer}" if trailer else "none"
        print(f"  [{m['id']}] {title} ({mtype}) rating={rating}")
        print(f"         trailer: {yt_url}")
    print()

    # Show first 10 TAGGED movies for verification
    print("--- First 10 TAGGED movies (have providers) ---")
    count = 0
    for m in movies:
        if m.get('providers') and count < 10:
            title = m.get('title', '?')
            mtype = m.get('type', '?')
            rating = m.get('imdb_rating', 'N/A')
            imdb = m.get('imdb_id', 'N/A')
            pnames = ', '.join(p.get('name', '?') for p in m['providers'])
            print(f"  [{m['id']}] {title} ({mtype}) rating={rating} imdb={imdb}")
            print(f"         providers: {pnames}")
            count += 1

if __name__ == '__main__':
    main()
