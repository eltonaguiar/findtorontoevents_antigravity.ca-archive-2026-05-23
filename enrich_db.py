"""
MovieShows Database Enrichment Script
=====================================
Uses TMDB API to:
1. Find tmdb_id and imdb_id for manually-entered movies (IDs 1-279)
2. Fetch imdb_id for TMDB entries that are missing it (IDs 280+)
3. Get correct streaming providers (Canadian region) via TMDB watch/providers API
4. Get IMDB ratings via TMDB
5. Flag duplicates
6. Validate existing data

Outputs a comprehensive CSV with corrections.
"""

import json
import csv
import time
import urllib.request
import urllib.error
import os
import sys

TMDB_API_KEY = 'b84ff7bfe35ffad8779b77bcbbda317f'
TMDB_BASE = 'https://api.themoviedb.org/3'
AUDIT_FILE = r'e:\findtorontoevents_antigravity.ca\db_audit_result.json'
OUTPUT_DIR = r'e:\findtorontoevents_antigravity.ca'

# Rate limiter
last_request_time = 0

def tmdb_request(endpoint, params=None):
    """Make a TMDB API request with rate limiting."""
    global last_request_time
    
    # Rate limit: max 4 requests per second
    elapsed = time.time() - last_request_time
    if elapsed < 0.3:
        time.sleep(0.3 - elapsed)
    
    url = f'{TMDB_BASE}{endpoint}'
    if params:
        query_parts = [f'{k}={urllib.request.quote(str(v))}' for k, v in params.items()]
        url += '?' + '&'.join(query_parts)
    else:
        url += f'?api_key={TMDB_API_KEY}'
    
    if 'api_key' not in url:
        url += f'&api_key={TMDB_API_KEY}'
    
    last_request_time = time.time()
    
    try:
        req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'MovieShowsAudit/1.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  Rate limited, waiting 2s...")
            time.sleep(2)
            return tmdb_request(endpoint, params)
        elif e.code == 404:
            return None
        else:
            print(f"  HTTP Error {e.code}: {url}")
            return None
    except Exception as e:
        print(f"  Request error: {e}")
        return None


def search_tmdb(title, type_str, year=None):
    """Search TMDB for a movie/tv entry by title."""
    media_type = 'movie' if type_str == 'movie' else 'tv'
    params = {
        'api_key': TMDB_API_KEY,
        'query': title,
        'include_adult': 'false',
    }
    if year and year > 1900:
        if media_type == 'movie':
            params['primary_release_year'] = str(year)
        else:
            params['first_air_date_year'] = str(year)
    
    result = tmdb_request(f'/search/{media_type}', params)
    if result and result.get('results'):
        # Return the best match
        return result['results'][0]
    
    # Try without year constraint if no results
    if year:
        params.pop('primary_release_year', None)
        params.pop('first_air_date_year', None)
        result = tmdb_request(f'/search/{media_type}', params)
        if result and result.get('results'):
            return result['results'][0]
    
    return None


def get_tmdb_details(tmdb_id, type_str):
    """Get full TMDB details including external IDs."""
    media_type = 'movie' if type_str == 'movie' else 'tv'
    params = {
        'api_key': TMDB_API_KEY,
        'append_to_response': 'external_ids,videos,watch/providers',
    }
    return tmdb_request(f'/{media_type}/{tmdb_id}', params)


def get_external_ids(tmdb_id, type_str):
    """Get external IDs (IMDB ID etc) for a TMDB entry."""
    media_type = 'movie' if type_str == 'movie' else 'tv'
    params = {'api_key': TMDB_API_KEY}
    return tmdb_request(f'/{media_type}/{tmdb_id}/external_ids', params)


def get_watch_providers(tmdb_id, type_str):
    """Get streaming providers for CA (Canada) region."""
    media_type = 'movie' if type_str == 'movie' else 'tv'
    params = {'api_key': TMDB_API_KEY}
    result = tmdb_request(f'/{media_type}/{tmdb_id}/watch/providers', params)
    if result and result.get('results'):
        # Try CA first, then US
        ca_data = result['results'].get('CA')
        us_data = result['results'].get('US')
        providers_data = ca_data or us_data
        if providers_data:
            providers = []
            # Flatrate = subscription streaming
            for p in providers_data.get('flatrate', []):
                providers.append({
                    'id': p.get('provider_id'),
                    'name': p.get('provider_name'),
                    'logo': f"https://image.tmdb.org/t/p/original{p.get('logo_path')}" if p.get('logo_path') else None,
                    'type': 'flatrate'
                })
            return providers
    return []


def get_trailer_url(tmdb_id, type_str):
    """Get YouTube trailer URL from TMDB."""
    media_type = 'movie' if type_str == 'movie' else 'tv'
    params = {'api_key': TMDB_API_KEY}
    result = tmdb_request(f'/{media_type}/{tmdb_id}/videos', params)
    if result and result.get('results'):
        # Prioritize official trailers
        videos = result['results']
        trailers = [v for v in videos if v.get('type') == 'Trailer' and v.get('site') == 'YouTube']
        if trailers:
            # Prefer official ones
            official = [t for t in trailers if t.get('official')]
            if official:
                return f"https://www.youtube.com/watch?v={official[0]['key']}", official[0]['key']
            return f"https://www.youtube.com/watch?v={trailers[0]['key']}", trailers[0]['key']
        
        # Fallback to teasers
        teasers = [v for v in videos if v.get('type') == 'Teaser' and v.get('site') == 'YouTube']
        if teasers:
            return f"https://www.youtube.com/watch?v={teasers[0]['key']}", teasers[0]['key']
    return None, None


def main():
    print("=" * 80)
    print("MOVIESHOWS DATABASE ENRICHMENT")
    print("=" * 80)
    
    # Load audit data
    with open(AUDIT_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    movies = data['all_movies']
    existing_providers = data['streaming_providers']
    
    print(f"Loaded {len(movies)} movies from audit")
    print(f"Loaded {len(existing_providers)} existing provider entries")
    
    # === PHASE 1: Find duplicates ===
    print("\n" + "=" * 80)
    print("PHASE 1: Identifying Duplicates")
    print("=" * 80)
    
    from collections import Counter
    title_type_counts = Counter((m.get('title'), m.get('type')) for m in movies)
    duplicates = {k: v for k, v in title_type_counts.items() if v > 1}
    
    duplicate_entries = []
    for (title, typ), count in duplicates.items():
        dup_movies = [m for m in movies if m.get('title') == title and m.get('type') == typ]
        # Keep the one with the most data (prefer tmdb_id > imdb_id > source)
        def score(m):
            s = 0
            if m.get('tmdb_id'): s += 100
            if m.get('imdb_id'): s += 50
            if m.get('source'): s += 25
            if m.get('trailer_url'): s += 10
            if m.get('imdb_rating'): s += 5
            return s
        
        dup_movies.sort(key=score, reverse=True)
        keep = dup_movies[0]
        remove = dup_movies[1:]
        
        for r in remove:
            duplicate_entries.append({
                'action': 'DELETE_DUPLICATE',
                'id': r['id'],
                'title': r['title'],
                'type': r['type'],
                'keep_id': keep['id'],
                'reason': f'Duplicate of ID {keep["id"]} which has more data'
            })
    
    print(f"Found {len(duplicates)} duplicate title+type combos")
    print(f"Marked {len(duplicate_entries)} entries for deletion")
    
    # === PHASE 2: Enrich manual entries (IDs 1-279) - Find their TMDB IDs ===
    print("\n" + "=" * 80)
    print("PHASE 2: Enriching Manual Entries (IDs 1-279) via TMDB Search")
    print("=" * 80)
    
    manual_movies = [m for m in movies if m.get('id') and m['id'] <= 279]
    # Remove duplicates that were marked for deletion
    delete_ids = set(d['id'] for d in duplicate_entries)
    manual_movies = [m for m in manual_movies if m['id'] not in delete_ids]
    
    manual_enrichment = []
    batch_size = 50  # Process in batches to be able to resume
    
    progress_file = os.path.join(OUTPUT_DIR, 'enrichment_progress.json')
    if os.path.exists(progress_file):
        with open(progress_file, 'r') as f:
            progress = json.load(f)
        manual_enrichment = progress.get('manual_enrichment', [])
        processed_ids = set(e['id'] for e in manual_enrichment)
        print(f"Resuming from progress file ({len(processed_ids)} already processed)")
    else:
        processed_ids = set()
    
    remaining = [m for m in manual_movies if m['id'] not in processed_ids]
    print(f"Processing {len(remaining)} manual movies...")
    
    for i, movie in enumerate(remaining):
        print(f"  [{i+1}/{len(remaining)}] Searching for: {movie['title']} ({movie['year']}, {movie['type']})")
        
        search_result = search_tmdb(movie['title'], movie['type'], movie.get('year'))
        
        enriched = {
            'id': movie['id'],
            'title': movie['title'],
            'type': movie['type'],
            'year': movie.get('year'),
            'original_source': movie.get('source'),
            'original_trailer_url': movie.get('trailer_url'),
            'original_imdb_rating': movie.get('imdb_rating'),
        }
        
        if search_result:
            tmdb_id = search_result.get('id')
            enriched['tmdb_id'] = tmdb_id
            
            # Get full details
            details = get_tmdb_details(tmdb_id, movie['type'])
            if details:
                # Extract IMDB ID
                ext_ids = details.get('external_ids', {})
                enriched['imdb_id'] = ext_ids.get('imdb_id')
                
                # Extract rating
                enriched['tmdb_rating'] = details.get('vote_average')
                enriched['tmdb_vote_count'] = details.get('vote_count')
                
                # Extract genres
                genres = details.get('genres', [])
                enriched['genre'] = ', '.join(g['name'] for g in genres) if genres else None
                
                # Extract poster
                poster = details.get('poster_path')
                enriched['poster_url'] = f"https://image.tmdb.org/t/p/w500{poster}" if poster else None
                
                # Extract trailer
                videos = details.get('videos', {}).get('results', [])
                trailers = [v for v in videos if v.get('type') == 'Trailer' and v.get('site') == 'YouTube']
                if trailers:
                    official = [t for t in trailers if t.get('official')]
                    best = official[0] if official else trailers[0]
                    enriched['trailer_url'] = f"https://www.youtube.com/watch?v={best['key']}"
                    enriched['trailer_youtube_id'] = best['key']
                
                # Extract streaming providers (Canada)
                wp = details.get('watch/providers', {}).get('results', {})
                ca_providers = wp.get('CA', {}).get('flatrate', [])
                us_providers = wp.get('US', {}).get('flatrate', [])
                providers = ca_providers or us_providers
                enriched['streaming_providers'] = [
                    {'id': p['provider_id'], 'name': p['provider_name']}
                    for p in providers
                ]
                
                # Build source string
                if enriched['streaming_providers']:
                    enriched['source'] = ', '.join(p['name'] for p in enriched['streaming_providers'])
                else:
                    enriched['source'] = movie.get('source', 'Unknown')
                
                print(f"    ✓ Found: TMDB={tmdb_id}, IMDB={enriched.get('imdb_id')}, Rating={enriched.get('tmdb_rating')}, Providers={enriched.get('source')}")
            else:
                enriched['error'] = 'Details fetch failed'
                print(f"    ✗ Details fetch failed for TMDB ID {tmdb_id}")
        else:
            enriched['tmdb_id'] = None
            enriched['error'] = 'Not found on TMDB'
            print(f"    ✗ Not found on TMDB")
        
        manual_enrichment.append(enriched)
        
        # Save progress every 25 items
        if (i + 1) % 25 == 0:
            with open(progress_file, 'w') as f:
                json.dump({'manual_enrichment': manual_enrichment}, f, indent=2, default=str)
            print(f"  Progress saved ({len(manual_enrichment)} items)")
    
    # Save final progress
    with open(progress_file, 'w') as f:
        json.dump({'manual_enrichment': manual_enrichment}, f, indent=2, default=str)
    
    # === PHASE 3: Enrich TMDB entries missing IMDB IDs ===
    print("\n" + "=" * 80)
    print("PHASE 3: Fetching missing IMDB IDs for TMDB entries")
    print("=" * 80)
    
    tmdb_movies_missing_imdb = [m for m in movies if m.get('tmdb_id') and not m.get('imdb_id') and m['id'] not in delete_ids]
    print(f"Found {len(tmdb_movies_missing_imdb)} TMDB entries missing IMDB ID")
    
    # Load existing progress for phase 3
    phase3_file = os.path.join(OUTPUT_DIR, 'phase3_progress.json')
    if os.path.exists(phase3_file):
        with open(phase3_file, 'r') as f:
            phase3_data = json.load(f)
        imdb_enrichment = phase3_data.get('imdb_enrichment', [])
        p3_processed = set(e['id'] for e in imdb_enrichment)
        print(f"Resuming from progress ({len(p3_processed)} already processed)")
    else:
        imdb_enrichment = []
        p3_processed = set()
    
    remaining_tmdb = [m for m in tmdb_movies_missing_imdb if m['id'] not in p3_processed]
    # Limit to first 500 for this run
    batch = remaining_tmdb[:500]
    print(f"Processing {len(batch)} of {len(remaining_tmdb)} remaining entries...")
    
    for i, movie in enumerate(batch):
        if (i + 1) % 50 == 0:
            print(f"  Processing {i+1}/{len(batch)}...")
        
        ext_ids = get_external_ids(movie['tmdb_id'], movie['type'])
        if ext_ids:
            imdb_id = ext_ids.get('imdb_id')
            enriched = {
                'id': movie['id'],
                'title': movie['title'],
                'tmdb_id': movie['tmdb_id'],
                'imdb_id': imdb_id,
            }
            imdb_enrichment.append(enriched)
        
        # Save progress every 100
        if (i + 1) % 100 == 0:
            with open(phase3_file, 'w') as f:
                json.dump({'imdb_enrichment': imdb_enrichment}, f, indent=2, default=str)
    
    with open(phase3_file, 'w') as f:
        json.dump({'imdb_enrichment': imdb_enrichment}, f, indent=2, default=str)
    
    # === PHASE 4: Fetch streaming providers for movies without them ===
    print("\n" + "=" * 80)
    print("PHASE 4: Fetching streaming providers for movies without them")
    print("=" * 80)
    
    existing_provider_movie_ids = set(sp.get('movie_id') for sp in existing_providers)
    movies_need_providers = [m for m in movies if m.get('tmdb_id') and m['id'] not in existing_provider_movie_ids and m['id'] not in delete_ids]
    
    phase4_file = os.path.join(OUTPUT_DIR, 'phase4_providers.json')
    if os.path.exists(phase4_file):
        with open(phase4_file, 'r') as f:
            provider_enrichment = json.load(f)
        p4_processed = set(e['id'] for e in provider_enrichment)
        print(f"Resuming from progress ({len(p4_processed)} already processed)")
    else:
        provider_enrichment = []
        p4_processed = set()
    
    remaining_for_providers = [m for m in movies_need_providers if m['id'] not in p4_processed]
    batch_p4 = remaining_for_providers[:500]
    print(f"Processing {len(batch_p4)} of {len(remaining_for_providers)} entries for providers...")
    
    for i, movie in enumerate(batch_p4):
        if (i + 1) % 50 == 0:
            print(f"  Processing {i+1}/{len(batch_p4)}...")
        
        providers = get_watch_providers(movie['tmdb_id'], movie['type'])
        enriched = {
            'id': movie['id'],
            'title': movie['title'],
            'tmdb_id': movie['tmdb_id'],
            'type': movie['type'],
            'providers': providers,
            'source_string': ', '.join(p['name'] for p in providers) if providers else None,
        }
        provider_enrichment.append(enriched)
        
        if (i + 1) % 100 == 0:
            with open(phase4_file, 'w') as f:
                json.dump(provider_enrichment, f, indent=2, default=str)
    
    with open(phase4_file, 'w') as f:
        json.dump(provider_enrichment, f, indent=2, default=str)
    
    # === GENERATE OUTPUT CSVs ===
    print("\n" + "=" * 80)
    print("GENERATING OUTPUT FILES")
    print("=" * 80)
    
    # CSV 1: Movies table updates
    movies_csv = os.path.join(OUTPUT_DIR, 'movies_corrections.csv')
    with open(movies_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['id', 'title', 'type', 'release_year', 'tmdb_id', 'imdb_id', 'imdb_rating', 'vote_count', 'source', 'trailer_url', 'poster_url', 'genre', 'action', 'notes'])
        
        # Manual entries enrichment
        for e in manual_enrichment:
            action = 'UPDATE' if e.get('tmdb_id') else 'NEEDS_MANUAL_REVIEW'
            notes = []
            if e.get('error'):
                notes.append(e['error'])
            if e.get('tmdb_id') and not e.get('original_trailer_url'):
                notes.append('Added trailer')
            
            writer.writerow([
                e.get('id'),
                e.get('title'),
                e.get('type'),
                e.get('year'),
                e.get('tmdb_id'),
                e.get('imdb_id'),
                e.get('tmdb_rating'),
                e.get('tmdb_vote_count'),
                e.get('source', e.get('original_source')),
                e.get('trailer_url', e.get('original_trailer_url')),
                e.get('poster_url'),
                e.get('genre'),
                action,
                '; '.join(notes) if notes else ''
            ])
        
        # IMDB enrichment for TMDB entries
        for e in imdb_enrichment:
            if e.get('imdb_id'):
                writer.writerow([
                    e.get('id'),
                    e.get('title'),
                    '', '', e.get('tmdb_id'),
                    e.get('imdb_id'),
                    '', '', '', '', '', '',
                    'UPDATE_IMDB_ID',
                    'Added IMDB ID from TMDB external_ids'
                ])
        
        # Duplicates
        for d in duplicate_entries:
            writer.writerow([
                d.get('id'),
                d.get('title'),
                d.get('type'),
                '', '', '', '', '', '', '', '', '',
                'DELETE_DUPLICATE',
                d.get('reason')
            ])
    
    print(f"✓ Movies corrections: {movies_csv}")
    
    # CSV 2: Streaming providers to add
    providers_csv = os.path.join(OUTPUT_DIR, 'streaming_providers_to_add.csv')
    with open(providers_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['movie_id', 'title', 'provider_id', 'provider_name', 'provider_logo', 'display_priority', 'is_active'])
        
        # From manual enrichment
        for e in manual_enrichment:
            for idx, p in enumerate(e.get('streaming_providers', [])):
                writer.writerow([
                    e.get('id'),
                    e.get('title'),
                    p.get('id'),
                    p.get('name'),
                    '', idx,
                    1
                ])
        
        # From phase 4
        for e in provider_enrichment:
            for idx, p in enumerate(e.get('providers', [])):
                writer.writerow([
                    e.get('id'),
                    e.get('title'),
                    p.get('id'),
                    p.get('name'),
                    p.get('logo', ''),
                    idx,
                    1
                ])
    
    print(f"✓ Streaming providers: {providers_csv}")
    
    # CSV 3: Suspicious ratings
    suspicious_csv = os.path.join(OUTPUT_DIR, 'suspicious_ratings.csv')
    with open(suspicious_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['id', 'title', 'type', 'year', 'current_rating', 'tmdb_id', 'notes'])
        
        for m in movies:
            if m.get('imdb_rating') and (m['imdb_rating'] > 9.5 or m['imdb_rating'] < 1.0):
                writer.writerow([
                    m['id'], m['title'], m['type'], m['year'],
                    m['imdb_rating'], m.get('tmdb_id'),
                    'Rating 10.0 is suspicious - likely from very few votes'
                ])
    
    print(f"✓ Suspicious ratings: {suspicious_csv}")
    
    # Summary
    print("\n" + "=" * 80)
    print("ENRICHMENT SUMMARY")
    print("=" * 80)
    found = len([e for e in manual_enrichment if e.get('tmdb_id')])
    not_found = len([e for e in manual_enrichment if not e.get('tmdb_id')])
    print(f"Manual entries found on TMDB: {found}/{len(manual_enrichment)}")
    print(f"Manual entries NOT found: {not_found}/{len(manual_enrichment)}")
    
    imdb_found = len([e for e in imdb_enrichment if e.get('imdb_id')])
    print(f"IMDB IDs fetched: {imdb_found}/{len(imdb_enrichment)}")
    
    providers_found = len([e for e in provider_enrichment if e.get('providers')])
    print(f"Movies with providers found: {providers_found}/{len(provider_enrichment)}")
    
    print(f"Duplicate entries to delete: {len(duplicate_entries)}")
    print(f"\nOutput files:")
    print(f"  1. {movies_csv}")
    print(f"  2. {providers_csv}")
    print(f"  3. {suspicious_csv}")


if __name__ == '__main__':
    main()
