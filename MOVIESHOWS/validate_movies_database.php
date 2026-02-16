<?php
/**
 * Movies Database Validation Report
 * Comprehensive data integrity check for ejaguiar1_tvmoviestrailers database
 */

header('Content-Type: text/plain; charset=utf-8');

// Database configuration
$host = 'mysql.50webs.com';
$dbname = 'ejaguiar1_tvmoviestrailers';
$username = 'ejaguiar1_tvmoviestrailers';
$password = 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD';

echo "================================================================================\n";
echo "                    MOVIES DATABASE VALIDATION REPORT\n";
echo "================================================================================\n";
echo "Generated: " . date('Y-m-d H:i:s') . "\n";
echo "Database: $dbname\n";
echo "Host: $host\n";
echo "================================================================================\n\n";

try {
    $pdo = new PDO("mysql:host=$host;dbname=$dbname;charset=utf8mb4", $username, $password);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    echo "✓ Database connection successful\n\n";
} catch (PDOException $e) {
    echo "✗ Connection failed: " . $e->getMessage() . "\n";
    exit(1);
}

// =============================================================================
// 1. TABLE STRUCTURE ANALYSIS
// =============================================================================
echo "\n📋 TABLE STRUCTURE\n";
echo str_repeat("-", 80) . "\n";

$tables = $pdo->query("SHOW TABLES")->fetchAll(PDO::FETCH_COLUMN);
echo "Tables found: " . implode(", ", $tables) . "\n\n";

// Get movies table structure
echo "Movies Table Columns:\n";
$columns = $pdo->query("DESCRIBE movies")->fetchAll(PDO::FETCH_ASSOC);
foreach ($columns as $col) {
    echo sprintf("  %-20s %-15s %s\n", $col['Field'], $col['Type'], $col['Null'] === 'YES' ? 'NULL' : 'NOT NULL');
}

// =============================================================================
// 2. BASIC COUNTS
// =============================================================================
echo "\n\n📊 BASIC STATISTICS\n";
echo str_repeat("-", 80) . "\n";

$totalMovies = $pdo->query("SELECT COUNT(*) FROM movies")->fetchColumn();
echo "Total Records in 'movies' table: $totalMovies\n";

// Get breakdown by type
$typeBreakdown = $pdo->query("
    SELECT 
        COALESCE(type, 'NULL') as type,
        COUNT(*) as count
    FROM movies
    GROUP BY type
")->fetchAll(PDO::FETCH_ASSOC);

echo "\nBreakdown by Type:\n";
foreach ($typeBreakdown as $row) {
    echo "  - " . str_pad($row['type'], 15) . ": " . $row['count'] . "\n";
}

// =============================================================================
// 3. MISSING TMDB IDs
// =============================================================================
echo "\n\n🆔 MISSING TMDB IDs\n";
echo str_repeat("-", 80) . "\n";

$missingTmdb = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''
")->fetchColumn();
$missingTmdbPct = $totalMovies > 0 ? round(($missingTmdb / $totalMovies) * 100, 2) : 0;
echo "Records without TMDB ID: $missingTmdb ($missingTmdbPct%)\n";

// Sample records without TMDB ID
$sampleNoTmdb = $pdo->query("
    SELECT id, title, release_year, type
    FROM movies 
    WHERE tmdb_id IS NULL OR tmdb_id = ''
    LIMIT 5
")->fetchAll(PDO::FETCH_ASSOC);

if (count($sampleNoTmdb) > 0) {
    echo "\nSample records without TMDB ID:\n";
    foreach ($sampleNoTmdb as $row) {
        echo sprintf("  ID %s: \"%s\" (%s, %s)\n", 
            $row['id'], 
            $row['title'], 
            $row['release_year'] ?? 'N/A',
            $row['type'] ?? 'N/A'
        );
    }
}

// =============================================================================
// 4. MISSING IMDB IDs
// =============================================================================
echo "\n\n🎬 MISSING IMDB IDs\n";
echo str_repeat("-", 80) . "\n";

$missingImdb = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE imdb_id IS NULL OR imdb_id = ''
")->fetchColumn();
$missingImdbPct = $totalMovies > 0 ? round(($missingImdb / $totalMovies) * 100, 2) : 0;
echo "Records without IMDB ID: $missingImdb ($missingImdbPct%)\n";

// Sample records without IMDB ID
$sampleNoImdb = $pdo->query("
    SELECT id, title, release_year, type
    FROM movies 
    WHERE imdb_id IS NULL OR imdb_id = ''
    LIMIT 5
")->fetchAll(PDO::FETCH_ASSOC);

if (count($sampleNoImdb) > 0) {
    echo "\nSample records without IMDB ID:\n";
    foreach ($sampleNoImdb as $row) {
        echo sprintf("  ID %s: \"%s\" (%s, %s)\n", 
            $row['id'], 
            $row['title'], 
            $row['release_year'] ?? 'N/A',
            $row['type'] ?? 'N/A'
        );
    }
}

// =============================================================================
// 5. MISSING RATINGS (vote_average / imdb_rating)
// =============================================================================
echo "\n\n⭐ MISSING RATINGS\n";
echo str_repeat("-", 80) . "\n";

$missingRating = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE imdb_rating IS NULL
")->fetchColumn();
$missingRatingPct = $totalMovies > 0 ? round(($missingRating / $totalMovies) * 100, 2) : 0;
echo "Records without IMDB Rating: $missingRating ($missingRatingPct%)\n";

// Check for TMDB rating column
$hasTmdbRating = false;
foreach ($columns as $col) {
    if ($col['Field'] === 'tmdb_rating') {
        $hasTmdbRating = true;
        break;
    }
}

if ($hasTmdbRating) {
    $missingTmdbRating = $pdo->query("
        SELECT COUNT(*) FROM movies WHERE tmdb_rating IS NULL
    ")->fetchColumn();
    echo "Records without TMDB Rating: $missingTmdbRating\n";
}

// Rating statistics
$ratingStats = $pdo->query("
    SELECT 
        MIN(imdb_rating) as min_rating,
        MAX(imdb_rating) as max_rating,
        AVG(imdb_rating) as avg_rating
    FROM movies 
    WHERE imdb_rating IS NOT NULL
")->fetch(PDO::FETCH_ASSOC);

echo "\nRating Statistics (for records with ratings):\n";
echo "  Min: " . ($ratingStats['min_rating'] ?? 'N/A') . "\n";
echo "  Max: " . ($ratingStats['max_rating'] ?? 'N/A') . "\n";
echo "  Avg: " . ($ratingStats['avg_rating'] ? round($ratingStats['avg_rating'], 2) : 'N/A') . "\n";

// =============================================================================
// 6. MISSING POSTER PATHS
// =============================================================================
echo "\n\n🖼️ MISSING POSTER PATHS\n";
echo str_repeat("-", 80) . "\n";

// Check what column stores poster info
$posterColumn = null;
foreach ($columns as $col) {
    if (in_array($col['Field'], ['poster_url', 'poster_path', 'poster'])) {
        $posterColumn = $col['Field'];
        break;
    }
}

if ($posterColumn) {
    $missingPoster = $pdo->query("
        SELECT COUNT(*) FROM movies WHERE $posterColumn IS NULL OR $posterColumn = ''
    ")->fetchColumn();
    $missingPosterPct = $totalMovies > 0 ? round(($missingPoster / $totalMovies) * 100, 2) : 0;
    echo "Records without Poster ($posterColumn): $missingPoster ($missingPosterPct%)\n";
    
    // Sample
    $sampleNoPoster = $pdo->query("
        SELECT id, title, release_year
        FROM movies 
        WHERE $posterColumn IS NULL OR $posterColumn = ''
        LIMIT 5
    ")->fetchAll(PDO::FETCH_ASSOC);
    
    if (count($sampleNoPoster) > 0) {
        echo "\nSample records without poster:\n";
        foreach ($sampleNoPoster as $row) {
            echo sprintf("  ID %s: \"%s\" (%s)\n", $row['id'], $row['title'], $row['release_year'] ?? 'N/A');
        }
    }
} else {
    echo "No poster column found in movies table\n";
}

// =============================================================================
// 7. MISSING RELEASE DATES
// =============================================================================
echo "\n\n📅 MISSING RELEASE DATES\n";
echo str_repeat("-", 80) . "\n";

$missingYear = $pdo->query("
    SELECT COUNT(*) FROM movies WHERE release_year IS NULL
")->fetchColumn();
$missingYearPct = $totalMovies > 0 ? round(($missingYear / $totalMovies) * 100, 2) : 0;
echo "Records without Release Year: $missingYear ($missingYearPct%)\n";

// Check for full release_date column
$hasFullDate = false;
foreach ($columns as $col) {
    if ($col['Field'] === 'release_date') {
        $hasFullDate = true;
        break;
    }
}

if ($hasFullDate) {
    $missingFullDate = $pdo->query("
        SELECT COUNT(*) FROM movies WHERE release_date IS NULL
    ")->fetchColumn();
    echo "Records without Release Date: $missingFullDate\n";
}

// =============================================================================
// 8. MISSING OVERVIEW/DESCRIPTION
// =============================================================================
echo "\n\n📝 MISSING DESCRIPTIONS\n";
echo str_repeat("-", 80) . "\n";

$descColumn = null;
foreach ($columns as $col) {
    if (in_array($col['Field'], ['description', 'overview', 'plot'])) {
        $descColumn = $col['Field'];
        break;
    }
}

if ($descColumn) {
    $missingDesc = $pdo->query("
        SELECT COUNT(*) FROM movies WHERE $descColumn IS NULL OR $descColumn = ''
    ")->fetchColumn();
    $missingDescPct = $totalMovies > 0 ? round(($missingDesc / $totalMovies) * 100, 2) : 0;
    echo "Records without Description ($descColumn): $missingDesc ($missingDescPct%)\n";
} else {
    echo "No description column found\n";
}

// =============================================================================
// 9. BROKEN/NULL YOUTUBE TRAILER URLs
// =============================================================================
echo "\n\n🎥 TRAILER/YOUTUBE URL ANALYSIS\n";
echo str_repeat("-", 80) . "\n";

// Check if trailers table exists
if (in_array('trailers', $tables)) {
    $totalTrailers = $pdo->query("SELECT COUNT(*) FROM trailers")->fetchColumn();
    echo "Total trailers in 'trailers' table: $totalTrailers\n";
    
    // Get trailer column info
    $trailerCols = $pdo->query("DESCRIBE trailers")->fetchAll(PDO::FETCH_ASSOC);
    $hasYoutubeId = false;
    $hasTrailerUrl = false;
    
    foreach ($trailerCols as $col) {
        if ($col['Field'] === 'youtube_id') $hasYoutubeId = true;
        if ($col['Field'] === 'trailer_url') $hasTrailerUrl = true;
    }
    
    if ($hasYoutubeId) {
        $missingYoutubeId = $pdo->query("
            SELECT COUNT(*) FROM trailers WHERE youtube_id IS NULL OR youtube_id = ''
        ")->fetchColumn();
        echo "Trailers without YouTube ID: $missingYoutubeId\n";
        
        // Sample broken trailers
        $sampleBrokenTrailers = $pdo->query("
            SELECT t.id, t.movie_id, t.youtube_id, m.title
            FROM trailers t
            LEFT JOIN movies m ON t.movie_id = m.id
            WHERE t.youtube_id IS NULL OR t.youtube_id = ''
            LIMIT 5
        ")->fetchAll(PDO::FETCH_ASSOC);
        
        if (count($sampleBrokenTrailers) > 0) {
            echo "\nSample trailers without YouTube ID:\n";
            foreach ($sampleBrokenTrailers as $row) {
                echo sprintf("  Trailer ID %s (Movie: %s): youtube_id=%s\n", 
                    $row['id'], 
                    $row['title'] ?? 'Unknown',
                    $row['youtube_id'] ?? 'NULL'
                );
            }
        }
    }
    
    // Movies without any trailers
    $moviesWithoutTrailers = $pdo->query("
        SELECT COUNT(*) FROM movies m
        WHERE NOT EXISTS (
            SELECT 1 FROM trailers t WHERE t.movie_id = m.id
        )
    ")->fetchColumn();
    echo "\nMovies without any trailers: $moviesWithoutTrailers\n";
    
} else {
    echo "No 'trailers' table found\n";
}

// =============================================================================
// 10. MISSING STREAMING PROVIDER INFO
// =============================================================================
echo "\n\n📺 STREAMING PROVIDER ANALYSIS\n";
echo str_repeat("-", 80) . "\n";

if (in_array('streaming_platforms', $tables) && in_array('movie_streaming_platforms', $tables)) {
    $totalPlatforms = $pdo->query("SELECT COUNT(*) FROM streaming_platforms")->fetchColumn();
    echo "Total streaming platforms: $totalPlatforms\n";
    
    // List platforms
    $platforms = $pdo->query("
        SELECT id, name, display_name FROM streaming_platforms ORDER BY id
    ")->fetchAll(PDO::FETCH_ASSOC);
    
    echo "\nAvailable platforms:\n";
    foreach ($platforms as $p) {
        echo sprintf("  ID %s: %s (%s)\n", $p['id'], $p['display_name'] ?? $p['name'], $p['name']);
    }
    
    // Movies with platform data
    $moviesWithPlatforms = $pdo->query("
        SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms
    ")->fetchColumn();
    $moviesWithoutPlatforms = $totalMovies - $moviesWithPlatforms;
    $platformCoverage = $totalMovies > 0 ? round(($moviesWithPlatforms / $totalMovies) * 100, 2) : 0;
    
    echo "\nMovies with streaming data: $moviesWithPlatforms ($platformCoverage%)\n";
    echo "Movies without streaming data: $moviesWithoutPlatforms\n";
    
    // Movies by platform
    $platformCounts = $pdo->query("
        SELECT 
            sp.display_name,
            COUNT(*) as movie_count
        FROM streaming_platforms sp
        JOIN movie_streaming_platforms msp ON sp.id = msp.platform_id
        WHERE msp.is_available = TRUE
        GROUP BY sp.id
        ORDER BY movie_count DESC
    ")->fetchAll(PDO::FETCH_ASSOC);
    
    echo "\nMovies available by platform:\n";
    foreach ($platformCounts as $row) {
        echo sprintf("  %-20s: %s movies\n", $row['display_name'], $row['movie_count']);
    }
    
} else {
    echo "Streaming platform tables not found\n";
}

// =============================================================================
// 11. DUPLICATE ENTRIES
// =============================================================================
echo "\n\n🔍 DUPLICATE ENTRIES\n";
echo str_repeat("-", 80) . "\n";

$duplicates = $pdo->query("
    SELECT title, release_year, COUNT(*) as count
    FROM movies
    GROUP BY title, release_year
    HAVING count > 1
    ORDER BY count DESC
    LIMIT 10
")->fetchAll(PDO::FETCH_ASSOC);

if (count($duplicates) > 0) {
    echo "Duplicate titles found (same title + year):\n";
    foreach ($duplicates as $dup) {
        echo sprintf("  \"%s\" (%s): %s copies\n", 
            $dup['title'], 
            $dup['release_year'] ?? 'N/A',
            $dup['count']
        );
    }
} else {
    echo "No duplicate titles found\n";
}

// Check for duplicate TMDB IDs
$dupTmdb = $pdo->query("
    SELECT tmdb_id, COUNT(*) as count
    FROM movies
    WHERE tmdb_id IS NOT NULL
    GROUP BY tmdb_id
    HAVING count > 1
    LIMIT 10
")->fetchAll(PDO::FETCH_ASSOC);

if (count($dupTmdb) > 0) {
    echo "\nDuplicate TMDB IDs found:\n";
    foreach ($dupTmdb as $dup) {
        echo "  TMDB ID " . $dup['tmdb_id'] . ": " . $dup['count'] . " copies\n";
    }
}

// =============================================================================
// 12. INVALID DATA
// =============================================================================
echo "\n\n⚠️ INVALID DATA CHECKS\n";
echo str_repeat("-", 80) . "\n";

// Invalid years (before 1900 or more than 5 years in future)
$currentYear = date('Y');
$invalidYears = $pdo->query("
    SELECT COUNT(*) FROM movies 
    WHERE release_year IS NOT NULL 
    AND (release_year < 1900 OR release_year > " . ($currentYear + 5) . ")
")->fetchColumn();
echo "Movies with invalid release years: $invalidYears\n";

if ($invalidYears > 0) {
    $sampleInvalidYears = $pdo->query("
        SELECT id, title, release_year
        FROM movies
        WHERE release_year IS NOT NULL 
        AND (release_year < 1900 OR release_year > " . ($currentYear + 5) . ")
        LIMIT 5
    ")->fetchAll(PDO::FETCH_ASSOC);
    
    echo "\nSample invalid years:\n";
    foreach ($sampleInvalidYears as $row) {
        echo sprintf("  ID %s: \"%s\" - Year: %s\n", $row['id'], $row['title'], $row['release_year']);
    }
}

// Invalid ratings (outside 0-10 range)
$invalidRatings = $pdo->query("
    SELECT COUNT(*) FROM movies 
    WHERE imdb_rating IS NOT NULL 
    AND (imdb_rating < 0 OR imdb_rating > 10)
")->fetchColumn();
echo "\nMovies with invalid ratings: $invalidRatings\n";

// =============================================================================
// 13. SUMMARY
// =============================================================================
echo "\n\n";
echo "================================================================================\n";
echo "                              SUMMARY REPORT\n";
echo "================================================================================\n\n";

echo "Table: movies\n";
echo "Total Rows: " . number_format($totalMovies) . "\n\n";

echo "Missing Data Counts:\n";
echo "  - No TMDB ID:           $missingTmdb records\n";
echo "  - No IMDB ID:           $missingImdb records\n";
echo "  - No Rating:            $missingRating records\n";
echo "  - No Poster:            " . ($missingPoster ?? 'N/A') . " records\n";
echo "  - No Release Year:      $missingYear records\n";
echo "  - No Description:       " . ($missingDesc ?? 'N/A') . " records\n";
echo "  - Broken YouTube URL:   " . ($missingYoutubeId ?? 'N/A') . " records\n";
echo "  - No Streaming Data:    " . ($moviesWithoutPlatforms ?? 'N/A') . " records\n";
echo "  - Invalid Years:        $invalidYears records\n";
echo "  - Duplicate Titles:     " . count($duplicates) . " groups\n";

// =============================================================================
// 14. SQL QUERIES USED
// =============================================================================
echo "\n\n";
echo "================================================================================\n";
echo "                         SQL QUERIES USED\n";
echo "================================================================================\n\n";

$queries = [
    "Table Structure" => "DESCRIBE movies",
    "Total Count" => "SELECT COUNT(*) FROM movies",
    "Missing TMDB IDs" => "SELECT COUNT(*) FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''",
    "Missing IMDB IDs" => "SELECT COUNT(*) FROM movies WHERE imdb_id IS NULL OR imdb_id = ''",
    "Missing Ratings" => "SELECT COUNT(*) FROM movies WHERE imdb_rating IS NULL",
    "Missing Posters" => "SELECT COUNT(*) FROM movies WHERE poster_url IS NULL OR poster_url = ''",
    "Missing Release Year" => "SELECT COUNT(*) FROM movies WHERE release_year IS NULL",
    "Missing Descriptions" => "SELECT COUNT(*) FROM movies WHERE description IS NULL OR description = ''",
    "Broken YouTube IDs" => "SELECT COUNT(*) FROM trailers WHERE youtube_id IS NULL OR youtube_id = ''",
    "Movies w/o Trailers" => "SELECT COUNT(*) FROM movies m WHERE NOT EXISTS (SELECT 1 FROM trailers t WHERE t.movie_id = m.id)",
    "Duplicate Titles" => "SELECT title, release_year, COUNT(*) as count FROM movies GROUP BY title, release_year HAVING count > 1",
    "Invalid Years" => "SELECT COUNT(*) FROM movies WHERE release_year IS NOT NULL AND (release_year < 1900 OR release_year > YEAR(CURDATE()) + 5)",
];

foreach ($queries as $name => $query) {
    echo "-- $name\n$query;\n\n";
}

echo "================================================================================\n";
echo "                         END OF VALIDATION REPORT\n";
echo "================================================================================\n";

// Output as JSON for programmatic access
echo "\n\n--- JSON DATA BELOW ---\n";
$report = [
    'timestamp' => date('Y-m-d H:i:s'),
    'database' => $dbname,
    'table' => 'movies',
    'total_rows' => (int)$totalMovies,
    'missing_data' => [
        'tmdb_id' => (int)$missingTmdb,
        'imdb_id' => (int)$missingImdb,
        'rating' => (int)$missingRating,
        'poster' => isset($missingPoster) ? (int)$missingPoster : null,
        'release_year' => (int)$missingYear,
        'description' => isset($missingDesc) ? (int)$missingDesc : null,
        'youtube_trailers' => isset($missingYoutubeId) ? (int)$missingYoutubeId : null,
        'movies_without_trailers' => isset($moviesWithoutTrailers) ? (int)$moviesWithoutTrailers : null,
        'streaming_data' => isset($moviesWithoutPlatforms) ? (int)$moviesWithoutPlatforms : null,
    ],
    'data_quality' => [
        'invalid_years' => (int)$invalidYears,
        'duplicate_title_groups' => count($duplicates),
        'invalid_ratings' => (int)$invalidRatings,
    ],
    'tables' => $tables,
];
echo json_encode($report, JSON_PRETTY_PRINT);
?>
