#!/usr/bin/env python3
"""Quick test: fetch movies from live API and report current data state"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import requests

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Referer': 'https://findtorontoevents.ca/',
}

url = 'https://findtorontoevents.ca/MOVIESHOWS3/api/get-movies.php'
try:
    r = requests.get(url, headers=headers, timeout=30)
    data = r.json()
    if data.get('success'):
        movies = data['movies']
        print(f'Total rows from API: {len(movies)}')

        # Deduplicate by movie id
        seen = set()
        unique = []
        for m in movies:
            mid = m.get('id')
            if mid not in seen:
                seen.add(mid)
                unique.append(m)

        types = {}
        with_rating = 0
        with_providers = 0
        with_trailer = 0
        with_imdb_id_count = 0
        provider_counts = {}

        for m in unique:
            t = m.get('type', 'unknown')
            types[t] = types.get(t, 0) + 1
            if m.get('imdb_rating'):
                with_rating += 1
            if m.get('trailer_id'):
                with_trailer += 1
            if m.get('imdb_id'):
                with_imdb_id_count += 1
            provs = m.get('providers', [])
            if provs:
                with_providers += 1
                for p in provs:
                    pname = p.get('name', '?')
                    provider_counts[pname] = provider_counts.get(pname, 0) + 1

        print(f'Unique movies/shows: {len(unique)}')
        print(f'Types: {types}')
        print(f'With rating: {with_rating} / {len(unique)}')
        print(f'With IMDB ID: {with_imdb_id_count} / {len(unique)}')
        print(f'With streaming providers: {with_providers} / {len(unique)}')
        print(f'With trailers: {with_trailer} / {len(unique)}')
        print()

        print('Provider distribution:')
        for name, count in sorted(provider_counts.items(), key=lambda x: -x[1]):
            print(f'  {name}: {count}')
        print()

        # Show 5 sample movies WITH providers
        print('--- Sample movies WITH providers ---')
        count = 0
        for m in unique:
            if m.get('providers') and count < 5:
                title = m.get('title', '?')
                rating = m.get('imdb_rating', 'N/A')
                imdb_id = m.get('imdb_id', 'N/A')
                pnames = ', '.join(p.get('name', '?') for p in m['providers'])
                print(f'  [{m["id"]}] {title} - rating={rating} - imdb={imdb_id} - providers: {pnames}')
                count += 1

        print()

        # Show 5 sample movies WITHOUT providers
        print('--- Sample movies WITHOUT providers ---')
        count = 0
        for m in unique:
            if not m.get('providers') and count < 5:
                title = m.get('title', '?')
                rating = m.get('imdb_rating', 'N/A')
                tmdb = m.get('tmdb_id', 'N/A')
                print(f'  [{m["id"]}] {title} - rating={rating} - tmdb={tmdb}')
                count += 1

    else:
        print(f'ERROR: {data.get("error")}')
except Exception as e:
    print(f'FAILED: {e}')
