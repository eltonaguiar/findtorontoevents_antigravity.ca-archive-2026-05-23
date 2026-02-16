<?php
/**
 * Audit Script: Find duplicate entries with missing provider data
 *
 * Identifies all duplicate movie entries and checks for:
 * 1. Missing provider data (at least one entry missing providers)
 * 2. Mismatched IMDB ratings between duplicates
 * 3. Incomplete trailers (one entry with trailer, other without)
 *
 * Database: ejaguiar1_tvmoviestrailers
 */

header('Content-Type: text/plain; charset=utf-8');
set_time_limit(300);

require_once 'db-config.php';

$pdo = getDbConnection();
if (!$pdo) {
    die("ERROR: Database connection failed\n");
}

echo "=== Duplicate Entries Audit ===\n";
echo "Scanning for missing provider data and data inconsistencies\n";
echo "Started: " . date('Y-m-d H:i:s') . "\n\n";

// Find all duplicate titles
$stmt = $pdo->query("
    SELECT title, COUNT(*) as count
    FROM movies
    GROUP BY title
    HAVING COUNT(*) > 1
    ORDER BY count DESC
");
$duplicates = $stmt->fetchAll(PDO::FETCH_ASSOC);

echo "Found " . count($duplicates) . " titles with duplicate entries\n\n";

$issueCount = 0;

foreach ($duplicates as $dup) {
    echo "=== " . $dup['title'] . " (" . $dup['count'] . " entries) ===\n";

    // Get all entries for this title
    $titleStmt = $pdo->prepare("
        SELECT
            m.id,
            m.imdb_id,
            m.tmdb_id,
            m.release_year,
            m.imdb_rating,
            m.vote_count,
            COUNT(DISTINCT t.id) as trailer_count,
            GROUP_CONCAT(DISTINCT sp.provider_name SEPARATOR ', ') as providers,
            GROUP_CONCAT(DISTINCT sp.provider_id SEPARATOR ', ') as provider_ids
        FROM movies m
        LEFT JOIN trailers t ON m.id = t.movie_id AND t.is_active = TRUE
        LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
        WHERE m.title = ?
        GROUP BY m.id
        ORDER BY m.id ASC
    ");
    $titleStmt->execute(array($dup['title']));
    $entries = $titleStmt->fetchAll(PDO::FETCH_ASSOC);

    // Check for issues
    $hasIssues = false;
    $issues = array();

    // Check for missing providers
    $providersPerEntry = array_map(function($e) { return $e['providers'] ? count(explode(',', $e['providers'])) : 0; }, $entries);
    $hasProviders = array_filter($providersPerEntry, function($c) { return $c > 0; });

    if (count($hasProviders) > 0 && count($hasProviders) < count($entries)) {
        $hasIssues = true;
        $issues[] = "PARTIAL PROVIDER DATA - Some entries missing providers";
    } else if (count($hasProviders) == 0) {
        $hasIssues = true;
        $issues[] = "NO PROVIDER DATA - All entries missing providers";
    }

    // Check for mismatched ratings
    $ratings = array_unique(array_map(function($e) { return $e['imdb_rating']; }, $entries));
    if (count($ratings) > 1 && in_array(null, $ratings)) {
        $hasIssues = true;
        $issues[] = "MISMATCHED RATINGS - Some entries missing IMDB rating";
    }

    // Check for incomplete trailers
    $trailerCounts = array_unique(array_map(function($e) { return (int)$e['trailer_count']; }, $entries));
    if (count($trailerCounts) > 1) {
        $hasIssues = true;
        $issues[] = "INCOMPLETE TRAILERS - Entries have different trailer counts";
    }

    if ($hasIssues) {
        $issueCount++;
        foreach ($issues as $issue) {
            echo "  ⚠ $issue\n";
        }
        echo "\n";

        foreach ($entries as $entry) {
            echo "    [ID {$entry['id']}]\n";
            echo "      TMDB ID: " . ($entry['tmdb_id'] ?: 'NULL') . "\n";
            echo "      IMDb ID: " . ($entry['imdb_id'] ?: 'NULL') . "\n";
            echo "      Year: {$entry['release_year']}\n";
            echo "      Rating: " . ($entry['imdb_rating'] ?: 'NULL') . " (votes: " . ($entry['vote_count'] ?: '0') . ")\n";
            echo "      Trailers: {$entry['trailer_count']}\n";
            echo "      Providers: " . ($entry['providers'] ?: '(none)') . "\n";
            echo "\n";
        }
    } else {
        echo "  ✓ All entries consistent\n\n";
    }
}

echo "\n=== Summary ===\n";
echo "Total duplicates with issues: $issueCount\n";
echo "Completed: " . date('Y-m-d H:i:s') . "\n";
?>
