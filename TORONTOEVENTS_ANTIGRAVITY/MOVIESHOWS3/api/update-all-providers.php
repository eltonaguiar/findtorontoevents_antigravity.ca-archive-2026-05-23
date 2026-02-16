<?php
/**
 * Comprehensive Provider Update Script
 * Runs both TMDB and YouTube scrapers to update all streaming providers
 *
 * Usage: update-all-providers.php?batch_size=1000&mode=tmdb|youtube|both
 */
set_time_limit(0); // No timeout
header('Content-Type: text/plain; charset=utf-8');

$mode = isset($_GET['mode']) ? $_GET['mode'] : 'both';
$batchSize = isset($_GET['batch_size']) ? min((int)$_GET['batch_size'], 2000) : 1000;

echo "=== Comprehensive Provider Update ===\n";
echo "Mode: $mode\n";
echo "Batch Size: $batchSize\n";
echo "Started: " . date('Y-m-d H:i:s T') . "\n\n";

$tmdbUpdates = 0;
$youtubeUpdates = 0;

// Run TMDB updates
if ($mode === 'tmdb' || $mode === 'both') {
    echo "--- TMDB Provider Updates ---\n";

    require_once 'db-config.php';
    $pdo = getDbConnection();

    // Get total count
    $stmt = $pdo->query("SELECT COUNT(*) as total FROM movies");
    $total = $stmt->fetch(PDO::FETCH_ASSOC)['total'];

    $offset = 0;
    while ($offset < $total) {
        echo "Batch: $offset - " . ($offset + $batchSize) . " / $total\n";

        $url = "https://findtorontoevents.ca/MOVIESHOWS3/api/run-provider-update.php?limit=$batchSize&offset=$offset";

        $ch = curl_init($url);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 600);
        curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
        $response = curl_exec($ch);
        curl_close($ch);

        // Count successful updates in response
        $count = substr_count($response, 'OK (');
        $tmdbUpdates += $count;
        echo "  Tagged: $count\n";

        $offset += $batchSize;

        // Brief pause between batches
        sleep(2);
    }

    echo "Total TMDB updates: $tmdbUpdates\n\n";
}

// Run YouTube updates
if ($mode === 'youtube' || $mode === 'both') {
    echo "--- YouTube Trailer Scraper ---\n";

    if (!isset($pdo)) {
        require_once 'db-config.php';
        $pdo = getDbConnection();
    }

    // Get count of movies with trailers
    $stmt = $pdo->query("
        SELECT COUNT(DISTINCT m.id) as total
        FROM movies m
        INNER JOIN trailers t ON m.id = t.movie_id
        WHERE t.youtube_id IS NOT NULL AND t.youtube_id != ''
    ");
    $total = $stmt->fetch(PDO::FETCH_ASSOC)['total'];

    $offset = 0;
    $ytBatchSize = 200; // Smaller batches for YouTube API quota

    while ($offset < $total) {
        echo "Batch: $offset - " . ($offset + $ytBatchSize) . " / $total\n";

        $url = "https://findtorontoevents.ca/MOVIESHOWS3/api/scrape-youtube-providers.php?limit=$ytBatchSize&offset=$offset";

        $ch = curl_init($url);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 600);
        curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
        $response = curl_exec($ch);
        curl_close($ch);

        // Count successful finds in response
        $count = substr_count($response, 'Found:');
        $youtubeUpdates += $count;
        echo "  Found: $count\n";

        $offset += $ytBatchSize;

        // Pause between batches to respect API limits
        sleep(5);
    }

    echo "Total YouTube updates: $youtubeUpdates\n\n";
}

// Final statistics
echo "\n=== SUMMARY ===\n";
echo "TMDB Updates: $tmdbUpdates\n";
echo "YouTube Updates: $youtubeUpdates\n";
echo "Total: " . ($tmdbUpdates + $youtubeUpdates) . "\n";
echo "Completed: " . date('Y-m-d H:i:s T') . "\n";

// Show updated coverage
echo "\n--- Coverage Statistics ---\n";
$ch = curl_init("https://findtorontoevents.ca/MOVIESHOWS3/api/provider-coverage-stats.php");
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_TIMEOUT, 30);
curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
$stats = curl_exec($ch);
curl_close($ch);

echo $stats;
?>
