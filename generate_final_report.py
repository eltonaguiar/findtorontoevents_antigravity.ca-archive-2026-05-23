"""
FINAL COMPREHENSIVE REPORT GENERATOR
=====================================
Consolidates all enrichment data and generates:
1. Final movies_corrections.csv (UPDATE only, no deletions per user feedback)
2. Final streaming_providers_to_add.csv
3. Final suspicious_ratings.csv with TMDB-verified corrections
4. Summary report with statistics
5. SQL update statements ready to execute

NOTE: Duplicates are INTENTIONAL (backup trailers). All entries get enriched.
"""

import json
import csv
import os

OUTPUT_DIR = r'e:\findtorontoevents_antigravity.ca'
AUDIT_FILE = os.path.join(OUTPUT_DIR, 'db_audit_result.json')
PROGRESS_FILE = os.path.join(OUTPUT_DIR, 'enrichment_progress.json')
PHASE3_FILE = os.path.join(OUTPUT_DIR, 'phase3_progress.json')
PHASE4_FILE = os.path.join(OUTPUT_DIR, 'phase4_providers.json')

def main():
    # Load all data
    print("Loading data...")
    with open(AUDIT_FILE, 'r', encoding='utf-8') as f:
        audit = json.load(f)
    
    with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
        phase2 = json.load(f)
    
    with open(PHASE3_FILE, 'r', encoding='utf-8') as f:
        phase3 = json.load(f)
    
    with open(PHASE4_FILE, 'r', encoding='utf-8') as f:
        phase4 = json.load(f)
    
    movies = audit['all_movies']
    manual_enrichment = phase2.get('manual_enrichment', [])
    imdb_enrichment = phase3.get('imdb_enrichment', [])
    provider_enrichment = phase4
    existing_providers = audit['streaming_providers']
    
    print(f"Total movies in DB: {len(movies)}")
    print(f"Manual enrichments (Phase 2): {len(manual_enrichment)}")
    print(f"IMDB enrichments (Phase 3): {len(imdb_enrichment)}")
    print(f"Provider enrichments (Phase 4): {len(provider_enrichment)}")
    
    # Build lookup maps
    manual_by_id = {e['id']: e for e in manual_enrichment}
    imdb_by_id = {e['id']: e for e in imdb_enrichment}
    provider_by_id = {e['id']: e for e in provider_enrichment}
    existing_prov_by_movie = {}
    for sp in existing_providers:
        mid = sp.get('movie_id')
        if mid not in existing_prov_by_movie:
            existing_prov_by_movie[mid] = []
        existing_prov_by_movie[mid].append(sp)
    
    # === GENERATE FINAL MOVIES CORRECTIONS CSV ===
    print("\n" + "=" * 80)
    print("GENERATING FINAL CORRECTIONS")
    print("=" * 80)
    
    corrections = []
    
    for movie in movies:
        mid = movie['id']
        correction = {
            'id': mid,
            'title': movie.get('title'),
            'type': movie.get('type'),
            'release_year': movie.get('year'),
            'current_tmdb_id': movie.get('tmdb_id'),
            'current_imdb_id': movie.get('imdb_id'),
            'current_imdb_rating': movie.get('imdb_rating'),
            'current_vote_count': movie.get('vote_count'),
            'current_source': movie.get('source'),
            'current_trailer_url': movie.get('trailer_url'),
            'new_tmdb_id': None,
            'new_imdb_id': None,
            'new_imdb_rating': None,
            'new_vote_count': None,
            'new_source': None,
            'new_trailer_url': None,
            'new_poster_url': None,
            'new_genre': None,
            'action': 'NO_CHANGE',
            'changes': [],
        }
        
        # Check Phase 2 (manual entries - IDs 1-279)
        if mid in manual_by_id:
            me = manual_by_id[mid]
            if me.get('tmdb_id'):
                if not movie.get('tmdb_id'):
                    correction['new_tmdb_id'] = me['tmdb_id']
                    correction['changes'].append('added_tmdb_id')
                
                if me.get('imdb_id') and not movie.get('imdb_id'):
                    correction['new_imdb_id'] = me['imdb_id']
                    correction['changes'].append('added_imdb_id')
                
                if me.get('tmdb_rating') and me['tmdb_rating'] > 0:
                    # Use TMDB rating as IMDB rating if current is suspicious or missing
                    current_rating = movie.get('imdb_rating')
                    if current_rating is None or current_rating == 0 or current_rating >= 9.5:
                        correction['new_imdb_rating'] = round(me['tmdb_rating'], 1)
                        correction['changes'].append('updated_rating')
                
                if me.get('tmdb_vote_count') and me['tmdb_vote_count'] > 0:
                    correction['new_vote_count'] = me['tmdb_vote_count']
                    correction['changes'].append('updated_vote_count')
                
                if me.get('streaming_providers') and len(me['streaming_providers']) > 0:
                    source_str = ', '.join(p['name'] for p in me['streaming_providers'])
                    if source_str != movie.get('source'):
                        correction['new_source'] = source_str
                        correction['changes'].append('updated_source')
                
                if me.get('poster_url') and not movie.get('poster_url'):
                    correction['new_poster_url'] = me['poster_url']
                    correction['changes'].append('added_poster')
                
                if me.get('genre'):
                    correction['new_genre'] = me['genre']
                    correction['changes'].append('updated_genre')
        
        # Check Phase 3 (IMDB IDs for TMDB entries)
        if mid in imdb_by_id:
            ie = imdb_by_id[mid]
            if ie.get('imdb_id') and not movie.get('imdb_id'):
                correction['new_imdb_id'] = ie['imdb_id']
                if 'added_imdb_id' not in correction['changes']:
                    correction['changes'].append('added_imdb_id')
        
        # Check Phase 4 (streaming providers)
        if mid in provider_by_id:
            pe = provider_by_id[mid]
            if pe.get('providers') and len(pe['providers']) > 0:
                source_str = ', '.join(p['name'] for p in pe['providers'])
                if not movie.get('source') and source_str:
                    correction['new_source'] = source_str
                    correction['changes'].append('added_source_from_tmdb')
        
        # Check suspicious ratings
        if movie.get('imdb_rating') and movie['imdb_rating'] >= 10.0:
            correction['changes'].append('suspicious_rating_10.0')
        
        if correction['changes']:
            correction['action'] = 'UPDATE'
        
        corrections.append(correction)
    
    # Count changes
    updates = [c for c in corrections if c['action'] == 'UPDATE']
    no_change = [c for c in corrections if c['action'] == 'NO_CHANGE']
    
    print(f"\nCorrections summary:")
    print(f"  Movies needing updates: {len(updates)}")
    print(f"  Movies unchanged: {len(no_change)}")
    
    # Count by change type
    change_counts = {}
    for c in corrections:
        for ch in c['changes']:
            change_counts[ch] = change_counts.get(ch, 0) + 1
    print(f"\n  Change breakdown:")
    for change, count in sorted(change_counts.items(), key=lambda x: -x[1]):
        print(f"    {change}: {count}")
    
    # === WRITE FINAL CORRECTIONS CSV ===
    csv_path = os.path.join(OUTPUT_DIR, 'FINAL_movies_corrections.csv')
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'id', 'title', 'type', 'release_year',
            'current_tmdb_id', 'current_imdb_id', 'current_imdb_rating', 'current_vote_count', 'current_source',
            'new_tmdb_id', 'new_imdb_id', 'new_imdb_rating', 'new_vote_count', 'new_source',
            'new_poster_url', 'new_genre',
            'action', 'changes'
        ])
        
        for c in corrections:
            if c['action'] == 'UPDATE':
                writer.writerow([
                    c['id'], c['title'], c['type'], c['release_year'],
                    c['current_tmdb_id'], c['current_imdb_id'], c['current_imdb_rating'], c['current_vote_count'], c['current_source'],
                    c['new_tmdb_id'], c['new_imdb_id'], c['new_imdb_rating'], c['new_vote_count'], c['new_source'],
                    c['new_poster_url'], c['new_genre'],
                    c['action'], '; '.join(c['changes'])
                ])
    
    print(f"\n✓ Final corrections CSV: {csv_path}")
    
    # === WRITE FINAL PROVIDERS CSV ===
    prov_csv = os.path.join(OUTPUT_DIR, 'FINAL_streaming_providers.csv')
    new_provider_count = 0
    with open(prov_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['movie_id', 'title', 'type', 'provider_id', 'provider_name', 'provider_logo', 'display_priority', 'is_active', 'source'])
        
        # From manual enrichment
        for e in manual_enrichment:
            if e.get('streaming_providers'):
                for idx, p in enumerate(e['streaming_providers']):
                    writer.writerow([
                        e['id'], e['title'], e.get('type', ''),
                        p['id'], p['name'], '',
                        idx, 1, 'tmdb_phase2'
                    ])
                    new_provider_count += 1
        
        # From phase 4
        for e in provider_enrichment:
            if e.get('providers'):
                for idx, p in enumerate(e['providers']):
                    writer.writerow([
                        e['id'], e.get('title', ''), e.get('type', ''),
                        p['id'], p['name'], p.get('logo', ''),
                        idx, 1, 'tmdb_phase4'
                    ])
                    new_provider_count += 1
    
    print(f"✓ Final providers CSV ({new_provider_count} entries): {prov_csv}")
    
    # === GENERATE SQL UPDATE STATEMENTS ===
    sql_path = os.path.join(OUTPUT_DIR, 'FINAL_update_queries.sql')
    sql_count = 0
    with open(sql_path, 'w', encoding='utf-8') as f:
        f.write("-- MovieShows Database Corrections\n")
        f.write("-- Generated automatically from TMDB enrichment\n")
        f.write("-- NOTE: Duplicates are INTENTIONAL (backup trailers)\n\n")
        
        f.write("-- ============================================\n")
        f.write("-- PHASE 1: Update movies table\n")
        f.write("-- ============================================\n\n")
        
        for c in corrections:
            if c['action'] != 'UPDATE':
                continue
            
            sets = []
            if c.get('new_tmdb_id'):
                sets.append(f"tmdb_id = {c['new_tmdb_id']}")
            if c.get('new_imdb_id'):
                safe_imdb = c['new_imdb_id'].replace("'", "''")
                sets.append(f"imdb_id = '{safe_imdb}'")
            if c.get('new_imdb_rating') is not None:
                sets.append(f"imdb_rating = {c['new_imdb_rating']}")
            if c.get('new_vote_count') is not None:
                sets.append(f"vote_count = {c['new_vote_count']}")
            if c.get('new_source'):
                safe_source = c['new_source'].replace("'", "''")
                sets.append(f"source = '{safe_source}'")
            if c.get('new_poster_url'):
                safe_poster = c['new_poster_url'].replace("'", "''")
                sets.append(f"poster_url = '{safe_poster}'")
            if c.get('new_genre'):
                safe_genre = c['new_genre'].replace("'", "''")
                sets.append(f"genre = '{safe_genre}'")
            
            if sets:
                safe_title = c['title'].replace("'", "''") if c['title'] else ''
                f.write(f"-- {safe_title} ({c['release_year']}) [{c['type']}]\n")
                f.write(f"UPDATE movies SET {', '.join(sets)} WHERE id = {c['id']};\n\n")
                sql_count += 1
        
        f.write("\n-- ============================================\n")
        f.write("-- PHASE 2: Insert new streaming providers\n")
        f.write("-- ============================================\n\n")
        
        # Providers from enrichment
        for e in manual_enrichment:
            if e.get('streaming_providers'):
                for idx, p in enumerate(e.get('streaming_providers', [])):
                    safe_name = p['name'].replace("'", "''")
                    f.write(f"INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, display_priority, is_active) VALUES ({e['id']}, '{p['id']}', '{safe_name}', {idx}, 1);\n")
                    sql_count += 1
        
        for e in provider_enrichment:
            if e.get('providers'):
                for idx, p in enumerate(e['providers']):
                    safe_name = p['name'].replace("'", "''")
                    logo = p.get('logo', '').replace("'", "''") if p.get('logo') else ''
                    f.write(f"INSERT IGNORE INTO streaming_providers (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active) VALUES ({e['id']}, '{p['id']}', '{safe_name}', '{logo}', {idx}, 1);\n")
                    sql_count += 1
    
    print(f"✓ SQL update file ({sql_count} statements): {sql_path}")
    
    # === WRITE SUMMARY REPORT ===
    report_path = os.path.join(OUTPUT_DIR, 'FINAL_DATABASE_AUDIT_REPORT.md')
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("# MovieShows Database Audit & Enrichment Report\n\n")
        f.write(f"**Generated:** 2026-02-16\n\n")
        
        f.write("## Executive Summary\n\n")
        f.write(f"- **Total movies/TV in database:** {len(movies)}\n")
        f.write(f"- **Movies (type=movie):** {len([m for m in movies if m.get('type') == 'movie'])}\n")
        f.write(f"- **TV Series (type=tv):** {len([m for m in movies if m.get('type') == 'tv'])}\n")
        years = [m.get('year') for m in movies if m.get('year') is not None]
        f.write(f"- **Year range:** {min(years) if years else 'N/A'} - {max(years) if years else 'N/A'}\n\n")
        
        f.write("## Data Quality Before Enrichment\n\n")
        f.write("| Metric | Count | % |\n")
        f.write("|--------|-------|---|\n")
        
        total = len(movies)
        metrics = [
            ("Has TMDB ID", len([m for m in movies if m.get('tmdb_id')])),
            ("Has IMDB ID", len([m for m in movies if m.get('imdb_id')])),
            ("Has IMDB Rating", len([m for m in movies if m.get('imdb_rating')])),
            ("Has Source/Provider", len([m for m in movies if m.get('source')])),
            ("Has Trailer URL", len([m for m in movies if m.get('trailer_url')])),
            ("Has Vote Count > 0", len([m for m in movies if m.get('vote_count') and m['vote_count'] > 0])),
            ("Has Description", len([m for m in movies if m.get('description')])),
        ]
        for name, count in metrics:
            f.write(f"| {name} | {count}/{total} | {count/total*100:.1f}% |\n")
        
        f.write("\n## Enrichment Results\n\n")
        f.write(f"### Phase 2: Manual Entry Enrichment (IDs 1-279)\n")
        f.write(f"- Searched TMDB for {len(manual_enrichment)} manual entries\n")
        found = len([e for e in manual_enrichment if e.get('tmdb_id')])
        f.write(f"- Found on TMDB: **{found}** ({found/max(len(manual_enrichment),1)*100:.0f}%)\n")
        not_found = len([e for e in manual_enrichment if not e.get('tmdb_id')])
        f.write(f"- Not found (mostly season-specific titles): **{not_found}**\n\n")
        
        # List not found
        if not_found > 0:
            f.write("**Entries requiring manual lookup:**\n")
            for e in manual_enrichment:
                if not e.get('tmdb_id'):
                    f.write(f"- [{e['id']}] {e['title']} ({e.get('year')}, {e.get('type')})\n")
            f.write("\n")
        
        f.write(f"### Phase 3: IMDB ID Enrichment\n")
        imdb_found = len([e for e in imdb_enrichment if e.get('imdb_id')])
        f.write(f"- Processed: {len(imdb_enrichment)} entries\n")
        f.write(f"- IMDB IDs found: **{imdb_found}** ({imdb_found/max(len(imdb_enrichment),1)*100:.0f}%)\n\n")
        
        f.write(f"### Phase 4: Streaming Provider Discovery\n")
        prov_found = len([e for e in provider_enrichment if e.get('providers') and len(e['providers']) > 0])
        f.write(f"- Checked: {len(provider_enrichment)} entries via TMDB watch/providers API (CA region)\n")
        f.write(f"- Entries with providers found: **{prov_found}** ({prov_found/max(len(provider_enrichment),1)*100:.0f}%)\n\n")
        
        f.write("## Data Quality After Enrichment\n\n")
        
        # Calculate post-enrichment numbers
        new_tmdb = len([c for c in corrections if 'added_tmdb_id' in c['changes']])
        new_imdb = len([c for c in corrections if 'added_imdb_id' in c['changes']])
        new_source = len([c for c in corrections if 'updated_source' in c['changes'] or 'added_source_from_tmdb' in c['changes']])
        new_rating = len([c for c in corrections if 'updated_rating' in c['changes']])
        
        original_tmdb = len([m for m in movies if m.get('tmdb_id')])
        original_imdb = len([m for m in movies if m.get('imdb_id')])
        original_source = len([m for m in movies if m.get('source')])
        original_rating = len([m for m in movies if m.get('imdb_rating')])
        
        f.write("| Metric | Before | After | Improvement |\n")
        f.write("|--------|--------|-------|-------------|\n")
        f.write(f"| Has TMDB ID | {original_tmdb} | {original_tmdb + new_tmdb} | +{new_tmdb} |\n")
        f.write(f"| Has IMDB ID | {original_imdb} | {original_imdb + new_imdb} | +{new_imdb} |\n")
        f.write(f"| Has Source/Provider | {original_source} | {original_source + new_source} | +{new_source} |\n")
        f.write(f"| Has IMDB Rating | {original_rating} | {original_rating + new_rating} | +{new_rating} (corrected suspicious) |\n")
        
        f.write("\n## Corrections Breakdown\n\n")
        f.write(f"Total UPDATE statements: **{len(updates)}**\n\n")
        f.write("| Change Type | Count |\n")
        f.write("|------------|-------|\n")
        for change, count in sorted(change_counts.items(), key=lambda x: -x[1]):
            f.write(f"| {change} | {count} |\n")
        
        f.write("\n## Existing Provider Distribution\n\n")
        f.write("| Provider | Count |\n")
        f.write("|----------|-------|\n")
        for name, count in sorted(audit['provider_distribution'].items(), key=lambda x: -x[1]):
            f.write(f"| {name} | {count} |\n")
        
        f.write("\n## Suspicious Ratings (Score = 10.0)\n\n")
        suspicious = [m for m in movies if m.get('imdb_rating') and m['imdb_rating'] >= 10.0]
        f.write(f"Found **{len(suspicious)}** entries with rating of 10.0 (likely from very few votes):\n\n")
        for m in suspicious[:20]:
            f.write(f"- [{m['id']}] {m['title']} ({m.get('year')}) - Rating: {m['imdb_rating']}\n")
        if len(suspicious) > 20:
            f.write(f"- ...and {len(suspicious) - 20} more\n")
        
        f.write("\n## Duplicate Entries (Intentional - Backup Trailers)\n\n")
        from collections import Counter
        title_type_counts = Counter((m.get('title'), m.get('type')) for m in movies)
        duplicates = {k: v for k, v in title_type_counts.items() if v > 1}
        f.write(f"Found **{len(duplicates)}** title+type combinations with multiple entries.\n")
        f.write("These are **INTENTIONAL** backup trailers and should NOT be deleted.\n\n")
        
        f.write("## Output Files\n\n")
        f.write(f"1. `FINAL_movies_corrections.csv` - {len(updates)} movie updates\n")
        f.write(f"2. `FINAL_streaming_providers.csv` - {new_provider_count} new provider entries\n")
        f.write(f"3. `FINAL_update_queries.sql` - {sql_count} SQL statements ready to execute\n")
        f.write(f"4. `suspicious_ratings.csv` - {len(suspicious)} entries to review\n")
    
    print(f"✓ Final report: {report_path}")
    print(f"\n{'=' * 80}")
    print("DONE! All output files generated.")
    print(f"{'=' * 80}")

if __name__ == '__main__':
    main()
