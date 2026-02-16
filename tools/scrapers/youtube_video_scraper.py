#!/usr/bin/env python3
"""
YouTube Video Page Scraper with Playwright
Visits each YouTube trailer URL directly to extract provider information
from video titles, descriptions, and channel names.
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

# Provider patterns to detect in titles/descriptions/channels
PROVIDER_PATTERNS = {
    'Netflix': {
        'id': '8',
        'patterns': ['netflix', 'only on netflix', 'netflix original'],
        'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'
    },
    'Amazon Prime Video': {
        'id': '119',
        'patterns': ['prime video', 'amazon prime', 'primevideo'],
        'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'
    },
    'Disney+': {
        'id': '337',
        'patterns': ['disney+', 'disney plus', 'disneyplus'],
        'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'
    },
    'Apple TV+': {
        'id': '350',
        'patterns': ['apple tv+', 'apple tv plus'],
        'logo': 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg'
    },
    'Max': {
        'id': '1899',
        'patterns': ['max original', 'hbo max', 'streaming on max'],
        'logo': 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg'
    },
    'Paramount+': {
        'id': '531',
        'patterns': ['paramount+', 'paramount plus'],
        'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'
    },
    'Hulu': {
        'id': '15',
        'patterns': ['hulu original', 'streaming on hulu'],
        'logo': 'https://image.tmdb.org/t/p/original/zxrVdFjIjLqkfnwyghnfywTn3Lh.jpg'
    },
    'Crave': {
        'id': '230',
        'patterns': ['crave original', 'streaming on crave'],
        'logo': 'https://image.tmdb.org/t/p/original/pGhEL21HqPycD4gWV8DQ1fKD9HG.jpg'
    }
}

def detect_providers(text):
    """Detect streaming providers in text"""
    if not text:
        return []

    text_lower = text.lower()
    found_providers = []

    for provider_name, provider_data in PROVIDER_PATTERNS.items():
        for pattern in provider_data['patterns']:
            if pattern in text_lower:
                found_providers.append({
                    'name': provider_name,
                    'id': provider_data['id'],
                    'logo': provider_data['logo']
                })
                break  # Only add each provider once

    return found_providers

def scrape_youtube_video(page, youtube_id):
    """Scrape a single YouTube video page"""
    url = f"https://www.youtube.com/watch?v={youtube_id}"

    try:
        page.goto(url, timeout=15000)
        page.wait_for_timeout(2000)  # Wait for page to load

        # Get video title
        try:
            title = page.locator('h1.ytd-watch-metadata yt-formatted-string').inner_text()
        except:
            title = ''

        # Get video description
        try:
            # Click "Show more" if description is collapsed
            show_more = page.locator('tp-yt-paper-button#expand')
            if show_more.is_visible():
                show_more.click()
                page.wait_for_timeout(500)

            description = page.locator('ytd-text-inline-expander#description-inline-expander').inner_text()
        except:
            description = ''

        # Get channel name
        try:
            channel = page.locator('ytd-channel-name a').inner_text()
        except:
            channel = ''

        # Combine all text for detection
        combined_text = f"{title}\n{description}\n{channel}"

        return {
            'title': title,
            'description': description,
            'channel': channel,
            'providers': detect_providers(combined_text)
        }

    except Exception as e:
        print(f"  Error scraping {youtube_id}: {e}")
        return None

def update_movie_providers(db, movie_id, providers):
    """Insert/update streaming providers for a movie"""
    cursor = db.cursor()

    for provider in providers:
        try:
            sql = """
                INSERT INTO streaming_providers
                    (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
                VALUES
                    (%s, %s, %s, %s, %s, 1)
                ON DUPLICATE KEY UPDATE
                    provider_name = VALUES(provider_name),
                    provider_logo = VALUES(provider_logo),
                    is_active = 1,
                    last_checked = NOW()
            """

            cursor.execute(sql, (
                movie_id,
                provider['id'],
                provider['name'],
                provider['logo'],
                int(provider['id'])
            ))

        except Exception as e:
            print(f"    Error inserting provider {provider['name']}: {e}")

    db.commit()
    cursor.close()

def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    offset = int(sys.argv[2]) if len(sys.argv) > 2 else 0

    print(f"\n=== YouTube Video Scraper (Playwright) ===")
    print(f"Processing {limit} movies (offset {offset})\n")

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Get movies with YouTube trailer IDs
    sql = """
        SELECT m.id, m.title, t.youtube_id
        FROM movies m
        INNER JOIN trailers t ON m.id = t.movie_id
        WHERE t.youtube_id IS NOT NULL AND t.youtube_id != ''
        ORDER BY m.created_at DESC
        LIMIT %s OFFSET %s
    """

    cursor.execute(sql, (limit, offset))
    movies = cursor.fetchall()

    print(f"Found {len(movies)} movies with trailers\n")

    processed = 0
    found = 0

    with sync_playwright() as p:
        # Launch browser in headless mode
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        page = context.new_page()

        for movie in movies:
            print(f"[{movie['id']}] {movie['title']}")
            print(f"  YouTube: {movie['youtube_id']}")

            # Scrape video page
            video_data = scrape_youtube_video(page, movie['youtube_id'])

            if video_data and video_data['providers']:
                provider_names = ', '.join([p['name'] for p in video_data['providers']])
                print(f"  ✅ Found: {provider_names}")

                # Update database
                update_movie_providers(db, movie['id'], video_data['providers'])
                found += 1
            else:
                print(f"  ℹ️  No providers detected")

            processed += 1
            print()

            # Rate limiting
            time.sleep(1)

        browser.close()

    cursor.close()
    db.close()

    print("\n" + "=" * 60)
    print(f"SUMMARY: {found} movies tagged (out of {processed} processed)")
    print(f"Next batch: offset={offset + limit}")

if __name__ == '__main__':
    main()
