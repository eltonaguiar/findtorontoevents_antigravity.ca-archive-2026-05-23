<?php
/**
 * Fix "The Wrecking Crew" Provider Data and IMDB Ratings
 *
 * Objectives:
 * 1. Add Prime Video (provider_id=9) to both ID 14 and ID 280
 * 2. Fetch and update correct IMDB rating from TMDB
 * 3. Verify both entries have proper trailer and provider data
 *
 * Database: ejaguiar1_tvmoviestrailers
 * Tables: movies, streaming_providers, trailers
 */

header('Content-Type: text/plain; charset=utf-8');
set_time_limit(300);

require_once 'db-config.php';

define('TMDB_API_KEY', 'b84ff7bfe35ffad8779b77bcbbda317f');

$pdo = getDbConnection();
if (!$pdo) {
    die("ERROR: Database connection failed\n");
}

echo "=== Fixing 'The Wrecking Crew' Provider Data ===\n";
echo "Started: " . date('Y-m-d H:i:s') . "\n\n";

// Step 1: Get both Wrecking Crew entries
echo "--- Step 1: Fetching Current Data ---\n";
$stmt = $pdo->prepare("
    SELECT
        m.id,
        m.title,
        m.type,
        m.imdb_id,
        m.tmdb_id,
        m.release_year,
        m.imdb_rating,
        m.vote_count,
        COUNT(t.id) as trailer_count,
        GROUP_CONCAT(sp.provider_name SEPARATOR ', ') as current_providers
    FROM movies m
    LEFT JOIN trailers t ON m.id = t.movie_id AND t.is_active = TRUE
    LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
    WHERE m.title = 'The Wrecking Crew'
    GROUP BY m.id
    ORDER BY m.id ASC
");
$stmt->execute();
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

if (empty($movies)) {
    die("ERROR: 'The Wrecking Crew' not found in database\n");
}

echo "Found " . count($movies) . " entries for 'The Wrecking Crew':\n\n";

foreach ($movies as $movie) {
    echo "  [ID {$movie['id']}] {$movie['title']}\n";
    echo "    TMDB ID: " . ($movie['tmdb_id'] ?: 'NULL') . "\n";
    echo "    IMDb ID: " . ($movie['imdb_id'] ?: 'NULL') . "\n";
    echo "    Release Year: {$movie['release_year']}\n";
    echo "    Current Rating: " . ($movie['imdb_rating'] ?: 'NULL') . "\n";
    echo "    Vote Count: " . ($movie['vote_count'] ?: '0') . "\n";
    echo "    Trailers: {$movie['trailer_count']}\n";
    echo "    Current Providers: " . ($movie['current_providers'] ?: '(none)') . "\n\n";
}

// Step 2: Fetch correct IMDB rating from TMDB for ID 280 (the one with correct TMDB ID)
echo "--- Step 2: Fetching Correct IMDB Rating from TMDB ---\n";
$correctRating = null;
$correctVoteCount = null;

$tmdbEntry = null;
foreach ($movies as $m) {
    if ($m['tmdb_id']) {
        $tmdbEntry = $m;
        break;
    }
}

if ($tmdbEntry && $tmdbEntry['tmdb_id']) {
    $tmdbId = $tmdbEntry['tmdb_id'];
    $detailType = $tmdbEntry['type'] === 'tv' ? 'tv' : 'movie';

    $url = "https://api.themoviedb.org/3/{$detailType}/{$tmdbId}?api_key=" . TMDB_API_KEY;

    $ch = curl_init();
    curl_setopt_array($ch, array(
        CURLOPT_URL => $url,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 10,
        CURLOPT_SSL_VERIFYPEER => false
    ));
    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($httpCode === 200) {
        $data = json_decode($response, true);
        if ($data && isset($data['vote_average'])) {
            $correctRating = round($data['vote_average'], 1);
            $correctVoteCount = isset($data['vote_count']) ? (int)$data['vote_count'] : 0;
            echo "✓ Retrieved from TMDB ID {$tmdbId}:\n";
            echo "  Rating: {$correctRating}\n";
            echo "  Vote Count: {$correctVoteCount}\n\n";
        }
    } else {
        echo "✗ Failed to fetch TMDB data (HTTP {$httpCode})\n\n";
    }
}

// Step 3: Update IMDB ratings for both entries
echo "--- Step 3: Updating IMDB Ratings ---\n";
if ($correctRating !== null) {
    foreach ($movies as $movie) {
        $stmt = $pdo->prepare("
            UPDATE movies
            SET imdb_rating = ?, vote_count = ?
            WHERE id = ?
        ");
        $stmt->execute(array($correctRating, $correctVoteCount, $movie['id']));
        echo "✓ Updated ID {$movie['id']}: rating = {$correctRating}, vote_count = {$correctVoteCount}\n";
    }
    echo "\n";
} else {
    echo "⚠ Skipping rating update - could not fetch from TMDB\n\n";
}

// Step 4: Add Prime Video to both entries
echo "--- Step 4: Adding Prime Video Provider ---\n";
foreach ($movies as $movie) {
    // Check if Prime Video already exists
    $checkStmt = $pdo->prepare("
        SELECT id FROM streaming_providers
        WHERE movie_id = ? AND provider_id = '9' AND is_active = 1
    ");
    $checkStmt->execute(array($movie['id']));

    if ($checkStmt->fetch()) {
        echo "✓ ID {$movie['id']}: Prime Video already exists (skipped)\n";
    } else {
        // Insert Prime Video
        try {
            $insertStmt = $pdo->prepare("
                INSERT INTO streaming_providers
                (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
                VALUES (?, '9', 'Prime Video', 'https://image.tmdb.org/t/p/original/68MNrwlkpF7WnIZVQdl1E39UNU5.jpg', 2, 1)
            ");
            $insertStmt->execute(array($movie['id']));
            echo "✓ ID {$movie['id']}: Added Prime Video (priority 2)\n";
        } catch (PDOException $e) {
            echo "✗ ID {$movie['id']}: Failed to add Prime Video - " . $e->getMessage() . "\n";
        }
    }
}
echo "\n";

// Step 5: Verify final state
echo "--- Step 5: Verifying Final State ---\n";
$stmt = $pdo->prepare("
    SELECT
        m.id,
        m.title,
        m.imdb_rating,
        m.vote_count,
        COUNT(t.id) as trailer_count,
        GROUP_CONCAT(sp.provider_name SEPARATOR ', ') as providers
    FROM movies m
    LEFT JOIN trailers t ON m.id = t.movie_id AND t.is_active = TRUE
    LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
    WHERE m.title = 'The Wrecking Crew'
    GROUP BY m.id
    ORDER BY m.id ASC
");
$stmt->execute();
$finalMovies = $stmt->fetchAll(PDO::FETCH_ASSOC);

foreach ($finalMovies as $movie) {
    echo "  [ID {$movie['id']}] {$movie['title']}\n";
    echo "    Rating: " . ($movie['imdb_rating'] ?: 'NULL') . " (votes: {$movie['vote_count']})\n";
    echo "    Trailers: {$movie['trailer_count']}\n";
    echo "    Providers: " . ($movie['providers'] ?: '(none)') . "\n";
    if (strpos($movie['providers'], 'Prime Video') !== false) {
        echo "    ✓ Prime Video confirmed\n";
    } else {
        echo "    ✗ Prime Video NOT FOUND\n";
    }
    echo "\n";
}

echo "=== Complete ===\n";
echo "Completed: " . date('Y-m-d H:i:s') . "\n";
?>
