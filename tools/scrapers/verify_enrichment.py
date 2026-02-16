#!/usr/bin/env python3
"""Verify enrichment data was written to database"""
import requests

h = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Referer': 'https://findtorontoevents.ca/',
}

r = requests.get('https://findtorontoevents.ca/MOVIESHOWS3/api/get-movies.php', headers=h, timeout=15)
data = r.json()
movies = data['movies']

target_ids = {'280', '281', '282', '283', '284'}
seen = set()

for m in movies:
    mid = m.get('id')
    if mid in seen:
        continue
    seen.add(mid)
    if mid in target_ids:
        provs = m.get('providers', [])
        pnames = ', '.join(p.get('name', '?') for p in provs) if provs else 'none'
        imdb_id = m.get('imdb_id', 'N/A')
        rating = m.get('imdb_rating', 'N/A')
        votes = m.get('vote_count', 'N/A')
        print(f"[{mid}] {m['title']}")
        print(f"    rating={rating}, imdb_id={imdb_id}, votes={votes}")
        print(f"    providers: {pnames}")
        print()
