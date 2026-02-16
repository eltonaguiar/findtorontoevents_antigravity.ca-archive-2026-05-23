"""
YouTube Trailer Provider Cross-Reference Validator
===================================================
For movies that have YouTube trailer URLs but NO streaming provider tagged,
check if the YouTube video title or channel contains provider names
(Netflix, Prime Video, Disney+, etc.).
This identifies movies that SHOULD have a provider tag based on their trailer source.
"""

import json
import csv
import urllib.request
import urllib.error
import time
import re
import os

AUDIT_FILE = r'e:\findtorontoevents_antigravity.ca\db_audit_result.json'
OUTPUT_DIR = r'e:\findtorontoevents_antigravity.ca'

# YouTube oEmbed API (no key required)
YOUTUBE_OEMBED = 'https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json'

# Provider name patterns to search for in YouTube titles/authors
PROVIDER_PATTERNS = {
    'Netflix': [r'\bNetflix\b'],
    'Prime Video': [r'\bPrime Video\b', r'\bAmazon Prime\b', r'\bAmazon Studios\b'],
    'Disney+': [r'\bDisney\+?\b', r'\bDisney Plus\b'],
    'Hulu': [r'\bHulu\b'],
    'Apple TV+': [r'\bApple TV\+?\b', r'\bApple TV Plus\b'],
    'Paramount+': [r'\bParamount\+?\b', r'\bParamount Plus\b'],
    'Max': [r'\bMax\b', r'\bHBO Max\b', r'\bHBO\b'],
    'Peacock': [r'\bPeacock\b'],
    'Crave': [r'\bCrave\b'],
    'Crunchyroll': [r'\bCrunchyroll\b'],
}


def get_youtube_info(video_id):
    """Get video title and author from YouTube oEmbed."""
    url = YOUTUBE_OEMBED.format(video_id=video_id)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'MovieShowsAudit/1.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode())
            return {
                'title': data.get('title', ''),
                'author_name': data.get('author_name', ''),
                'author_url': data.get('author_url', ''),
            }
    except Exception as e:
        return None


def detect_provider_from_youtube(yt_title, yt_author):
    """Check if provider name appears in YouTube video title or author."""
    detected = []
    combined = f"{yt_title} {yt_author}"
    
    for provider, patterns in PROVIDER_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, combined, re.IGNORECASE):
                detected.append(provider)
                break
    
    return detected


def main():
    print("=" * 80)
    print("YOUTUBE TRAILER PROVIDER CROSS-REFERENCE")
    print("=" * 80)
    
    with open(AUDIT_FILE, 'r', encoding='utf-8') as f:
        audit = json.load(f)
    
    movies = audit['all_movies']
    existing_providers = audit['streaming_providers']
    
    # Build set of movies with existing providers
    movies_with_providers = set(sp.get('movie_id') for sp in existing_providers)
    
    # Get trailers from SQL dump
    # We need to cross-reference movies without providers that have YouTube trailers
    # Use the trailers from the audit data
    
    # Movies without providers but with trailer URL
    targets = [m for m in movies if m['id'] not in movies_with_providers and m.get('trailer_url')]
    print(f"Movies without providers but with trailer URL: {len(targets)}")
    
    # Also check movies with providers for mismatches
    # For efficiency, sample from various categories
    
    # Extract YouTube video IDs from trailer URLs
    def extract_yt_id(url):
        if not url:
            return None
        match = re.search(r'(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})', url)
        return match.group(1) if match else None
    
    # Process targets
    progress_file = os.path.join(OUTPUT_DIR, 'youtube_provider_check.json')
    if os.path.exists(progress_file):
        with open(progress_file, 'r', encoding='utf-8') as f:
            results = json.load(f)
        processed_ids = set(r['id'] for r in results)
        print(f"Resuming from {len(processed_ids)} already processed")
    else:
        results = []
        processed_ids = set()
    
    remaining = [m for m in targets if m['id'] not in processed_ids]
    batch = remaining[:200]  # Process 200 at a time
    
    print(f"Processing {len(batch)} of {len(remaining)} remaining...")
    
    mismatches = []
    
    for i, movie in enumerate(batch):
        video_id = extract_yt_id(movie.get('trailer_url'))
        if not video_id:
            continue
        
        yt_info = get_youtube_info(video_id)
        if not yt_info:
            results.append({
                'id': movie['id'],
                'title': movie['title'],
                'error': 'YouTube API failed'
            })
            continue
        
        detected = detect_provider_from_youtube(yt_info['title'], yt_info['author_name'])
        
        result = {
            'id': movie['id'],
            'title': movie['title'],
            'type': movie.get('type'),
            'year': movie.get('year'),
            'video_id': video_id,
            'yt_title': yt_info['title'],
            'yt_author': yt_info['author_name'],
            'detected_providers': detected,
            'current_source': movie.get('source'),
        }
        results.append(result)
        
        if detected:
            mismatches.append(result)
            print(f"  [{movie['id']}] {movie['title']} -> YouTube: '{yt_info['author_name']}' -> DETECTED: {', '.join(detected)}")
        
        if (i + 1) % 50 == 0:
            print(f"  Processed {i+1}/{len(batch)}...")
            with open(progress_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, default=str)
        
        time.sleep(0.2)  # Be gentle with YouTube
    
    # Save progress
    with open(progress_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, default=str)
    
    # Generate CSV of mismatches
    csv_path = os.path.join(OUTPUT_DIR, 'youtube_provider_mismatches.csv')
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['movie_id', 'title', 'type', 'year', 'yt_video_id', 'yt_title', 'yt_author', 'detected_providers', 'current_source'])
        
        for m in mismatches:
            writer.writerow([
                m['id'], m['title'], m.get('type'), m.get('year'),
                m.get('video_id'), m.get('yt_title'), m.get('yt_author'),
                ', '.join(m.get('detected_providers', [])),
                m.get('current_source', '')
            ])
    
    print(f"\n{'=' * 80}")
    print("RESULTS")
    print(f"{'=' * 80}")
    print(f"Total checked: {len(batch)}")
    print(f"YouTube-detectable provider mismatches: {len(mismatches)}")
    print(f"Output CSV: {csv_path}")
    
    # Provider breakdown
    prov_counts = {}
    for m in mismatches:
        for p in m.get('detected_providers', []):
            prov_counts[p] = prov_counts.get(p, 0) + 1
    print(f"\nProvider detection breakdown:")
    for p, c in sorted(prov_counts.items(), key=lambda x: -x[1]):
        print(f"  {p}: {c}")


if __name__ == '__main__':
    main()
