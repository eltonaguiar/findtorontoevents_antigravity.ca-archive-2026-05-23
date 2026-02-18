<?php
/**
 * Movies API - returns movies with trailers + streaming providers
 */
// Suppress HTML error output — always return clean JSON
error_reporting(0);
ini_set('display_errors', '0');

// CORS headers — set here in PHP to avoid duplication with .htaccess
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');
header('Content-Type: application/json');

// Handle OPTIONS preflight
if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(204);
    exit;
}

$dbConfigPath = dirname(__FILE__) . '/db-config.php';
if (!file_exists($dbConfigPath)) {
    echo json_encode(array(
        'success' => false,
        'error' => 'Missing db-config.php'
    ));
    exit;
}

require_once $dbConfigPath;

try {
    if (!function_exists('getDbConnection')) {
        throw new Exception('getDbConnection() is not defined');
    }

    $pdo = getDbConnection();
    if ($pdo === null) {
        throw new Exception('Database connection failed — check db-config.php credentials');
    }

    // Main query: movies + trailers + thumbnails
    $stmt = $pdo->query("
        (SELECT
            m.id,
            m.title,
            m.type,
            m.genre,
            m.description,
            m.release_year,
            m.imdb_rating,
            m.tmdb_id,
            t.youtube_id as trailer_id,
            th.url as thumbnail
        FROM movies m
        INNER JOIN trailers t ON m.id = t.movie_id
        LEFT JOIN thumbnails th ON m.id = th.movie_id AND th.is_primary = TRUE
        WHERE t.is_active = TRUE AND m.type = 'movie'
        ORDER BY m.created_at DESC)
        UNION ALL
        (SELECT
            m.id,
            m.title,
            m.type,
            m.genre,
            m.description,
            m.release_year,
            m.imdb_rating,
            m.tmdb_id,
            t.youtube_id as trailer_id,
            th.url as thumbnail
        FROM movies m
        INNER JOIN trailers t ON m.id = t.movie_id
        LEFT JOIN thumbnails th ON m.id = th.movie_id AND th.is_primary = TRUE
        WHERE t.is_active = TRUE AND m.type = 'tv'
        ORDER BY m.created_at DESC)
    ");

    $movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

    // Fetch streaming providers (if table exists)
    $providers = array();
    try {
        $provStmt = $pdo->query("
            SELECT movie_id, provider_name, provider_logo
            FROM streaming_providers
            ORDER BY movie_id, provider_name
        ");
        $provRows = $provStmt->fetchAll(PDO::FETCH_ASSOC);
        foreach ($provRows as $row) {
            $mid = $row['movie_id'];
            if (!isset($providers[$mid])) {
                $providers[$mid] = array();
            }
            $providers[$mid][] = array(
                'name' => $row['provider_name'],
                'logo' => $row['provider_logo']
            );
        }
    } catch (Exception $e2) {
        // streaming_providers table may not exist yet — continue without it
    }

    // Merge providers into movie data
    foreach ($movies as &$movie) {
        $mid = $movie['id'];
        $movie['providers'] = isset($providers[$mid]) ? $providers[$mid] : array();
    }
    unset($movie);

    echo json_encode(array(
        'success' => true,
        'count' => count($movies),
        'movies' => $movies
    ));

} catch (Exception $e) {
    echo json_encode(array(
        'success' => false,
        'error' => $e->getMessage()
    ));
}
?>
