<?php
/**
 * Provider Coverage Statistics
 * Shows how many movies/shows have streaming providers tagged
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$pdo = getDbConnection();

echo "=== Streaming Provider Coverage Statistics ===\n\n";

// Total movies and TV shows
$stmt = $pdo->query("SELECT type, COUNT(*) as count FROM movies GROUP BY type");
$typeStats = array();
$totalCount = 0;
while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
    $typeStats[$row['type']] = $row['count'];
    $totalCount += $row['count'];
}

echo "Total Content:\n";
foreach ($typeStats as $type => $count) {
    echo "  $type: $count\n";
}
echo "  TOTAL: $totalCount\n\n";

// Movies/shows with at least one provider
$stmt = $pdo->query("
    SELECT m.type, COUNT(DISTINCT m.id) as count
    FROM movies m
    INNER JOIN streaming_providers sp ON m.id = sp.movie_id
    WHERE sp.is_active = 1
    GROUP BY m.type
");
$taggedStats = array();
$totalTagged = 0;
while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
    $taggedStats[$row['type']] = $row['count'];
    $totalTagged += $row['count'];
}

echo "Content with Providers:\n";
foreach ($typeStats as $type => $count) {
    $tagged = isset($taggedStats[$type]) ? $taggedStats[$type] : 0;
    $percentage = ($count > 0) ? round(($tagged / $count) * 100, 1) : 0;
    echo "  $type: $tagged / $count ($percentage%)\n";
}
$totalPercentage = ($totalCount > 0) ? round(($totalTagged / $totalCount) * 100, 1) : 0;
echo "  TOTAL: $totalTagged / $totalCount ($totalPercentage%)\n\n";

// Provider breakdown
$stmt = $pdo->query("
    SELECT sp.provider_name, COUNT(DISTINCT sp.movie_id) as count
    FROM streaming_providers sp
    WHERE sp.is_active = 1
    GROUP BY sp.provider_name
    ORDER BY count DESC
");

echo "Breakdown by Provider:\n";
while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
    echo "  {$row['provider_name']}: {$row['count']}\n";
}

echo "\n";

// Recent popular shows without providers
$stmt = $pdo->query("
    SELECT m.id, m.title, m.type, m.release_year
    FROM movies m
    LEFT JOIN streaming_providers sp ON m.id = sp.movie_id AND sp.is_active = 1
    WHERE sp.id IS NULL
    AND m.release_year >= 2020
    ORDER BY m.created_at DESC
    LIMIT 20
");

echo "Recent Content Missing Providers (sample):\n";
while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
    echo "  [{$row['id']}] {$row['title']} ({$row['type']}, {$row['release_year']})\n";
}

?>
