<?php
/**
 * Migration: Add vote_count column and populate from TMDB
 */
header('Content-Type: text/plain');
set_time_limit(600);

require_once 'db-config.php';

$pdo = getDbConnection();

echo "=== Migration: Add vote_count Column ===\n\n";

// Step 1: Add column if it doesn't exist
echo "Step 1: Adding vote_count column...\n";
try {
    $pdo->exec("ALTER TABLE movies ADD COLUMN vote_count INT DEFAULT 0 COMMENT 'Number of votes for rating'");
    echo "✅ Column added successfully\n\n";
} catch (PDOException $e) {
    if (strpos($e->getMessage(), 'Duplicate column') !== false) {
        echo "ℹ️  Column already exists\n\n";
    } else {
        die("❌ Error: " . $e->getMessage() . "\n");
    }
}

// Step 2: Add index
echo "Step 2: Adding index...\n";
try {
    $pdo->exec("CREATE INDEX idx_vote_count ON movies(vote_count)");
    echo "✅ Index added successfully\n\n";
} catch (PDOException $e) {
    if (strpos($e->getMessage(), 'Duplicate key') !== false) {
        echo "ℹ️  Index already exists\n\n";
    } else {
        echo "⚠️  Warning: " . $e->getMessage() . "\n\n";
    }
}

// Step 3: Update vote counts from TMDB for movies with ratings but no vote count
echo "Step 3: Updating vote counts from TMDB...\n";

$stmt = $pdo->query("
    SELECT id, tmdb_id, type
    FROM movies
    WHERE (vote_count IS NULL OR vote_count = 0)
    AND tmdb_id IS NOT NULL
    AND imdb_rating IS NOT NULL
    LIMIT 100
");
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

echo "Found " . count($movies) . " movies to update\n\n";

$updated = 0;
$apiKey = 'b84ff7bfe35ffad8779b77bcbbda317f';

foreach ($movies as $movie) {
    $contentType = ($movie['type'] === 'tv') ? 'tv' : 'movie';
    $url = "https://api.themoviedb.org/3/{$contentType}/{$movie['tmdb_id']}?api_key={$apiKey}";

    $ch = curl_init($url);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 10);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    $response = curl_exec($ch);
    curl_close($ch);

    if ($response) {
        $data = json_decode($response, true);
        if (isset($data['vote_count'])) {
            $voteCount = (int)$data['vote_count'];

            $updateStmt = $pdo->prepare("UPDATE movies SET vote_count = ? WHERE id = ?");
            $updateStmt->execute(array($voteCount, $movie['id']));

            $updated++;
            echo "[{$movie['id']}] Updated with vote_count: $voteCount\n";
        }
    }

    usleep(250000); // Rate limiting
}

echo "\n=== Summary ===\n";
echo "Updated: $updated movies\n";
echo "Migration complete!\n";
?>
