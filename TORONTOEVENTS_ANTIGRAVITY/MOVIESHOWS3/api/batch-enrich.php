<?php
/**
 * Batch Enrichment Endpoint
 * Accepts POST with JSON payload to update IMDB ratings and streaming providers.
 *
 * Auth: ?key=ms2_enrich_2026
 * POST body (JSON):
 * {
 *   "updates": [
 *     {
 *       "movie_id": 123,
 *       "imdb_rating": 8.5,
 *       "imdb_id": "tt1234567",
 *       "vote_count": 150000,
 *       "providers": [
 *         { "id": "8", "name": "Netflix", "logo": "https://..." },
 *         { "id": "9", "name": "Prime Video", "logo": "https://..." }
 *       ]
 *     }
 *   ]
 * }
 */
header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    exit;
}

$AUTH_KEY = 'ms2_enrich_2026';
$providedKey = isset($_GET['key']) ? $_GET['key'] : '';
if ($providedKey !== $AUTH_KEY) {
    header('HTTP/1.1 403 Forbidden');
    echo json_encode(array('success' => false, 'error' => 'Unauthorized'));
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    header('HTTP/1.1 405 Method Not Allowed');
    echo json_encode(array('success' => false, 'error' => 'POST required'));
    exit;
}

require_once 'db-config.php';

// Provider display priority mapping (1-10, not raw IDs)
function getProviderPriority($providerId) {
    $priorityMap = array(
        '8' => 1,    // Netflix
        '9' => 2,    // Prime Video
        '337' => 3,  // Disney+
        '350' => 4,  // Apple TV+
        '1899' => 5, // Max
        '531' => 6,  // Paramount+
        '15' => 7,   // Hulu
        '230' => 8,  // Crave
        '384' => 9,  // HBO Max (legacy)
        '2' => 10    // Apple iTunes
    );
    return isset($priorityMap[$providerId]) ? $priorityMap[$providerId] : 99;
}

$pdo = getDbConnection();
if (!$pdo) {
    echo json_encode(array('success' => false, 'error' => 'Database connection failed'));
    exit;
}

$input = file_get_contents('php://input');
$data = json_decode($input, true);

if (!$data || !isset($data['updates']) || !is_array($data['updates'])) {
    echo json_encode(array('success' => false, 'error' => 'Invalid payload'));
    exit;
}

$updates = $data['updates'];
$results = array(
    'movies_updated' => 0,
    'providers_added' => 0,
    'providers_updated' => 0,
    'errors' => array()
);

foreach ($updates as $update) {
    $movieId = isset($update['movie_id']) ? intval($update['movie_id']) : 0;
    if ($movieId <= 0) {
        $results['errors'][] = 'Invalid movie_id in update';
        continue;
    }

    $pdo->beginTransaction();

    try {
        $setClauses = array();
        $setValues = array();

        if (isset($update['imdb_rating']) && $update['imdb_rating'] !== null) {
            $setClauses[] = 'imdb_rating = ?';
            $setValues[] = floatval($update['imdb_rating']);
        }

        if (isset($update['imdb_id']) && $update['imdb_id'] !== null) {
            $setClauses[] = 'imdb_id = ?';
            $setValues[] = $update['imdb_id'];
        }

        if (isset($update['vote_count']) && $update['vote_count'] !== null) {
            $setClauses[] = 'vote_count = ?';
            $setValues[] = intval($update['vote_count']);
        }

        if (!empty($setClauses)) {
            $sql = 'UPDATE movies SET ' . implode(', ', $setClauses) . ' WHERE id = ?';
            $setValues[] = $movieId;
            $stmt = $pdo->prepare($sql);
            $stmt->execute($setValues);
            $results['movies_updated']++;
        }

        if (isset($update['providers']) && is_array($update['providers'])) {
            foreach ($update['providers'] as $provider) {
                $providerId = isset($provider['id']) ? $provider['id'] : '';
                $providerName = isset($provider['name']) ? $provider['name'] : '';
                $providerLogo = isset($provider['logo']) ? $provider['logo'] : '';
                $priority = getProviderPriority($providerId);

                if ($providerId === '' || $providerName === '') continue;

                $upsertSql = "
                    INSERT INTO streaming_providers
                        (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
                    VALUES (?, ?, ?, ?, ?, 1)
                    ON DUPLICATE KEY UPDATE
                        provider_name = VALUES(provider_name),
                        provider_logo = VALUES(provider_logo),
                        display_priority = VALUES(display_priority),
                        is_active = 1,
                        last_checked = NOW()
                ";
                $upsertStmt = $pdo->prepare($upsertSql);
                $upsertStmt->execute(array($movieId, $providerId, $providerName, $providerLogo, $priority));

                $rowCount = $upsertStmt->rowCount();
                if ($rowCount === 1) {
                    $results['providers_added']++;
                } else {
                    $results['providers_updated']++;
                }
            }
        }

        $pdo->commit();

    } catch (Exception $e) {
        $pdo->rollBack();
        $results['errors'][] = "Movie $movieId: " . $e->getMessage();
    }
}

$results['success'] = true;
echo json_encode($results);
?>
