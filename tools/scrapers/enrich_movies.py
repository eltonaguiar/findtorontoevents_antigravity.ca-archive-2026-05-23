#!/usr/bin/env python3
"""
Comprehensive Movie/TV Show Enrichment Pipeline

Enriches the MOVIESHOWS3 database with:
1. Real IMDB ratings (scraped from IMDB via Playwright)
2. Streaming provider data (from TMDB watch/providers API, Canada region)
3. YouTube trailer scraping (Playwright - extracts provider mentions from descriptions)
4. YouTube trailer link verification (checks if trailers are still active)

Usage:
    python tools/scrapers/enrich_movies.py                    # Full enrichment
    python tools/scrapers/enrich_movies.py --providers-only   # Only TMDB providers
    python tools/scrapers/enrich_movies.py --imdb-only        # Only IMDB ratings
    python tools/scrapers/enrich_movies.py --youtube-only     # Only YouTube scraping
    python tools/scrapers/enrich_movies.py --limit 50         # Process first 50
    python tools/scrapers/enrich_movies.py --offset 100       # Start from 100th movie
    python tools/scrapers/enrich_movies.py --dry-run          # Preview without updating
"""

import os
import sys
import json
import time
import argparse
import re
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

# Force UTF-8 output on Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

# ──────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────

TMDB_API_KEY = 'b84ff7bfe35ffad8779b77bcbbda317f'
TMDB_BASE = 'https://api.themoviedb.org/3'
TMDB_REGION = 'CA'

API_BASE = 'https://findtorontoevents.ca/MOVIESHOWS3/api'
ENRICH_KEY = 'ms2_enrich_2026'
BATCH_SIZE = 20  # movies per batch update

PROVIDER_MAP = {
    '8':    {'name': 'Netflix',      'logo': 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg'},
    '9':    {'name': 'Prime Video',  'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'},
    '119':  {'name': 'Amazon Prime Video', 'logo': 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg'},
    '337':  {'name': 'Disney+',      'logo': 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg'},
    '15':   {'name': 'Hulu',         'logo': 'https://image.tmdb.org/t/p/original/zxrVdFjIjLqkfnwyghnfywTn3Lh.jpg'},
    '350':  {'name': 'Apple TV+',    'logo': 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg'},
    '1899': {'name': 'Max',          'logo': 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg'},
    '531':  {'name': 'Paramount+',   'logo': 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg'},
    '386':  {'name': 'Peacock',      'logo': 'https://image.tmdb.org/t/p/original/xTHltMrZPAJFLQ6qyCBjAnXSmZt.jpg'},
    '230':  {'name': 'Crave',        'logo': 'https://image.tmdb.org/t/p/original/pGhEL21HqPycD4gWV8DQ1fKD9HG.jpg'},
    '73':   {'name': 'Tubi',         'logo': 'https://image.tmdb.org/t/p/original/pFsvtJhAzafMiHPjOPCBXRVoSXv.jpg'},
}

# YouTube channel patterns that strongly indicate a specific provider
YOUTUBE_CHANNEL_PATTERNS = {
    'Netflix':          [r'netflix'],
    'Prime Video':      [r'prime\s*video', r'amazon\s*prime'],
    'Disney+':          [r'disney\s*\+', r'disneyplus'],
    'Apple TV+':        [r'apple\s*tv'],
    'Max':              [r'\bmax\b', r'hbo\s*max'],
    'Paramount+':       [r'paramount\s*\+', r'paramount\s*plus'],
    'Hulu':             [r'\bhulu\b'],
    'Crave':            [r'\bcrave\b'],
    'Peacock':          [r'\bpeacock\b'],
    'Tubi':             [r'\btubi\b'],
}

# YouTube description patterns for provider detection
YOUTUBE_DESC_PATTERNS = {
    'Netflix': {
        'id': '8',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*netflix',
            r'netflix\s+(?:original|exclusive|series|film)',
            r'only\s+on\s+netflix',
            r'netflix\.com',
            r'a\s+netflix\s+(?:original|film|series)',
        ]
    },
    'Prime Video': {
        'id': '9',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*(?:amazon\s*)?prime\s*video',
            r'prime\s*video\s+(?:original|exclusive)',
            r'only\s+on\s+prime',
            r'primevideo\.com',
            r'amazon\.com/gp/video',
        ]
    },
    'Disney+': {
        'id': '337',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*disney\s*[\+]',
            r'disney\s*[\+]\s+(?:original|exclusive)',
            r'only\s+on\s+disney',
            r'disneyplus\.com',
        ]
    },
    'Hulu': {
        'id': '15',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*hulu',
            r'hulu\s+(?:original|exclusive)',
            r'only\s+on\s+hulu',
            r'hulu\.com',
        ]
    },
    'Apple TV+': {
        'id': '350',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*apple\s*tv\s*[\+]',
            r'apple\s*tv\s*[\+]\s+(?:original|exclusive)',
            r'tv\.apple\.com',
            r'an\s+apple\s+(?:original|tv)',
        ]
    },
    'Max': {
        'id': '1899',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*(?:hbo\s*)?max\b',
            r'(?:hbo\s*)?max\s+(?:original|exclusive)',
            r'only\s+on\s+max\b',
            r'max\.com',
            r'an?\s+hbo\s+(?:original|max)',
        ]
    },
    'Paramount+': {
        'id': '531',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*paramount\s*[\+]',
            r'paramount\s*[\+]\s+(?:original|exclusive)',
            r'paramountplus\.com',
        ]
    },
    'Crave': {
        'id': '230',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*crave',
            r'crave\s+(?:original|exclusive)',
            r'crave\.ca',
        ]
    },
    'Peacock': {
        'id': '386',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*peacock',
            r'peacock\s+(?:original|exclusive)',
            r'peacocktv\.com',
        ]
    },
    'Tubi': {
        'id': '73',
        'patterns': [
            r'(?:available|streaming|watch|now|stream).*?(?:on|@)\s*tubi',
            r'tubi\s+(?:original|exclusive)',
            r'tubitv\.com',
        ]
    },
}

# Reverse lookup: provider name -> id
PROVIDER_NAME_TO_ID = {}
for name, data in YOUTUBE_DESC_PATTERNS.items():
    PROVIDER_NAME_TO_ID[name] = data['id']


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────

class Stats:
    def __init__(self):
        self.total = 0
        self.imdb_updated = 0
        self.imdb_missing_id = 0
        self.imdb_scraped = 0
        self.imdb_failed = 0
        self.providers_tmdb = 0
        self.providers_youtube = 0
        self.youtube_dead = 0
        self.youtube_active = 0
        self.errors = []
        self.start_time = time.time()

    def summary(self):
        elapsed = time.time() - self.start_time
        mins = int(elapsed // 60)
        secs = int(elapsed % 60)
        return (
            f"\n{'='*70}\n"
            f"  ENRICHMENT COMPLETE  ({mins}m {secs}s)\n"
            f"{'='*70}\n"
            f"  Total movies processed:      {self.total}\n"
            f"  IMDB ratings updated:        {self.imdb_updated}\n"
            f"  IMDB ratings scraped:        {self.imdb_scraped}\n"
            f"  IMDB missing ID (skipped):   {self.imdb_missing_id}\n"
            f"  IMDB scrape failures:        {self.imdb_failed}\n"
            f"  Providers from TMDB:         {self.providers_tmdb}\n"
            f"  Providers from YouTube:      {self.providers_youtube}\n"
            f"  YouTube trailers active:     {self.youtube_active}\n"
            f"  YouTube trailers dead:       {self.youtube_dead}\n"
            f"  Errors:                      {len(self.errors)}\n"
            f"{'='*70}\n"
        )


def log(msg, level='INFO'):
    ts = datetime.now().strftime('%H:%M:%S')
    try:
        print(f"[{ts}] [{level}] {msg}", flush=True)
    except UnicodeEncodeError:
        safe_msg = msg.encode('ascii', errors='replace').decode('ascii')
        print(f"[{ts}] [{level}] {safe_msg}", flush=True)


# ──────────────────────────────────────────────────────────────
# Phase 1: Fetch all movies from the live API
# ──────────────────────────────────────────────────────────────

def fetch_all_movies():
    """Fetch all movies/shows from the live get-movies.php API"""
    log("Fetching movie list from live API...")
    url = f"{API_BASE}/get-movies.php"

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'en-US,en;q=0.9',
        'Referer': 'https://findtorontoevents.ca/',
    }

    try:
        resp = requests.get(url, headers=headers, timeout=60)
        resp.raise_for_status()
        data = resp.json()

        if not data.get('success'):
            log(f"API returned error: {data.get('error')}", 'ERROR')
            return []

        movies = data.get('movies', [])
        log(f"Fetched {len(movies)} movies/shows from API")
        return movies

    except Exception as e:
        log(f"Failed to fetch movies: {e}", 'ERROR')
        return []


# ──────────────────────────────────────────────────────────────
# Phase 2: TMDB Provider Enrichment
# ──────────────────────────────────────────────────────────────

def get_tmdb_providers(tmdb_id, media_type='movie'):
    """Fetch streaming providers from TMDB watch/providers API (Canada region)"""
    if not tmdb_id:
        return []

    url = f"{TMDB_BASE}/{media_type}/{tmdb_id}/watch/providers?api_key={TMDB_API_KEY}"

    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return []

        data = resp.json()
        ca_data = data.get('results', {}).get(TMDB_REGION, {})

        providers = {}
        for source in ['flatrate', 'rent', 'buy']:
            for p in ca_data.get(source, []):
                pid = str(p.get('provider_id', ''))
                if pid in PROVIDER_MAP:
                    providers[pid] = {
                        'id': pid,
                        'name': PROVIDER_MAP[pid]['name'],
                        'logo': f"https://image.tmdb.org/t/p/original{p.get('logo_path', '')}",
                    }

        return list(providers.values())

    except Exception as e:
        log(f"  TMDB provider error for {tmdb_id}: {e}", 'WARN')
        return []


def get_tmdb_details(tmdb_id, media_type='movie'):
    """Fetch full TMDB details including external IDs"""
    if not tmdb_id:
        return None

    url = f"{TMDB_BASE}/{media_type}/{tmdb_id}?api_key={TMDB_API_KEY}&append_to_response=external_ids"

    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return None
        return resp.json()
    except Exception:
        return None


# ──────────────────────────────────────────────────────────────
# Phase 3: IMDB Rating Scraping (Playwright)
# ──────────────────────────────────────────────────────────────

def scrape_imdb_rating(page, imdb_id):
    """Visit IMDB page and extract the actual IMDB rating + vote count"""
    if not imdb_id or not imdb_id.startswith('tt'):
        return None, None

    url = f"https://www.imdb.com/title/{imdb_id}/"

    try:
        page.goto(url, timeout=20000, wait_until='domcontentloaded')
        page.wait_for_timeout(2000)

        rating = None
        vote_count = None

        # Try multiple selectors for the IMDB rating
        selectors = [
            '[data-testid="hero-rating-bar__aggregate-rating__score"] span:first-child',
            'span.sc-eb51e184-1',
            'div[data-testid="hero-rating-bar__aggregate-rating"] span.sc-bde20123-1',
            'span[itemprop="ratingValue"]',
        ]

        for sel in selectors:
            try:
                el = page.locator(sel).first
                if el.is_visible(timeout=2000):
                    text = el.inner_text().strip()
                    val = float(text)
                    if 0 < val <= 10:
                        rating = round(val, 1)
                        break
            except Exception:
                continue

        # Try to get vote count
        vote_selectors = [
            '[data-testid="hero-rating-bar__aggregate-rating__score"] ~ div',
            'div.sc-bde20123-3',
            'span[itemprop="ratingCount"]',
        ]

        for sel in vote_selectors:
            try:
                el = page.locator(sel).first
                if el.is_visible(timeout=1000):
                    text = el.inner_text().strip().upper()
                    text = text.replace(',', '').replace(' ', '')
                    if 'M' in text:
                        vote_count = int(float(text.replace('M', '')) * 1000000)
                    elif 'K' in text:
                        vote_count = int(float(text.replace('K', '')) * 1000)
                    else:
                        nums = re.findall(r'\d+', text)
                        if nums:
                            vote_count = int(nums[0])
                    if vote_count:
                        break
            except Exception:
                continue

        # Fallback: try parsing from the JSON-LD structured data
        try:
            ld_json = page.locator('script[type="application/ld+json"]').first.inner_text()
            ld_data = json.loads(ld_json)
            agg = ld_data.get('aggregateRating', {})
            if agg:
                if rating is None:
                    r_val = agg.get('ratingValue')
                    if r_val:
                        rating = round(float(r_val), 1)
                if vote_count is None:
                    vc = agg.get('ratingCount')
                    if vc:
                        vote_count = int(vc)
        except Exception:
            pass

        return rating, vote_count

    except Exception as e:
        log(f"    IMDB scrape error for {imdb_id}: {e}", 'WARN')
        return None, None


# ──────────────────────────────────────────────────────────────
# Phase 4: YouTube Trailer Scraping (Playwright)
# ──────────────────────────────────────────────────────────────

def scrape_youtube_trailer(page, youtube_id):
    """Visit YouTube trailer page, extract provider info from description/channel"""
    if not youtube_id:
        return {'active': False, 'providers': [], 'channel': '', 'description': ''}

    url = f"https://www.youtube.com/watch?v={youtube_id}"

    try:
        page.goto(url, timeout=20000, wait_until='domcontentloaded')
        page.wait_for_timeout(3000)

        # Check if video is available
        is_unavailable = False
        try:
            unavail = page.locator('#reason, yt-playability-error-supported-renderers, [id="player-unavailable"]')
            if unavail.first.is_visible(timeout=1000):
                is_unavailable = True
        except Exception:
            pass

        if is_unavailable:
            return {'active': False, 'providers': [], 'channel': '', 'description': ''}

        # Get channel name
        channel = ''
        try:
            chan_el = page.locator('ytd-channel-name a, #channel-name a').first
            if chan_el.is_visible(timeout=3000):
                channel = chan_el.inner_text().strip()
        except Exception:
            pass

        # Get video title
        title = ''
        try:
            title_el = page.locator('h1.ytd-watch-metadata yt-formatted-string, h1 yt-formatted-string.ytd-watch-metadata').first
            if title_el.is_visible(timeout=3000):
                title = title_el.inner_text().strip()
        except Exception:
            pass

        # Expand description
        description = ''
        try:
            expand_btn = page.locator('tp-yt-paper-button#expand, #description-inline-expander #expand')
            if expand_btn.first.is_visible(timeout=2000):
                expand_btn.first.click()
                page.wait_for_timeout(800)
        except Exception:
            pass

        try:
            desc_el = page.locator(
                'ytd-text-inline-expander#description-inline-expander, '
                '#description-inline-expander .ytd-text-inline-expander, '
                '#description ytd-text-inline-expander'
            ).first
            if desc_el.is_visible(timeout=2000):
                description = desc_el.inner_text().strip()
        except Exception:
            pass

        # Detect providers from channel name, title, and description
        combined = f"{channel}\n{title}\n{description}"
        providers = detect_providers_from_text(combined, channel)

        return {
            'active': True,
            'providers': providers,
            'channel': channel,
            'description': description[:500],
            'title': title,
        }

    except Exception as e:
        log(f"    YouTube error for {youtube_id}: {e}", 'WARN')
        return {'active': True, 'providers': [], 'channel': '', 'description': ''}


def detect_providers_from_text(text, channel_name=''):
    """Detect streaming providers from YouTube text (description + channel + title)"""
    if not text:
        return []

    found = {}
    text_lower = text.lower()

    # Check channel name patterns (high confidence)
    if channel_name:
        channel_lower = channel_name.lower()
        for provider_name, patterns in YOUTUBE_CHANNEL_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, channel_lower, re.IGNORECASE):
                    pid = PROVIDER_NAME_TO_ID.get(provider_name)
                    if pid and pid in PROVIDER_MAP:
                        found[pid] = {
                            'id': pid,
                            'name': PROVIDER_MAP[pid]['name'],
                            'logo': PROVIDER_MAP[pid]['logo'],
                        }
                    break

    # Check description/title patterns
    for provider_name, data in YOUTUBE_DESC_PATTERNS.items():
        if data['id'] in found:
            continue
        for pat in data['patterns']:
            if re.search(pat, text_lower, re.IGNORECASE):
                pid = data['id']
                found[pid] = {
                    'id': pid,
                    'name': PROVIDER_MAP.get(pid, {}).get('name', provider_name),
                    'logo': PROVIDER_MAP.get(pid, {}).get('logo', ''),
                }
                break

    return list(found.values())


# ──────────────────────────────────────────────────────────────
# Phase 5: Send updates to PHP endpoint
# ──────────────────────────────────────────────────────────────

def send_batch_update(updates, dry_run=False):
    """Send a batch of enrichment updates to the PHP endpoint"""
    if not updates:
        return True

    if dry_run:
        log(f"  [DRY RUN] Would update {len(updates)} movies")
        return True

    url = f"{API_BASE}/batch-enrich.php?key={ENRICH_KEY}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json, text/plain, */*',
        'Content-Type': 'application/json',
        'Referer': 'https://findtorontoevents.ca/',
    }

    try:
        resp = requests.post(url, json={'updates': updates}, headers=headers, timeout=30)
        if resp.status_code == 200:
            result = resp.json()
            if result.get('success'):
                log(f"  Batch sent: {result.get('movies_updated', 0)} movies, "
                    f"{result.get('providers_added', 0)} providers added, "
                    f"{result.get('providers_updated', 0)} providers updated")
                return True
            else:
                log(f"  Batch error: {result.get('error', 'unknown')}", 'ERROR')
                return False
        else:
            log(f"  HTTP {resp.status_code}: {resp.text[:200]}", 'ERROR')
            return False
    except Exception as e:
        log(f"  Batch send error: {e}", 'ERROR')
        return False


# ──────────────────────────────────────────────────────────────
# Main Enrichment Pipeline
# ──────────────────────────────────────────────────────────────

def run_enrichment(args):
    stats = Stats()

    # Fetch all movies
    all_movies = fetch_all_movies()
    if not all_movies:
        log("No movies found. Exiting.", 'ERROR')
        return

    # Deduplicate by movie ID (API may return dupes from UNION query)
    seen_ids = set()
    movies = []
    for m in all_movies:
        mid = m.get('id')
        if mid and mid not in seen_ids:
            seen_ids.add(mid)
            movies.append(m)

    log(f"Total unique movies/shows: {len(movies)}")

    # Apply limit/offset
    if args.offset > 0:
        movies = movies[args.offset:]
    if args.limit > 0:
        movies = movies[:args.limit]

    log(f"Processing {len(movies)} movies (offset={args.offset}, limit={args.limit})")

    do_imdb = not args.providers_only and not args.youtube_only
    do_providers = not args.imdb_only and not args.youtube_only
    do_youtube = not args.imdb_only and not args.providers_only

    log(f"Phases: IMDB={'ON' if do_imdb else 'OFF'} | "
        f"TMDB_Providers={'ON' if do_providers else 'OFF'} | "
        f"YouTube={'ON' if do_youtube else 'OFF'}")
    log("")

    # Start Playwright browser for IMDB + YouTube scraping
    need_browser = do_imdb or do_youtube
    browser = None
    imdb_page = None
    youtube_page = None
    pw = None

    if need_browser:
        log("Launching Playwright browser...")
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=True)

        if do_imdb:
            imdb_ctx = browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                viewport={'width': 1280, 'height': 800},
            )
            imdb_page = imdb_ctx.new_page()

        if do_youtube:
            yt_ctx = browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                viewport={'width': 1280, 'height': 800},
            )
            youtube_page = yt_ctx.new_page()
            # Dismiss YouTube consent if needed
            try:
                youtube_page.goto('https://www.youtube.com', timeout=15000)
                youtube_page.wait_for_timeout(2000)
                consent = youtube_page.locator('button:has-text("Accept all"), button:has-text("Accept"), [aria-label="Accept all"]')
                if consent.first.is_visible(timeout=3000):
                    consent.first.click()
                    youtube_page.wait_for_timeout(1000)
            except Exception:
                pass

    batch_updates = []
    batch_count = 0

    try:
        for idx, movie in enumerate(movies):
            movie_id = movie.get('id')
            title = movie.get('title', 'Unknown')
            media_type = 'tv' if movie.get('type') == 'tv' else 'movie'
            tmdb_id = movie.get('tmdb_id')
            trailer_id = movie.get('trailer_id', '')
            existing_providers = movie.get('providers', [])

            stats.total += 1
            progress = f"[{idx+1}/{len(movies)}]"
            log(f"{progress} {title} (ID:{movie_id}, type:{media_type}, tmdb:{tmdb_id})")

            update = {'movie_id': int(movie_id)}
            providers_found = {}

            # ── TMDB Provider Enrichment ──
            if do_providers and tmdb_id:
                tmdb_providers = get_tmdb_providers(tmdb_id, media_type)
                if tmdb_providers:
                    for p in tmdb_providers:
                        providers_found[p['id']] = p
                    stats.providers_tmdb += len(tmdb_providers)
                    names = ', '.join(p['name'] for p in tmdb_providers)
                    log(f"    TMDB providers ({TMDB_REGION}): {names}")
                else:
                    log(f"    TMDB providers: none found for {TMDB_REGION}")
                time.sleep(0.3)

            # ── TMDB IMDB ID lookup (if missing) ──
            imdb_id_for_movie = movie.get('imdb_id') or None

            if do_imdb and not imdb_id_for_movie and tmdb_id:
                details = get_tmdb_details(tmdb_id, media_type)
                if details:
                    ext_ids = details.get('external_ids', {})
                    imdb_id_for_movie = ext_ids.get('imdb_id') or details.get('imdb_id')
                    if imdb_id_for_movie:
                        update['imdb_id'] = imdb_id_for_movie
                        log(f"    Found IMDB ID via TMDB: {imdb_id_for_movie}")
                time.sleep(0.3)

            # ── IMDB Rating Scraping ──
            if do_imdb:
                if imdb_id_for_movie and imdb_id_for_movie.startswith('tt'):
                    rating, votes = scrape_imdb_rating(imdb_page, imdb_id_for_movie)
                    if rating is not None:
                        update['imdb_rating'] = rating
                        if votes:
                            update['vote_count'] = votes
                        log(f"    IMDB rating: {rating}/10 ({votes or '?'} votes)")
                        stats.imdb_scraped += 1
                        stats.imdb_updated += 1
                    else:
                        log(f"    IMDB rating: could not extract from {imdb_id_for_movie}")
                        stats.imdb_failed += 1
                    time.sleep(1)
                else:
                    stats.imdb_missing_id += 1
                    log(f"    IMDB: no valid IMDB ID available")

            # ── YouTube Trailer Scraping ──
            if do_youtube and trailer_id:
                yt_data = scrape_youtube_trailer(youtube_page, trailer_id)
                if yt_data['active']:
                    stats.youtube_active += 1
                    if yt_data['providers']:
                        for p in yt_data['providers']:
                            if p['id'] not in providers_found:
                                providers_found[p['id']] = p
                                stats.providers_youtube += 1
                        names = ', '.join(p['name'] for p in yt_data['providers'])
                        log(f"    YouTube providers: {names} (channel: {yt_data.get('channel', '?')})")
                    else:
                        log(f"    YouTube: no providers detected (channel: {yt_data.get('channel', '?')})")
                else:
                    stats.youtube_dead += 1
                    log(f"    YouTube: trailer DEAD/unavailable")
                time.sleep(1)

            # Merge all discovered providers into the update
            if providers_found:
                update['providers'] = list(providers_found.values())
                total_p = len(providers_found)
                existing_ids = set(p.get('id', '') for p in existing_providers)
                new_count = sum(1 for pid in providers_found if pid not in existing_ids)
                log(f"    Total providers: {total_p} ({new_count} new)")

            batch_updates.append(update)
            batch_count += 1

            # Send batch when full
            if batch_count >= BATCH_SIZE:
                log(f"\n  Sending batch of {batch_count} updates...")
                send_batch_update(batch_updates, dry_run=args.dry_run)
                batch_updates = []
                batch_count = 0

            log("")

    except KeyboardInterrupt:
        log("\nInterrupted by user. Sending remaining updates...", 'WARN')

    finally:
        # Send remaining updates
        if batch_updates:
            log(f"Sending final batch of {len(batch_updates)} updates...")
            send_batch_update(batch_updates, dry_run=args.dry_run)

        # Cleanup browser
        if browser:
            browser.close()
        if pw:
            pw.stop()

    print(stats.summary())


# ──────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Enrich MOVIESHOWS3 database with IMDB ratings and streaming providers')
    parser.add_argument('--limit', type=int, default=0, help='Max movies to process (0=all)')
    parser.add_argument('--offset', type=int, default=0, help='Start from Nth movie')
    parser.add_argument('--providers-only', action='store_true', help='Only update streaming providers (TMDB)')
    parser.add_argument('--imdb-only', action='store_true', help='Only update IMDB ratings')
    parser.add_argument('--youtube-only', action='store_true', help='Only scrape YouTube trailers')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without updating')
    parser.add_argument('--batch-size', type=int, default=20, help='Batch size for updates')

    args = parser.parse_args()

    global BATCH_SIZE
    BATCH_SIZE = args.batch_size

    log("=" * 70)
    log("  MOVIESHOWS3 Enrichment Pipeline")
    log(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log("=" * 70)
    log("")

    run_enrichment(args)


if __name__ == '__main__':
    main()
