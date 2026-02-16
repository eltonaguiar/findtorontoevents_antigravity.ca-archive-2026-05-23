#!/usr/bin/env python3
"""
YouTube Channel-Based Provider Tagger

Visits every YouTube trailer and checks the CHANNEL NAME to determine
if the video is posted by a streaming service (Netflix, Prime Video, etc.).
This catches the obvious cases where a trailer is literally posted by
"Netflix" or "Prime Video" on YouTube but we missed the tag.

Also checks the video description for provider mentions as a secondary signal.

Usage:
    python tools/scrapers/youtube_channel_tagger.py                     # All untagged
    python tools/scrapers/youtube_channel_tagger.py --all               # ALL movies (re-check tagged too)
    python tools/scrapers/youtube_channel_tagger.py --limit 100         # First 100
    python tools/scrapers/youtube_channel_tagger.py --dry-run           # Preview only
    python tools/scrapers/youtube_channel_tagger.py --offset 500        # Start from 500th
"""

import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

import os
import json
import time
import re
import argparse
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

# ──────────────────────────────────────────────────────────────
# Config
# ──────────────────────────────────────────────────────────────

API_BASE = 'https://findtorontoevents.ca/MOVIESHOWS3/api'
ENRICH_KEY = 'ms2_enrich_2026'
BATCH_SIZE = 25

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Referer': 'https://findtorontoevents.ca/',
}

# ──────────────────────────────────────────────────────────────
# Channel name → provider mapping
# Exact and fuzzy matches for YouTube channel names
# ──────────────────────────────────────────────────────────────

CHANNEL_TO_PROVIDER = {
    # Netflix channels
    'netflix': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix film': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix series': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix anime': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix asia': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix india': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix k-content': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix philippines': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix latinoamérica': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'still watching netflix': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix uk & ireland': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    'netflix canada': {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},

    # Prime Video channels
    'prime video': {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'},
    'amazon prime video': {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'},
    'prime video uk': {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'},
    'prime video canada': {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'},
    'amazon prime video uk': {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'},

    # Disney+ channels
    'disney+': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'disneyplus': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'disney+ hotstar': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'walt disney studios': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'walt disney animation studios': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'pixar': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'marvel entertainment': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'star wars': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    '20th century studios': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    'searchlight pictures': {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},

    # Apple TV+ channels
    'apple tv': {'id': '350', 'name': 'Apple TV+', 'logo': 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg'},
    'apple tv+': {'id': '350', 'name': 'Apple TV+', 'logo': 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg'},

    # Max / HBO channels
    'max': {'id': '1899', 'name': 'Max', 'logo': 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg'},
    'hbo': {'id': '1899', 'name': 'Max', 'logo': 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg'},
    'hbo max': {'id': '1899', 'name': 'Max', 'logo': 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg'},

    # Paramount+ channels
    'paramount+': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    'paramount pictures': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    'paramount plus': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    'paramount movies': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    'paramount pictures international': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    'nickelodeon': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    'showtime': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    'cbs': {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},

    # Hulu
    'hulu': {'id': '15', 'name': 'Hulu', 'logo': 'https://image.tmdb.org/t/p/original/zxrVdFjIjLqkfnwyghnfywTn3Lh.jpg'},

    # Peacock / Universal / NBC
    'peacock': {'id': '386', 'name': 'Peacock', 'logo': 'https://image.tmdb.org/t/p/original/xTHltMrZPAJFLQ6qyCBjAnXSmZt.jpg'},
    'universal pictures': {'id': '386', 'name': 'Peacock', 'logo': 'https://image.tmdb.org/t/p/original/xTHltMrZPAJFLQ6qyCBjAnXSmZt.jpg'},
    'nbc': {'id': '386', 'name': 'Peacock', 'logo': 'https://image.tmdb.org/t/p/original/xTHltMrZPAJFLQ6qyCBjAnXSmZt.jpg'},
    'focus features': {'id': '386', 'name': 'Peacock', 'logo': 'https://image.tmdb.org/t/p/original/xTHltMrZPAJFLQ6qyCBjAnXSmZt.jpg'},

    # Crave
    'crave': {'id': '230', 'name': 'Crave', 'logo': 'https://image.tmdb.org/t/p/original/pGhEL21HqPycD4gWV8DQ1fKD9HG.jpg'},

    # Tubi
    'tubi': {'id': '73', 'name': 'Tubi', 'logo': 'https://image.tmdb.org/t/p/original/pFsvtJhAzafMiHPjOPCBXRVoSXv.jpg'},
}

# Fuzzy channel patterns (regex) for partial matches
CHANNEL_PATTERNS = [
    (re.compile(r'\bnetflix\b', re.IGNORECASE),
     {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'}),
    (re.compile(r'\bprime\s*video\b', re.IGNORECASE),
     {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'}),
    (re.compile(r'\bamazon\s*prime\b', re.IGNORECASE),
     {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'}),
    (re.compile(r'\bdisney\s*\+', re.IGNORECASE),
     {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'}),
    (re.compile(r'\bapple\s*tv', re.IGNORECASE),
     {'id': '350', 'name': 'Apple TV+', 'logo': 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg'}),
    (re.compile(r'\bhbo\b', re.IGNORECASE),
     {'id': '1899', 'name': 'Max', 'logo': 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg'}),
    (re.compile(r'\bparamount', re.IGNORECASE),
     {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'}),
    (re.compile(r'\bhulu\b', re.IGNORECASE),
     {'id': '15', 'name': 'Hulu', 'logo': 'https://image.tmdb.org/t/p/original/zxrVdFjIjLqkfnwyghnfywTn3Lh.jpg'}),
    (re.compile(r'\bpeacock\b', re.IGNORECASE),
     {'id': '386', 'name': 'Peacock', 'logo': 'https://image.tmdb.org/t/p/original/xTHltMrZPAJFLQ6qyCBjAnXSmZt.jpg'}),
    (re.compile(r'\bcrave\b', re.IGNORECASE),
     {'id': '230', 'name': 'Crave', 'logo': 'https://image.tmdb.org/t/p/original/pGhEL21HqPycD4gWV8DQ1fKD9HG.jpg'}),
    (re.compile(r'\btubi\b', re.IGNORECASE),
     {'id': '73', 'name': 'Tubi', 'logo': 'https://image.tmdb.org/t/p/original/pFsvtJhAzafMiHPjOPCBXRVoSXv.jpg'}),
]

# Description patterns - stronger signals
DESC_PATTERNS = [
    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+netflix', re.IGNORECASE),
     {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'}),
    (re.compile(r'(?:a|an)\s+netflix\s+(?:original|film|series|movie)', re.IGNORECASE),
     {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'}),
    (re.compile(r'netflix\.com', re.IGNORECASE),
     {'id': '8', 'name': 'Netflix', 'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+(?:amazon\s+)?prime\s+video', re.IGNORECASE),
     {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'}),
    (re.compile(r'primevideo\.com', re.IGNORECASE),
     {'id': '9', 'name': 'Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+disney\s*\+', re.IGNORECASE),
     {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'}),
    (re.compile(r'disneyplus\.com', re.IGNORECASE),
     {'id': '337', 'name': 'Disney+', 'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+apple\s*tv', re.IGNORECASE),
     {'id': '350', 'name': 'Apple TV+', 'logo': 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg'}),
    (re.compile(r'tv\.apple\.com', re.IGNORECASE),
     {'id': '350', 'name': 'Apple TV+', 'logo': 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+(?:hbo\s+)?max\b', re.IGNORECASE),
     {'id': '1899', 'name': 'Max', 'logo': 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+paramount\s*\+', re.IGNORECASE),
     {'id': '531', 'name': 'Paramount+', 'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+hulu', re.IGNORECASE),
     {'id': '15', 'name': 'Hulu', 'logo': 'https://image.tmdb.org/t/p/original/zxrVdFjIjLqkfnwyghnfywTn3Lh.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+peacock', re.IGNORECASE),
     {'id': '386', 'name': 'Peacock', 'logo': 'https://image.tmdb.org/t/p/original/xTHltMrZPAJFLQ6qyCBjAnXSmZt.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+crave', re.IGNORECASE),
     {'id': '230', 'name': 'Crave', 'logo': 'https://image.tmdb.org/t/p/original/pGhEL21HqPycD4gWV8DQ1fKD9HG.jpg'}),

    (re.compile(r'(?:now\s+)?(?:streaming|available|watch)\s+(?:only\s+)?on\s+tubi', re.IGNORECASE),
     {'id': '73', 'name': 'Tubi', 'logo': 'https://image.tmdb.org/t/p/original/pFsvtJhAzafMiHPjOPCBXRVoSXv.jpg'}),
]


def log(msg, level='INFO'):
    ts = datetime.now().strftime('%H:%M:%S')
    try:
        print(f"[{ts}] [{level}] {msg}", flush=True)
    except UnicodeEncodeError:
        safe = msg.encode('ascii', errors='replace').decode('ascii')
        print(f"[{ts}] [{level}] {safe}", flush=True)


# ──────────────────────────────────────────────────────────────
# Fetch movies from API
# ──────────────────────────────────────────────────────────────

def fetch_movies():
    url = f"{API_BASE}/get-movies.php"
    r = requests.get(url, headers=HEADERS, timeout=60)
    data = r.json()
    if not data.get('success'):
        return []
    # Deduplicate
    seen = set()
    unique = []
    for m in data['movies']:
        mid = m.get('id')
        if mid not in seen:
            seen.add(mid)
            unique.append(m)
    return unique


# ──────────────────────────────────────────────────────────────
# YouTube scraping
# ──────────────────────────────────────────────────────────────

def scrape_youtube_page(page, youtube_id):
    """Visit YouTube trailer, extract channel name and description."""
    url = f"https://www.youtube.com/watch?v={youtube_id}"

    try:
        page.goto(url, timeout=20000, wait_until='domcontentloaded')
        page.wait_for_timeout(3000)

        # Check if unavailable
        try:
            unavail = page.locator('#reason, yt-playability-error-supported-renderers')
            if unavail.first.is_visible(timeout=1000):
                return {'active': False, 'channel': '', 'description': '', 'title': ''}
        except Exception:
            pass

        # Channel name
        channel = ''
        try:
            chan_el = page.locator('ytd-channel-name a, #channel-name a').first
            if chan_el.is_visible(timeout=3000):
                channel = chan_el.inner_text().strip()
        except Exception:
            pass

        # Video title
        title = ''
        try:
            title_el = page.locator('h1.ytd-watch-metadata yt-formatted-string').first
            if title_el.is_visible(timeout=2000):
                title = title_el.inner_text().strip()
        except Exception:
            pass

        # Expand + get description
        description = ''
        try:
            expand_btn = page.locator('tp-yt-paper-button#expand, #description-inline-expander #expand')
            if expand_btn.first.is_visible(timeout=1500):
                expand_btn.first.click()
                page.wait_for_timeout(600)
        except Exception:
            pass

        try:
            desc_el = page.locator('ytd-text-inline-expander#description-inline-expander').first
            if desc_el.is_visible(timeout=1500):
                description = desc_el.inner_text().strip()
        except Exception:
            pass

        return {
            'active': True,
            'channel': channel,
            'description': description[:2000],
            'title': title,
        }

    except Exception as e:
        log(f"    Error scraping {youtube_id}: {e}", 'WARN')
        return {'active': True, 'channel': '', 'description': '', 'title': ''}


def detect_provider_from_channel(channel_name):
    """Match channel name to a streaming provider."""
    if not channel_name:
        return None

    normalized = channel_name.strip().lower()

    # Exact match first
    if normalized in CHANNEL_TO_PROVIDER:
        return CHANNEL_TO_PROVIDER[normalized]

    # Fuzzy pattern match
    for pattern, provider in CHANNEL_PATTERNS:
        if pattern.search(channel_name):
            return provider

    return None


def detect_providers_from_desc(description):
    """Detect providers from video description text."""
    if not description:
        return []

    found = {}
    for pattern, provider in DESC_PATTERNS:
        if provider['id'] not in found and pattern.search(description):
            found[provider['id']] = provider

    return list(found.values())


# ──────────────────────────────────────────────────────────────
# Batch update
# ──────────────────────────────────────────────────────────────

def send_batch_update(updates, dry_run=False):
    if not updates:
        return True
    if dry_run:
        log(f"  [DRY RUN] Would update {len(updates)} movies")
        return True

    url = f"{API_BASE}/batch-enrich.php?key={ENRICH_KEY}"
    headers = {**HEADERS, 'Content-Type': 'application/json'}

    try:
        r = requests.post(url, json={'updates': updates}, headers=headers, timeout=30)
        if r.status_code == 200:
            result = r.json()
            if result.get('success'):
                log(f"  Batch: {result.get('providers_added', 0)} added, "
                    f"{result.get('providers_updated', 0)} updated")
                return True
            log(f"  Batch error: {result.get('error')}", 'ERROR')
        else:
            log(f"  HTTP {r.status_code}", 'ERROR')
        return False
    except Exception as e:
        log(f"  Send error: {e}", 'ERROR')
        return False


# ──────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='YouTube channel-based provider tagger')
    parser.add_argument('--limit', type=int, default=0, help='Max movies to process (0=all)')
    parser.add_argument('--offset', type=int, default=0, help='Start offset')
    parser.add_argument('--all', action='store_true', help='Check ALL movies (not just untagged)')
    parser.add_argument('--dry-run', action='store_true', help='Preview without updating')
    args = parser.parse_args()

    log("=" * 70)
    log("  YouTube Channel-Based Provider Tagger")
    log(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log("=" * 70)
    log("")

    # Fetch all movies
    log("Fetching movies from API...")
    all_movies = fetch_movies()
    log(f"Total unique movies: {len(all_movies)}")

    # Filter to movies with trailers
    if args.all:
        candidates = [m for m in all_movies if m.get('trailer_id')]
        log(f"Mode: ALL movies with trailers: {len(candidates)}")
    else:
        candidates = [m for m in all_movies if m.get('trailer_id') and not m.get('providers')]
        log(f"Mode: UNTAGGED movies with trailers: {len(candidates)}")

    # Apply offset/limit
    if args.offset > 0:
        candidates = candidates[args.offset:]
    if args.limit > 0:
        candidates = candidates[:args.limit]

    log(f"Processing {len(candidates)} movies (offset={args.offset}, limit={args.limit})")
    log("")

    # Stats
    total_processed = 0
    total_tagged = 0
    total_dead = 0
    provider_found_counts = {}
    channel_stats = {}
    start_time = time.time()

    # Launch browser
    log("Launching Playwright browser...")
    pw = sync_playwright().start()
    browser = pw.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        viewport={'width': 1280, 'height': 800},
    )
    page = ctx.new_page()

    # Dismiss YouTube consent
    try:
        page.goto('https://www.youtube.com', timeout=15000)
        page.wait_for_timeout(2000)
        consent = page.locator('button:has-text("Accept all"), button:has-text("Accept")')
        if consent.first.is_visible(timeout=3000):
            consent.first.click()
            page.wait_for_timeout(1000)
    except Exception:
        pass

    batch_updates = []

    try:
        for idx, movie in enumerate(candidates):
            movie_id = movie['id']
            title = movie.get('title', '?')
            trailer_id = movie.get('trailer_id', '')
            existing = movie.get('providers', [])

            total_processed += 1
            progress = f"[{idx+1}/{len(candidates)}]"

            log(f"{progress} {title} (ID:{movie_id})")

            if not trailer_id:
                log(f"    No trailer, skip")
                continue

            # Scrape YouTube
            yt_data = scrape_youtube_page(page, trailer_id)

            if not yt_data['active']:
                log(f"    DEAD trailer: {trailer_id}")
                total_dead += 1
                continue

            channel = yt_data['channel']
            log(f"    Channel: {channel or '(unknown)'}")

            # Track channel stats
            ch_key = channel.lower().strip() if channel else '(unknown)'
            channel_stats[ch_key] = channel_stats.get(ch_key, 0) + 1

            # Detect provider from channel
            providers_found = {}

            channel_provider = detect_provider_from_channel(channel)
            if channel_provider:
                providers_found[channel_provider['id']] = channel_provider
                log(f"    CHANNEL MATCH: {channel} → {channel_provider['name']}")

            # Detect from description
            desc_providers = detect_providers_from_desc(yt_data['description'])
            for p in desc_providers:
                if p['id'] not in providers_found:
                    providers_found[p['id']] = p
                    log(f"    DESC MATCH: → {p['name']}")

            if providers_found:
                # Check if these are NEW providers
                existing_ids = set(p.get('id', '') for p in existing)
                new_providers = {pid: p for pid, p in providers_found.items() if pid not in existing_ids}

                if new_providers:
                    total_tagged += 1
                    names = ', '.join(p['name'] for p in new_providers.values())
                    log(f"    ✅ NEW TAGS: {names}")

                    for p in new_providers.values():
                        pname = p['name']
                        provider_found_counts[pname] = provider_found_counts.get(pname, 0) + 1

                    batch_updates.append({
                        'movie_id': int(movie_id),
                        'providers': list(providers_found.values()),
                    })
                else:
                    log(f"    Already tagged correctly")
            else:
                log(f"    No provider signal")

            # Send batch when full
            if len(batch_updates) >= BATCH_SIZE:
                log(f"\n  Sending batch of {len(batch_updates)} updates...")
                send_batch_update(batch_updates, dry_run=args.dry_run)
                batch_updates = []

            time.sleep(1.5)

    except KeyboardInterrupt:
        log("\nInterrupted!", 'WARN')

    finally:
        # Send remaining
        if batch_updates:
            log(f"Sending final batch of {len(batch_updates)}...")
            send_batch_update(batch_updates, dry_run=args.dry_run)

        browser.close()
        pw.stop()

    # Summary
    elapsed = time.time() - start_time
    mins = int(elapsed // 60)
    secs = int(elapsed % 60)

    log("")
    log("=" * 70)
    log(f"  COMPLETE ({mins}m {secs}s)")
    log("=" * 70)
    log(f"  Processed:     {total_processed}")
    log(f"  Newly tagged:  {total_tagged}")
    log(f"  Dead trailers: {total_dead}")
    log(f"")

    if provider_found_counts:
        log("  New provider tags found:")
        for name, count in sorted(provider_found_counts.items(), key=lambda x: -x[1]):
            log(f"    {name}: {count}")
    log("")

    # Top YouTube channels (for debugging/insight)
    top_channels = sorted(channel_stats.items(), key=lambda x: -x[1])[:30]
    log("  Top 30 YouTube channels seen:")
    for ch, count in top_channels:
        marker = " ← PROVIDER" if detect_provider_from_channel(ch) else ""
        log(f"    {ch}: {count}{marker}")


if __name__ == '__main__':
    main()
