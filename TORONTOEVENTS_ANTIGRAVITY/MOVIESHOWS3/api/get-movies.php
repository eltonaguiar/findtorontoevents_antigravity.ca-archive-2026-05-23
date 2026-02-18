<?php
/**
 * Simple movies API - returns movies with trailers
 * Plain text output to avoid ModSecurity blocking JSON
 */
header('Content-Type: application/json');
// CORS headers are set by the server's .htaccess — do NOT set them here
// to avoid duplicate Access-Control-Allow-Origin: *, * which browsers reject.
// Note: header_remove() requires PHP 5.3+ and this server runs PHP 5.2.17. .htaccess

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
