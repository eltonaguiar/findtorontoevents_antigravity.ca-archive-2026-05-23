#!/usr/bin/env python3
"""
Audit movies for missing streaming provider data.
Fetches from the live API and analyzes:
1. Movies with trailers but NO streaming providers
2. YouTube trailer URLs to detect provider channels/descriptions
3. Generates CSV report of movies needing provider fixes
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import requests
import csv
import json
import re
import time
from datetime import datetime
from pathlib import Path

# Known YouTube channels that indicate streaming providers
YOUTUBE_CHANNEL_PROVIDERS = {
    # Netflix channels
    'netflix': 'Netflix',
    'netflix film': 'Netflix',
    'netflix series': 'Netflix',
    'still watching netflix': 'Netflix',
    'netflixnordic': 'Netflix',
    'netflix asia': 'Netflix',
    'netflix anime': 'Netflix',
    'netflix uk & ireland': 'Netflix',
    'netflix india': 'Netflix',
    'netflix latinoamerica': 'Netflix',
    # Prime Video channels
    'prime video': 'Prime Video',
    'amazon prime video': 'Prime Video',
    'amazon prime video uk': 'Prime Video',
    'prime video ca': 'Prime Video',
    'amazon mgm studios': 'Prime Video',
    # Disney+ channels
    'disney+': 'Disney+',
    'disney plus': 'Disney+',
    'walt disney studios': 'Disney+',
    'disney': 'Disney+',
    'disneymovietrailers': 'Disney+',
    'pixar': 'Disney+',
    'marvel entertainment': 'Disney+',
    '20th century studios': 'Disney+',
    'searchlight pictures': 'Disney+',
    # Apple TV+
    'apple tv': 'Apple TV+',
    'apple tv+': 'Apple TV+',
    # Max / HBO
    'max': 'Max',
    'hbo': 'Max',
    'hbo max': 'Max',
    'warner bros. pictures': 'Max',
    'warner bros. entertainment': 'Max',
    # Paramount+
    'paramount+': 'Paramount+',
    'paramount pictures': 'Paramount+',
    'paramount plus': 'Paramount+',
    # Hulu
    'hulu': 'Hulu',
    # Crave
    'crave': 'Crave',
    # Peacock
    'peacock': 'Peacock',
    'nbc': 'Peacock',
    'universal pictures': 'Peacock',
}

# Patterns in YouTube video titles/descriptions that indicate providers
PROVIDER_TITLE_PATTERNS = {
    'Netflix': [
        r'\bnetflix\b',
        r'\bon netflix\b',
        r'\bnetflix original\b',
    ],
    'Prime Video': [
        r'\bprime video\b',
        r'\bamazon prime\b',
        r'\bon prime\b',
        r'\bprimevideo\b',
    ],
    'Disney+': [
        r'\bdisney\+\b',
        r'\bdisney plus\b',
        r'\bdisneyplus\b',
        r'\bon disney\+\b',
    ],
    'Apple TV+': [
        r'\bapple tv\+\b',
        r'\bapple tv plus\b',
        r'\bon apple tv\b',
    ],
    'Max': [
        r'\bhbo max\b',
        r'\bstreaming on max\b',
        r'\bmax original\b',
        r'\bon max\b',
    ],
    'Paramount+': [
        r'\bparamount\+\b',
        r'\bparamount plus\b',
    ],
    'Hulu': [
        r'\bhulu\b',
        r'\bhulu original\b',
        r'\bon hulu\b',
    ],
    'Crave': [
        r'\bcrave\b',
        r'\bcrave original\b',
    ],
}

YOUTUBE_API_KEY = 'AIzaSyBjZruHqjPi2I5XEkpfoNMO5LY-8pzbvgs'

def fetch_movies_from_api():
    """Fetch all movies from the live API."""
    url = 'https://findtorontoevents.ca/MOVIESHOWS3/api/get-movies.php'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://findtorontoevents.ca/',
    }
    r = requests.get(url, headers=headers, timeout=60)
    data = r.json()
    if not data.get('success'):
        raise Exception(f"API error: {data.get('error')}")
    return data['movies']


def deduplicate_movies(movies):
    """Deduplicate movies by ID."""
    seen = set()
    unique = []
    for m in movies:
        mid = m.get('id')
        if mid not in seen:
            seen.add(mid)
            unique.append(m)
    return unique


def fetch_youtube_info_batch(video_ids):
    """Fetch YouTube video info for a batch of IDs (max 50 per request)."""
    results = {}
    # YouTube API allows up to 50 IDs per request
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i+50]
        ids_str = ','.join(batch)
        url = f'https://www.googleapis.com/youtube/v3/videos?part=snippet&id={ids_str}&key={YOUTUBE_API_KEY}'
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200:
                data = r.json()
                for item in data.get('items', []):
                    vid = item['id']
                    snippet = item.get('snippet', {})
                    results[vid] = {
                        'channel': snippet.get('channelTitle', ''),
                        'title': snippet.get('title', ''),
                        'description': snippet.get('description', ''),
                    }
            else:
                print(f"  YouTube API error (status {r.status_code}): {r.text[:200]}")
        except Exception as e:
            print(f"  YouTube API fetch error: {e}")
        time.sleep(0.5)
    return results


def detect_provider_from_youtube(channel, title, description):
    """Detect streaming provider from YouTube video metadata."""
    detected = set()

    # Check channel name
    channel_lower = channel.lower().strip()
    for channel_key, provider_name in YOUTUBE_CHANNEL_PROVIDERS.items():
        if channel_lower == channel_key or channel_lower.startswith(channel_key):
            detected.add(provider_name)

    # Check title and description with regex patterns
    combined = (title + ' ' + description).lower()
    for provider_name, patterns in PROVIDER_TITLE_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, combined, re.IGNORECASE):
                detected.add(provider_name)
                break

    return list(detected)


def main():
    print("=" * 70)
    print("MOVIE PROVIDER AUDIT REPORT")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Step 1: Fetch all movies from API
    print("\n[1/5] Fetching movies from API...")
    raw_movies = fetch_movies_from_api()
    movies = deduplicate_movies(raw_movies)
    print(f"  Total unique movies/shows: {len(movies)}")

    # Separate by type
    movies_only = [m for m in movies if m.get('type') == 'movie']
    tv_only = [m for m in movies if m.get('type') == 'tv']
    print(f"  Movies: {len(movies_only)}")
    print(f"  TV Shows: {len(tv_only)}")

    # Step 2: Identify movies missing providers
    print("\n[2/5] Analyzing provider coverage...")
    with_providers = [m for m in movies if m.get('providers')]
    without_providers = [m for m in movies if not m.get('providers')]
    movies_without_providers = [m for m in movies_only if not m.get('providers')]
    tv_without_providers = [m for m in tv_only if not m.get('providers')]

    print(f"\n  PROVIDER COVERAGE SUMMARY:")
    print(f"  {'Category':<30} {'With Providers':>15} {'Missing':>10} {'Coverage':>10}")
    print(f"  {'-'*65}")

    total = len(movies)
    wp = len(with_providers)
    print(f"  {'All Content':<30} {wp:>15} {total - wp:>10} {wp/total*100 if total else 0:>9.1f}%")

    mt = len(movies_only)
    mwp = len([m for m in movies_only if m.get('providers')])
    print(f"  {'Movies':<30} {mwp:>15} {mt - mwp:>10} {mwp/mt*100 if mt else 0:>9.1f}%")

    tt = len(tv_only)
    twp = len([m for m in tv_only if m.get('providers')])
    print(f"  {'TV Shows':<30} {twp:>15} {tt - twp:>10} {twp/tt*100 if tt else 0:>9.1f}%")

    # Provider breakdown
    provider_counts = {}
    for m in movies:
        for p in m.get('providers', []):
            pname = p.get('name', '?')
            provider_counts[pname] = provider_counts.get(pname, 0) + 1

    print(f"\n  PROVIDER BREAKDOWN:")
    for name, count in sorted(provider_counts.items(), key=lambda x: -x[1]):
        print(f"    {name}: {count} titles")

    # Step 3: Fetch YouTube info for movies missing providers
    print("\n[3/5] Fetching YouTube trailer metadata for movies missing providers...")
    trailer_ids = []
    movie_by_trailer = {}
    for m in without_providers:
        tid = m.get('trailer_id')
        if tid:
            trailer_ids.append(tid)
            movie_by_trailer[tid] = m

    print(f"  Movies missing providers with trailers: {len(trailer_ids)}")

    youtube_info = {}
    if trailer_ids:
        print(f"  Fetching YouTube info for {len(trailer_ids)} trailers...")
        youtube_info = fetch_youtube_info_batch(trailer_ids)
        print(f"  Retrieved info for {len(youtube_info)} trailers")

    # Step 4: Detect providers from YouTube metadata
    print("\n[4/5] Analyzing YouTube metadata for provider indicators...")
    provider_suggestions = []  # (movie, detected_providers, youtube_channel)
    no_provider_detected = []

    for tid, info in youtube_info.items():
        movie = movie_by_trailer.get(tid)
        if not movie:
            continue

        detected = detect_provider_from_youtube(
            info.get('channel', ''),
            info.get('title', ''),
            info.get('description', '')
        )

        if detected:
            provider_suggestions.append({
                'id': movie.get('id'),
                'title': movie.get('title'),
                'type': movie.get('type'),
                'release_year': movie.get('release_year', ''),
                'trailer_id': tid,
                'youtube_channel': info.get('channel', ''),
                'youtube_title': info.get('title', ''),
                'detected_providers': ', '.join(detected),
                'imdb_rating': movie.get('imdb_rating', ''),
            })
        else:
            no_provider_detected.append({
                'id': movie.get('id'),
                'title': movie.get('title'),
                'type': movie.get('type'),
                'release_year': movie.get('release_year', ''),
                'trailer_id': tid,
                'youtube_channel': info.get('channel', ''),
                'youtube_title': info.get('title', ''),
            })

    # Movies without trailers at all
    no_trailer = [m for m in without_providers if not m.get('trailer_id')]

    print(f"\n  YOUTUBE ANALYSIS RESULTS:")
    print(f"    Movies with detected providers from YouTube: {len(provider_suggestions)}")
    print(f"    Movies with no provider clues from YouTube: {len(no_provider_detected)}")
    print(f"    Movies with no trailer at all: {len(no_trailer)}")

    # Step 5: Generate reports
    print("\n[5/5] Generating reports...")

    # CSV of movies that SHOULD have providers (detected from YouTube)
    csv_path = Path(__file__).parent.parent.parent / 'streaming_providers_to_add.csv'
    if provider_suggestions:
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'id', 'title', 'type', 'release_year', 'trailer_id',
                'youtube_channel', 'youtube_title', 'detected_providers', 'imdb_rating'
            ])
            writer.writeheader()
            writer.writerows(provider_suggestions)
        print(f"  Saved provider suggestions to: {csv_path}")

    # CSV of all movies missing providers (for manual review)
    missing_csv_path = Path(__file__).parent.parent.parent / 'movies_missing_providers.csv'
    all_missing = []
    for m in without_providers:
        tid = m.get('trailer_id', '')
        yt = youtube_info.get(tid, {})
        all_missing.append({
            'id': m.get('id'),
            'title': m.get('title'),
            'type': m.get('type'),
            'release_year': m.get('release_year', ''),
            'imdb_rating': m.get('imdb_rating', ''),
            'trailer_id': tid,
            'youtube_channel': yt.get('channel', ''),
        })

    with open(missing_csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'id', 'title', 'type', 'release_year', 'imdb_rating', 'trailer_id', 'youtube_channel'
        ])
        writer.writeheader()
        writer.writerows(all_missing)
    print(f"  Saved all missing providers to: {missing_csv_path}")

    # Print detailed findings
    print("\n" + "=" * 70)
    print("DETAILED FINDINGS")
    print("=" * 70)

    print(f"\n--- MOVIES THAT SHOULD HAVE PROVIDERS (from YouTube analysis) ---")
    print(f"{'ID':>5} {'Title':<45} {'Type':<6} {'Detected Providers':<30} {'YouTube Channel'}")
    print(f"{'-'*120}")
    for s in sorted(provider_suggestions, key=lambda x: x['title']):
        title = s['title'][:44]
        print(f"{s['id']:>5} {title:<45} {s['type']:<6} {s['detected_providers']:<30} {s['youtube_channel']}")

    # Show YouTube channel distribution for movies WITHOUT detected providers
    print(f"\n--- TOP YOUTUBE CHANNELS (movies with no detected provider) ---")
    channel_counts = {}
    for m in no_provider_detected:
        ch = m.get('youtube_channel', 'Unknown')
        channel_counts[ch] = channel_counts.get(ch, 0) + 1

    for ch, cnt in sorted(channel_counts.items(), key=lambda x: -x[1])[:25]:
        print(f"  {ch}: {cnt} movies")

    # Summary
    print("\n" + "=" * 70)
    print("EXECUTIVE SUMMARY")
    print("=" * 70)
    print(f"\n  Total content in database: {len(movies)}")
    print(f"  Content with providers: {len(with_providers)} ({len(with_providers)/len(movies)*100:.1f}%)")
    print(f"  Content MISSING providers: {len(without_providers)} ({len(without_providers)/len(movies)*100:.1f}%)")
    print(f"    - Movies missing: {len(movies_without_providers)}")
    print(f"    - TV shows missing: {len(tv_without_providers)}")
    print(f"\n  YouTube analysis found {len(provider_suggestions)} movies that SHOULD have providers")
    print(f"  These can be auto-tagged using the existing scrape-youtube-providers.php script")
    print(f"\n  Recommended actions:")
    print(f"    1. Auto-tag {len(provider_suggestions)} movies with providers detected from YouTube")
    print(f"    2. Use TMDB API for remaining {len(no_provider_detected)} movies with trailers but no YouTube provider clue")
    print(f"    3. Review {len(no_trailer)} movies with no trailers at all")

    return {
        'total': len(movies),
        'with_providers': len(with_providers),
        'without_providers': len(without_providers),
        'movies_missing': len(movies_without_providers),
        'tv_missing': len(tv_without_providers),
        'youtube_detected': len(provider_suggestions),
        'suggestions': provider_suggestions,
        'provider_counts': provider_counts,
    }


if __name__ == '__main__':
    main()
