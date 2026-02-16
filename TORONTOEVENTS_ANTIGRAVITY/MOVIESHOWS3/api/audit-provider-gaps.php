<?php
/**
 * Audit provider data gaps and IMDB rating issues
 * Run via: https://findtorontoevents.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/api/audit-provider-gaps.php
 */
header('Content-Type: text/plain; charset=utf-8');
require_once 'db-config.php';

$pdo = getDbConnection();

echo "=== MOVIESHOWS PROVIDER & RATING AUDIT ===\n\n";

// 1. Movies with YouTube trailers but NO provider data
echo "1. MOVIES WITH TRAILERS BUT NO PROVIDER DATA:\n";
echo "----------------------------------------------\n";
$stmt = $pdo->query("
    SELECT m.id, m.title, m.type, m.release_year, t.youtube_id
    FROM movies m
    INNER JOIN trailers t ON m.id = t.movie_id
    LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
    WHERE t.youtube_id IS NOT NULL
      AND sp.movie_id IS NULL
    ORDER BY m.created_at DESC
    LIMIT 50
");

$no_providers = $stmt->fetchAll(PDO::FETCH_ASSOC);
echo "Found " . count($no_providers) . " entries without provider data:\n";

foreach ($no_providers as $movie) {
    echo "  - ID {$movie['id']}: {$movie['title']} ({$movie['release_year']}) - YouTube: {$movie['youtube_id']}\n";
}

// 2. Movies with suspicious IMDB ratings
echo "\n\n2. SUSPICIOUS IMDB RATINGS:\n";
echo "----------------------------\n";

// Check for exact 10.0 ratings
$stmt = $pdo->query("
    SELECT id, title, type, release_year, imdb_rating, vote_count, imdb_id
    FROM movies
    WHERE imdb_rating = 10.0
    ORDER BY created_at DESC
    LIMIT 20
");

$perfect_ratings = $stmt->fetchAll(PDO::FETCH_ASSOC);
echo "Movies with IMDB rating = 10.0 (" . count($perfect_ratings) . " total):\n";

foreach ($perfect_ratings as $movie) {
    $votes = $movie['vote_count'] ?? 0;
    echo "  - ID {$movie['id']}: {$movie['title']} ({$movie['release_year']}) - Votes: {$votes}, IMDB ID: {$movie['imdb_id']}\n";
}

// Check for NULL/0 ratings
$stmt = $pdo->query("
    SELECT COUNT(*) as count
    FROM movies
    WHERE imdb_rating IS NULL OR imdb_rating = 0
");
$null_ratings = $stmt->fetch(PDO::FETCH_ASSOC);
echo "\nMovies with NULL or 0 rating: {$null_ratings['count']}\n";

// 3. Provider coverage stats
echo "\n\n3. PROVIDER COVERAGE STATISTICS:\n";
echo "---------------------------------\n";

$stmt = $pdo->query("
    SELECT
        COUNT(DISTINCT m.id) as total_movies,
        COUNT(DISTINCT sp.movie_id) as movies_with_providers,
        (COUNT(DISTINCT sp.movie_id) / COUNT(DISTINCT m.id) * 100) as coverage_pct
    FROM movies m
    LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
");

$stats = $stmt->fetch(PDO::FETCH_ASSOC);
echo "Total movies: {$stats['total_movies']}\n";
echo "Movies with providers: {$stats['movies_with_providers']}\n";
echo "Coverage: " . round($stats['coverage_pct'], 2) . "%\n";

// Provider breakdown
echo "\nProvider breakdown:\n";
$stmt = $pdo->query("
    SELECT provider_name, COUNT(DISTINCT movie_id) as count
    FROM streaming_providers
    WHERE is_active = 1
    GROUP BY provider_name
    ORDER BY count DESC
");

$provider_counts = $stmt->fetchAll(PDO::FETCH_ASSOC);
foreach ($provider_counts as $p) {
    echo "  - {$p['provider_name']}: {$p['count']} titles\n";
}

// 4. YouTube channels that might indicate providers
echo "\n\n4. YOUTUBE CHANNEL ANALYSIS (sample):\n";
echo "--------------------------------------\n";
echo "This would require API calls - run scrape-youtube-providers.php to detect providers from YouTube data.\n";

echo "\n=== RECOMMENDED ACTIONS ===\n";
echo "1. Run scrape-youtube-providers.php to scan YouTube trailers for provider mentions\n";
echo "2. Fix IMDB ratings using OMDB/TMDB API for entries with 10.0 or NULL ratings\n";
echo "3. Review movies without provider data and add manual tags if needed\n";
echo "4. Set up automated enrichment for new entries\n";
?>
