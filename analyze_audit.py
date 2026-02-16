import json

with open(r'e:\findtorontoevents_antigravity.ca\db_audit_result.json', 'r') as f:
    data = json.load(f)

movies = data['all_movies']

print('=== WELL-POPULATED MOVIES (with tmdb_id) ===')
well = [m for m in movies if m.get('tmdb_id')]
for m in well[:10]:
    print(f"  [{m['id']}] {m['title']} ({m['year']}) tmdb:{m['tmdb_id']} imdb:{m['imdb_id']} rating:{m['imdb_rating']} source:{m['source']}")

print()
print('=== POORLY POPULATED MOVIES (no tmdb_id, first 10) ===')
poor = [m for m in movies if not m.get('tmdb_id')]
for m in poor[:10]:
    print(f"  [{m['id']}] {m['title']} ({m['year']}) tmdb:{m['tmdb_id']} imdb:{m['imdb_id']} rating:{m['imdb_rating']} source:{m['source']}")

print()
has_tmdb = len(well)
has_source = len([m for m in movies if m.get('source')])
has_trailer = len([m for m in movies if m.get('trailer_url')])
has_imdb = len([m for m in movies if m.get('imdb_id')])
print(f'Has TMDB ID: {has_tmdb}/{len(movies)}')
print(f'Has Source: {has_source}/{len(movies)}')
print(f'Has trailer_url: {has_trailer}/{len(movies)}')
print(f'Has IMDB ID: {has_imdb}/{len(movies)}')

manual = [m for m in movies if m.get('id') and m['id'] <= 279]
tmdb_entries = [m for m in movies if m.get('id') and m['id'] > 279]
print(f'\nManual/early entries (id<=279): {len(manual)}')
print(f"  With source: {len([m for m in manual if m.get('source')])}")
print(f"  With tmdb_id: {len([m for m in manual if m.get('tmdb_id')])}")
print(f"  With imdb_id: {len([m for m in manual if m.get('imdb_id')])}")
print(f"  With trailer_url: {len([m for m in manual if m.get('trailer_url')])}")
print(f'TMDB bulk entries (id>279): {len(tmdb_entries)}')
print(f"  With source: {len([m for m in tmdb_entries if m.get('source')])}")
print(f"  With tmdb_id: {len([m for m in tmdb_entries if m.get('tmdb_id')])}")
print(f"  With imdb_id: {len([m for m in tmdb_entries if m.get('imdb_id')])}")
print(f"  With trailer_url: {len([m for m in tmdb_entries if m.get('trailer_url')])}")

# Check provider data quality
print()
print('=== STREAMING PROVIDERS ANALYSIS ===')
providers = data['streaming_providers']
print(f'Total provider entries: {len(providers)}')
print(f'Provider distribution: {data["provider_distribution"]}')

# Check if provider entries link to valid movies
provider_movie_ids = set(sp.get('movie_id') for sp in providers)
valid_movie_ids = set(m.get('id') for m in movies)
orphan_providers = provider_movie_ids - valid_movie_ids
print(f'Orphaned provider entries (no matching movie): {len(orphan_providers)}')

# Sample providers
print()
print('=== SAMPLE PROVIDERS (first 10) ===')
for p in providers[:10]:
    movie = next((m for m in movies if m.get('id') == p.get('movie_id')), None)
    movie_title = movie['title'] if movie else 'UNKNOWN'
    print(f"  Movie [{p.get('movie_id')}] {movie_title} -> {p.get('provider_name')} (id:{p.get('provider_id')}) active:{p.get('is_active')}")

# Show some specific data issues
print()
print('=== SPECIFIC DATA ISSUES ===')

# 1. Movies with "In Theatres" source but might be streaming
in_theatres = [m for m in movies if m.get('source') == 'In Theatres']
print(f"1. Movies with source='In Theatres': {len(in_theatres)}")

# 2. Movies with suspicious IMDB ratings (too high or too low)
suspicious_ratings = [m for m in movies if m.get('imdb_rating') and (m['imdb_rating'] > 9.5 or m['imdb_rating'] < 1.0)]
print(f"2. Movies with suspicious IMDB ratings: {len(suspicious_ratings)}")
for m in suspicious_ratings[:5]:
    print(f"   [{m['id']}] {m['title']} - rating: {m['imdb_rating']}")

# 3. Duplicate titles
from collections import Counter
title_counts = Counter((m.get('title'), m.get('type')) for m in movies)
duplicates = {k: v for k, v in title_counts.items() if v > 1}
print(f"3. Duplicate title+type combinations: {len(duplicates)}")
for (title, typ), count in list(duplicates.items())[:10]:
    dup_movies = [m for m in movies if m.get('title') == title and m.get('type') == typ]
    ids = [m.get('id') for m in dup_movies]
    print(f"   '{title}' ({typ}): {count}x - IDs: {ids}")
