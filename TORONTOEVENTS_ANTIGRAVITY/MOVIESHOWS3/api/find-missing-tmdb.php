<?php
/**
 * Find and Fix Missing TMDB IDs
 *
 * Searches TMDB by title + release_year for entries without a tmdb_id,
 * then verifies the match is correct before updating.
 *
 * Usage: find-missing-tmdb.php?limit=50&offset=0&dry_run=1
 */

set_time_limit(0);
header('Content-Type: text/plain; charset=utf-8');

require_once 'db-config.php';

define('TMDB_API_KEY', 'b84ff7bfe35ffad8779b77bcbbda317f');
define('RATE_LIMIT_DELAY', 260000);

$limit = isset($_GET['limit']) ? min((int)$_GET['limit'], 200) : 50;
$offset = isset($_GET['offset']) ? (int)$_GET['offset'] : 0;
$dryRun = isset($_GET['dry_run']) ? (bool)$_GET['dry_run'] : true;

$pdo = getDbConnection();
if (!$pdo) {
    die("ERROR: Database connection failed\n");
}

echo "=== Find Missing TMDB IDs ===\n";
echo "Dry run: " . ($dryRun ? 'YES (preview only)' : 'NO (will update DB)') . "\n\n";

// Get entries without TMDB ID
$stmt = $pdo->prepare("
    SELECT id, title, type, release_year
    FROM movies
    WHERE tmdb_id IS NULL OR tmdb_id = ''
    ORDER BY id ASC
    LIMIT :limit OFFSET :offset
");
$stmt->bindValue(':limit', $limit, PDO::PARAM_INT);
$stmt->bindValue(':offset', $offset, PDO::PARAM_INT);
$stmt->execute();
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

$countStmt = $pdo->query("SELECT COUNT(*) FROM movies WHERE tmdb_id IS NULL OR tmdb_id = ''");
$totalMissing = $countStmt->fetchColumn();

echo "Found $totalMissing entries without TMDB ID\n";
echo "Processing " . count($movies) . " (offset $offset)\n\n";

if (empty($movies)) {
    echo "All entries have TMDB IDs. Nothing to do.\n";
    exit;
}

$found = 0;
$notFound = 0;
$ambiguous = array();

foreach ($movies as $movie) {
    $mediaType = ($movie['type'] === 'tv') ? 'tv' : 'movie';
    $title = $movie['title'];
    $year = $movie['release_year'];

    echo "[{$movie['id']}] \"{$title}\" ({$mediaType}, $year)... ";
    flush();

    // Search TMDB
    $searchUrl = "https://api.themoviedb.org/3/search/{$mediaType}?api_key=" . TMDB_API_KEY
        . "&query=" . urlencode($title)
        . ($year ? "&year=$year" : "");

    $ch = curl_init($searchUrl);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 15);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($response === false || $httpCode !== 200) {
        echo "API ERROR ($httpCode)\n";
        usleep(RATE_LIMIT_DELAY);
        continue;
    }

    $data = json_decode($response, true);
    $results = isset($data['results']) ? $data['results'] : array();

    if (empty($results)) {
        echo "NOT FOUND\n";
        $notFound++;
        usleep(RATE_LIMIT_DELAY);
        continue;
    }

    // Check first result
    $best = $results[0];
    $tmdbTitle = isset($best['title']) ? $best['title'] : (isset($best['name']) ? $best['name'] : '');
    $tmdbYear = '';
    if ($mediaType === 'movie' && isset($best['release_date'])) {
        $tmdbYear = substr($best['release_date'], 0, 4);
    } elseif ($mediaType === 'tv' && isset($best['first_air_date'])) {
        $tmdbYear = substr($best['first_air_date'], 0, 4);
    }

    // Verify match: title should be similar and year within 1
    $titleMatch = (strtolower(trim($title)) === strtolower(trim($tmdbTitle)));
    $yearMatch = !$year || !$tmdbYear || abs((int)$year - (int)$tmdbYear) <= 1;

    if ($titleMatch && $yearMatch) {
        echo "FOUND -> TMDB ID: {$best['id']} (\"{$tmdbTitle}\", $tmdbYear)\n";
        $found++;

        if (!$dryRun) {
            $updateStmt = $pdo->prepare("UPDATE movies SET tmdb_id = :tmdb_id WHERE id = :id");
            $updateStmt->execute(array('tmdb_id' => $best['id'], 'id' => $movie['id']));
            echo "  -> Updated DB\n";
        }
    } elseif (count($results) > 1) {
        echo "AMBIGUOUS ($tmdbTitle, $tmdbYear - " . count($results) . " results)\n";
        $ambiguous[] = array(
            'id' => $movie['id'],
            'title' => $title,
            'year' => $year,
            'type' => $mediaType,
            'candidates' => array_slice($results, 0, 3),
        );
    } else {
        echo "MISMATCH (TMDB: \"$tmdbTitle\", $tmdbYear)\n";
        $notFound++;
    }

    usleep(RATE_LIMIT_DELAY);
}

echo "\n=== SUMMARY ===\n";
echo "Found & matched: $found\n";
echo "Not found: $notFound\n";
echo "Ambiguous (need manual review): " . count($ambiguous) . "\n";

if (!empty($ambiguous)) {
    echo "\nAmbiguous entries:\n";
    foreach ($ambiguous as $a) {
        echo "  [{$a['id']}] \"{$a['title']}\" ({$a['type']}, {$a['year']})\n";
        foreach ($a['candidates'] as $i => $c) {
            $cTitle = isset($c['title']) ? $c['title'] : (isset($c['name']) ? $c['name'] : '?');
            $cYear = '';
            if (isset($c['release_date'])) $cYear = substr($c['release_date'], 0, 4);
            elseif (isset($c['first_air_date'])) $cYear = substr($c['first_air_date'], 0, 4);
            echo "    Candidate " . ($i + 1) . ": TMDB {$c['id']} - \"$cTitle\" ($cYear)\n";
        }
    }
}

echo "\nDone: " . date('Y-m-d H:i:s') . "\n";
?>
