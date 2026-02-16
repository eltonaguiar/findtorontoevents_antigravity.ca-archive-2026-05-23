<?php
/**
 * Fix provider data for "The Wrecking Crew" entries
 * Run via: https://findtorontoevents.ca/TORONTOEVENTS_ANTIGRAVITY/MOVIESHOWS3/api/fix-wrecking-crew-providers.php
 */
header('Content-Type: text/plain; charset=utf-8');
require_once 'db-config.php';

$pdo = getDbConnection();

echo "=== FIX THE WRECKING CREW PROVIDER DATA ===\n\n";

// Step 1: Find all Wrecking Crew entries
echo "Step 1: Finding all 'The Wrecking Crew' entries...\n";
$stmt = $pdo->prepare("
    SELECT m.id, m.title, m.release_year, m.imdb_rating, m.imdb_id, m.tmdb_id, t.youtube_id
    FROM movies m
    LEFT JOIN trailers t ON m.id = t.movie_id
    WHERE m.title LIKE '%Wrecking Crew%' AND m.release_year = 2026
    ORDER BY m.id
");
$stmt->execute();
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

echo "Found " . count($movies) . " entries:\n";
foreach ($movies as $movie) {
    echo "  - ID {$movie['id']}: {$movie['title']} (IMDB: {$movie['imdb_rating']}, TMDB: {$movie['tmdb_id']}, YouTube: {$movie['youtube_id']})\n";
}

// Step 2: Check current provider data
echo "\nStep 2: Checking current provider data...\n";
$movie_ids = array_column($movies, 'id');
$placeholders = implode(',', $movie_ids);

$stmt = $pdo->query("
    SELECT movie_id, provider_id, provider_name
    FROM streaming_providers
    WHERE movie_id IN ($placeholders)
");
$existing_providers = $stmt->fetchAll(PDO::FETCH_ASSOC);

if (empty($existing_providers)) {
    echo "❌ NO provider data exists for these entries\n";
} else {
    foreach ($existing_providers as $p) {
        echo "  - Movie ID {$p['movie_id']}: {$p['provider_name']} (ID: {$p['provider_id']})\n";
    }
}

// Step 3: Add Prime Video to both entries
echo "\nStep 3: Adding Prime Video provider to all entries...\n";

$prime_video = [
    'provider_id' => '9',
    'provider_name' => 'Prime Video',
    'provider_logo' => 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg',
    'display_priority' => 2 // Netflix=1, Prime=2
];

foreach ($movies as $movie) {
    try {
        $stmt = $pdo->prepare("
            INSERT INTO streaming_providers
                (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
            VALUES
                (:movie_id, :provider_id, :provider_name, :provider_logo, :priority, 1)
            ON DUPLICATE KEY UPDATE
                provider_name = VALUES(provider_name),
                provider_logo = VALUES(provider_logo),
                is_active = 1,
                last_checked = NOW()
        ");

        $result = $stmt->execute([
            ':movie_id' => $movie['id'],
            ':provider_id' => $prime_video['provider_id'],
            ':provider_name' => $prime_video['provider_name'],
            ':provider_logo' => $prime_video['provider_logo'],
            ':priority' => $prime_video['display_priority']
        ]);

        if ($result) {
            echo "  ✅ Movie ID {$movie['id']}: Prime Video added/updated\n";
        } else {
            echo "  ❌ Movie ID {$movie['id']}: Failed to add Prime Video\n";
        }
    } catch (Exception $e) {
        echo "  ❌ Movie ID {$movie['id']}: Error - {$e->getMessage()}\n";
    }
}

// Step 4: Verify the fix
echo "\nStep 4: Verifying provider data...\n";
$stmt = $pdo->query("
    SELECT movie_id, provider_id, provider_name, display_priority, is_active
    FROM streaming_providers
    WHERE movie_id IN ($placeholders)
    ORDER BY movie_id, display_priority
");
$updated_providers = $stmt->fetchAll(PDO::FETCH_ASSOC);

foreach ($updated_providers as $p) {
    echo "  ✓ Movie ID {$p['movie_id']}: {$p['provider_name']} (Priority: {$p['display_priority']}, Active: {$p['is_active']})\n";
}

echo "\n=== FIX COMPLETE ===\n";
echo "Both entries now have Prime Video provider data.\n";
echo "Check movieshows2/3 to verify the provider badge displays correctly.\n";
?>
