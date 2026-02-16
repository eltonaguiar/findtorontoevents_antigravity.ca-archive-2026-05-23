"""
TV Series Data Validation Script
Analyzes CSV files for TV series data quality issues
"""

import csv
import json
from datetime import datetime

def analyze_tv_shows():
    """Analyze tv_shows_missing_providers.csv for data quality issues"""
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "table": "movies (TV series)",
        "source_file": "tv_shows_missing_providers.csv",
        "total_rows": 0,
        "missing_data": {},
        "sample_issues": [],
        "queries_used": []
    }
    
    # Read the CSV file
    with open('tv_shows_missing_providers.csv', 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    
    report["total_rows"] = len(rows)
    
    # Initialize counters
    no_tmdb_id = 0
    no_imdb_id = 0
    no_imdb_rating = 0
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
            no_imdb_rating += 1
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
    
    # Update report
    report["missing_data"] = {
        "no_tmdb_id": no_tmdb_id,
        "no_imdb_id": no_imdb_id,
        "no_rating": no_imdb_rating,
        "no_youtube_id": no_youtube_id,
        "no_provider": no_provider
    }
    
    # Get sample of 5 problematic records
    report["sample_issues"] = problematic_records[:5]
    
    # SQL queries that would be used
    report["queries_used"] = [
        "SELECT COUNT(*) as total FROM movies WHERE type = 'tv'",
        "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (tmdb_id IS NULL OR tmdb_id = '' OR tmdb_id = 0)",
        "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (imdb_id IS NULL OR imdb_id = '')",
        "SELECT COUNT(*) as count FROM movies WHERE type = 'tv' AND (imdb_rating IS NULL OR imdb_rating = 0)",
        "SELECT COUNT(*) as count FROM trailers t JOIN movies m ON t.movie_id = m.id WHERE m.type = 'tv' AND (t.youtube_id IS NULL OR t.youtube_id = '')",
        "SELECT m.id, m.title, m.tmdb_id, m.imdb_id, m.imdb_rating FROM movies m WHERE m.type = 'tv' AND (m.tmdb_id IS NULL OR m.imdb_id IS NULL) LIMIT 5"
    ]
    
    return report, rows

def print_report(report):
    """Print formatted validation report"""
    print("=" * 60)
    print("TV SERIES VALIDATION REPORT")
    print("=" * 60)
    print(f"Timestamp: {report['timestamp']}")
    print(f"Table: {report['table']}")
    print(f"Source: {report['source_file']}")
    print(f"Total TV Series Rows: {report['total_rows']:,}")
    print()
    
    print("MISSING DATA COUNTS:")
    print("-" * 40)
    total = report['total_rows']
    md = report['missing_data']
    
    print(f"  No TMDB ID:       {md['no_tmdb_id']:,} records ({(md['no_tmdb_id']/total*100):.1f}%)")
    print(f"  No IMDB ID:       {md['no_imdb_id']:,} records ({(md['no_imdb_id']/total*100):.1f}%)")
    print(f"  No Rating:        {md['no_rating']:,} records ({(md['no_rating']/total*100):.1f}%)")
    print(f"  No YouTube ID:    {md['no_youtube_id']:,} records ({(md['no_youtube_id']/total*100):.1f}%)")
    print(f"  No Provider Info: {md['no_provider']:,} records ({(md['no_provider']/total*100):.1f}%)")
    print()
    
    print("SAMPLE PROBLEMATIC RECORDS:")
    print("-" * 40)
    for i, record in enumerate(report['sample_issues'], 1):
        print(f"{i}. ID {record['id']}: \"{record['title']}\"")
        print(f"   - TMDB ID: {record['tmdb_id'] if record['tmdb_id'] else 'MISSING'}")
        print(f"   - IMDB ID: {record['imdb_id'] if record['imdb_id'] else 'MISSING'}")
        print(f"   - Rating: {record['imdb_rating'] if record['imdb_rating'] else 'MISSING'}")
        print(f"   - YouTube ID: {record['youtube_id'] if record['youtube_id'] else 'MISSING'}")
        print(f"   - Issues: {record['issues']}")
        print()
    
    print("SQL QUERIES USED FOR VALIDATION:")
    print("-" * 40)
    for i, query in enumerate(report['queries_used'], 1):
        print(f"{i}. {query}")
    print()
    
    print("=" * 60)
    print("END OF REPORT")
    print("=" * 60)

def main():
    print("Analyzing TV series data...\n")
    
    report, raw_data = analyze_tv_shows()
    
    # Print report to console
    print_report(report)
    
    # Save report to JSON file
    with open('tv_series_validation_report.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print("\nDetailed report saved to: tv_series_validation_report.json")
    
    # Also save a summary text report
    with open('tv_series_validation_report.txt', 'w', encoding='utf-8') as f:
        import io
        import sys
        old_stdout = sys.stdout
        sys.stdout = buffer = io.StringIO()
        print_report(report)
        sys.stdout = old_stdout
        f.write(buffer.getvalue())
    
    print("Summary report saved to: tv_series_validation_report.txt")

if __name__ == "__main__":
    main()
