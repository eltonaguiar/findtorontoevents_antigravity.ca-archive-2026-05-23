#!/usr/bin/env python3
"""
IMDB Rating Scraper with Playwright
Fetches accurate IMDB ratings directly from IMDB pages
"""

import os
import sys
import time
import mysql.connector
from playwright.sync_api import sync_playwright

# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        user=os.getenv('DB_USER', 'ejaguiar1_tvmoviestrailers'),
        password=os.getenv('DB_PASS', 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD'),
        database=os.getenv('DB_NAME', 'ejaguiar1_tvmoviestrailers')
    )

def scrape_imdb_rating(page, imdb_id):
    """Scrape IMDB rating from IMDB page"""
    url = f"https://www.imdb.com/title/{imdb_id}/"

    try:
        page.goto(url, timeout=15000)
        page.wait_for_timeout(2000)

        # Try to get rating
        try:
            # New IMDB layout
            rating_element = page.locator('div[data-testid="hero-rating-bar__aggregate-rating__score"] span').first
            rating_text = rating_element.inner_text()
            rating = float(rating_text.split('/')[0])

            # Get vote count
            vote_element = page.locator('div[data-testid="hero-rating-bar__aggregate-rating__score"]').locator('..').locator('div.sc-bde20123-3')
            vote_text = vote_element.inner_text()

            # Parse vote count (e.g., "1.2K", "15K", "100")
            if 'K' in vote_text:
                vote_count = int(float(vote_text.replace('K', '').replace(',', '')) * 1000)
            elif 'M' in vote_text:
                vote_count = int(float(vote_text.replace('M', '').replace(',', '')) * 1000000)
            else:
                vote_count = int(vote_text.replace(',', ''))

            return {
                'rating': rating,
                'vote_count': vote_count
            }

        except:
            # Try old layout
            try:
                rating_element = page.locator('span[itemprop="ratingValue"]')
                rating = float(rating_element.inner_text())

                vote_element = page.locator('span[itemprop="ratingCount"]')
                vote_count = int(vote_element.inner_text().replace(',', ''))

                return {
                    'rating': rating,
                    'vote_count': vote_count
                }
            except:
                return None

    except Exception as e:
        print(f"  Error scraping {imdb_id}: {e}")
        return None

def update_movie_rating(db, movie_id, rating_data):
    """Update movie rating in database"""
    cursor = db.cursor()

    try:
        # Only update if vote count >= 10 (reliable)
        if rating_data['vote_count'] >= 10:
            sql = """
                UPDATE movies
                SET imdb_rating = %s, vote_count = %s
                WHERE id = %s
            """
            cursor.execute(sql, (rating_data['rating'], rating_data['vote_count'], movie_id))
        else:
            # Hide unreliable ratings
            sql = """
                UPDATE movies
                SET imdb_rating = NULL, vote_count = %s
                WHERE id = %s
            """
            cursor.execute(sql, (rating_data['vote_count'], movie_id))

        db.commit()
    except Exception as e:
        print(f"    Error updating rating: {e}")

    cursor.close()

def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    offset = int(sys.argv[2]) if len(sys.argv) > 2 else 0

    print(f"\n=== IMDB Rating Scraper (Playwright) ===")
    print(f"Processing {limit} movies (offset {offset})\n")

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Get movies with IMDB IDs
    sql = """
        SELECT id, title, imdb_id
        FROM movies
        WHERE imdb_id IS NOT NULL AND imdb_id != ''
        ORDER BY created_at DESC
        LIMIT %s OFFSET %s
    """

    cursor.execute(sql, (limit, offset))
    movies = cursor.fetchall()

    print(f"Found {len(movies)} movies with IMDB IDs\n")

    processed = 0
    updated = 0

    with sync_playwright() as p:
        # Launch browser in headless mode
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        page = context.new_page()

        for movie in movies:
            print(f"[{movie['id']}] {movie['title']}")
            print(f"  IMDB: {movie['imdb_id']}")

            # Scrape IMDB page
            rating_data = scrape_imdb_rating(page, movie['imdb_id'])

            if rating_data:
                print(f"  ✅ Rating: {rating_data['rating']}/10 ({rating_data['vote_count']:,} votes)")

                # Update database
                update_movie_rating(db, movie['id'], rating_data)
                updated += 1
            else:
                print(f"  ⚠️  Could not fetch rating")

            processed += 1
            print()

            # Rate limiting (IMDB is strict)
            time.sleep(2)

        browser.close()

    cursor.close()
    db.close()

    print("\n" + "=" * 60)
    print(f"SUMMARY: {updated} ratings updated (out of {processed} processed)")
    print(f"Next batch: offset={offset + limit}")

if __name__ == '__main__':
    main()
