#!/usr/bin/env python3
"""
YouTube Provider Extraction Test Script
Tests the comprehensive-youtube-scraper.php logic locally via Python.

This script:
1. Fetches YouTube video pages for known movie/show trailers
2. Extracts title, description, channel from HTML meta tags
3. Applies provider detection patterns (same as comprehensive-youtube-scraper.php)
4. Reports hit rate statistics

Usage: python test_youtube_provider_extraction.py
"""

import re
import time
import json
import urllib.request
import urllib.error
import ssl
from datetime import datetime

# Provider detection patterns (mirrors comprehensive-youtube-scraper.php)
PROVIDERS_SIMPLE = {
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
        'patterns': ['hulu original', 'streaming on hulu', 'hulu'],
        'logo': 'https://image.tmdb.org/t/p/original/zxrVdFjIjLqkfnwyghnfywTn3Lh.jpg'
    },
    'Crave': {
        'id': '230',
        'patterns': ['crave original', 'streaming on crave', 'crave'],
        'logo': 'https://image.tmdb.org/t/p/original/pGhEL21HqPycD4gWV8DQ1fKD9HG.jpg'
    }
}

# Enhanced regex patterns (mirrors scrape-youtube-providers.php)
PROVIDERS_REGEX = {
    'Netflix': {
        'id': '8',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*netflix',
            r'netflix\s+(?:original|exclusive)',
            r'only on netflix',
            r'netflix\.com',
            r'netflix',  # fallback: channel name or simple mention
        ],
    },
    'Amazon Prime Video': {
        'id': '119',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*(?:amazon\s*)?prime\s*video',
            r'prime\s*video\s+(?:original|exclusive)',
            r'only on prime',
            r'primevideo\.com',
            r'prime video',
        ],
    },
    'Disney+': {
        'id': '337',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*disney\s*\+',
            r'disney\s*\+\s+(?:original|exclusive)',
            r'only on disney\+',
            r'disneyplus\.com',
            r'disney\s*\+',
            r'disney plus',
        ],
    },
    'Apple TV+': {
        'id': '350',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*apple\s*tv\s*\+',
            r'apple\s*tv\s*\+\s+(?:original|exclusive)',
            r'only on apple tv\+',
            r'tv\.apple\.com',
            r'apple tv\+',
            r'apple tv plus',
        ],
    },
    'Max': {
        'id': '1899',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*(?:hbo\s*)?max',
            r'(?:hbo\s*)?max\s+(?:original|exclusive)',
            r'only on max',
            r'max\.com',
            r'hbo max',
        ],
    },
    'Paramount+': {
        'id': '531',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*paramount\s*\+',
            r'paramount\s*\+\s+(?:original|exclusive)',
            r'only on paramount\+',
            r'paramountplus\.com',
            r'paramount\+',
            r'paramount plus',
        ],
    },
    'Hulu': {
        'id': '15',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*hulu',
            r'hulu\s+(?:original|exclusive)',
            r'only on hulu',
            r'hulu\.com',
        ],
    },
    'Crave': {
        'id': '230',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*crave',
            r'crave\s+(?:original|exclusive)',
            r'only on crave',
            r'crave\.ca',
        ],
    },
    'Peacock': {
        'id': '386',
        'patterns': [
            r'(?:available|streaming|watch|now).*?(?:on|@)\s*peacock',
            r'peacock\s+(?:original|exclusive)',
            r'only on peacock',
            r'peacocktv\.com',
        ],
    }
}

# Test YouTube video IDs - known trailers with expected providers
# Format: (youtube_id, movie_title, expected_providers)
TEST_VIDEOS = [
    # Netflix originals
    ('CZ1raEVU5lY', 'Stranger Things Season 5', ['Netflix']),
    ('HN4oJVWFunk', 'Wednesday Season 2', ['Netflix']),
    ('VoIBfNR57OA', 'Squid Game Season 2', ['Netflix']),
    ('QI-hQf0GiEM', 'The Night Agent Season 2', ['Netflix']),
    # Amazon Prime Video
    ('3NhMqk71mgs', 'The Lord of the Rings: Rings of Power Season 2', ['Amazon Prime Video']),
    ('UTqSh3t-9Io', 'Fallout', ['Amazon Prime Video']),
    # Disney+
    ('_Z3QKkl1WyM', 'Andor Season 2', ['Disney+']),
    ('Jfne5bKDqhE', 'Agatha All Along', ['Disney+']),
    # Apple TV+
    ('uOsAQfnb5jQ', 'Severance Season 2', ['Apple TV+']),
    ('WFIBxrRfMZE', 'Silo Season 2', ['Apple TV+']),
    # Max/HBO
    ('k0T2lmj3KJw', 'The Last of Us Season 2', ['Max']),
    ('PjJRk6QjHBg', 'White Lotus Season 3', ['Max']),
    # Paramount+
    ('FTfKAbOjmVU', 'Yellowstone Season 5', ['Paramount+']),
    ('6s1_PFkSUjM', 'Lioness Season 2', ['Paramount+']),
    # Hulu
    ('yd8jh9QYfEs', 'The Bear Season 3', ['Hulu']),
    # Mixed/Theatrical (may not detect provider)
    ('YoHD9XEInc0', 'Inception', []),
    ('8hP9D6kZseM', 'Interstellar', []),
    # Additional Netflix
    ('nP6SKMa_Bwg', 'Black Mirror Season 7', ['Netflix']),
    # Peacock
    ('aNPvOOSLKQc', 'Poker Face', ['Peacock']),
]


def fetch_youtube_page(video_id):
    """Fetch YouTube video page HTML using meta tags (same as comprehensive-youtube-scraper.php)"""
    url = f"https://www.youtube.com/watch?v={video_id}"

    # Create SSL context that doesn't verify (same as PHP curl with SSL_VERIFYPEER=false)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
    })

    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as response:
            html = response.read().decode('utf-8', errors='replace')
            return html
    except Exception as e:
        print(f"  [ERROR] Failed to fetch: {e}")
        return None


def extract_meta_info(html):
    """Extract title, description, channel from YouTube HTML meta tags"""
    title = ''
    description = ''
    channel = ''

    # og:title
    match = re.search(r'<meta property="og:title" content="([^"]+)"', html)
    if match:
        title = match.group(1)

    # og:description
    match = re.search(r'<meta property="og:description" content="([^"]+)"', html)
    if match:
        description = match.group(1)

    # Channel name
    match = re.search(r'<link itemprop="name" content="([^"]+)"', html)
    if match:
        channel = match.group(1)

    return title, description, channel


def detect_providers_simple(combined_text):
    """Simple strpos detection (mirrors comprehensive-youtube-scraper.php)"""
    text_lower = combined_text.lower()
    found = []
    for provider_name, data in PROVIDERS_SIMPLE.items():
        for pattern in data['patterns']:
            if pattern in text_lower:
                found.append(provider_name)
                break
    return found


def detect_providers_regex(combined_text):
    """Regex detection (mirrors scrape-youtube-providers.php)"""
    found = []
    for provider_name, data in PROVIDERS_REGEX.items():
        for pattern in data['patterns']:
            if re.search(pattern, combined_text, re.IGNORECASE):
                found.append(provider_name)
                break
    return found


def run_test():
    """Run the comprehensive test"""
    print("=" * 70)
    print("  YouTube Provider Extraction Test")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Test videos: {len(TEST_VIDEOS)}")
    print("=" * 70)
    print()

    results = []
    total_processed = 0
    total_found_simple = 0
    total_found_regex = 0
    total_fetch_failed = 0
    provider_counts_simple = {}
    provider_counts_regex = {}
    correct_simple = 0
    correct_regex = 0
    false_positives_simple = []
    false_positives_regex = []
    missed_simple = []
    missed_regex = []

    for video_id, movie_title, expected in TEST_VIDEOS:
        total_processed += 1
        print(f"[{total_processed}/{len(TEST_VIDEOS)}] {movie_title}")
        print(f"  YouTube ID: {video_id}")

        html = fetch_youtube_page(video_id)
        if not html:
            total_fetch_failed += 1
            results.append({
                'movie': movie_title,
                'video_id': video_id,
                'status': 'FETCH_FAILED',
                'expected': expected,
            })
            print(f"  STATUS: FETCH FAILED")
            print()
            time.sleep(2)
            continue

        title, description, channel = extract_meta_info(html)
        combined = f"{title} {description} {channel}"

        print(f"  Title: {title[:80]}..." if len(title) > 80 else f"  Title: {title}")
        print(f"  Channel: {channel}")
        print(f"  Description: {description[:100]}..." if len(description) > 100 else f"  Description: {description}")

        # Test both detection methods
        found_simple = detect_providers_simple(combined)
        found_regex = detect_providers_regex(combined)

        # Track counts
        for p in found_simple:
            provider_counts_simple[p] = provider_counts_simple.get(p, 0) + 1
        for p in found_regex:
            provider_counts_regex[p] = provider_counts_regex.get(p, 0) + 1

        if found_simple:
            total_found_simple += 1
        if found_regex:
            total_found_regex += 1

        # Check accuracy against expected
        simple_match = set(found_simple) == set(expected) if expected else len(found_simple) == 0
        regex_match = set(found_regex) >= set(expected) if expected else True  # regex may find more

        if set(found_simple) >= set(expected) and expected:
            correct_simple += 1
        elif not expected and not found_simple:
            correct_simple += 1

        if set(found_regex) >= set(expected) and expected:
            correct_regex += 1
        elif not expected and not found_regex:
            correct_regex += 1

        # Track false positives / misses
        if expected and not set(found_simple) >= set(expected):
            missed_simple.append((movie_title, expected, found_simple))
        if expected and not set(found_regex) >= set(expected):
            missed_regex.append((movie_title, expected, found_regex))

        if not expected and found_simple:
            false_positives_simple.append((movie_title, found_simple))
        if not expected and found_regex:
            false_positives_regex.append((movie_title, found_regex))

        # Display results
        status_simple = "FOUND" if found_simple else "NONE"
        status_regex = "FOUND" if found_regex else "NONE"
        print(f"  Simple detection: {status_simple} -> {', '.join(found_simple) if found_simple else '(none)'}")
        print(f"  Regex detection:  {status_regex} -> {', '.join(found_regex) if found_regex else '(none)'}")
        print(f"  Expected:         {', '.join(expected) if expected else '(none/theatrical)'}")

        if expected:
            if set(found_simple) >= set(expected):
                print(f"  Simple: CORRECT")
            else:
                print(f"  Simple: MISSED {set(expected) - set(found_simple)}")
            if set(found_regex) >= set(expected):
                print(f"  Regex:  CORRECT")
            else:
                print(f"  Regex:  MISSED {set(expected) - set(found_regex)}")

        results.append({
            'movie': movie_title,
            'video_id': video_id,
            'status': 'OK',
            'title': title,
            'channel': channel,
            'found_simple': found_simple,
            'found_regex': found_regex,
            'expected': expected,
        })

        print()
        time.sleep(2)  # Rate limiting

    # Print summary
    print()
    print("=" * 70)
    print("  SUMMARY REPORT")
    print("=" * 70)
    print()

    print(f"Total videos tested:    {total_processed}")
    print(f"Fetch failures:         {total_fetch_failed}")
    successful = total_processed - total_fetch_failed
    print(f"Successfully fetched:   {successful}")
    print()

    print("--- SIMPLE DETECTION (strpos, comprehensive-youtube-scraper.php) ---")
    hit_rate_simple = (total_found_simple / successful * 100) if successful > 0 else 0
    accuracy_simple = (correct_simple / successful * 100) if successful > 0 else 0
    print(f"  Videos with providers found:  {total_found_simple} / {successful} ({hit_rate_simple:.1f}%)")
    print(f"  Accuracy (correct matches):   {correct_simple} / {successful} ({accuracy_simple:.1f}%)")
    print(f"  Provider breakdown:")
    for provider, count in sorted(provider_counts_simple.items(), key=lambda x: -x[1]):
        print(f"    {provider}: {count}")
    print()

    print("--- REGEX DETECTION (scrape-youtube-providers.php) ---")
    hit_rate_regex = (total_found_regex / successful * 100) if successful > 0 else 0
    accuracy_regex = (correct_regex / successful * 100) if successful > 0 else 0
    print(f"  Videos with providers found:  {total_found_regex} / {successful} ({hit_rate_regex:.1f}%)")
    print(f"  Accuracy (correct matches):   {correct_regex} / {successful} ({accuracy_regex:.1f}%)")
    print(f"  Provider breakdown:")
    for provider, count in sorted(provider_counts_regex.items(), key=lambda x: -x[1]):
        print(f"    {provider}: {count}")
    print()

    if missed_simple:
        print("--- MISSED by Simple Detection ---")
        for movie, expected, found in missed_simple:
            print(f"  {movie}: expected {expected}, got {found}")
        print()

    if missed_regex:
        print("--- MISSED by Regex Detection ---")
        for movie, expected, found in missed_regex:
            print(f"  {movie}: expected {expected}, got {found}")
        print()

    if false_positives_simple:
        print("--- FALSE POSITIVES (Simple) ---")
        for movie, found in false_positives_simple:
            print(f"  {movie}: unexpected {found}")
        print()

    if false_positives_regex:
        print("--- FALSE POSITIVES (Regex) ---")
        for movie, found in false_positives_regex:
            print(f"  {movie}: unexpected {found}")
        print()

    print("--- RECOMMENDATIONS ---")
    if hit_rate_simple < 50:
        print("  - Simple detection hit rate is low (<50%). Consider:")
        print("    * Adding channel name matching (e.g. 'Netflix' channel)")
        print("    * Adding more pattern variations")
        print("    * Checking if YouTube blocks meta tag content for bot requests")
    if hit_rate_regex > hit_rate_simple:
        print(f"  - Regex detection ({hit_rate_regex:.1f}%) outperforms simple ({hit_rate_simple:.1f}%)")
        print("    * Recommend using regex-based approach for production")
    print()

    # Save results to JSON
    output = {
        'timestamp': datetime.now().isoformat(),
        'total_tested': total_processed,
        'fetch_failures': total_fetch_failed,
        'simple_detection': {
            'hit_rate': round(hit_rate_simple, 1),
            'accuracy': round(accuracy_simple, 1),
            'found_count': total_found_simple,
            'provider_counts': provider_counts_simple,
        },
        'regex_detection': {
            'hit_rate': round(hit_rate_regex, 1),
            'accuracy': round(accuracy_regex, 1),
            'found_count': total_found_regex,
            'provider_counts': provider_counts_regex,
        },
        'results': results,
    }

    output_file = 'youtube_provider_test_results.json'
    with open(output_file, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"Results saved to: {output_file}")


if __name__ == '__main__':
    run_test()
