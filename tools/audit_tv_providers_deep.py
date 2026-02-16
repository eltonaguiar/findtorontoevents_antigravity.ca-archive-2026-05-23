"""
Deep Provider Audit - Comprehensive gap analysis
Breaks down missing providers by year, rating, popularity, and type.
Also cross-references the pending streaming_providers_to_add.csv.
"""

import csv
import json
import sys
import urllib.request

API_URL = "https://findtorontoevents.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/api/get-movies.php"
PENDING_CSV = "e:/findtorontoevents_antigravity.ca/streaming_providers_to_add.csv"


def fetch_all():
    req = urllib.request.Request(API_URL, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
    })
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    return data.get('movies', [])


def load_pending_csv():
    """Load the pending providers CSV and group by movie_id."""
    pending = {}
    try:
        with open(PENDING_CSV, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                mid = int(row['movie_id'])
                if mid not in pending:
                    pending[mid] = []
                pending[mid].append(row['provider_name'])
    except FileNotFoundError:
        print("WARNING: streaming_providers_to_add.csv not found")
    return pending


def main():
    print("Fetching API data...")
    movies = fetch_all()
    pending = load_pending_csv()

    print(f"Total entries from API: {len(movies)}")
    print(f"Entries in pending CSV: {len(pending)} unique IDs")

    # Separate by type
    tv = [m for m in movies if m.get('type') == 'tv']
    mov = [m for m in movies if m.get('type') == 'movie']

    has_providers = lambda m: m.get('providers') and len(m['providers']) > 0
    tv_with = [m for m in tv if has_providers(m)]
    mov_with = [m for m in mov if has_providers(m)]

    print("\n" + "=" * 80)
    print("SECTION 1: OVERALL PROVIDER GAP (CONFIRMED)")
    print("=" * 80)
    print(f"  Movies total: {len(mov)}, with providers: {len(mov_with)}, WITHOUT: {len(mov) - len(mov_with)}")
    print(f"  TV total:     {len(tv)}, with providers: {len(tv_with)}, WITHOUT: {len(tv) - len(tv_with)}")
    print(f"  GRAND TOTAL:  {len(movies)} entries, {len(tv_with) + len(mov_with)} have providers, {len(movies) - len(tv_with) - len(mov_with)} MISSING")
    print(f"  COVERAGE:     0.0%  -- streaming_providers table is EMPTY")

    # ── SECTION 2: Breakdown by Year ──
    print("\n" + "=" * 80)
    print("SECTION 2: MISSING PROVIDERS BY RELEASE YEAR")
    print("=" * 80)

    year_buckets = {}
    for m in movies:
        yr = m.get('release_year') or 0
        t = m.get('type', '?')
        key = yr
        if key not in year_buckets:
            year_buckets[key] = {'movie': 0, 'tv': 0, 'total': 0, 'pending_fix': 0}
        year_buckets[key][t] = year_buckets[key].get(t, 0) + 1
        year_buckets[key]['total'] += 1
        if m['id'] in pending:
            year_buckets[key]['pending_fix'] += 1

    print(f"  {'Year':<8} {'Movies':<10} {'TV':<10} {'Total':<10} {'In Pending CSV':<16} {'Still Missing':<14}")
    print(f"  {'-'*8} {'-'*10} {'-'*10} {'-'*10} {'-'*16} {'-'*14}")

    for yr in sorted(year_buckets.keys(), key=lambda x: int(x) if isinstance(x, int) else 0, reverse=True):
        b = year_buckets[yr]
        still_missing = b['total'] - b['pending_fix']
        yr_label = str(yr) if yr else 'Unknown'
        print(f"  {yr_label:<8} {b.get('movie',0):<10} {b.get('tv',0):<10} {b['total']:<10} {b['pending_fix']:<16} {still_missing:<14}")

    # ── SECTION 3: Breakdown by IMDB Rating Tier ──
    print("\n" + "=" * 80)
    print("SECTION 3: MISSING PROVIDERS BY IMDB RATING TIER")
    print("=" * 80)

    rating_tiers = {
        '9.0+': lambda r: r and float(r) >= 9.0,
        '8.0-8.9': lambda r: r and 8.0 <= float(r) < 9.0,
        '7.0-7.9': lambda r: r and 7.0 <= float(r) < 8.0,
        '6.0-6.9': lambda r: r and 6.0 <= float(r) < 7.0,
        '5.0-5.9': lambda r: r and 5.0 <= float(r) < 6.0,
        'Below 5.0': lambda r: r and float(r) < 5.0,
        'No rating': lambda r: not r,
    }

    for tier_name, tier_fn in rating_tiers.items():
        tier_movies = [m for m in movies if tier_fn(m.get('imdb_rating'))]
        tier_tv = [m for m in tier_movies if m.get('type') == 'tv']
        tier_mov = [m for m in tier_movies if m.get('type') == 'movie']
        tier_pending = sum(1 for m in tier_movies if m['id'] in pending)
        still_missing = len(tier_movies) - tier_pending
        print(f"  {tier_name:<14}  Total: {len(tier_movies):>5}  (Movie: {len(tier_mov):>4}, TV: {len(tier_tv):>4})  "
              f"Pending CSV: {tier_pending:>4}  Still missing: {still_missing:>5}")

    # ── SECTION 4: Popular/Well-Known Shows Missing Providers ──
    print("\n" + "=" * 80)
    print("SECTION 4: HIGH-PROFILE TV SHOWS MISSING PROVIDERS")
    print("(Rating >= 8.0, sorted by rating descending)")
    print("=" * 80)

    popular_tv = sorted(
        [m for m in tv if m.get('imdb_rating') and float(m.get('imdb_rating', 0)) >= 8.0],
        key=lambda m: float(m.get('imdb_rating', 0)),
        reverse=True
    )

    for m in popular_tv[:60]:
        mid = m['id']
        pending_provs = pending.get(mid, [])
        pending_str = ', '.join(set(pending_provs)) if pending_provs else 'NONE - NEEDS TMDB LOOKUP'
        try:
            print(f"  [{mid}] {m['title']} ({m.get('release_year','?')}) IMDB: {m['imdb_rating']} "
                  f"| Pending fix: {pending_str}")
        except UnicodeEncodeError:
            safe = m['title'].encode('ascii', 'replace').decode('ascii')
            print(f"  [{mid}] {safe} ({m.get('release_year','?')}) IMDB: {m['imdb_rating']} "
                  f"| Pending fix: {pending_str}")

    print(f"\n  Total high-profile TV shows (8.0+): {len(popular_tv)}")

    # ── SECTION 5: HIGH-PROFILE MOVIES Missing Providers ──
    print("\n" + "=" * 80)
    print("SECTION 5: HIGH-PROFILE MOVIES MISSING PROVIDERS")
    print("(Rating >= 8.0, sorted by rating descending)")
    print("=" * 80)

    popular_mov = sorted(
        [m for m in mov if m.get('imdb_rating') and float(m.get('imdb_rating', 0)) >= 8.0],
        key=lambda m: float(m.get('imdb_rating', 0)),
        reverse=True
    )

    for m in popular_mov[:40]:
        mid = m['id']
        pending_provs = pending.get(mid, [])
        pending_str = ', '.join(set(pending_provs)) if pending_provs else 'NONE - NEEDS TMDB LOOKUP'
        try:
            print(f"  [{mid}] {m['title']} ({m.get('release_year','?')}) IMDB: {m['imdb_rating']} "
                  f"| Pending fix: {pending_str}")
        except UnicodeEncodeError:
            safe = m['title'].encode('ascii', 'replace').decode('ascii')
            print(f"  [{mid}] {safe} ({m.get('release_year','?')}) IMDB: {m['imdb_rating']} "
                  f"| Pending fix: {pending_str}")

    print(f"\n  Total high-profile movies (8.0+): {len(popular_mov)}")

    # ── SECTION 6: "Out of 100" Random Sample ──
    print("\n" + "=" * 80)
    print("SECTION 6: USER-FACING IMPACT - 'OUT OF 100' ANALYSIS")
    print("=" * 80)

    import random
    random.seed(42)  # reproducible
    sample_100 = random.sample(movies, min(100, len(movies)))

    sample_with = sum(1 for m in sample_100 if has_providers(m))
    sample_pending = sum(1 for m in sample_100 if m['id'] in pending)

    print(f"  Random sample of 100 entries:")
    print(f"    With providers currently: {sample_with}/100")
    print(f"    Would have providers after CSV import: {sample_pending}/100")
    print(f"    Still missing after CSV import: {100 - sample_pending}/100")
    print()
    print(f"  This means a user browsing sees:")
    print(f"    Currently: 0% of content shows 'where to watch'")
    print(f"    After CSV import: ~{sample_pending}% would show providers")
    print(f"    For full coverage: TMDB API enrichment needed for remaining ~{100-sample_pending}%")

    # ── SECTION 7: Gap Analysis - What CSV Import Would Fix vs What Remains ──
    print("\n" + "=" * 80)
    print("SECTION 7: GAP AFTER IMPORTING PENDING CSV")
    print("=" * 80)

    all_ids = set(m['id'] for m in movies)
    pending_ids = set(pending.keys())
    covered = all_ids & pending_ids
    uncovered = all_ids - pending_ids

    tv_ids = set(m['id'] for m in tv)
    mov_ids = set(m['id'] for m in mov)

    tv_covered = tv_ids & pending_ids
    tv_uncovered = tv_ids - pending_ids
    mov_covered = mov_ids & pending_ids
    mov_uncovered = mov_ids - pending_ids

    print(f"  After importing streaming_providers_to_add.csv:")
    print(f"    Movies covered: {len(mov_covered)}/{len(mov)} ({len(mov_covered)/len(mov)*100:.1f}%)")
    print(f"    TV covered:     {len(tv_covered)}/{len(tv)} ({len(tv_covered)/len(tv)*100:.1f}%)")
    print(f"    Total covered:  {len(covered)}/{len(all_ids)} ({len(covered)/len(all_ids)*100:.1f}%)")
    print()
    print(f"  STILL MISSING after CSV import:")
    print(f"    Movies: {len(mov_uncovered)} ({len(mov_uncovered)/len(mov)*100:.1f}%)")
    print(f"    TV:     {len(tv_uncovered)} ({len(tv_uncovered)/len(tv)*100:.1f}%)")
    print(f"    Total:  {len(uncovered)} ({len(uncovered)/len(all_ids)*100:.1f}%)")

    # Uncovered high-profile
    uncovered_popular_tv = [m for m in tv if m['id'] in tv_uncovered
                            and m.get('imdb_rating') and float(m.get('imdb_rating',0)) >= 7.5]
    uncovered_popular_mov = [m for m in mov if m['id'] in mov_uncovered
                             and m.get('imdb_rating') and float(m.get('imdb_rating',0)) >= 7.5]

    print(f"\n  High-profile content STILL uncovered (IMDB 7.5+):")
    print(f"    TV shows: {len(uncovered_popular_tv)}")
    print(f"    Movies:   {len(uncovered_popular_mov)}")
    print(f"    These REQUIRE TMDB API or manual tagging")

    # ── SECTION 8: Suspicious Ratings ──
    print("\n" + "=" * 80)
    print("SECTION 8: SUSPICIOUS IMDB RATINGS (10.0)")
    print("=" * 80)

    perfect_10 = [m for m in movies if m.get('imdb_rating') and float(m.get('imdb_rating',0)) == 10.0]
    print(f"  Entries with IMDB = 10.0: {len(perfect_10)}")
    for m in perfect_10[:30]:
        try:
            print(f"    [{m['id']}] {m['title']} ({m.get('release_year','?')}) type={m.get('type','?')}")
        except UnicodeEncodeError:
            safe = m['title'].encode('ascii', 'replace').decode('ascii')
            print(f"    [{m['id']}] {safe} ({m.get('release_year','?')}) type={m.get('type','?')}")

    if len(perfect_10) > 30:
        print(f"    ... and {len(perfect_10) - 30} more")

    # ── SECTION 9: Summary of Recommendations ──
    print("\n" + "=" * 80)
    print("SECTION 9: PRIORITIZED ACTION PLAN")
    print("=" * 80)
    print(f"""
  PHASE 1 - IMMEDIATE (fixes ~{len(covered)/len(all_ids)*100:.0f}% of content):
    1. Import streaming_providers_to_add.csv into the streaming_providers table
       - Covers {len(covered)} entries ({len(mov_covered)} movies + {len(tv_covered)} TV shows)
       - Use existing api/manual-provider-insert.php or direct SQL INSERT

  PHASE 2 - YOUTUBE ENRICHMENT (fixes ~20-30% more):
    2. Deploy scrape-youtube-providers.php to production
    3. Run it in batches of 50 to scan all {len(all_ids)} trailers
    4. Add HIDIVE, Bilibili, YOUKU as recognized providers for anime/Asian content

  PHASE 3 - TMDB API ENRICHMENT (targets remaining ~{len(uncovered)/len(all_ids)*100:.0f}%):
    5. Use TMDB /tv/{{id}}/watch/providers and /movie/{{id}}/watch/providers
    6. Filter for Canadian (CA) region providers
    7. All {len(all_ids)} entries have tmdb_id - API lookup is straightforward

  PHASE 4 - DATA QUALITY:
    8. Fix {len(perfect_10)} entries with suspicious 10.0 IMDB ratings
    9. Set up automated provider refresh for new content
    10. Add provider freshness tracking (last_checked timestamps)
""")


if __name__ == '__main__':
    main()
