<?php
/**
 * Check Fallout TV show provider status
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$pdo = getDbConnection();

// Find Fallout
$stmt = $pdo->prepare("SELECT id, title, tmdb_id, type FROM movies WHERE title LIKE ?");
$stmt->execute(array('%Fallout%'));
$movie = $stmt->fetch(PDO::FETCH_ASSOC);

if (!$movie) {
    die("Fallout not found in database\n");
}

echo "Found: {$movie['title']} (ID: {$movie['id']}, TMDB: {$movie['tmdb_id']}, Type: {$movie['type']})\n\n";

// Check current providers
$stmt = $pdo->prepare("
    SELECT sp.provider_name, sp.provider_id
    FROM streaming_providers sp
    WHERE sp.movie_id = ? AND sp.is_active = 1
");
$stmt->execute(array($movie['id']));
$providers = $stmt->fetchAll(PDO::FETCH_ASSOC);

echo "Current providers in database:\n";
if (empty($providers)) {
    echo "  (none)\n";
} else {
    foreach ($providers as $p) {
        echo "  - {$p['provider_name']} (ID: {$p['provider_id']})\n";
    }
}
echo "\n";

// Check TMDB for providers
$tmdbId = $movie['tmdb_id'];
$contentType = ($movie['type'] === 'tv') ? 'tv' : 'movie';
$url = "https://api.themoviedb.org/3/{$contentType}/{$tmdbId}/watch/providers?api_key=b84ff7bfe35ffad8779b77bcbbda317f";

$ch = curl_init($url);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_TIMEOUT, 10);
curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
$response = curl_exec($ch);
curl_close($ch);

$data = json_decode($response, true);

echo "TMDB Canada providers:\n";
if (isset($data['results']['CA']['flatrate'])) {
    foreach ($data['results']['CA']['flatrate'] as $provider) {
        echo "  - {$provider['provider_name']} (ID: {$provider['provider_id']})\n";
    }
} else {
    echo "  (none found)\n";
}
?>
