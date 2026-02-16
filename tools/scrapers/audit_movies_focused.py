#!/usr/bin/env python3
"""
Focused audit: Movies (type='movie') with trailers but missing providers.
Uses the live API which already joins movies -> trailers -> streaming_providers.
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import requests
from datetime import datetime

def main():
    print("=" * 70)
    print("FOCUSED MOVIE PROVIDER AUDIT (type='movie' only)")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Fetch from API (already joins movies INNER JOIN trailers)
    url = 'https://findtorontoevents.ca/MOVIESHOWS3/api/get-movies.php'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://findtorontoevents.ca/',
    }
    r = requests.get(url, headers=headers, timeout=60)
    data = r.json()
    if not data.get('success'):
        print(f"API error: {data.get('error')}")
        return

    # Deduplicate by movie ID
    seen = set()
    all_content = []
    for m in data['movies']:
        mid = m.get('id')
        if mid not in seen:
            seen.add(mid)
            all_content.append(m)

    # Filter to type='movie' only
    movies = [m for m in all_content if m.get('type') == 'movie']
    tv_shows = [m for m in all_content if m.get('type') == 'tv']

    # Split by provider status
    movies_with_providers = [m for m in movies if m.get('providers')]
    movies_without_providers = [m for m in movies if not m.get('providers')]

    tv_with_providers = [m for m in tv_shows if m.get('providers')]
    tv_without_providers = [m for m in tv_shows if not m.get('providers')]

    print(f"\n1. TOTAL CONTENT WITH TRAILERS (from trailers table via API)")
    print(f"   All content: {len(all_content)}")
    print(f"   Movies (type='movie'): {len(movies)}")
    print(f"   TV Shows (type='tv'): {len(tv_shows)}")

    print(f"\n2. MOVIES MISSING PROVIDER DATA")
    print(f"   Movies WITH providers: {len(movies_with_providers)}")
    print(f"   Movies WITHOUT providers: {len(movies_without_providers)}")
    pct = len(movies_without_providers) / len(movies) * 100 if movies else 0
    print(f"   >> {pct:.1f}% of movies are MISSING provider tags <<")

    print(f"\n   TV Shows WITH providers: {len(tv_with_providers)}")
    print(f"   TV Shows WITHOUT providers: {len(tv_without_providers)}")
    tv_pct = len(tv_without_providers) / len(tv_shows) * 100 if tv_shows else 0
    print(f"   >> {tv_pct:.1f}% of TV shows are MISSING provider tags <<")

    total_missing = len(movies_without_providers) + len(tv_without_providers)
    total_pct = total_missing / len(all_content) * 100 if all_content else 0
    print(f"\n   OVERALL: {total_missing} / {len(all_content)} ({total_pct:.1f}%) missing providers")

    # Provider breakdown for movies that DO have providers
    print(f"\n3. PROVIDER DISTRIBUTION (movies with providers)")
    provider_counts = {}
    for m in movies_with_providers:
        for p in m.get('providers', []):
            pname = p.get('name', '?')
            provider_counts[pname] = provider_counts.get(pname, 0) + 1
    for name, count in sorted(provider_counts.items(), key=lambda x: -x[1]):
        print(f"   {name}: {count} movies")

    # Sample 50 movies missing providers (most recent first - API returns by created_at DESC)
    print(f"\n4. SAMPLE: 50 MOVIES MISSING PROVIDERS (most recent first)")
    print(f"   {'ID':>5} {'Title':<50} {'Year':>5} {'Rating':>7} {'YouTube ID':<15}")
    print(f"   {'-'*95}")
    for m in movies_without_providers[:50]:
        title = (m.get('title') or '?')[:49]
        year = m.get('release_year', '?')
        rating = m.get('imdb_rating') or 'N/A'
        trailer = m.get('trailer_id', 'N/A')
        print(f"   {m['id']:>5} {title:<50} {year:>5} {str(rating):>7} {trailer:<15}")

    # High-profile movies missing providers (by IMDB rating)
    print(f"\n5. HIGH-PROFILE MOVIES MISSING PROVIDERS (rating >= 7.0)")
    rated_missing = [m for m in movies_without_providers
                     if m.get('imdb_rating') and float(m.get('imdb_rating', 0)) >= 7.0]
    rated_missing.sort(key=lambda x: -float(x.get('imdb_rating', 0)))
    print(f"   Found {len(rated_missing)} well-rated movies with NO provider tag")
    print(f"   {'ID':>5} {'Title':<50} {'Year':>5} {'Rating':>7}")
    print(f"   {'-'*70}")
    for m in rated_missing[:30]:
        title = (m.get('title') or '?')[:49]
        print(f"   {m['id']:>5} {title:<50} {m.get('release_year', '?'):>5} {m.get('imdb_rating'):>7}")

    # Summary
    print(f"\n{'='*70}")
    print(f"EXECUTIVE SUMMARY")
    print(f"{'='*70}")
    print(f"  Data source: Live API (get-movies.php)")
    print(f"  Query path: movies INNER JOIN trailers (active trailers only)")
    print(f"")
    print(f"  MOVIES: {len(movies_without_providers)} / {len(movies)} ({pct:.1f}%) MISSING providers")
    print(f"  TV:     {len(tv_without_providers)} / {len(tv_shows)} ({tv_pct:.1f}%) MISSING providers")
    print(f"  TOTAL:  {total_missing} / {len(all_content)} ({total_pct:.1f}%) MISSING providers")
    print(f"")
    print(f"  High-rated movies (>= 7.0) missing providers: {len(rated_missing)}")
    print(f"  All movies with trailers have youtube_id from trailers table")


if __name__ == '__main__':
    main()
