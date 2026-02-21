<?php
/**
 * db_export_runner.php
 * Server-side DB export helper — deployed temporarily by GitHub Actions.
 * Protected by a secret token passed as ?token=SECRET
 * Returns a gzipped SQL dump of all databases as a JSON response.
 *
 * Usage: GET /path/to/db_export_runner.php?token=SECRET&db=ejaguiar1_events
 *        GET /path/to/db_export_runner.php?token=SECRET&db=ALL
 */

// ── Authentication ────────────────────────────────────────────────────────────
$expected_token = getenv('DB_SCRIPT_TOKEN') ?: (defined('DB_SCRIPT_TOKEN') ? DB_SCRIPT_TOKEN : '');
$provided_token = $_GET['token'] ?? '';

if (empty($expected_token) || !hash_equals($expected_token, $provided_token)) {
    http_response_code(403);
    header('Content-Type: application/json');
    echo json_encode(['error' => 'Forbidden']);
    exit;
}

// ── Extend execution time (shared hosting default is often 30s) ──────────────
@set_time_limit(300);
@ini_set('max_execution_time', '300');

// ── Config ────────────────────────────────────────────────────────────────────
$db_host = 'localhost';

// Per-database credentials map — injected by GitHub Actions workflow.
// Placeholder is replaced at deploy time with a JSON string.
// Format: {"ejaguiar1_dbname": ["mysql_user", "mysql_pass"], ...}
$_db_creds_json    = getenv('DB_CREDENTIALS_JSON') ?: 'DB_CREDENTIALS_JSON_PLACEHOLDER';
$db_credentials_map = json_decode($_db_creds_json, true) ?: [];
// Fallback for any DB not in the map
$db_user_default   = getenv('DB_USER') ?: 'ejaguiar1';
$db_pass_default   = getenv('DB_PASS') ?: '';

$all_databases = [
    'ejaguiar1_deals',
    'ejaguiar1_events',
    'ejaguiar1_favcreators',
    'ejaguiar1_memecoin',
    'ejaguiar1_news',
    'ejaguiar1_sportsbet',
    'ejaguiar1_stocks',
    'ejaguiar1_tvmovietrailers',
];

$requested_db = $_GET['db'] ?? 'ALL';

// Health-check ping — returns immediately without touching any database
if ($requested_db === '__ping__') {
    header('Content-Type: application/json');
    echo json_encode(['status' => 'ok', 'ping' => true, 'timestamp' => date('c')]);
    exit;
}

$databases_to_export = ($requested_db === 'ALL') ? $all_databases : [$requested_db];

// ── Export ────────────────────────────────────────────────────────────────────
$results = [];
$errors  = [];

foreach ($databases_to_export as $dbname) {
    // Reset time limit per database to avoid cumulative timeout
    @set_time_limit(120);

    if (!preg_match('/^[a-zA-Z0-9_]+$/', $dbname)) {
        $errors[] = "Invalid database name: $dbname";
        continue;
    }

    // Resolve per-DB credentials
    $cred    = $db_credentials_map[$dbname] ?? [$db_user_default, $db_pass_default];
    $db_user = $cred[0];
    $db_pass = $cred[1];

    // Try exec() with mysqldump first (fastest, most complete)
    $dump_sql = '';
    if (function_exists('exec') && !in_array('exec', array_map('trim', explode(',', ini_get('disable_functions'))))) {
        $escaped_pass = escapeshellarg($db_pass);
        $escaped_user = escapeshellarg($db_user);
        $escaped_db   = escapeshellarg($dbname);
        $cmd = "mysqldump -h " . escapeshellarg($db_host) . " -u $escaped_user -p$escaped_pass"
             . " --single-transaction --routines --triggers $escaped_db 2>&1";
        exec($cmd, $lines, $exit_code);
        if ($exit_code === 0) {
            $dump_sql = implode("\n", $lines);
        } else {
            // mysqldump failed — fall through to PDO export
            $dump_sql = '';
        }
    }

    // Fallback: PDO row-by-row export
    if (empty($dump_sql)) {
        try {
            $pdo = new PDO("mysql:host=$db_host;dbname=$dbname;charset=utf8mb4", $db_user, $db_pass, [
                PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            ]);
            $dump_sql = pdo_dump_database($pdo, $dbname);
        } catch (Exception $e) {
            $errors[] = "Failed to export $dbname: " . $e->getMessage();
            continue;
        }
    }

    // Gzip + base64 for safe JSON transport
    $compressed = gzencode($dump_sql, 9);
    $results[$dbname] = base64_encode($compressed);
}

header('Content-Type: application/json');
echo json_encode([
    'status'    => empty($errors) ? 'ok' : 'partial',
    'exported'  => array_keys($results),
    'errors'    => $errors,
    'dumps'     => $results,   // base64(gzip(sql))
    'timestamp' => date('c'),
], JSON_PRETTY_PRINT);

// ── PDO fallback dump function ────────────────────────────────────────────────
function pdo_dump_database(PDO $pdo, string $dbname): string {
    $sql = "-- PDO export of `$dbname`\n";
    $sql .= "-- Generated: " . date('Y-m-d H:i:s') . "\n\n";
    $sql .= "SET FOREIGN_KEY_CHECKS=0;\n\n";

    $tables = $pdo->query("SHOW TABLES")->fetchAll(PDO::FETCH_COLUMN);

    foreach ($tables as $table) {
        // Table structure
        $create = $pdo->query("SHOW CREATE TABLE `$table`")->fetch(PDO::FETCH_NUM);
        $sql .= "DROP TABLE IF EXISTS `$table`;\n";
        $sql .= $create[1] . ";\n\n";

        // Table data
        $rows = $pdo->query("SELECT * FROM `$table`")->fetchAll(PDO::FETCH_ASSOC);
        if (!empty($rows)) {
            $cols = '`' . implode('`, `', array_keys($rows[0])) . '`';
            $sql .= "INSERT INTO `$table` ($cols) VALUES\n";
            $chunks = array_chunk($rows, 500);
            foreach ($chunks as $chunk) {
                $values = [];
                foreach ($chunk as $row) {
                    $escaped = array_map(fn($v) => ($v === null) ? 'NULL' : $pdo->quote($v), $row);
                    $values[] = '(' . implode(', ', $escaped) . ')';
                }
                $sql .= implode(",\n", $values) . ";\n";
            }
            $sql .= "\n";
        }
    }

    $sql .= "SET FOREIGN_KEY_CHECKS=1;\n";
    return $sql;
}
