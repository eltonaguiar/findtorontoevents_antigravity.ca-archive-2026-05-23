<?php
/**
 * Tag Fallout TV show with Prime Video
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

// Provider display priority mapping
function getProviderPriority($providerId) {
    $priorityMap = array(
        '8' => 1,    // Netflix
        '9' => 2,    // Prime Video
        '337' => 3,  // Disney+
        '350' => 4,  // Apple TV+
        '1899' => 5, // Max
        '531' => 6,  // Paramount+
        '15' => 7,   // Hulu
        '230' => 8   // Crave
    );
    return isset($priorityMap[(string)$providerId]) ? $priorityMap[(string)$providerId] : 99;
}

$pdo = getDbConnection();

// Find Fallout
$stmt = $pdo->prepare("SELECT id, title, tmdb_id, type FROM movies WHERE title LIKE ?");
$stmt->execute(array('%Fallout%'));
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

if (empty($movies)) {
    die("Fallout not found in database\n");
}

foreach ($movies as $movie) {
    echo "Found: {$movie['title']} (ID: {$movie['id']}, TMDB: {$movie['tmdb_id']}, Type: {$movie['type']})\n";

    // Check current providers
    $stmt = $pdo->prepare("
        SELECT sp.provider_name
        FROM streaming_providers sp
        WHERE sp.movie_id = ? AND sp.is_active = 1
    ");
    $stmt->execute(array($movie['id']));
    $providers = $stmt->fetchAll(PDO::FETCH_ASSOC);

    if (empty($providers)) {
        echo "  Current providers: (none)\n";
    } else {
        echo "  Current providers: " . implode(', ', array_column($providers, 'provider_name')) . "\n";
    }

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

    echo "  TMDB Canada providers: ";
    if (isset($data['results']['CA']['flatrate'])) {
        $tmdbProviders = array();
        foreach ($data['results']['CA']['flatrate'] as $provider) {
            $tmdbProviders[] = $provider['provider_name'];

            // Insert provider
            $sql = "INSERT INTO streaming_providers
                (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
            VALUES
                (?, ?, ?, ?, ?, 1)
            ON DUPLICATE KEY UPDATE
                is_active = 1,
                last_checked = NOW()";

            $stmt = $pdo->prepare($sql);
            $stmt->execute(array(
                $movie['id'],
                $provider['provider_id'],
                $provider['provider_name'],
                $provider['logo_path'] ? 'https://image.tmdb.org/t/p/original' . $provider['logo_path'] : null,
                getProviderPriority($provider['provider_id'])
            ));
        }
        echo implode(', ', $tmdbProviders) . " ✅ ADDED\n";
    } else {
        echo "(none found)\n";
    }

    echo "\n";
}

echo "Done!\n";
?>
