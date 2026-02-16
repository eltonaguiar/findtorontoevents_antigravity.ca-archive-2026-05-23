<?php
/**
 * Fix ALL display_priority values to use correct 1-10 scale
 * Auth: ?key=imdb_scrape_2026
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

if (!isset($_GET['key']) || $_GET['key'] !== 'imdb_scrape_2026') {
    die("Access denied\n");
}

$pdo = getDbConnection();

echo "=== Fixing ALL Display Priorities ===\n\n";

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

$totalFixed = 0;

foreach ($priorityMap as $providerId => $correctPriority) {
    $stmt = $pdo->prepare("
        UPDATE streaming_providers
        SET display_priority = ?
        WHERE provider_id = ? AND display_priority != ?
    ");
    $stmt->execute(array($correctPriority, $providerId, $correctPriority));
    $fixed = $stmt->rowCount();

    if ($fixed > 0) {
        echo "Provider $providerId: Fixed $fixed entries to priority=$correctPriority\n";
        $totalFixed += $fixed;
    }
}

echo "\n✅ Total fixed: $totalFixed\n";
echo "Done!\n";
?>
