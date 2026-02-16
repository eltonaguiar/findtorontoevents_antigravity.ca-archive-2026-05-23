"""
Audit TV Series Provider Data
Uses the get-movies.php API to find TV shows missing provider data,
then checks YouTube oEmbed for channel info to detect providers.
"""

import csv
import json
import re
import sys
import time
import urllib.request
import urllib.error

API_URL = "https://findtorontoevents.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/api/get-movies.php"

# YouTube channel names that strongly indicate a provider
PROVIDER_CHANNELS = {
    'Netflix': ['netflix', 'netflix film', 'netflix series', 'netflix anime', 'still watching netflix', 'netflix k-content', 'netflixkr', 'netflix asia', 'netflix india', 'netflix uk & ireland', 'netflix philippines', 'netflix japan'],
    'Prime Video': ['amazon prime video', 'prime video', 'prime video ca', 'prime video uk', 'prime video india', 'amazon prime video uk', 'amazon prime video jp'],
    'Disney+': ['disney plus', 'disney+', 'disneyplus', 'disney'],
    'Apple TV+': ['apple tv', 'apple tv+', 'apple tv uk', 'appletv'],
    'Max': ['max', 'hbo', 'hbo max'],
    'Paramount+': ['paramount plus', 'paramount+', 'paramount pictures', 'paramount movies'],
    'Hulu': ['hulu'],
    'Crave': ['crave'],
    'Peacock': ['peacock'],
    'AMC+': ['amc', 'amc+', 'amc networks'],
    'Crunchyroll': ['crunchyroll', 'crunchyroll collection', 'crunchyroll dubs', 'crunchyroll de'],
    'FX': ['fx networks', 'fxnetworks'],
    'Showtime': ['showtime', 'sho'],
    'CBS': ['cbs'],
    'NBC': ['nbc'],
    'ABC': ['abc'],
    'FOX': ['fox', 'fox entertainment'],
    'The CW': ['the cw', 'cw'],
    'HBO': ['hbo'],
    'Starz': ['starz'],
    'BET+': ['bet+', 'bet networks'],
    'Tubi': ['tubi'],
}

# Map channel-based detections to actual streaming provider
CHANNEL_TO_PROVIDER = {
    'Netflix': 'Netflix',
    'Prime Video': 'Prime Video',
    'Disney+': 'Disney+',
    'Apple TV+': 'Apple TV+',
    'Max': 'Max',
    'Paramount+': 'Paramount+',
    'Hulu': 'Hulu',
    'Crave': 'Crave',
    'Peacock': 'Peacock',
    'AMC+': 'AMC+',
    'Crunchyroll': 'Crunchyroll',
    'FX': 'Hulu',  # FX shows are on Hulu
    'Showtime': 'Paramount+',  # Showtime merged into Paramount+
    'CBS': 'Paramount+',
    'NBC': 'Peacock',
    'ABC': 'Hulu',
    'FOX': 'Hulu',
    'The CW': 'Max',
    'HBO': 'Max',
    'Starz': 'Starz',
    'BET+': 'BET+',
    'Tubi': 'Tubi',
}


def fetch_all_movies():
    """Fetch all movies from the API."""
    print(f"Fetching data from API: {API_URL}")
    req = urllib.request.Request(API_URL, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    with urllib.request.urlopen(req, timeout=60) as response:
        data = json.loads(response.read().decode('utf-8'))

    if not data.get('success'):
        print("API returned error!")
        sys.exit(1)

    movies = data.get('movies', [])
    print(f"Fetched {len(movies)} total entries")
    return movies


def analyze_overview(movies):
    """Print overview statistics."""
    tv = [m for m in movies if m.get('type') == 'tv']
    mov = [m for m in movies if m.get('type') == 'movie']
    tv_with = [m for m in tv if m.get('providers') and len(m['providers']) > 0]
    mov_with = [m for m in mov if m.get('providers') and len(m['providers']) > 0]

    print("\n" + "=" * 70)
    print("DATABASE OVERVIEW STATISTICS")
    print("=" * 70)
    print(f"  Total entries: {len(movies)}")
    print(f"  Movies: {len(mov)} (with providers: {len(mov_with)}, without: {len(mov) - len(mov_with)})")
    print(f"  TV Shows: {len(tv)} (with providers: {len(tv_with)}, without: {len(tv) - len(tv_with)})")

    # Provider breakdown
    all_providers = {}
    for m in movies:
        for p in m.get('providers', []):
            name = p.get('name', 'Unknown')
            all_providers[name] = all_providers.get(name, 0) + 1

    if all_providers:
        print("\n  Provider Distribution:")
        for name, cnt in sorted(all_providers.items(), key=lambda x: -x[1]):
            print(f"    {name}: {cnt}")
    else:
        print("\n  ** NO PROVIDERS FOUND IN DATABASE FOR ANY ENTRY **")

    return tv, mov


def get_youtube_channel(youtube_id):
    """Get YouTube channel name via oEmbed API."""
    yt_url = f"https://www.youtube.com/watch?v={youtube_id}"
    oembed_url = f"https://www.youtube.com/oembed?url={yt_url}&format=json"

    try:
        req = urllib.request.Request(oembed_url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode('utf-8'))
            return {
                'channel': data.get('author_name', ''),
                'title': data.get('title', ''),
                'error': None
            }
    except urllib.error.HTTPError as e:
        return {'channel': '', 'title': '', 'error': f'HTTP {e.code}'}
    except Exception as e:
        return {'channel': '', 'title': '', 'error': str(e)[:60]}


def detect_provider_from_channel(channel_name):
    """Detect streaming provider from YouTube channel name."""
    if not channel_name:
        return None

    channel_lower = channel_name.lower().strip()

    for provider_key, channels in PROVIDER_CHANNELS.items():
        for ch in channels:
            if ch.lower() == channel_lower or ch.lower() in channel_lower:
                return CHANNEL_TO_PROVIDER.get(provider_key, provider_key)

    return None


def analyze_youtube_channels(tv_shows, sample_size=30):
    """Analyze YouTube channels for a sample of TV shows."""
    print(f"\n{'=' * 70}")
    print(f"YOUTUBE CHANNEL ANALYSIS (sampling {min(sample_size, len(tv_shows))} TV shows)")
    print(f"{'=' * 70}\n")

    # Prioritize recent shows with higher ratings
    sorted_shows = sorted(tv_shows,
        key=lambda m: (
            m.get('release_year') or 0,
            float(m.get('imdb_rating') or 0)
        ),
        reverse=True
    )

    analyzed = []
    detected_count = 0

    for i, show in enumerate(sorted_shows[:sample_size]):
        yt_id = show.get('trailer_id', '')
        if not yt_id:
            continue

        yt_info = get_youtube_channel(yt_id)
        channel = yt_info['channel']
        detected = detect_provider_from_channel(channel)

        if detected:
            detected_count += 1
            status = f"-> {detected}"
        elif yt_info['error']:
            status = f"(error: {yt_info['error']})"
        else:
            status = "(no provider detected)"

        title = show.get('title', 'Unknown')
        year = show.get('release_year', '?')
        rating = show.get('imdb_rating', 'N/A')

        # Safely print - handle non-ASCII
        try:
            print(f"  [{show['id']}] {title} ({year}) IMDB:{rating}")
            print(f"         Channel: {channel}  {status}")
        except UnicodeEncodeError:
            safe_title = title.encode('ascii', 'replace').decode('ascii')
            print(f"  [{show['id']}] {safe_title} ({year}) IMDB:{rating}")
            print(f"         Channel: {channel.encode('ascii','replace').decode('ascii')}  {status}")

        analyzed.append({
            'id': show['id'],
            'title': title,
            'release_year': year,
            'imdb_rating': rating,
            'youtube_id': yt_id,
            'channel_name': channel,
            'video_title': yt_info.get('title', ''),
            'detected_provider': detected,
            'imdb_id': show.get('imdb_id', ''),
            'tmdb_id': show.get('tmdb_id', ''),
        })

        # Rate limiting - be polite to YouTube
        time.sleep(0.3)

    print(f"\n  Analyzed: {len(analyzed)}, Providers detected: {detected_count}")
    return analyzed


def generate_csv(tv_shows, analyzed, csv_path):
    """Generate CSV report."""
    print(f"\n{'=' * 70}")
    print("GENERATING CSV REPORT")
    print(f"{'=' * 70}\n")

    analysis_lookup = {a['id']: a for a in analyzed}

    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'movie_id', 'title', 'type', 'release_year', 'imdb_rating',
            'imdb_id', 'tmdb_id', 'youtube_id', 'youtube_channel',
            'detected_provider', 'recommended_action'
        ])

        for show in tv_shows:
            analysis = analysis_lookup.get(show['id'], {})
            channel = analysis.get('channel_name', 'Not analyzed')
            detected = analysis.get('detected_provider', '')
            action = f'Add {detected}' if detected else 'TMDB lookup needed'

            writer.writerow([
                show['id'],
                show.get('title', ''),
                'tv',
                show.get('release_year', ''),
                show.get('imdb_rating', ''),
                show.get('imdb_id', ''),
                show.get('tmdb_id', ''),
                show.get('trailer_id', ''),
                channel,
                detected,
                action
            ])

    print(f"  CSV saved to: {csv_path}")
    print(f"  Total TV shows without providers: {len(tv_shows)}")


def print_summary(tv_shows, analyzed, total_tv, total_movies):
    """Print final summary."""
    detected = [a for a in analyzed if a.get('detected_provider')]
    detected_count = len(detected)

    print(f"\n{'=' * 70}")
    print("FINAL AUDIT SUMMARY")
    print(f"{'=' * 70}\n")

    print(f"Total TV shows in database: {total_tv}")
    print(f"Total movies in database: {total_movies}")
    print(f"TV shows with trailers but NO providers: {len(tv_shows)}")
    missing_pct = (len(tv_shows) / total_tv * 100) if total_tv > 0 else 0
    print(f"Percentage of TV shows missing providers: {missing_pct:.1f}%")
    print()

    print(f"YouTube channel analysis (sampled {len(analyzed)} shows):")
    print(f"  Provider detected from YouTube channel: {detected_count}")
    print(f"  No provider detected: {len(analyzed) - detected_count}")
    print()

    # Group by provider
    provider_counts = {}
    for a in detected:
        p = a['detected_provider']
        provider_counts[p] = provider_counts.get(p, 0) + 1

    if provider_counts:
        print("Detected providers from YouTube analysis:")
        for p, c in sorted(provider_counts.items(), key=lambda x: -x[1]):
            print(f"  {p}: {c} shows")
        print()

    if detected:
        print("Shows that SHOULD have providers based on YouTube source:")
        for a in detected:
            try:
                print(f"  [{a['id']}] {a['title']} ({a['release_year']}) -> {a['detected_provider']} (channel: {a['channel_name']})")
            except UnicodeEncodeError:
                safe_title = a['title'].encode('ascii', 'replace').decode('ascii')
                print(f"  [{a['id']}] {safe_title} ({a['release_year']}) -> {a['detected_provider']} (channel: {a['channel_name']})")

    print(f"\nRECOMMENDED FIXES:")
    print(f"  1. The streaming_providers table appears EMPTY - all {total_tv + total_movies} entries lack providers")
    print(f"  2. There is a pending CSV at streaming_providers_to_add.csv that needs to be imported")
    print(f"  3. For TV shows specifically, {detected_count}/{len(analyzed)} sampled could be tagged from YouTube channel alone")
    print(f"  4. Use TMDB API (watch/providers endpoint) to bulk-fill providers for all content")
    print(f"  5. Run the existing scrape-youtube-providers.php for additional YouTube-based detection")
    print(f"  6. Prioritize: Netflix, Prime Video, Disney+, Apple TV+, Max, Paramount+, Crave (Canadian)")


def main():
    # 1. Fetch all data from API
    movies = fetch_all_movies()

    # 2. Overview stats
    tv_shows_all, mov_all = analyze_overview(movies)

    # Filter to TV shows without providers (which is all of them)
    tv_no_providers = [m for m in tv_shows_all if not m.get('providers') or len(m.get('providers', [])) == 0]

    # 3. Print sample of TV shows missing providers
    print(f"\n{'=' * 70}")
    print(f"TV SHOWS WITH TRAILERS BUT NO PROVIDERS ({len(tv_no_providers)} total)")
    print(f"{'=' * 70}\n")

    # Show first 50 sorted by year desc
    sorted_tv = sorted(tv_no_providers,
        key=lambda m: (m.get('release_year') or 0, float(m.get('imdb_rating') or 0)),
        reverse=True
    )

    for show in sorted_tv[:50]:
        try:
            print(f"  [{show['id']}] {show['title']} ({show.get('release_year','?')}) "
                  f"IMDB: {show.get('imdb_rating','N/A')} - YT: {show.get('trailer_id','N/A')}")
        except UnicodeEncodeError:
            safe_title = show['title'].encode('ascii', 'replace').decode('ascii')
            print(f"  [{show['id']}] {safe_title} ({show.get('release_year','?')}) "
                  f"IMDB: {show.get('imdb_rating','N/A')} - YT: {show.get('trailer_id','N/A')}")

    if len(tv_no_providers) > 50:
        print(f"\n  ... and {len(tv_no_providers) - 50} more TV shows without providers")

    # 4. YouTube channel analysis
    analyzed = analyze_youtube_channels(tv_no_providers, sample_size=30)

    # 5. Generate CSV
    csv_path = 'e:/findtorontoevents_antigravity.ca/tv_shows_missing_providers.csv'
    generate_csv(tv_no_providers, analyzed, csv_path)

    # 6. Summary
    print_summary(tv_no_providers, analyzed, len(tv_shows_all), len(mov_all))


if __name__ == '__main__':
    main()
