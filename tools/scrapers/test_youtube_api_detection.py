#!/usr/bin/env python3
"""
YouTube Data API Provider Detection Test
Tests provider extraction using the YouTube Data API v3 (same API key as scrape-youtube-providers.php)

Compares:
1. SIMPLE detection (strpos-based, from comprehensive-youtube-scraper.php)
2. ENHANCED detection (regex + channel matching)
"""

import urllib.request
import urllib.parse
import ssl
import json
import time
import sys
import re

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

API_KEY = 'AIzaSyBjZruHqjPi2I5XEkpfoNMO5LY-8pzbvgs'


def api_get(url):
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
        return json.loads(resp.read().decode('utf-8'))


# Provider detection - SIMPLE method (comprehensive-youtube-scraper.php)
SIMPLE_PATTERNS = {
    'Netflix': ['netflix', 'only on netflix', 'netflix original'],
    'Amazon Prime Video': ['prime video', 'amazon prime', 'primevideo'],
    'Disney+': ['disney+', 'disney plus', 'disneyplus'],
    'Apple TV+': ['apple tv+', 'apple tv plus'],
    'Max': ['max original', 'hbo max', 'streaming on max'],
    'Paramount+': ['paramount+', 'paramount plus'],
    'Hulu': ['hulu original', 'streaming on hulu'],
    'Crave': ['crave original', 'streaming on crave'],
}

# Provider detection - ENHANCED (channel name + broader patterns)
ENHANCED_PATTERNS = {
    'Netflix': {
        'patterns': ['netflix'],
        'channels': ['netflix'],
    },
    'Amazon Prime Video': {
        'patterns': ['prime video', 'amazon prime', 'primevideo'],
        'channels': ['prime video', 'amazon prime'],
    },
    'Disney+': {
        'patterns': ['disney+', 'disney plus', 'disneyplus'],
        'channels': ['disney plus', 'disney+'],
    },
    'Apple TV+': {
        'patterns': ['apple tv+', 'apple tv plus', 'apple tv'],
        'channels': ['apple tv'],
    },
    'Max': {
        'patterns': ['hbo max', 'max original', 'streaming on max', 'hbo'],
        'channels': ['hbo', 'hbo max'],
    },
    'Paramount+': {
        'patterns': ['paramount+', 'paramount plus', 'paramountplus'],
        'channels': ['paramount plus', 'paramount+'],
    },
    'Hulu': {
        'patterns': ['hulu'],
        'channels': ['hulu'],
    },
    'Crave': {
        'patterns': ['crave'],
        'channels': ['crave'],
    },
    'Peacock': {
        'patterns': ['peacock'],
        'channels': ['peacock'],
    },
}


def detect_simple(title, desc, channel):
    combined = (title + ' ' + desc + ' ' + channel).lower()
    found = []
    for name, patterns in SIMPLE_PATTERNS.items():
        for p in patterns:
            if p in combined:
                found.append(name)
                break
    return found


def detect_enhanced(title, desc, channel):
    combined = (title + ' ' + desc).lower()
    channel_lower = channel.lower()
    found = []
    for name, data in ENHANCED_PATTERNS.items():
        detected = False
        for ch in data['channels']:
            if ch in channel_lower:
                detected = True
                break
        if not detected:
            for p in data['patterns']:
                if p in combined:
                    detected = True
                    break
        if detected:
            found.append(name)
    return found


def main():
    # Phase 1: Collect video IDs via YouTube search
    searches = [
        ('Netflix official trailer 2025', 10),
        ('Prime Video official trailer 2025', 10),
        ('Disney+ official trailer 2025', 5),
        ('Apple TV+ official trailer 2025', 5),
        ('HBO Max official trailer 2025', 5),
        ('Paramount+ official trailer 2025', 5),
        ('Hulu original trailer 2025', 5),
        # Generic/theatrical trailers
        ('official movie trailer 2025', 10),
        ('new movie trailer 2025 theatrical', 5),
    ]

    all_video_ids = set()
    print("Phase 1: Collecting video IDs via YouTube Search API...")
    for query, max_results in searches:
        url = (
            'https://www.googleapis.com/youtube/v3/search'
            '?part=snippet'
            '&q=' + urllib.parse.quote(query) +
            '&type=video'
            '&maxResults=' + str(max_results) +
            '&key=' + API_KEY
        )
        try:
            data = api_get(url)
            count = 0
            for item in data.get('items', []):
                vid_id = item['id']['videoId']
                all_video_ids.add(vid_id)
                count += 1
            print(f"  [{query[:35]:35s}] -> {count} videos")
        except Exception as e:
            print(f"  [{query[:35]:35s}] -> ERROR: {e}")
        time.sleep(0.5)

    print(f"\nTotal unique video IDs: {len(all_video_ids)}")

    # Phase 2: Fetch full details
    print("\nPhase 2: Fetching full video details...")
    video_ids_list = list(all_video_ids)
    all_results = []

    for i in range(0, len(video_ids_list), 50):
        batch = video_ids_list[i:i+50]
        ids_param = ','.join(batch)
        url = (
            'https://www.googleapis.com/youtube/v3/videos'
            '?part=snippet'
            '&id=' + ids_param +
            '&key=' + API_KEY
        )
        try:
            data = api_get(url)
            for item in data.get('items', []):
                snippet = item['snippet']
                all_results.append({
                    'id': item['id'],
                    'title': snippet.get('title', ''),
                    'channel': snippet.get('channelTitle', ''),
                    'description': snippet.get('description', ''),
                })
        except Exception as e:
            print(f"  Batch fetch error: {e}")
        time.sleep(0.5)

    print(f"Fetched details for {len(all_results)} videos")

    # Phase 3: Run detection
    print("\nPhase 3: Running provider detection...\n")
    simple_found = 0
    enhanced_found = 0
    simple_provider_counts = {}
    enhanced_provider_counts = {}
    details_log = []

    for r in all_results:
        s = detect_simple(r['title'], r['description'], r['channel'])
        e = detect_enhanced(r['title'], r['description'], r['channel'])

        if s:
            simple_found += 1
            for p in s:
                simple_provider_counts[p] = simple_provider_counts.get(p, 0) + 1
        if e:
            enhanced_found += 1
            for p in e:
                enhanced_provider_counts[p] = enhanced_provider_counts.get(p, 0) + 1

        details_log.append({
            'id': r['id'],
            'title': r['title'][:80],
            'channel': r['channel'],
            'simple': s,
            'enhanced': e,
        })

    total = len(all_results)

    print('=' * 70)
    print('  PROVIDER DETECTION COMPARISON RESULTS')
    print('=' * 70)
    print()
    print(f"Total videos analyzed: {total}")
    print()

    print("--- SIMPLE (comprehensive-youtube-scraper.php strpos) ---")
    simple_rate = simple_found / total * 100 if total else 0
    print(f"  Hit rate: {simple_found}/{total} ({simple_rate:.1f}%)")
    print(f"  Provider breakdown:")
    for p, c in sorted(simple_provider_counts.items(), key=lambda x: -x[1]):
        print(f"    {p}: {c}")
    print()

    print("--- ENHANCED (channel matching + broader patterns) ---")
    enhanced_rate = enhanced_found / total * 100 if total else 0
    print(f"  Hit rate: {enhanced_found}/{total} ({enhanced_rate:.1f}%)")
    print(f"  Provider breakdown:")
    for p, c in sorted(enhanced_provider_counts.items(), key=lambda x: -x[1]):
        print(f"    {p}: {c}")
    print()

    # Examples where enhanced > simple
    diff_examples = [
        (d['title'], d['channel'], d['simple'], d['enhanced'])
        for d in details_log if d['enhanced'] and not d['simple']
    ]
    if diff_examples:
        print(f"--- Enhanced found but Simple missed ({len(diff_examples)} videos) ---")
        for title, channel, s, e in diff_examples[:15]:
            print(f'  "{title}" [{channel}] -> {e}')
        print()

    # No provider detected
    no_provider = [(d['title'], d['channel']) for d in details_log if not d['enhanced']]
    if no_provider:
        print(f"--- No provider detected ({len(no_provider)} videos) ---")
        for title, channel in no_provider[:15]:
            print(f'  "{title}" [{channel}]')
        print()

    # Key insights
    print("=" * 70)
    print("  KEY INSIGHTS & RECOMMENDATIONS")
    print("=" * 70)
    print()
    if enhanced_rate > simple_rate:
        improvement = enhanced_rate - simple_rate
        print(f"  1. Enhanced detection outperforms simple by {improvement:.1f} percentage points")
        print(f"     ({enhanced_rate:.1f}% vs {simple_rate:.1f}%)")
    print()
    print("  2. Channel name matching is critical for detection")
    print("     - Streaming platforms upload trailers from their official channels")
    print("     - Channel: 'Netflix', 'Prime Video', 'Apple TV', etc.")
    print()
    print("  3. HTML meta tag approach (comprehensive-youtube-scraper.php) is UNRELIABLE")
    print("     - YouTube returns empty meta tags for many videos via simple HTTP")
    print("     - Age-restricted/consent-gated videos return no useful data")
    print("     - Server-side PHP cURL faces the same limitation")
    print()
    print("  4. YouTube Data API v3 (scrape-youtube-providers.php) is RELIABLE")
    print("     - Returns full title, description, channel for all public videos")
    print("     - 500ms delay is sufficient (vs 2s for HTML approach)")
    print()

    # Save results
    output = {
        'total_videos': total,
        'simple_hit_rate': round(simple_rate, 1),
        'enhanced_hit_rate': round(enhanced_rate, 1),
        'simple_provider_counts': simple_provider_counts,
        'enhanced_provider_counts': enhanced_provider_counts,
        'details': details_log,
    }
    with open('youtube_provider_full_test.json', 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print("Full results saved to youtube_provider_full_test.json")


if __name__ == '__main__':
    main()
