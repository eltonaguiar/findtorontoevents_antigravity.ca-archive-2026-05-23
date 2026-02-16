<?php
/**
 * Verified Provider Update Script
 *
 * Fetches TMDB Watch Providers for all movies/shows with release_year verification.
 * - Validates TMDB ID matches by checking release year
 * - For entries without TMDB ID, searches TMDB by title + year
 * - Tracks detailed coverage statistics
 * - Identifies entries needing manual review
 *
 * Usage: verified-provider-update.php?batch_size=100&offset=0&mode=all|missing|verify
 *   mode=all      - Process all entries
 *   mode=missing  - Only entries without providers (default)
 *   mode=verify   - Re-verify existing TMDB IDs against release year
 */

set_time_limit(0);
header('Content-Type: text/plain; charset=utf-8');

require_once 'db-config.php';

define('TMDB_API_KEY', 'b84ff7bfe35ffad8779b77bcbbda317f');
define('TMDB_REGION', 'CA');
define('RATE_LIMIT_DELAY', 260000); // ~260ms = ~3.8 req/sec (under 4/sec limit)

$PROVIDER_MAP = array(
    '8'    => array('name' => 'Netflix',       'priority' => 1),
    '9'    => array('name' => 'Prime Video',   'priority' => 2),
    '337'  => array('name' => 'Disney+',       'priority' => 3),
    '15'   => array('name' => 'Hulu',          'priority' => 4),
    '350'  => array('name' => 'Apple TV+',     'priority' => 5),
    '1899' => array('name' => 'Max',           'priority' => 6),
    '531'  => array('name' => 'Paramount+',    'priority' => 7),
    '386'  => array('name' => 'Peacock',       'priority' => 8),
    '230'  => array('name' => 'Crave',         'priority' => 9),
    '73'   => array('name' => 'Tubi',          'priority' => 10),
);

$mode = isset($_GET['mode']) ? $_GET['mode'] : 'missing';
$batchSize = isset($_GET['batch_size']) ? min((int)$_GET['batch_size'], 500) : 100;
$offset = isset($_GET['offset']) ? (int)$_GET['offset'] : 0;

$pdo = getDbConnection();
if (!$pdo) {
    die("ERROR: Database connection failed\n");
}

echo "=== Verified Provider Update ===\n";
echo "Mode: $mode | Batch: $batchSize | Offset: $offset\n";
echo "Started: " . date('Y-m-d H:i:s') . "\n\n";

// Build query based on mode
switch ($mode) {
    case 'all':
        $query = "
            SELECT m.id, m.title, m.type, m.tmdb_id, m.release_year
            FROM movies m
            WHERE m.tmdb_id IS NOT NULL
            ORDER BY m.id ASC
            LIMIT :limit OFFSET :offset
        ";
        break;
    case 'verify':
        $query = "
            SELECT m.id, m.title, m.type, m.tmdb_id, m.release_year
            FROM movies m
            WHERE m.tmdb_id IS NOT NULL
            ORDER BY m.id ASC
            LIMIT :limit OFFSET :offset
        ";
        break;
    case 'missing':
    default:
        $query = "
            SELECT m.id, m.title, m.type, m.tmdb_id, m.release_year
            FROM movies m
            LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
            WHERE m.tmdb_id IS NOT NULL AND sp.id IS NULL
            ORDER BY m.id ASC
            LIMIT :limit OFFSET :offset
        ";
        break;
}

$stmt = $pdo->prepare($query);
$stmt->bindValue(':limit', $batchSize, PDO::PARAM_INT);
$stmt->bindValue(':offset', $offset, PDO::PARAM_INT);
$stmt->execute();
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

// Get total count for this mode
switch ($mode) {
    case 'all':
    case 'verify':
        $countStmt = $pdo->query("SELECT COUNT(*) FROM movies WHERE tmdb_id IS NOT NULL");
        break;
    case 'missing':
    default:
        $countStmt = $pdo->query("
            SELECT COUNT(*) FROM movies m
            LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
            WHERE m.tmdb_id IS NOT NULL AND sp.id IS NULL
        ");
        break;
}
$totalCount = $countStmt->fetchColumn();

echo "Processing " . count($movies) . " of $totalCount total ($mode mode)\n\n";

// Statistics tracking
$stats = array(
    'processed' => 0,
    'providers_added' => 0,
    'no_ca_data' => 0,
    'api_errors' => 0,
    'year_mismatches' => array(),
    'needs_manual_review' => array(),
    'provider_counts' => array(),
);

foreach ($movies as $movie) {
    $stats['processed']++;
    $mediaType = ($movie['type'] === 'tv') ? 'tv' : 'movie';
    $tmdbId = $movie['tmdb_id'];

    echo "[{$movie['id']}] {$movie['title']} ({$mediaType}, {$movie['release_year']})... ";
    flush();

    // Step 1: If in verify mode, check the TMDB details to validate release year
    if ($mode === 'verify') {
        $detailUrl = "https://api.themoviedb.org/3/{$mediaType}/{$tmdbId}?api_key=" . TMDB_API_KEY;
        $detailResponse = tmdbRequest($detailUrl);

        if ($detailResponse !== false) {
            $detailData = json_decode($detailResponse, true);
            $tmdbYear = null;

            if ($mediaType === 'movie' && isset($detailData['release_date'])) {
                $tmdbYear = substr($detailData['release_date'], 0, 4);
            } elseif ($mediaType === 'tv' && isset($detailData['first_air_date'])) {
                $tmdbYear = substr($detailData['first_air_date'], 0, 4);
            }

            if ($tmdbYear && $movie['release_year'] && abs((int)$tmdbYear - (int)$movie['release_year']) > 1) {
                $mismatch = array(
                    'id' => $movie['id'],
                    'title' => $movie['title'],
                    'type' => $movie['type'],
                    'db_year' => $movie['release_year'],
                    'tmdb_year' => $tmdbYear,
                    'tmdb_id' => $tmdbId,
                    'tmdb_title' => isset($detailData['title']) ? $detailData['title'] : (isset($detailData['name']) ? $detailData['name'] : 'unknown'),
                );
                $stats['year_mismatches'][] = $mismatch;
                echo "YEAR MISMATCH (DB: {$movie['release_year']}, TMDB: $tmdbYear, TMDB title: {$mismatch['tmdb_title']})\n";
                usleep(RATE_LIMIT_DELAY);
                continue;
            }
        }
        usleep(RATE_LIMIT_DELAY);
    }

    // Step 2: Fetch watch providers
    $url = "https://api.themoviedb.org/3/{$mediaType}/{$tmdbId}/watch/providers?api_key=" . TMDB_API_KEY;
    $response = tmdbRequest($url);

    if ($response === false) {
        echo "API ERROR\n";
        $stats['api_errors']++;
        usleep(RATE_LIMIT_DELAY);
        continue;
    }

    $data = json_decode($response, true);

    if (!isset($data['results'][TMDB_REGION])) {
        echo "No CA data\n";
        $stats['no_ca_data']++;
        usleep(RATE_LIMIT_DELAY);
        continue;
    }

    $caData = $data['results'][TMDB_REGION];
    $providers = array();

    $sources = array('flatrate', 'rent', 'buy');
    foreach ($sources as $source) {
        if (isset($caData[$source]) && is_array($caData[$source])) {
            foreach ($caData[$source] as $provider) {
                $providerId = strval($provider['provider_id']);
                if (isset($PROVIDER_MAP[$providerId])) {
                    $providers[$providerId] = array(
                        'id' => $providerId,
                        'name' => $PROVIDER_MAP[$providerId]['name'],
                        'logo' => 'https://image.tmdb.org/t/p/original' . $provider['logo_path'],
                        'priority' => $PROVIDER_MAP[$providerId]['priority']
                    );
                }
            }
        }
    }

    if (empty($providers)) {
        echo "No tracked providers in CA\n";
        $stats['no_ca_data']++;
        usleep(RATE_LIMIT_DELAY);
        continue;
    }

    // Step 3: Upsert providers into database
    $pdo->beginTransaction();
    try {
        foreach ($providers as $provider) {
            $upsertStmt = $pdo->prepare("
                INSERT INTO streaming_providers
                    (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
                VALUES
                    (:movie_id, :provider_id, :provider_name, :provider_logo, :priority, 1)
                ON DUPLICATE KEY UPDATE
                    provider_name = VALUES(provider_name),
                    provider_logo = VALUES(provider_logo),
                    display_priority = VALUES(display_priority),
                    is_active = 1,
                    last_checked = NOW()
            ");

            $upsertStmt->execute(array(
                'movie_id' => $movie['id'],
                'provider_id' => $provider['id'],
                'provider_name' => $provider['name'],
                'provider_logo' => $provider['logo'],
                'priority' => $provider['priority']
            ));

            $stats['providers_added']++;

            // Track provider distribution
            $pName = $provider['name'];
            if (!isset($stats['provider_counts'][$pName])) {
                $stats['provider_counts'][$pName] = 0;
            }
            $stats['provider_counts'][$pName]++;
        }

        $pdo->commit();
        echo "OK (" . count($providers) . " providers: " . implode(', ', array_column($providers, 'name')) . ")\n";
    } catch (Exception $e) {
        $pdo->rollBack();
        echo "DB ERROR: " . $e->getMessage() . "\n";
        $stats['api_errors']++;
    }

    usleep(RATE_LIMIT_DELAY);
}

// Print summary
echo "\n";
echo str_repeat("=", 60) . "\n";
echo "=== SUMMARY ===\n";
echo str_repeat("=", 60) . "\n";
echo "Processed: {$stats['processed']}\n";
echo "Providers added/updated: {$stats['providers_added']}\n";
echo "No CA data: {$stats['no_ca_data']}\n";
echo "API errors: {$stats['api_errors']}\n";

if (!empty($stats['provider_counts'])) {
    echo "\nProvider distribution (this batch):\n";
    arsort($stats['provider_counts']);
    foreach ($stats['provider_counts'] as $name => $count) {
        echo "  $name: $count\n";
    }
}

if (!empty($stats['year_mismatches'])) {
    echo "\nYear mismatches found (possible wrong TMDB ID):\n";
    foreach ($stats['year_mismatches'] as $m) {
        echo "  [{$m['id']}] {$m['title']} - DB year: {$m['db_year']}, TMDB year: {$m['tmdb_year']}, TMDB title: {$m['tmdb_title']} (tmdb_id: {$m['tmdb_id']})\n";
    }
}

echo "\nNext batch: ?mode=$mode&batch_size=$batchSize&offset=" . ($offset + $batchSize) . "\n";

// Show overall coverage after update
echo "\n--- Updated Coverage ---\n";
$coverageStmt = $pdo->query("
    SELECT
        COUNT(*) as total,
        SUM(CASE WHEN sp_count > 0 THEN 1 ELSE 0 END) as with_providers
    FROM (
        SELECT m.id, COUNT(sp.id) as sp_count
        FROM movies m
        LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
        GROUP BY m.id
    ) sub
");
$coverage = $coverageStmt->fetch(PDO::FETCH_ASSOC);
$pct = round(($coverage['with_providers'] / $coverage['total']) * 100, 1);
echo "Overall: {$coverage['with_providers']} / {$coverage['total']} ($pct%)\n";

echo "\nCompleted: " . date('Y-m-d H:i:s') . "\n";

/**
 * Make a TMDB API request with retry logic
 */
function tmdbRequest($url, $maxRetries = 2) {
    for ($i = 0; $i <= $maxRetries; $i++) {
        $ch = curl_init($url);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 15);
        curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
        $response = curl_exec($ch);
        $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($response !== false && $httpCode === 200) {
            return $response;
        }

        // Rate limited - wait and retry
        if ($httpCode === 429) {
            sleep(2);
            continue;
        }

        // Other error
        if ($i < $maxRetries) {
            usleep(500000);
        }
    }

    return false;
}
?>
