<?php
/**
 * Manually update vote count for Teddy Told Me To and hide unreliable rating
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$pdo = getDbConnection();

echo "Updating Teddy Told Me To...\n\n";

// Update vote count to 1 (from TMDB)
$pdo->exec("UPDATE movies SET vote_count = 1 WHERE id = 3321");
echo "✅ Set vote_count = 1\n";

// Hide the unreliable rating
$pdo->exec("UPDATE movies SET imdb_rating = NULL WHERE id = 3321");
echo "✅ Hidden unreliable rating (was 10.0)\n\n";

// Verify
$stmt = $pdo->query("SELECT id, title, imdb_rating, vote_count FROM movies WHERE id = 3321");
$row = $stmt->fetch(PDO::FETCH_ASSOC);

echo "Current state:\n";
echo "  Title: {$row['title']}\n";
echo "  Rating: " . ($row['imdb_rating'] ? $row['imdb_rating'] : 'NULL (hidden)') . "\n";
echo "  Vote Count: {$row['vote_count']}\n";

echo "\nDone! Movie will now show NO rating instead of unreliable 10.0\n";
?>
