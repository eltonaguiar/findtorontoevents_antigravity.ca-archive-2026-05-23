<?php
/**
 * Fix unreliable ratings by hiding ratings with low vote counts
 * Sets imdb_rating to NULL when vote_count < 10
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$pdo = getDbConnection();

$minVotes = isset($_GET['min_votes']) ? (int)$_GET['min_votes'] : 10;

echo "=== Fix Unreliable Ratings ===\n\n";
echo "Minimum votes required: $minVotes\n\n";

// Find movies with unreliable ratings
$stmt = $pdo->query("
    SELECT COUNT(*) as count
    FROM movies
    WHERE imdb_rating IS NOT NULL
    AND vote_count > 0
    AND vote_count < $minVotes
");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$count = $result['count'];

echo "Movies with ratings but < $minVotes votes: $count\n\n";

if ($count > 0) {
    // Show examples
    echo "Examples of unreliable ratings:\n";
    $stmt = $pdo->query("
        SELECT id, title, imdb_rating, vote_count
        FROM movies
        WHERE imdb_rating IS NOT NULL
        AND vote_count > 0
        AND vote_count < $minVotes
        ORDER BY vote_count ASC
        LIMIT 10
    ");
    while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
        echo "  [{$row['id']}] {$row['title']} - Rating: {$row['imdb_rating']} (votes: {$row['vote_count']})\n";
    }
    echo "\n";

    // Ask for confirmation (bypass with ?confirm=1)
    if (!isset($_GET['confirm'])) {
        echo "⚠️  Add ?confirm=1 to proceed with hiding these ratings\n";
        exit;
    }

    // Update: set imdb_rating to NULL for unreliable ratings
    echo "Hiding unreliable ratings...\n";
    $stmt = $pdo->exec("
        UPDATE movies
        SET imdb_rating = NULL
        WHERE imdb_rating IS NOT NULL
        AND vote_count > 0
        AND vote_count < $minVotes
    ");

    echo "✅ Hidden $stmt unreliable ratings\n";
    echo "\nThese movies will show no rating instead of unreliable ratings.\n";
} else {
    echo "✅ No unreliable ratings found!\n";
}

echo "\nDone!\n";
?>
