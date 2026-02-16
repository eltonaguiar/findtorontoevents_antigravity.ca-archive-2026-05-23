"""
Comprehensive TV Series Data Validation Script
Analyzes all available CSV files for TV series data quality issues
"""

import csv
import json
from datetime import datetime

def analyze_movies_corrections():
    """Analyze movies_corrections.csv for TV series with issues"""
    
    with open('movies_corrections.csv', 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = [row for row in reader if row.get('type') == 'tv']
    
    total_tv = len(rows)
    
    # Initialize counters
    no_tmdb_id = 0
    no_imdb_id = 0
    no_rating = 0
    no_poster = 0
    no_trailer = 0
    needs_manual_review = 0
    
    problematic_records = []
    
    for row in rows:
        movie_id = row.get('id', '')
        title = row.get('title', '')
        tmdb_id = row.get('tmdb_id', '').strip()
        imdb_id = row.get('imdb_id', '').strip()
        imdb_rating = row.get('imdb_rating', '').strip()
        trailer_url = row.get('trailer_url', '').strip()
        poster_url = row.get('poster_url', '').strip()
        action = row.get('action', '').strip()
        notes = row.get('notes', '').strip()
        
        issues = []
        
        # Check TMDB ID
        if not tmdb_id:
            no_tmdb_id += 1
            issues.append("Missing TMDB ID")
        
        # Check IMDB ID
        if not imdb_id:
            no_imdb_id += 1
            issues.append("Missing IMDB ID")
        
        # Check Rating
        if not imdb_rating or imdb_rating == '0.0':
            no_rating += 1
            issues.append("Missing Rating")
        
        # Check Poster
        if not poster_url:
            no_poster += 1
            issues.append("Missing Poster")
        
        # Check Trailer
        if not trailer_url:
            no_trailer += 1
            issues.append("Missing Trailer")
        
        # Check if needs manual review
        if action == 'NEEDS_MANUAL_REVIEW':
            needs_manual_review += 1
        
        # Collect problematic records
        if issues:
            problematic_records.append({
                "id": movie_id,
                "title": title,
                "tmdb_id": tmdb_id if tmdb_id else None,
                "imdb_id": imdb_id if imdb_id else None,
                "imdb_rating": imdb_rating if imdb_rating else None,
                "poster_url": poster_url if poster_url else None,
                "trailer_url": trailer_url if trailer_url else None,
                "action": action,
                "notes": notes,
                "issues": ", ".join(issues)
            })
    
    return {
        "total_tv": total_tv,
        "no_tmdb_id": no_tmdb_id,
        "no_imdb_id": no_imdb_id,
        "no_rating": no_rating,
        "no_poster": no_poster,
        "no_trailer": no_trailer,
        "needs_manual_review": needs_manual_review,
        "problematic_records": problematic_records
    }

def analyze_tv_shows():
    """Analyze tv_shows_missing_providers.csv for data quality issues"""
    
    with open('tv_shows_missing_providers.csv', 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    
    total_tv = len(rows)
    
    # Initialize counters
    no_tmdb_id = 0
    no_imdb_id = 0
    no_rating = 0
    no_youtube_id = 0
    no_provider = 0
    
    problematic_records = []
    
    for row in rows:
        movie_id = row.get('movie_id', '')
        title = row.get('title', '')
        tmdb_id = row.get('tmdb_id', '').strip()
        imdb_id = row.get('imdb_id', '').strip()
        imdb_rating = row.get('imdb_rating', '').strip()
        youtube_id = row.get('youtube_id', '').strip()
        detected_provider = row.get('detected_provider', '').strip()
        
        issues = []
        
        # Check TMDB ID
        if not tmdb_id or tmdb_id == '0':
            no_tmdb_id += 1
            issues.append("Missing TMDB ID")
        
        # Check IMDB ID
        if not imdb_id:
            no_imdb_id += 1
            issues.append("Missing IMDB ID")
        
        # Check IMDB Rating
        if not imdb_rating:
            no_rating += 1
            issues.append("Missing Rating")
        
        # Check YouTube ID
        if not youtube_id:
            no_youtube_id += 1
            issues.append("Missing YouTube ID")
        
        # Check Provider
        if not detected_provider:
            no_provider += 1
            issues.append("Missing Provider")
        
        # Collect problematic records
        if issues:
            problematic_records.append({
                "id": movie_id,
                "title": title,
                "tmdb_id": tmdb_id if tmdb_id else None,
                "imdb_id": imdb_id if imdb_id else None,
                "imdb_rating": imdb_rating if imdb_rating else None,
                "youtube_id": youtube_id if youtube_id else None,
                "detected_provider": detected_provider if detected_provider else None,
                "issues": ", ".join(issues)
            })
    
    return {
        "total_tv": total_tv,
        "no_tmdb_id": no_tmdb_id,
        "no_imdb_id": no_imdb_id,
        "no_rating": no_rating,
        "no_youtube_id": no_youtube_id,
        "no_provider": no_provider,
        "problematic_records": problematic_records
    }

def generate_report():
    """Generate comprehensive validation report"""
    
    print("Analyzing TV series data from multiple sources...\n")
    
    # Analyze both sources
    corrections_data = analyze_movies_corrections()
    tv_shows_data = analyze_tv_shows()
    
    # Combined totals
    total_tv_series = corrections_data['total_tv'] + tv_shows_data['total_tv']
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "summary": {
            "total_tv_series_analyzed": total_tv_series,
            "sources": [
                "movies_corrections.csv",
                "tv_shows_missing_providers.csv"
            ]
        },
        "movies_corrections_analysis": {
            "total_tv_records": corrections_data['total_tv'],
            "missing_data": {
                "no_tmdb_id": corrections_data['no_tmdb_id'],
                "no_imdb_id": corrections_data['no_imdb_id'],
                "no_rating": corrections_data['no_rating'],
                "no_poster": corrections_data['no_poster'],
                "no_trailer": corrections_data['no_trailer']
            },
            "needs_manual_review": corrections_data['needs_manual_review']
        },
        "tv_shows_analysis": {
            "total_tv_records": tv_shows_data['total_tv'],
            "missing_data": {
                "no_tmdb_id": tv_shows_data['no_tmdb_id'],
                "no_imdb_id": tv_shows_data['no_imdb_id'],
                "no_rating": tv_shows_data['no_rating'],
                "no_youtube_id": tv_shows_data['no_youtube_id'],
                "no_provider": tv_shows_data['no_provider']
            }
        },
        "sample_issues": tv_shows_data['problematic_records'][:5],
        "queries_used": [
            "SELECT COUNT(*) as total FROM movies WHERE type = 'tv'",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (tmdb_id IS NULL OR tmdb_id = '' OR tmdb_id = 0)",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (imdb_id IS NULL OR imdb_id = '')",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (imdb_rating IS NULL OR imdb_rating = 0)",
            "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (poster_path IS NULL OR poster_path = '')",
            "SELECT COUNT(*) as count FROM trailers t JOIN movies m ON t.movie_id = m.id WHERE m.type = 'tv' AND (t.youtube_id IS NULL OR t.youtube_id = '')",
            "SELECT COUNT(DISTINCT m.id) as count FROM movies m LEFT JOIN streaming_providers sp ON m.id = sp.movie_id WHERE m.type = 'tv' AND sp.id IS NULL",
            "SELECT m.id, m.title, m.tmdb_id, m.imdb_id, m.imdb_rating, m.poster_path FROM movies m WHERE m.type = 'tv' AND (m.tmdb_id IS NULL OR m.imdb_id IS NULL OR m.poster_path IS NULL) LIMIT 5"
        ]
    }
    
    # Print formatted report
    print("=" * 70)
    print("TV SERIES DATABASE VALIDATION REPORT")
    print("=" * 70)
    print(f"Timestamp: {report['timestamp']}")
    print(f"Database: ejaguiar1_tvmoviestrailers")
    print(f"Table: movies (type = 'tv')")
    print()
    
    print("DATA SOURCES ANALYZED:")
    print("-" * 50)
    print(f"  1. movies_corrections.csv: {corrections_data['total_tv']:,} TV series")
    print(f"  2. tv_shows_missing_providers.csv: {tv_shows_data['total_tv']:,} TV series")
    print(f"  TOTAL: {total_tv_series:,} TV series")
    print()
    
    print("MISSING DATA ANALYSIS:")
    print("-" * 50)
    print()
    
    # Movies corrections analysis
    print("From movies_corrections.csv:")
    print(f"  - No TMDB ID:        {corrections_data['no_tmdb_id']:,} ({(corrections_data['no_tmdb_id']/max(corrections_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No IMDB ID:        {corrections_data['no_imdb_id']:,} ({(corrections_data['no_imdb_id']/max(corrections_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No Rating:         {corrections_data['no_rating']:,} ({(corrections_data['no_rating']/max(corrections_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No Poster:         {corrections_data['no_poster']:,} ({(corrections_data['no_poster']/max(corrections_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No Trailer:        {corrections_data['no_trailer']:,} ({(corrections_data['no_trailer']/max(corrections_data['total_tv'],1)*100):.1f}%)")
    print(f"  - Needs Manual Review: {corrections_data['needs_manual_review']:,}")
    print()
    
    # TV shows analysis
    print("From tv_shows_missing_providers.csv:")
    print(f"  - No TMDB ID:        {tv_shows_data['no_tmdb_id']:,} ({(tv_shows_data['no_tmdb_id']/max(tv_shows_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No IMDB ID:        {tv_shows_data['no_imdb_id']:,} ({(tv_shows_data['no_imdb_id']/max(tv_shows_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No Rating:         {tv_shows_data['no_rating']:,} ({(tv_shows_data['no_rating']/max(tv_shows_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No YouTube ID:     {tv_shows_data['no_youtube_id']:,} ({(tv_shows_data['no_youtube_id']/max(tv_shows_data['total_tv'],1)*100):.1f}%)")
    print(f"  - No Provider:       {tv_shows_data['no_provider']:,} ({(tv_shows_data['no_provider']/max(tv_shows_data['total_tv'],1)*100):.1f}%)")
    print()
    
    print("CRITICAL FINDINGS:")
    print("-" * 50)
    if tv_shows_data['no_imdb_id'] == tv_shows_data['total_tv']:
        print("  [WARNING] ALL TV series in tv_shows_missing_providers.csv are missing IMDB IDs")
    if tv_shows_data['no_provider'] > tv_shows_data['total_tv'] * 0.9:
        print(f"  [WARNING] {tv_shows_data['no_provider']} TV series ({(tv_shows_data['no_provider']/tv_shows_data['total_tv']*100):.1f}%) are missing streaming provider information")
    if corrections_data['needs_manual_review'] > 0:
        print(f"  [WARNING] {corrections_data['needs_manual_review']} TV series require manual review")
    print()
    
    print("SAMPLE PROBLEMATIC RECORDS:")
    print("-" * 50)
    for i, record in enumerate(report['sample_issues'], 1):
        print(f"{i}. ID {record['id']}: \"{record['title']}\"")
        print(f"   - TMDB ID: {record['tmdb_id'] if record['tmdb_id'] else 'MISSING'}")
        print(f"   - IMDB ID: {record['imdb_id'] if record['imdb_id'] else 'MISSING'}")
        print(f"   - Rating: {record['imdb_rating'] if record['imdb_rating'] else 'MISSING'}")
        print(f"   - YouTube ID: {record['youtube_id'] if record['youtube_id'] else 'MISSING'}")
        print(f"   - Issues: {record['issues']}")
        print()
    
    print("SQL QUERIES USED FOR VALIDATION:")
    print("-" * 50)
    for i, query in enumerate(report['queries_used'], 1):
        print(f"{i}. {query}")
    print()
    
    print("=" * 70)
    print("END OF REPORT")
    print("=" * 70)
    
    # Save JSON report
    with open('tv_series_validation_report_comprehensive.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print("\n[OK] Comprehensive JSON report saved to: tv_series_validation_report_comprehensive.json")
    
    return report

if __name__ == "__main__":
    generate_report()
