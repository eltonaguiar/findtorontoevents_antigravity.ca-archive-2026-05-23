"""
Audit the MovieShows database SQL dump for data quality issues.
Parses the INSERT statements and checks for:
1. Missing/incorrect trailer_url in movies table
2. Missing/incorrect source field in movies table
3. Missing IMDB IDs / TMDB IDs
4. Missing/Invalid IMDB ratings
5. Streaming provider mapping accuracy
"""
import re
import json
import sys

SQL_FILE = r"C:\Users\zerou\Downloads\ejaguiar1_tvmoviestrailers_forsupplement.sql"

def parse_insert_values(sql_content, table_name):
    """Parse INSERT INTO statements for a given table and extract row tuples."""
    # Find all INSERT INTO statements for this table
    pattern = rf"INSERT INTO `{table_name}` \(([^)]+)\) VALUES\s*(.*?);\s*$"
    matches = re.findall(pattern, sql_content, re.MULTILINE | re.DOTALL)
    
    rows = []
    for columns_str, values_str in matches:
        # Parse column names
        columns = [c.strip().strip('`') for c in columns_str.split(',')]
        
        # Parse value tuples - handle nested parens and quoted strings
        # Split the values string into individual tuples
        tuple_strs = []
        depth = 0
        current = ''
        in_string = False
        escape_next = False
        
        for char in values_str:
            if escape_next:
                current += char
                escape_next = False
                continue
            if char == '\\':
                current += char
                escape_next = True
                continue
            if char == "'" and not escape_next:
                in_string = not in_string
                current += char
                continue
            if not in_string:
                if char == '(':
                    depth += 1
                    if depth == 1:
                        current = ''
                        continue
                elif char == ')':
                    depth -= 1
                    if depth == 0:
                        tuple_strs.append(current)
                        current = ''
                        continue
            current += char
        
        for ts in tuple_strs:
            # Parse individual values from the tuple string
            values = []
            current_val = ''
            in_str = False
            esc = False
            
            for char in ts:
                if esc:
                    current_val += char
                    esc = False
                    continue
                if char == '\\':
                    current_val += char
                    esc = True
                    continue
                if char == "'" and not esc:
                    in_str = not in_str
                    current_val += char
                    continue
                if char == ',' and not in_str:
                    values.append(current_val.strip())
                    current_val = ''
                    continue
                current_val += char
            values.append(current_val.strip())
            
            # Clean values
            clean_values = []
            for v in values:
                v = v.strip()
                if v == 'NULL':
                    clean_values.append(None)
                elif v.startswith("'") and v.endswith("'"):
                    clean_values.append(v[1:-1].replace("\\'", "'").replace("\\\\", "\\"))
                else:
                    try:
                        if '.' in v:
                            clean_values.append(float(v))
                        else:
                            clean_values.append(int(v))
                    except ValueError:
                        clean_values.append(v)
            
            if len(clean_values) == len(columns):
                row = dict(zip(columns, clean_values))
                rows.append(row)
            else:
                pass  # Skip malformed rows
    
    return rows

def main():
    print("Reading SQL dump...")
    with open(SQL_FILE, 'r', encoding='utf-8') as f:
        sql_content = f.read()
    
    print(f"SQL file size: {len(sql_content):,} bytes\n")
    
    # Parse all tables
    print("=" * 80)
    print("PARSING TABLES")
    print("=" * 80)
    
    movies = parse_insert_values(sql_content, 'movies')
    trailers = parse_insert_values(sql_content, 'trailers')
    streaming_providers = parse_insert_values(sql_content, 'streaming_providers')
    content_sources = parse_insert_values(sql_content, 'content_sources')
    thumbnails = parse_insert_values(sql_content, 'thumbnails')
    
    print(f"Movies: {len(movies)} rows")
    print(f"Trailers: {len(trailers)} rows")
    print(f"Streaming Providers: {len(streaming_providers)} rows")
    print(f"Content Sources: {len(content_sources)} rows")
    print(f"Thumbnails: {len(thumbnails)} rows")
    
    # --- MOVIES TABLE AUDIT ---
    print("\n" + "=" * 80)
    print("MOVIES TABLE AUDIT")
    print("=" * 80)
    
    # Check for missing trailer_url
    missing_trailer_url = [m for m in movies if not m.get('trailer_url')]
    print(f"\n1. Missing trailer_url: {len(missing_trailer_url)} / {len(movies)}")
    
    # Check for missing source  
    missing_source = [m for m in movies if not m.get('source')]
    print(f"2. Missing source (streaming providers): {len(missing_source)} / {len(movies)}")
    if movies:
        sources_found = set()
        for m in movies:
            if m.get('source'):
                sources_found.add(m['source'])
        print(f"   Unique sources found: {sources_found}")
    
    # Check for missing IMDB rating
    missing_imdb_rating = [m for m in movies if m.get('imdb_rating') is None]
    print(f"3. Missing IMDB rating: {len(missing_imdb_rating)} / {len(movies)}")
    
    # Check for missing IMDB ID
    missing_imdb_id = [m for m in movies if not m.get('imdb_id')]
    print(f"4. Missing IMDB ID: {len(missing_imdb_id)} / {len(movies)}")
    
    # Check for missing TMDB ID
    missing_tmdb_id = [m for m in movies if not m.get('tmdb_id')]
    print(f"5. Missing TMDB ID: {len(missing_tmdb_id)} / {len(movies)}")
    
    # Check for missing vote_count
    missing_vote = [m for m in movies if m.get('vote_count') is None or m.get('vote_count') == 0]
    print(f"6. Missing/zero vote_count: {len(missing_vote)} / {len(movies)}")
    
    # Check for missing poster_url
    missing_poster = [m for m in movies if not m.get('poster_url')]
    print(f"7. Missing poster_url: {len(missing_poster)} / {len(movies)}")
    
    # Check for missing description
    missing_desc = [m for m in movies if not m.get('description')]
    print(f"8. Missing description: {len(missing_desc)} / {len(movies)}")
    
    # Check for missing genre
    missing_genre = [m for m in movies if not m.get('genre')]
    print(f"9. Missing genre: {len(missing_genre)} / {len(movies)}")
    
    # Check type distribution
    movie_count = len([m for m in movies if m.get('type') == 'movie'])
    tv_count = len([m for m in movies if m.get('type') == 'tv'])
    print(f"\n10. Type distribution: {movie_count} movies, {tv_count} TV series")
    
    # Year distribution
    years = {}
    for m in movies:
        y = m.get('release_year')
        if y:
            years[y] = years.get(y, 0) + 1
    print(f"11. Year range: {min(years.keys()) if years else 'N/A'} - {max(years.keys()) if years else 'N/A'}")
    
    # --- TRAILER TABLE AUDIT ---
    print("\n" + "=" * 80)
    print("TRAILERS TABLE AUDIT")
    print("=" * 80)
    
    # Check for inactive trailers
    inactive_trailers = [t for t in trailers if t.get('is_active') == 0]
    print(f"1. Inactive trailers: {len(inactive_trailers)} / {len(trailers)}")
    
    # Check for trailers with errors
    error_trailers = [t for t in trailers if t.get('error_count') and t.get('error_count') > 0]
    print(f"2. Trailers with errors: {len(error_trailers)} / {len(trailers)}")
    
    # Check movies without trailers
    movies_with_trailers = set(t.get('movie_id') for t in trailers)
    movies_without_trailers = [m for m in movies if m.get('id') not in movies_with_trailers]
    print(f"3. Movies WITHOUT any trailer entry: {len(movies_without_trailers)} / {len(movies)}")
    
    # --- STREAMING PROVIDERS AUDIT ---
    print("\n" + "=" * 80)
    print("STREAMING PROVIDERS TABLE AUDIT")
    print("=" * 80)
    
    movies_with_providers = set(sp.get('movie_id') for sp in streaming_providers)
    movies_without_providers = [m for m in movies if m.get('id') not in movies_with_providers]
    print(f"1. Movies WITHOUT streaming providers: {len(movies_without_providers)} / {len(movies)}")
    
    # Provider distribution
    provider_counts = {}
    for sp in streaming_providers:
        name = sp.get('provider_name', 'Unknown')
        provider_counts[name] = provider_counts.get(name, 0) + 1
    print(f"\n2. Provider distribution:")
    for name, count in sorted(provider_counts.items(), key=lambda x: -x[1]):
        print(f"   {name}: {count}")
    
    # --- SAMPLE DATA ---
    print("\n" + "=" * 80)
    print("SAMPLE DATA FROM MOVIES TABLE (first 20)")
    print("=" * 80)
    
    for i, m in enumerate(movies[:20]):
        print(f"\n--- Movie #{i+1}: {m.get('title')} ---")
        print(f"  ID: {m.get('id')}")
        print(f"  Type: {m.get('type')}")
        print(f"  Year: {m.get('release_year')}")
        print(f"  IMDB Rating: {m.get('imdb_rating')}")
        print(f"  IMDB ID: {m.get('imdb_id')}")
        print(f"  TMDB ID: {m.get('tmdb_id')}")
        print(f"  Source: {m.get('source')}")
        print(f"  Trailer URL: {m.get('trailer_url')}")
        print(f"  Vote Count: {m.get('vote_count')}")
        
    # --- MOVIES WITH ISSUES (DETAILED) ---
    print("\n" + "=" * 80)
    print("MOVIES NEEDING DATA FIXES (missing source, IMDB rating, or trailer_url)")
    print("=" * 80)
    
    needs_fix = []
    for m in movies:
        issues = []
        if not m.get('source'):
            issues.append('missing_source')
        if m.get('imdb_rating') is None:
            issues.append('missing_imdb_rating')
        if not m.get('trailer_url'):
            issues.append('missing_trailer_url')
        if not m.get('imdb_id'):
            issues.append('missing_imdb_id')
        if issues:
            needs_fix.append({'movie': m, 'issues': issues})
    
    print(f"\nTotal movies needing fixes: {len(needs_fix)} / {len(movies)}")
    
    # Show first 50 movies needing fixes
    for item in needs_fix[:50]:
        m = item['movie']
        print(f"  [{m.get('id')}] {m.get('title')} ({m.get('release_year')}) - Issues: {', '.join(item['issues'])}")
    
    if len(needs_fix) > 50:
        print(f"  ... and {len(needs_fix) - 50} more")
    
    # Save full audit to JSON
    audit_result = {
        'summary': {
            'total_movies': len(movies),
            'total_trailers': len(trailers),
            'total_providers': len(streaming_providers),
            'missing_trailer_url': len(missing_trailer_url),
            'missing_source': len(missing_source),
            'missing_imdb_rating': len(missing_imdb_rating),
            'missing_imdb_id': len(missing_imdb_id),
            'missing_tmdb_id': len(missing_tmdb_id),
            'movies_without_trailers': len(movies_without_trailers),
            'movies_without_providers': len(movies_without_providers),
        },
        'movies_needing_fixes': [
            {
                'id': item['movie'].get('id'),
                'title': item['movie'].get('title'),
                'type': item['movie'].get('type'),
                'year': item['movie'].get('release_year'),
                'tmdb_id': item['movie'].get('tmdb_id'),
                'imdb_id': item['movie'].get('imdb_id'),
                'imdb_rating': item['movie'].get('imdb_rating'),
                'source': item['movie'].get('source'),
                'trailer_url': item['movie'].get('trailer_url'),
                'issues': item['issues']
            }
            for item in needs_fix
        ],
        'all_movies': [
            {
                'id': m.get('id'),
                'title': m.get('title'),
                'type': m.get('type'),
                'year': m.get('release_year'),
                'tmdb_id': m.get('tmdb_id'),
                'imdb_id': m.get('imdb_id'),
                'imdb_rating': m.get('imdb_rating'),
                'source': m.get('source'),
                'trailer_url': m.get('trailer_url'),
                'vote_count': m.get('vote_count'),
            }
            for m in movies
        ],
        'streaming_providers': streaming_providers,
        'provider_distribution': provider_counts,
    }
    
    with open(r'e:\findtorontoevents_antigravity.ca\db_audit_result.json', 'w', encoding='utf-8') as f:
        json.dump(audit_result, f, indent=2, default=str)
    
    print(f"\nFull audit saved to db_audit_result.json")

if __name__ == '__main__':
    main()
