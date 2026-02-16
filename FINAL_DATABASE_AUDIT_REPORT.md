# MovieShows Database Audit & Enrichment Report

**Generated:** 2026-02-16

## Executive Summary

- **Total movies/TV in database:** 5038
- **Movies (type=movie):** 2649
- **TV Series (type=tv):** 2389
- **Year range:** 1962 - 2028

## Data Quality Before Enrichment

| Metric | Count | % |
|--------|-------|---|
| Has TMDB ID | 4759/5038 | 94.5% |
| Has IMDB ID | 599/5038 | 11.9% |
| Has IMDB Rating | 4277/5038 | 84.9% |
| Has Source/Provider | 279/5038 | 5.5% |
| Has Trailer URL | 279/5038 | 5.5% |
| Has Vote Count > 0 | 310/5038 | 6.2% |
| Has Description | 0/5038 | 0.0% |

## Enrichment Results

### Phase 2: Manual Entry Enrichment (IDs 1-279)
- Searched TMDB for 75 manual entries
- Found on TMDB: **59** (79%)
- Not found (mostly season-specific titles): **16**

**Entries requiring manual lookup:**
- [120] The Boys Season 5 (2026, tv)
- [121] House of the Dragon Season 3 (2026, tv)
- [122] Hacks Season 4 (2026, tv)
- [123] Euphoria Season 3 (2026, tv)
- [124] The Gilded Age Season 3 (2026, tv)
- [125] Ahsoka Season 2 (2026, tv)
- [132] Reacher Season 3 (2025, tv)
- [133] The Witcher Season 4 (2025, tv)
- [136] Arcane Season 2 (2024, tv)
- [139] Slow Horses Season 4 (2024, tv)
- [140] Cobra Kai Season 6 (2024, tv)
- [143] Silo Season 2 (2024, tv)
- [144] Abbott Elementary Season 4 (2024, tv)
- [145] Industry Season 3 (2024, tv)
- [146] Only Murders in the Building Season 4 (2024, tv)
- [156] Rings of Power Season 2 (2024, tv)

### Phase 3: IMDB ID Enrichment
- Processed: 4109 entries
- IMDB IDs found: **3802** (93%)

### Phase 4: Streaming Provider Discovery
- Checked: 3301 entries via TMDB watch/providers API (CA region)
- Entries with providers found: **1166** (35%)

## Data Quality After Enrichment

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Has TMDB ID | 4759 | 4818 | +59 |
| Has IMDB ID | 599 | 4458 | +3859 |
| Has Source/Provider | 279 | 1476 | +1197 |
| Has IMDB Rating | 4277 | 4283 | +6 (corrected suspicious) |

## Corrections Breakdown

Total UPDATE statements: **3962**

| Change Type | Count |
|------------|-------|
| added_imdb_id | 3859 |
| added_source_from_tmdb | 1166 |
| added_tmdb_id | 59 |
| updated_genre | 59 |
| added_poster | 57 |
| updated_vote_count | 49 |
| suspicious_rating_10.0 | 44 |
| updated_source | 31 |
| updated_rating | 6 |

## Existing Provider Distribution

| Provider | Count |
|----------|-------|
| Netflix | 674 |
| Crave | 340 |
| Disney+ | 325 |
| Paramount+ | 153 |
| Apple TV+ | 60 |
| Hulu | 9 |
| Max | 8 |
| Prime Video | 7 |
| Amazon Prime Video | 4 |
| Crave Amazon Channel | 2 |
| Amazon Prime Video with Ads | 1 |
| Paramount+ Amazon Channel | 1 |
| Club Illico | 1 |
| Paramount Plus Premium | 1 |
| Paramount Plus Basic with Ads | 1 |

## Suspicious Ratings (Score = 10.0)

Found **44** entries with rating of 10.0 (likely from very few votes):

- [630] Amazing Night Featured (2024) - Rating: 10.0
- [668] Affinity (2026) - Rating: 10.0
- [669] Padre no hay más que uno, la serie (2026) - Rating: 10.0
- [677] Hell Mode: The Hardcore Gamer Dominates in Another World with Garbage Balancing (2026) - Rating: 10.0
- [683] The Judge Returns (2026) - Rating: 10.0
- [741] Meri Zindagi Hai Tu (2025) - Rating: 10.0
- [815] Vicdansız (2025) - Rating: 10.0
- [983] Volition (2023) - Rating: 10.0
- [1410] Mon Phagun (2021) - Rating: 10.0
- [1531] Chosen Few (2020) - Rating: 10.0
- [1536] Bad Hombres (2020) - Rating: 10.0
- [1586] News Treasury (2020) - Rating: 10.0
- [1709] Magnetick Pathways (2019) - Rating: 10.0
- [2019] Mr & Mrs Gao (2018) - Rating: 10.0
- [2164] Yeh Un Dinon Ki Baat Hai (2017) - Rating: 10.0
- [2184] Chinna Thambi (2017) - Rating: 10.0
- [2371] Jaana Na Dil Se Door (2016) - Rating: 10.0
- [2474] Scarecrow (2015) - Rating: 10.0
- [2551] Potol Kumar Gaanwala (2015) - Rating: 10.0
- [2707] Mouth of the Wolf: Amanda Knox Returns to Italy (2026) - Rating: 10.0
- ...and 24 more

## Duplicate Entries (Intentional - Backup Trailers)

Found **246** title+type combinations with multiple entries.
These are **INTENTIONAL** backup trailers and should NOT be deleted.

## Output Files

1. `FINAL_movies_corrections.csv` - 3962 movie updates
2. `FINAL_streaming_providers.csv` - 2464 new provider entries
3. `FINAL_update_queries.sql` - 6410 SQL statements ready to execute
4. `suspicious_ratings.csv` - 44 entries to review
