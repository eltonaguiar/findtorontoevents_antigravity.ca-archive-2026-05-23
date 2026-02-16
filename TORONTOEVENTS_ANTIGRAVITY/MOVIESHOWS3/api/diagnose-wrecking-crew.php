<?php
/**
 * Diagnose "The Wrecking Crew" duplicate entries and provider data
 */
header('Content-Type: text/plain; charset=utf-8');
require_once 'db-config.php';

$pdo = getDbConnection();

echo "=== THE WRECKING CREW DIAGNOSTIC ===\n\n";

// 1. Check for all "The Wrecking Crew" entries
echo "1. ALL ENTRIES FOR 'THE WRECKING CREW':\n";
echo "----------------------------------------\n";
$stmt = $pdo->prepare("
    SELECT
        m.id,
        m.title,
        m.type,
        m.release_year,
        m.imdb_rating,
        m.imdb_id,
        m.tmdb_id,
        m.created_at,
        t.youtube_id
    FROM movies m
    LEFT JOIN trailers t ON m.id = t.movie_id
    WHERE m.title LIKE '%Wrecking Crew%'
    ORDER BY m.id
");
$stmt->execute();
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

foreach ($movies as $movie) {
    echo "\nID: {$movie['id']}\n";
    echo "  Title: {$movie['title']}\n";
    echo "  Type: {$movie['type']}\n";
    echo "  Year: {$movie['release_year']}\n";
    echo "  IMDB Rating: {$movie['imdb_rating']}\n";
    echo "  IMDB ID: " . ($movie['imdb_id'] ?? 'NULL') . "\n";
    echo "  TMDB ID: " . ($movie['tmdb_id'] ?? 'NULL') . "\n";
    echo "  YouTube: " . ($movie['youtube_id'] ?? 'NULL') . "\n";
    echo "  Created: {$movie['created_at']}\n";
}

// 2. Check streaming providers for these entries
echo "\n\n2. STREAMING PROVIDER DATA:\n";
echo "----------------------------\n";
$movieIds = array_column($movies, 'id');
if (!empty($movieIds)) {
    $placeholders = implode(',', $movieIds);
    $stmt = $pdo->query("
        SELECT
            movie_id,
            provider_id,
            provider_name,
            display_priority,
            is_active,
            last_checked
        FROM streaming_providers
        WHERE movie_id IN ($placeholders)
        ORDER BY movie_id, display_priority
    ");
    $providers = $stmt->fetchAll(PDO::FETCH_ASSOC);

    if (empty($providers)) {
        echo "❌ NO PROVIDER DATA FOUND for any Wrecking Crew entry!\n";
    } else {
        foreach ($providers as $p) {
            echo "\nMovie ID {$p['movie_id']}:\n";
            echo "  Provider: {$p['provider_name']} (ID: {$p['provider_id']})\n";
            echo "  Priority: {$p['display_priority']}\n";
            echo "  Active: {$p['is_active']}\n";
            echo "  Last Checked: " . ($p['last_checked'] ?? 'Never') . "\n";
        }
    }
}

// 3. Check YouTube channel info for ID 14
echo "\n\n3. YOUTUBE TRAILER ANALYSIS:\n";
echo "-----------------------------\n";
foreach ($movies as $movie) {
    if (!empty($movie['youtube_id'])) {
        echo "\nMovie ID {$movie['id']} - YouTube ID: {$movie['youtube_id']}\n";
        echo "  Full URL: https://www.youtube.com/watch?v={$movie['youtube_id']}\n";

        // Try to fetch YouTube data
        $apiKey = 'AIzaSyBjZruHqjPi2I5XEkpfoNMO5LY-8pzbvgs';
        $url = "https://www.googleapis.com/youtube/v3/videos?part=snippet&id={$movie['youtube_id']}&key=$apiKey";

        $ch = curl_init($url);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, 5);
        $response = curl_exec($ch);
        curl_close($ch);

        if ($response) {
            $data = json_decode($response, true);
            if (isset($data['items'][0]['snippet'])) {
                $snippet = $data['items'][0]['snippet'];
                echo "  Channel: {$snippet['channelTitle']}\n";
                echo "  Published: {$snippet['publishedAt']}\n";

                // Check if Prime Video mentioned
                $combined = $snippet['title'] . ' ' . $snippet['description'];
                if (stripos($combined, 'prime') !== false || stripos($combined, 'amazon') !== false) {
                    echo "  ✅ PRIME VIDEO MENTIONED in title/description\n";
                } else {
                    echo "  ℹ️  No Prime Video mention detected\n";
                }
            }
        }
    }
}

// 4. Check for other duplicate movies
echo "\n\n4. OTHER DUPLICATE MOVIES:\n";
echo "---------------------------\n";
$stmt = $pdo->query("
    SELECT title, release_year, COUNT(*) as count
    FROM movies
    GROUP BY title, release_year
    HAVING count > 1
    ORDER BY count DESC
    LIMIT 10
");
$dupes = $stmt->fetchAll(PDO::FETCH_ASSOC);

if (empty($dupes)) {
    echo "No other duplicates found.\n";
} else {
    foreach ($dupes as $d) {
        echo "  '{$d['title']}' ({$d['release_year']}): {$d['count']} entries\n";
    }
}

echo "\n\n=== RECOMMENDED ACTIONS ===\n";
echo "1. Add Prime Video to streaming_providers for the correct movie ID\n";
echo "2. Decide which duplicate to keep (likely ID 280 with IMDB/TMDB data)\n";
echo "3. Delete or merge the duplicate entry\n";
echo "4. Verify movieshows2/3 display the correct entry\n";
?>
