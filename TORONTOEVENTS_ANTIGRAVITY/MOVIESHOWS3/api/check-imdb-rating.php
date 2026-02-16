<?php
/**
 * Check IMDB rating for a specific movie
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$imdbId = isset($_GET['imdb_id']) ? $_GET['imdb_id'] : 'tt21293382';

$pdo = getDbConnection();

// Find movie by IMDB ID (need to check if we store this)
$stmt = $pdo->prepare("
    SELECT id, title, imdb_rating, release_year, tmdb_id
    FROM movies
    WHERE title LIKE ?
    LIMIT 5
");
$stmt->execute(array('%Teddy%'));
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

echo "Movies matching 'Teddy':\n";
echo str_repeat("=", 60) . "\n\n";

foreach ($movies as $movie) {
    echo "Title: {$movie['title']}\n";
    echo "ID: {$movie['id']}\n";
    echo "IMDB Rating (in DB): {$movie['imdb_rating']}\n";
    echo "TMDB ID: {$movie['tmdb_id']}\n";
    echo "Release Year: {$movie['release_year']}\n";

    // Fetch from TMDB to verify
    if ($movie['tmdb_id']) {
        $url = "https://api.themoviedb.org/3/movie/{$movie['tmdb_id']}?api_key=b84ff7bfe35ffad8779b77bcbbda317f";

        $ch = curl_init($url);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 10);
        curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
        $response = curl_exec($ch);
        curl_close($ch);

        $data = json_decode($response, true);

        if (isset($data['vote_average'])) {
            echo "TMDB Rating: {$data['vote_average']}\n";
            echo "TMDB Vote Count: {$data['vote_count']}\n";

            // TMDB uses 0-10 scale
            // IMDB uses 0-10 scale
            // They should match roughly
        }

        if (isset($data['imdb_id'])) {
            echo "IMDB ID from TMDB: {$data['imdb_id']}\n";
        }
    }

    echo "\n" . str_repeat("-", 60) . "\n\n";
}
