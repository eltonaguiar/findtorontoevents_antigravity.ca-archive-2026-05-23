<?php
/**
 * Fix IMDB ratings that are defaulting to 10.0
 * Fetches real ratings from OMDB API
 *
 * Usage: fix-imdb-ratings.php?limit=20&fix=1
 */
header('Content-Type: text/plain; charset=utf-8');
require_once 'db-config.php';

$OMDB_API_KEY = '6c1778f8'; // OMDB API key
$limit = isset($_GET['limit']) ? intval($_GET['limit']) : 20;
$fix = isset($_GET['fix']) ? true : false; // Set fix=1 to actually update database

$pdo = getDbConnection();

echo "=== IMDB RATING FIX UTILITY ===\n\n";
echo "Mode: " . ($fix ? "FIX (will update database)" : "AUDIT ONLY") . "\n";
echo "Limit: $limit entries\n\n";

// Find movies with rating = 10.0 or NULL that have IMDB IDs
$stmt = $pdo->prepare("
    SELECT id, title, type, release_year, imdb_rating, imdb_id, tmdb_id
    FROM movies
    WHERE (imdb_rating = 10.0 OR imdb_rating IS NULL)
      AND imdb_id IS NOT NULL
      AND imdb_id != ''
    ORDER BY created_at DESC
    LIMIT :limit
");
$stmt->bindValue(':limit', $limit, PDO::PARAM_INT);
$stmt->execute();

$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

echo "Found " . count($movies) . " movies with suspicious ratings and IMDB IDs\n\n";

$updated = 0;
$failed = 0;

foreach ($movies as $movie) {
    echo "[{$movie['id']}] {$movie['title']} ({$movie['release_year']})\n";
    echo "  Current rating: " . ($movie['imdb_rating'] ?? 'NULL') . "\n";
    echo "  IMDB ID: {$movie['imdb_id']}\n";

    // Fetch from OMDB
    $url = "http://www.omdbapi.com/?i={$movie['imdb_id']}&apikey=$OMDB_API_KEY";

    $ch = curl_init($url);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 5);
    $response = curl_exec($ch);
    curl_close($ch);

    if ($response) {
        $data = json_decode($response, true);

        if (isset($data['Response']) && $data['Response'] === 'True') {
            $real_rating = isset($data['imdbRating']) && $data['imdbRating'] !== 'N/A'
                ? floatval($data['imdbRating'])
                : null;

            $votes = isset($data['imdbVotes']) && $data['imdbVotes'] !== 'N/A'
                ? intval(str_replace(',', '', $data['imdbVotes']))
                : null;

            if ($real_rating !== null) {
                echo "  ✅ OMDB rating: $real_rating (votes: $votes)\n";

                if ($fix) {
                    try {
                        $updateStmt = $pdo->prepare("
                            UPDATE movies
                            SET imdb_rating = :rating,
                                vote_count = :votes,
                                updated_at = NOW()
                            WHERE id = :id
                        ");

                        $updateStmt->execute([
                            ':rating' => $real_rating,
                            ':votes' => $votes,
                            ':id' => $movie['id']
                        ]);

                        echo "  💾 Database updated\n";
                        $updated++;
                    } catch (Exception $e) {
                        echo "  ❌ Update failed: {$e->getMessage()}\n";
                        $failed++;
                    }
                } else {
                    echo "  ℹ️  Would update (run with ?fix=1 to apply)\n";
                }
            } else {
                echo "  ⚠️  No rating available on IMDB\n";
            }
        } else {
            echo "  ❌ OMDB API error: " . ($data['Error'] ?? 'Unknown') . "\n";
            $failed++;
        }
    } else {
        echo "  ❌ Failed to fetch from OMDB\n";
        $failed++;
    }

    echo "\n";

    // Rate limiting
    usleep(100000); // 0.1 second delay
}

echo "=== SUMMARY ===\n";
echo "Processed: " . count($movies) . " movies\n";
if ($fix) {
    echo "Updated: $updated\n";
    echo "Failed: $failed\n";
} else {
    echo "Run with ?fix=1 to actually update the database\n";
}
?>
