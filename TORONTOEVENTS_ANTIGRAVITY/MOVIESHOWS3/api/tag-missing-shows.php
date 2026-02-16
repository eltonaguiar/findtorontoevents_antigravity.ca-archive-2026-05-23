<?php
/**
 * Tag specific missing shows with their streaming providers
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$pdo = getDbConnection();

$showsToTag = array(
    array(
        'search' => 'Snake Killer',
        'providers' => array(
            array('id' => '9', 'name' => 'Prime Video', 'logo' => 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg', 'priority' => 2)
        )
    ),
    array(
        'search' => 'Take That',
        'providers' => array(
            array('id' => '8', 'name' => 'Netflix', 'logo' => 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg', 'priority' => 1),
            array('id' => '9', 'name' => 'Prime Video', 'logo' => 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg', 'priority' => 2)
        )
    )
);

foreach ($showsToTag as $item) {
    echo "Searching for: {$item['search']}\n";

    $stmt = $pdo->prepare("SELECT id, title, type, tmdb_id FROM movies WHERE title LIKE ?");
    $stmt->execute(array('%' . $item['search'] . '%'));
    $movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

    if (empty($movies)) {
        echo "  ❌ Not found in database\n\n";
        continue;
    }

    foreach ($movies as $movie) {
        echo "  Found: {$movie['title']} (ID: {$movie['id']}, Type: {$movie['type']})\n";

        // Check current providers
        $stmt = $pdo->prepare("
            SELECT provider_name FROM streaming_providers
            WHERE movie_id = ? AND is_active = 1
        ");
        $stmt->execute(array($movie['id']));
        $existing = $stmt->fetchAll(PDO::FETCH_COLUMN);

        if (!empty($existing)) {
            echo "    Current providers: " . implode(', ', $existing) . "\n";
        }

        // Add new providers
        foreach ($item['providers'] as $provider) {
            $stmt = $pdo->prepare("
                INSERT INTO streaming_providers
                    (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
                VALUES
                    (?, ?, ?, ?, ?, 1)
                ON DUPLICATE KEY UPDATE
                    is_active = 1,
                    last_checked = NOW()
            ");
            $stmt->execute(array(
                $movie['id'],
                $provider['id'],
                $provider['name'],
                $provider['logo'],
                $provider['priority']
            ));
            echo "    ✅ Added: {$provider['name']}\n";
        }
        echo "\n";
    }
}

echo "Done!\n";
?>
