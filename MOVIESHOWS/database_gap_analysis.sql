-- ============================================================================
-- COMPREHENSIVE DATABASE GAP ANALYSIS & FIX QUERIES
-- Run this on your MySQL server to identify and fix gaps
-- ============================================================================

-- ============================================================================
-- PART 1: GAP ANALYSIS QUERIES
-- ============================================================================

-- 1.1 Basic Statistics
SELECT '=== BASIC STATISTICS ===' as section;
SELECT 
    COUNT(*) as total_records,
    SUM(CASE WHEN type = 'movie' THEN 1 ELSE 0 END) as movies,
    SUM(CASE WHEN type = 'tv' OR type = 'tv_series' THEN 1 ELSE 0 END) as tv_series,
    SUM(CASE WHEN type IS NULL THEN 1 ELSE 0 END) as no_type
FROM movies;

-- 1.2 Identifier Gaps
SELECT '=== IDENTIFIER GAPS ===' as section;
SELECT 
    'Missing TMDB ID' as issue,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE tmdb_id IS NULL
UNION ALL
SELECT 
    'Missing IMDB ID' as issue,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE imdb_id IS NULL OR imdb_id = ''
UNION ALL
SELECT 
    'Missing Both IDs' as issue,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE tmdb_id IS NULL AND (imdb_id IS NULL OR imdb_id = '');

-- 1.3 Rating Gaps
SELECT '=== RATING GAPS ===' as section;
SELECT 
    'Missing IMDB Rating' as issue,
    COUNT(*) as count
FROM movies WHERE imdb_rating IS NULL
UNION ALL
SELECT 
    'Missing TMDB Rating' as issue,
    COUNT(*) as count
FROM movies WHERE tmdb_rating IS NULL
UNION ALL
SELECT 
    'Missing Metacritic' as issue,
    COUNT(*) as count
FROM movies WHERE metacritic_rating IS NULL
UNION ALL
SELECT 
    'Missing Rotten Tomatoes' as issue,
    COUNT(*) as count
FROM movies WHERE rotten_tomatoes_rating IS NULL;

-- 1.4 Metadata Completeness
SELECT '=== METADATA COMPLETENESS ===' as section;
SELECT 
    'Missing Description' as field,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE description IS NULL OR description = ''
UNION ALL
SELECT 
    'Missing Genre' as field,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE genre IS NULL OR genre = ''
UNION ALL
SELECT 
    'Missing Year' as field,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE release_year IS NULL
UNION ALL
SELECT 
    'Missing Runtime' as field,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE runtime_minutes IS NULL
UNION ALL
SELECT 
    'Missing Poster' as field,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE poster_url IS NULL OR poster_url = ''
UNION ALL
SELECT 
    'Missing MPAA Rating' as field,
    COUNT(*) as count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM movies), 1) as percentage
FROM movies WHERE mpaa_rating IS NULL OR mpaa_rating = '';

-- 1.5 Trailer Status
SELECT '=== TRAILER STATUS ===' as section;
SELECT 
    (SELECT COUNT(*) FROM trailers) as total_trailers,
    (SELECT COUNT(DISTINCT movie_id) FROM trailers) as movies_with_trailers,
    (SELECT COUNT(*) FROM trailers WHERE is_active = TRUE) as active_trailers,
    (SELECT COUNT(*) FROM trailers WHERE is_active = FALSE) as inactive_trailers,
    (SELECT COUNT(*) FROM trailers WHERE error_count > 0) as trailers_with_errors,
    (SELECT COUNT(*) FROM trailers WHERE last_checked IS NULL) as never_checked,
    (SELECT COUNT(*) FROM trailers WHERE last_checked < DATE_SUB(NOW(), INTERVAL 30 DAY)) as stale_trailers,
    (SELECT COUNT(*) FROM movies) - (SELECT COUNT(DISTINCT movie_id) FROM trailers) as movies_without_trailers;

-- 1.6 Streaming Platform Coverage
SELECT '=== STREAMING PLATFORM COVERAGE ===' as section;
SELECT 
    (SELECT COUNT(*) FROM streaming_platforms) as total_platforms,
    (SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms WHERE is_available = TRUE) as movies_with_platforms,
    (SELECT COUNT(*) FROM movies) - (SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms WHERE is_available = TRUE) as movies_without_platforms,
    ROUND(
        (SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms WHERE is_available = TRUE) * 100.0 / 
        (SELECT COUNT(*) FROM movies), 1
    ) as coverage_percentage;

-- 1.7 Top Streaming Platforms
SELECT '=== TOP STREAMING PLATFORMS ===' as section;
SELECT 
    sp.display_name,
    sp.name,
    COUNT(*) as movie_count,
    msp.availability_type
FROM streaming_platforms sp
JOIN movie_streaming_platforms msp ON sp.id = msp.platform_id
WHERE msp.is_available = TRUE
GROUP BY sp.id, msp.availability_type
ORDER BY movie_count DESC
LIMIT 15;

-- 1.8 Duplicate Titles
SELECT '=== DUPLICATE TITLES ===' as section;
SELECT 
    title, 
    release_year, 
    COUNT(*) as duplicate_count,
    GROUP_CONCAT(id) as movie_ids
FROM movies
GROUP BY title, release_year
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC, title
LIMIT 20;

-- 1.9 Critical Gaps (Movies missing 3+ key fields)
SELECT '=== CRITICAL GAPS (Missing 3+ Fields) ===' as section;
SELECT 
    id,
    title,
    release_year,
    tmdb_id,
    imdb_id,
    imdb_rating,
    (
        (tmdb_id IS NULL) +
        (imdb_id IS NULL OR imdb_id = '') +
        (imdb_rating IS NULL) +
        (description IS NULL OR description = '') +
        (poster_url IS NULL OR poster_url = '')
    ) as missing_fields_count
FROM movies
HAVING missing_fields_count >= 3
ORDER BY release_year DESC, missing_fields_count DESC
LIMIT 50;

-- ============================================================================
-- PART 2: VALIDATION QUERIES
-- ============================================================================

-- 2.1 Invalid Data Detection
SELECT '=== DATA VALIDATION ISSUES ===' as section;

-- Invalid years
SELECT 
    'Invalid Years' as issue,
    COUNT(*) as count
FROM movies 
WHERE release_year IS NOT NULL 
AND (release_year < 1900 OR release_year > YEAR(CURDATE()) + 5)

UNION ALL

-- Invalid ratings
SELECT 
    'Invalid IMDB Ratings' as issue,
    COUNT(*) as count
FROM movies 
WHERE imdb_rating IS NOT NULL 
AND (imdb_rating < 0 OR imdb_rating > 10)

UNION ALL

-- Movies with trailer errors
SELECT 
    'Trailers with Errors' as issue,
    COUNT(*) as count
FROM trailers 
WHERE error_count > 0;

-- 2.2 Orphaned Records Check
SELECT '=== ORPHANED RECORDS ===' as section;
SELECT 
    'Trailers without movies' as issue,
    COUNT(*) as count
FROM trailers t
LEFT JOIN movies m ON t.movie_id = m.id
WHERE m.id IS NULL

UNION ALL

SELECT 
    'Thumbnails without movies' as issue,
    COUNT(*) as count
FROM thumbnails th
LEFT JOIN movies m ON th.movie_id = m.id
WHERE m.id IS NULL

UNION ALL

SELECT 
    'Streaming links without movies' as issue,
    COUNT(*) as count
FROM movie_streaming_platforms msp
LEFT JOIN movies m ON msp.movie_id = m.id
WHERE m.id IS NULL;

-- ============================================================================
-- PART 3: FIX QUERIES (Run these carefully!)
-- ============================================================================

-- 3.1 Mark trailers with errors as inactive (if they have 3+ errors)
-- UPDATE trailers 
-- SET is_active = FALSE 
-- WHERE error_count >= 3;

-- 3.2 Delete orphaned trailers
-- DELETE t FROM trailers t
-- LEFT JOIN movies m ON t.movie_id = m.id
-- WHERE m.id IS NULL;

-- 3.3 Delete orphaned thumbnails
-- DELETE th FROM thumbnails th
-- LEFT JOIN movies m ON th.movie_id = m.id
-- WHERE m.id IS NULL;

-- 3.4 Delete orphaned streaming links
-- DELETE msp FROM movie_streaming_platforms msp
-- LEFT JOIN movies m ON msp.movie_id = m.id
-- WHERE m.id IS NULL;

-- 3.5 Reset sync status for movies that haven't been synced in 30 days
-- UPDATE movies
-- SET metadata_sync_status = 'pending',
--     last_metadata_sync = NULL
-- WHERE last_metadata_sync < DATE_SUB(NOW(), INTERVAL 30 DAY)
-- OR last_metadata_sync IS NULL;

-- ============================================================================
-- PART 4: RECOMMENDATIONS VIEW
-- ============================================================================

SELECT '=== RECOMMENDED ACTIONS ===' as section;

-- Generate a list of movies to prioritize for enrichment
SELECT 
    'Priority List' as info,
    COUNT(*) as movies_to_fix
FROM (
    SELECT id
    FROM movies
    WHERE (
        (tmdb_id IS NULL ? 1 : 0) +
        (imdb_id IS NULL OR imdb_id = '' ? 1 : 0) +
        (imdb_rating IS NULL ? 1 : 0) +
        (description IS NULL OR description = '' ? 1 : 0) +
        (poster_url IS NULL OR poster_url = '' ? 1 : 0)
    ) >= 2
) priority_movies;

-- Summary of work needed
SELECT 
    'SUMMARY' as section,
    CASE 
        WHEN (SELECT COUNT(*) FROM movies WHERE tmdb_id IS NULL) > (SELECT COUNT(*) * 0.5 FROM movies) 
        THEN 'CRITICAL: Most movies missing TMDB IDs'
        WHEN (SELECT COUNT(*) FROM movies WHERE imdb_rating IS NULL) > (SELECT COUNT(*) * 0.5 FROM movies)
        THEN 'HIGH: Most movies missing ratings'
        WHEN (SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms) < (SELECT COUNT(*) * 0.3 FROM movies)
        THEN 'MEDIUM: Streaming data incomplete'
        ELSE 'Database in good shape, minor gaps remain'
    END as status;
