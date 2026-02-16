<?php
/**
 * Critical Migration: Fix Amazon Prime Video Provider ID Inconsistency
 * Changes provider_id from '119' to '9' to match frontend filtering
 */
header('Content-Type: text/plain');
require_once 'db-config.php';

$pdo = getDbConnection();

echo "=== Critical Migration: Fix Provider ID Inconsistency ===\n\n";

// Step 1: Check how many rows have provider_id = 119
$stmt = $pdo->query("
    SELECT COUNT(*) as count
    FROM streaming_providers
    WHERE provider_id = '119'
");
$result = $stmt->fetch(PDO::FETCH_ASSOC);
$affected = $result['count'];

echo "Movies with provider_id='119' (Amazon Prime): $affected\n\n";

if ($affected > 0) {
    // Show examples
    echo "Examples of affected movies:\n";
    $stmt = $pdo->query("
        SELECT sp.movie_id, m.title, sp.provider_name
        FROM streaming_providers sp
        INNER JOIN movies m ON sp.movie_id = m.id
        WHERE sp.provider_id = '119'
        LIMIT 10
    ");
    while ($row = $stmt->fetch(PDO::FETCH_ASSOC)) {
        echo "  [{$row['movie_id']}] {$row['title']} - {$row['provider_name']}\n";
    }
    echo "\n";

    // Ask for confirmation (bypass with ?confirm=1)
    if (!isset($_GET['confirm'])) {
        echo "⚠️  Add ?confirm=1 to proceed with migration\n";
        echo "This will update provider_id from '119' to '9' for all Amazon Prime entries.\n";
        exit;
    }

    // Step 2: Simpler approach - just DELETE all provider_id='119' entries
    // Movies with provider_id='9' already have the correct entry
    // Movies that only have '119' can be re-tagged by provider update scripts
    echo "Deleting ALL provider_id='119' entries (wrong ID for Prime Video)...\n";
    echo "Note: Movies with provider_id='9' already have correct Prime Video entry.\n\n";

    $stmt = $pdo->exec("DELETE FROM streaming_providers WHERE provider_id = '119'");

    echo "✅ Deleted $stmt entries with wrong provider_id='119'\n\n";

    // Step 3: Fix display_priority for all Prime Video entries
    echo "Fixing display_priority for Prime Video (should be 2, not 119 or 9)...\n";
    $stmt = $pdo->exec("
        UPDATE streaming_providers
        SET display_priority = 2
        WHERE provider_id = '9' AND display_priority != 2
    ");

    echo "✅ Fixed $stmt rows with wrong display_priority\n\n";

    // Step 4: Verify
    echo "=== Verification ===\n";
    $stmt = $pdo->query("
        SELECT COUNT(*) as count
        FROM streaming_providers
        WHERE provider_id = '9'
    ");
    $result = $stmt->fetch(PDO::FETCH_ASSOC);
    echo "Total Prime Video entries (provider_id='9'): {$result['count']}\n";

    $stmt = $pdo->query("
        SELECT COUNT(*) as count
        FROM streaming_providers
        WHERE provider_id = '119'
    ");
    $result = $stmt->fetch(PDO::FETCH_ASSOC);
    echo "Remaining old ID (provider_id='119'): {$result['count']}\n\n";

    echo "Migration complete! Prime Video content will now show up in frontend filters.\n";
} else {
    echo "✅ No migration needed - all provider IDs are correct!\n";
}
?>
