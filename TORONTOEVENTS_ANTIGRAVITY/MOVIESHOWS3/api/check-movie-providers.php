<?php
/**
 * Check if a specific movie/show has providers in the API response
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$movieId = isset($_GET['id']) ? (int)$_GET['id'] : null;
$search = isset($_GET['search']) ? $_GET['search'] : null;

if (!$movieId && !$search) {
    die("Usage: ?id=123 or ?search=fallout\n");
}

$pdo = getDbConnection();

// Find movie
if ($movieId) {
    $stmt = $pdo->prepare("SELECT id, title, type FROM movies WHERE id = ?");
    $stmt->execute(array($movieId));
} else {
    $stmt = $pdo->prepare("SELECT id, title, type FROM movies WHERE title LIKE ? LIMIT 5");
    $stmt->execute(array("%$search%"));
}

$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

if (empty($movies)) {
    die("No movies found\n");
}

foreach ($movies as $movie) {
    echo "=== {$movie['title']} (ID: {$movie['id']}, Type: {$movie['type']}) ===\n";

    // Get providers from database
    $stmt = $pdo->prepare("
        SELECT provider_id, provider_name, provider_logo
        FROM streaming_providers
        WHERE movie_id = ? AND is_active = 1
        ORDER BY display_priority
    ");
    $stmt->execute(array($movie['id']));
    $providers = $stmt->fetchAll(PDO::FETCH_ASSOC);

    if (empty($providers)) {
        echo "No providers in database\n";
    } else {
        echo "Providers in database:\n";
        foreach ($providers as $p) {
            echo "  - {$p['provider_name']} (ID: {$p['provider_id']})\n";
        }
    }

    // Check API response
    $apiUrl = "https://findtorontoevents.ca/MOVIESHOWS3/api/get-movies.php";
    $ch = curl_init($apiUrl);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 30);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    $response = curl_exec($ch);
    curl_close($ch);

    $data = json_decode($response, true);
    if ($data && isset($data['movies'])) {
        foreach ($data['movies'] as $apiMovie) {
            if ($apiMovie['id'] == $movie['id']) {
                echo "\nProviders in API response:\n";
                if (empty($apiMovie['providers'])) {
                    echo "  (none - providers array empty)\n";
                } else {
                    foreach ($apiMovie['providers'] as $p) {
                        $name = isset($p['name']) ? $p['name'] : (isset($p['provider_name']) ? $p['provider_name'] : '(no name)');
                        echo "  - $name\n";
                    }
                }
                break;
            }
        }
    }

    echo "\n";
}
?>
