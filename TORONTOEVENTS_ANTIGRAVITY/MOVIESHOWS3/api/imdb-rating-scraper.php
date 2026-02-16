<?php
/**
 * IMDB Rating Scraper (PHP / Server-side)
 *
 * Fetches accurate IMDB ratings directly from IMDB pages using JSON-LD structured data.
 * Two phases:
 *   Phase 1: Resolve IMDB IDs via TMDB API for movies missing imdb_id
 *   Phase 2: Scrape IMDB pages for actual ratings and vote counts
 *
 * Usage:
 *   ?mode=resolve&limit=50       - Phase 1: resolve IMDB IDs via TMDB
 *   ?mode=scrape&limit=50        - Phase 2: scrape IMDB ratings
 *   ?mode=stats                  - Show current coverage statistics
 *   ?mode=all&limit=50           - Run both phases sequentially
 *   &offset=0                    - Pagination offset
 *   &force=1                     - Re-scrape even if rating already exists
 *
 * Auth: ?key=imdb_scrape_2026
 */

set_time_limit(600);
header('Content-Type: text/plain; charset=utf-8');

// Simple auth
$AUTH_KEY = 'imdb_scrape_2026';
$providedKey = isset($_GET['key']) ? $_GET['key'] : '';
if ($providedKey !== $AUTH_KEY) {
    echo "Unauthorized. Use ?key=imdb_scrape_2026\n";
    exit;
}

require_once 'db-config.php';

define('TMDB_API_KEY', 'b84ff7bfe35ffad8779b77bcbbda317f');
define('MIN_VOTES_FOR_RATING', 10);

$pdo = getDbConnection();
if (!$pdo) {
    die("ERROR: Database connection failed\n");
}

$mode = isset($_GET['mode']) ? $_GET['mode'] : 'stats';
$limit = isset($_GET['limit']) ? intval($_GET['limit']) : 50;
$offset = isset($_GET['offset']) ? intval($_GET['offset']) : 0;
$force = isset($_GET['force']) && $_GET['force'] === '1';

echo "=== IMDB Rating Scraper ===\n";
echo "Mode: $mode | Limit: $limit | Offset: $offset" . ($force ? " | FORCE" : "") . "\n";
echo str_repeat("=", 60) . "\n\n";

switch ($mode) {
    case 'stats':
        showStats($pdo);
        break;
    case 'resolve':
        resolveImdbIds($pdo, $limit, $offset);
        break;
    case 'scrape':
        scrapeImdbRatings($pdo, $limit, $offset, $force);
        break;
    case 'all':
        resolveImdbIds($pdo, $limit, $offset);
        echo "\n" . str_repeat("=", 60) . "\n\n";
        scrapeImdbRatings($pdo, $limit, $offset, $force);
        break;
    default:
        echo "Unknown mode: $mode\n";
        echo "Valid modes: stats, resolve, scrape, all\n";
}

// ===================================================================
// STATS
// ===================================================================
function showStats($pdo) {
    echo "--- Coverage Statistics ---\n\n";

    $queries = array(
        'Total movies' => "SELECT COUNT(*) FROM movies",
        'With TMDB ID' => "SELECT COUNT(*) FROM movies WHERE tmdb_id IS NOT NULL",
        'With IMDB ID' => "SELECT COUNT(*) FROM movies WHERE imdb_id IS NOT NULL AND imdb_id != ''",
        'Without IMDB ID' => "SELECT COUNT(*) FROM movies WHERE imdb_id IS NULL OR imdb_id = ''",
        'With IMDB rating' => "SELECT COUNT(*) FROM movies WHERE imdb_rating IS NOT NULL",
        'Without IMDB rating' => "SELECT COUNT(*) FROM movies WHERE imdb_rating IS NULL",
        'With vote_count' => "SELECT COUNT(*) FROM movies WHERE vote_count IS NOT NULL AND vote_count > 0",
        'Reliable ratings (votes >= 10)' => "SELECT COUNT(*) FROM movies WHERE imdb_rating IS NOT NULL AND vote_count >= " . MIN_VOTES_FOR_RATING,
        'Unreliable ratings (votes < 10)' => "SELECT COUNT(*) FROM movies WHERE imdb_rating IS NOT NULL AND vote_count > 0 AND vote_count < " . MIN_VOTES_FOR_RATING,
    );

    foreach ($queries as $label => $sql) {
        $stmt = $pdo->query($sql);
        $count = $stmt->fetchColumn();
        echo sprintf("  %-40s %s\n", $label . ":", $count);
    }

    // Show some movies without ratings
    echo "\n--- Sample Movies Without Ratings (first 10) ---\n\n";
    $stmt = $pdo->query("
        SELECT id, title, type, tmdb_id, imdb_id, imdb_rating, vote_count
        FROM movies
        WHERE imdb_rating IS NULL
        ORDER BY created_at DESC
        LIMIT 10
    ");
    while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
        $imdbId = $row['imdb_id'] ? $row['imdb_id'] : 'MISSING';
        $tmdbId = $row['tmdb_id'] ? $row['tmdb_id'] : 'MISSING';
        echo "  [{$row['id']}] {$row['title']} ({$row['type']}) - TMDB: $tmdbId | IMDB: $imdbId\n";
    }
}

// ===================================================================
// PHASE 1: Resolve IMDB IDs via TMDB
// ===================================================================
function resolveImdbIds($pdo, $limit, $offset) {
    echo "--- Phase 1: Resolve IMDB IDs via TMDB API ---\n\n";

    // Find movies with TMDB ID but no IMDB ID
    $stmt = $pdo->prepare("
        SELECT id, title, type, tmdb_id
        FROM movies
        WHERE tmdb_id IS NOT NULL
        AND (imdb_id IS NULL OR imdb_id = '')
        ORDER BY created_at DESC
        LIMIT :limit OFFSET :offset
    ");
    $stmt->bindValue(':limit', $limit, PDO::PARAM_INT);
    $stmt->bindValue(':offset', $offset, PDO::PARAM_INT);
    $stmt->execute();
    $movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

    echo "Found " . count($movies) . " movies without IMDB IDs\n\n";

    if (count($movies) === 0) {
        echo "All movies with TMDB IDs already have IMDB IDs!\n";
        return;
    }

    $resolved = 0;
    $failed = 0;

    foreach ($movies as $movie) {
        $mediaType = ($movie['type'] === 'tv') ? 'tv' : 'movie';

        // TMDB external IDs endpoint
        $url = "https://api.themoviedb.org/3/{$mediaType}/{$movie['tmdb_id']}/external_ids?api_key=" . TMDB_API_KEY;

        echo "[{$movie['id']}] {$movie['title']} (TMDB: {$movie['tmdb_id']})... ";
        flush();

        $response = curlGet($url);

        if ($response === false) {
            echo "FAILED (network error)\n";
            $failed++;
            usleep(300000);
            continue;
        }

        $data = json_decode($response, true);

        if (isset($data['imdb_id']) && !empty($data['imdb_id'])) {
            $imdbId = $data['imdb_id'];

            $updateStmt = $pdo->prepare("UPDATE movies SET imdb_id = ? WHERE id = ?");
            $updateStmt->execute(array($imdbId, $movie['id']));

            echo "RESOLVED -> $imdbId\n";
            $resolved++;
        } else {
            echo "No IMDB ID found on TMDB\n";
            $failed++;
        }

        usleep(300000); // Rate limiting for TMDB API
    }

    echo "\n--- Phase 1 Summary ---\n";
    echo "Resolved: $resolved\n";
    echo "Failed: $failed\n";
    echo "Next batch: ?mode=resolve&limit=$limit&offset=" . ($offset + $limit) . "&key=imdb_scrape_2026\n";
}

// ===================================================================
// PHASE 2: Scrape IMDB Ratings
// ===================================================================
function scrapeImdbRatings($pdo, $limit, $offset, $force) {
    echo "--- Phase 2: Scrape IMDB Ratings ---\n\n";

    // Build query based on force flag
    if ($force) {
        $sql = "
            SELECT id, title, type, imdb_id, imdb_rating, vote_count
            FROM movies
            WHERE imdb_id IS NOT NULL AND imdb_id != ''
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        ";
    } else {
        $sql = "
            SELECT id, title, type, imdb_id, imdb_rating, vote_count
            FROM movies
            WHERE imdb_id IS NOT NULL AND imdb_id != ''
            AND (imdb_rating IS NULL OR vote_count IS NULL OR vote_count = 0)
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        ";
    }

    $stmt = $pdo->prepare($sql);
    $stmt->bindValue(':limit', $limit, PDO::PARAM_INT);
    $stmt->bindValue(':offset', $offset, PDO::PARAM_INT);
    $stmt->execute();
    $movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

    echo "Found " . count($movies) . " movies to scrape\n\n";

    if (count($movies) === 0) {
        echo "No movies need scraping!\n";
        return;
    }

    $updated = 0;
    $noRating = 0;
    $failed = 0;
    $hidden = 0;

    $updateStmt = $pdo->prepare("
        UPDATE movies SET imdb_rating = :rating, vote_count = :votes WHERE id = :id
    ");
    $hideStmt = $pdo->prepare("
        UPDATE movies SET imdb_rating = NULL, vote_count = :votes WHERE id = :id
    ");

    foreach ($movies as $movie) {
        echo "[{$movie['id']}] {$movie['title']} (IMDB: {$movie['imdb_id']})... ";
        flush();

        $ratingData = scrapeImdbPage($movie['imdb_id']);

        if ($ratingData === null) {
            echo "FAILED (could not parse)\n";
            $failed++;
            usleep(1500000); // 1.5s delay on failure
            continue;
        }

        if ($ratingData === false) {
            echo "No rating on IMDB (unrated/unreleased)\n";
            $noRating++;
            usleep(1000000); // 1s delay
            continue;
        }

        $rating = $ratingData['rating'];
        $votes = $ratingData['votes'];

        if ($votes >= MIN_VOTES_FOR_RATING) {
            $updateStmt->execute(array(
                'rating' => $rating,
                'votes' => $votes,
                'id' => $movie['id']
            ));
            echo "Rating: $rating/10 (" . number_format($votes) . " votes)\n";
            $updated++;
        } else {
            $hideStmt->execute(array(
                'votes' => $votes,
                'id' => $movie['id']
            ));
            echo "HIDDEN (only $votes votes)\n";
            $hidden++;
        }

        // Rate limiting: 1-2 seconds between IMDB requests
        usleep(1500000);
    }

    echo "\n--- Phase 2 Summary ---\n";
    echo "Updated with rating: $updated\n";
    echo "Hidden (low votes):  $hidden\n";
    echo "No rating on IMDB:   $noRating\n";
    echo "Scrape failures:     $failed\n";
    echo "Total processed:     " . ($updated + $hidden + $noRating + $failed) . "\n";
    echo "Next batch: ?mode=scrape&limit=$limit&offset=" . ($offset + $limit) . "&key=imdb_scrape_2026\n";
}

// ===================================================================
// Scrape a single IMDB page for rating via JSON-LD
// Returns: array('rating'=>float, 'votes'=>int) on success
//          false if no rating exists (unrated)
//          null on error
// ===================================================================
function scrapeImdbPage($imdbId) {
    $url = "https://www.imdb.com/title/{$imdbId}/";

    $html = curlGet($url, array(
        'User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept-Language: en-US,en;q=0.9',
        'Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    ));

    if ($html === false) {
        return null;
    }

    // Extract JSON-LD structured data
    if (!preg_match('/<script type="application\/ld\+json">(.*?)<\/script>/s', $html, $match)) {
        return null;
    }

    $jsonLd = json_decode($match[1], true);
    if (!$jsonLd) {
        return null;
    }

    // Check for aggregateRating
    if (!isset($jsonLd['aggregateRating'])) {
        return false; // No rating (unrated title)
    }

    $aggRating = $jsonLd['aggregateRating'];

    $rating = isset($aggRating['ratingValue']) ? floatval($aggRating['ratingValue']) : null;
    $votes = isset($aggRating['ratingCount']) ? intval($aggRating['ratingCount']) : 0;

    if ($rating === null || $rating <= 0 || $rating > 10) {
        return false;
    }

    return array('rating' => $rating, 'votes' => $votes);
}

// ===================================================================
// cURL helper
// ===================================================================
function curlGet($url, $headers = array()) {
    $ch = curl_init($url);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 15);
    curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
    curl_setopt($ch, CURLOPT_MAXREDIRS, 3);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    curl_setopt($ch, CURLOPT_ENCODING, 'gzip, deflate');

    if (!empty($headers)) {
        curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
    } else {
        curl_setopt($ch, CURLOPT_HTTPHEADER, array(
            'User-Agent: Mozilla/5.0 (compatible; bot/1.0)',
        ));
    }

    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($response === false || $httpCode !== 200) {
        return false;
    }

    return $response;
}
?>
