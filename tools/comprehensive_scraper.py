#!/usr/bin/env python3
"""
Comprehensive Movie/TV Show Data Scraper
Runs both YouTube and IMDB scrapers to ensure maximum accuracy
"""

import subprocess
import time
import sys

def run_scraper(script_name, limit, offset):
    """Run a scraper script"""
    print(f"\n{'='*80}")
    print(f"Running {script_name} (limit={limit}, offset={offset})")
    print(f"{'='*80}\n")

    result = subprocess.run(
        ['python', f'tools/scrapers/{script_name}', str(limit), str(offset)],
        capture_output=False
    )

    return result.returncode == 0

def main():
    total_items = 5038  # Total movies/shows in database
    batch_size = 100

    mode = sys.argv[1] if len(sys.argv) > 1 else 'both'

    print("\n" + "="*80)
    print("COMPREHENSIVE MOVIE/TV SHOW DATA SCRAPER")
    print("="*80)
    print(f"\nMode: {mode}")
    print(f"Total items: {total_items}")
    print(f"Batch size: {batch_size}")
    print(f"Estimated batches: {total_items // batch_size}")
    print("\n" + "="*80 + "\n")

    offset = 0

    if mode in ['youtube', 'both']:
        print("\n### PHASE 1: YouTube Video Scraping ###\n")

        while offset < total_items:
            print(f"\n--- YouTube Batch {offset//batch_size + 1} ({offset}-{offset+batch_size}) ---")

            success = run_scraper('youtube_video_scraper.py', batch_size, offset)

            if not success:
                print(f"Warning: Batch failed at offset {offset}")

            offset += batch_size

            # Pause between batches to avoid rate limiting
            if offset < total_items:
                print("\nPausing 10 seconds before next batch...")
                time.sleep(10)

        print("\n✅ YouTube scraping complete!\n")

    offset = 0

    if mode in ['imdb', 'both']:
        print("\n### PHASE 2: IMDB Rating Scraping ###\n")

        # Use smaller batches for IMDB (stricter rate limits)
        imdb_batch_size = 50

        while offset < total_items:
            print(f"\n--- IMDB Batch {offset//imdb_batch_size + 1} ({offset}-{offset+imdb_batch_size}) ---")

            success = run_scraper('imdb_rating_scraper.py', imdb_batch_size, offset)

            if not success:
                print(f"Warning: Batch failed at offset {offset}")

            offset += imdb_batch_size

            # Longer pause for IMDB to avoid blocking
            if offset < total_items:
                print("\nPausing 30 seconds before next batch...")
                time.sleep(30)

        print("\n✅ IMDB scraping complete!\n")

    print("\n" + "="*80)
    print("COMPREHENSIVE SCRAPING COMPLETE!")
    print("="*80)
    print("\nAll movies/shows have been processed for:")
    if mode in ['youtube', 'both']:
        print("  ✅ Streaming provider detection (YouTube)")
    if mode in ['imdb', 'both']:
        print("  ✅ Accurate IMDB ratings")
    print("\n" + "="*80 + "\n")

if __name__ == '__main__':
    main()
