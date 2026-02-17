<?php
/**
 * db_import_runner.php
 * Server-side DB import helper — deployed temporarily by GitHub Actions.
 * Protected by a secret token passed as ?token=SECRET
 * Accepts a POST with JSON body: { "token": "...", "db": "...", "dump": "<base64(gzip(sql))>" }
 *
 * Usage: POST /path/to/db_import_runner.php
 *        Body: application/json with token, db, dump fields
 */

// ── Authentication ────────────────────────────────────────────────────────────
$raw   = file_get_contents('php://input');
$input = json_decode($raw, true) ?: [];

$expected_token = getenv('DB_SCRIPT_TOKEN') ?: (defined('DB_SCRIPT_TOKEN') ? DB_SCRIPT_TOKEN : '');
$provided_token = $input['token'] ?? ($_GET['token'] ?? '');

if (empty($expected_token) || !hash_equals($expected_token, $provided_token)) {
    http_response_code(403);
    header('Content-Type: application/json');
    echo json_encode(['error' => 'Forbidden']);
    exit;
}

// ── Config ────────────────────────────────────────────────────────────────────
$db_host = 'localhost';
$db_user = getenv('DB_USER') ?: 'admin';
$db_pass = getenv('DB_PASS') ?: '';

$dbname    = $input['db']   ?? '';
$dump_b64  = $input['dump'] ?? '';

if (empty($dbname) || empty($dump_b64)) {
    http_response_code(400);
    header('Content-Type: application/json');
    echo json_encode(['error' => 'Missing db or dump field']);
    exit;
}

if (!preg_match('/^[a-zA-Z0-9_]+$/', $dbname)) {
    http_response_code(400);
    header('Content-Type: application/json');
    echo json_encode(['error' => 'Invalid database name']);
    exit;
}

// ── Decode dump ───────────────────────────────────────────────────────────────
$compressed = base64_decode($dump_b64);
if ($compressed === false) {
    http_response_code(400);
    echo json_encode(['error' => 'Invalid base64 data']);
    exit;
}

$sql = gzdecode($compressed);
if ($sql === false) {
    http_response_code(400);
    echo json_encode(['error' => 'Failed to decompress dump']);
    exit;
}

// ── Import via mysql CLI (fastest) ───────────────────────────────────────────
$import_ok = false;

if (function_exists('proc_open') && !in_array('proc_open', array_map('trim', explode(',', ini_get('disable_functions'))))) {
    $tmp_file = tempnam(sys_get_temp_dir(), 'db_import_') . '.sql';
    file_put_contents($tmp_file, $sql);

    $escaped_pass = escapeshellarg($db_pass);
    $escaped_user = escapeshellarg($db_user);
    $escaped_db   = escapeshellarg($dbname);
    $cmd = "mysql -h " . escapeshellarg($db_host) . " -u $escaped_user -p$escaped_pass $escaped_db < " . escapeshellarg($tmp_file) . " 2>&1";

    exec($cmd, $out, $exit_code);
    unlink($tmp_file);

    if ($exit_code === 0) {
        $import_ok = true;
    }
}

// ── Fallback: PDO statement-by-statement ─────────────────────────────────────
if (!$import_ok) {
    try {
        $pdo = new PDO("mysql:host=$db_host;dbname=$dbname;charset=utf8mb4", $db_user, $db_pass, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        ]);
        $pdo->setAttribute(PDO::MYSQL_ATTR_USE_BUFFERED_QUERY, true);

        // Split SQL into individual statements
        $statements = preg_split('/;\s*\n/', $sql, -1, PREG_SPLIT_NO_EMPTY);
        $executed = 0;
        $errors = [];
        foreach ($statements as $stmt) {
            $stmt = trim($stmt);
            if (empty($stmt) || str_starts_with($stmt, '--')) continue;
            try {
                $pdo->exec($stmt);
                $executed++;
            } catch (PDOException $e) {
                $errors[] = substr($e->getMessage(), 0, 200);
            }
        }
        $import_ok = (count($errors) === 0);
    } catch (Exception $e) {
        header('Content-Type: application/json');
        http_response_code(500);
        echo json_encode(['error' => 'PDO connection failed: ' . $e->getMessage()]);
        exit;
    }
}

header('Content-Type: application/json');
echo json_encode([
    'status'    => $import_ok ? 'ok' : 'error',
    'db'        => $dbname,
    'timestamp' => date('c'),
]);
