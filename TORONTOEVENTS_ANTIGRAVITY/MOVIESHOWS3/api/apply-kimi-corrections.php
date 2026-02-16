<?php
/**
 * Apply Kimi Agent validation corrections
 * Fixes IMDB ratings and IMDB IDs based on real IMDB data verification
 *
 * Auth: ?key=imdb_scrape_2026
 */
header('Content-Type: text/plain; charset=utf-8');

if (!isset($_GET['key']) || $_GET['key'] !== 'imdb_scrape_2026') {
    die("❌ Access denied. Use ?key=imdb_scrape_2026\n");
}

require_once 'db-config.php';

$pdo = getDbConnection();

echo "=== Applying Kimi Agent Data Corrections ===\n\n";

// Corrections from Kimi Agent validation (movie_corrections.csv)
$corrections = array(
    array('id' => 100, 'title' => 'Game of Thrones', 'rating' => 9.2, 'imdb_id' => 'tt0944947'),
    array('id' => 9, 'title' => 'Wonder Man', 'rating' => 7.6, 'imdb_id' => 'tt21066182'),
    array('id' => 4, 'title' => 'A Knight of the Seven Kingdoms', 'rating' => 8.8, 'imdb_id' => 'tt27497448'),
    array('id' => 3, 'title' => 'The Lord of the Rings: The Two Towers', 'rating' => 8.8, 'imdb_id' => 'tt0167261'),
    array('id' => 11, 'title' => 'Send Help', 'rating' => 7.2, 'imdb_id' => 'tt8036976'),
    array('id' => 102, 'title' => 'Supernatural', 'rating' => 8.4, 'imdb_id' => 'tt0460681'),
    array('id' => 1, 'title' => 'Sentenced to Be a Hero', 'rating' => 9.0, 'imdb_id' => 'tt32536168'),
    array('id' => 239, 'title' => 'Once Upon a Time in Hollywood', 'rating' => 7.6, 'imdb_id' => 'tt7131622'),
    array('id' => 236, 'title' => 'Ford v Ferrari', 'rating' => 8.1, 'imdb_id' => 'tt1950186'),
    array('id' => 238, 'title' => 'Knives Out', 'rating' => 7.9, 'imdb_id' => 'tt8946378'),
    array('id' => 99, 'title' => 'Late Night with Seth Meyers', 'rating' => 5.3, 'imdb_id' => 'tt3513388'),
    array('id' => 98, 'title' => 'The Tonight Show Starring Jimmy Fallon', 'rating' => 5.9, 'imdb_id' => 'tt3444938'),
    array('id' => 101, 'title' => 'Death in Paradise', 'rating' => 7.5, 'imdb_id' => 'tt1888075'),
    array('id' => 235, 'title' => '1917', 'rating' => 8.2, 'imdb_id' => 'tt8579674'),
    array('id' => 237, 'title' => 'The Witcher', 'rating' => 7.9, 'imdb_id' => 'tt5180504'),
    array('id' => 5, 'title' => 'Steal', 'rating' => 7.0, 'imdb_id' => 'tt32499731'),
    array('id' => 13, 'title' => 'Primate', 'rating' => 5.9, 'imdb_id' => 'tt33028778'),
    array('id' => 8, 'title' => 'Dracula', 'rating' => 6.2, 'imdb_id' => 'tt31434030'),
    array('id' => 6, 'title' => 'Shelter', 'rating' => 6.5, 'imdb_id' => 'tt32357218'),
    array('id' => 15, 'title' => 'Return to Silent Hill', 'rating' => 4.1, 'imdb_id' => 'tt22868010'),
    array('id' => 12, 'title' => 'Greenland 2: Migration', 'rating' => 5.3, 'imdb_id' => 'tt14850054'),
    array('id' => 2, 'title' => 'The Pendragon Cycle: Rise of the Merlin', 'rating' => 6.1, 'imdb_id' => 'tt23734948'),
);

$updated = 0;
$skipped = 0;

foreach ($corrections as $correction) {
    echo "[{$correction['id']}] {$correction['title']}\n";

    // Check if movie exists
    $stmt = $pdo->prepare("SELECT imdb_rating, imdb_id FROM movies WHERE id = ?");
    $stmt->execute(array($correction['id']));
    $movie = $stmt->fetch(PDO::FETCH_ASSOC);

    if (!$movie) {
        echo "  ⚠️  Movie not found in database\n\n";
        $skipped++;
        continue;
    }

    $oldRating = $movie['imdb_rating'];
    $oldImdbId = $movie['imdb_id'];

    // Update rating and IMDB ID
    $stmt = $pdo->prepare("UPDATE movies SET imdb_rating = ?, imdb_id = ? WHERE id = ?");
    $stmt->execute(array($correction['rating'], $correction['imdb_id'], $correction['id']));

    echo "  Old: Rating=$oldRating, IMDB=$oldImdbId\n";
    echo "  New: Rating={$correction['rating']}, IMDB={$correction['imdb_id']}\n";
    echo "  ✅ Updated\n\n";

    $updated++;
}

echo "====================================\n";
echo "SUMMARY: $updated updated, $skipped skipped\n";
echo "Done!\n";
?>
