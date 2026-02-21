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
$_decoded = json_decode($raw, true);
$input = is_array($_decoded) ? $_decoded : array();

$expected_token = 'IMPORT_TOKEN_PLACEHOLDER';
$provided_token = isset($input['token']) ? $input['token'] : (isset($_GET['token']) ? $_GET['token'] : '');

if ($expected_token === '' || substr($expected_token, 0, 7) === 'IMPORT_' || $expected_token !== $provided_token) {
    header('HTTP/1.1 403 Forbidden');
    header('Content-Type: application/json');
    echo json_encode(array('error' => 'Forbidden'));
    exit;
}

// ── Config ────────────────────────────────────────────────────────────────────
$db_host = 'localhost';
$db_user = 'IMPORT_DB_USER_PLACEHOLDER';
$db_pass = 'IMPORT_DB_PASS_PLACEHOLDER';

$dbname    = isset($input['db'])   ? $input['db']   : (isset($_GET['db']) ? $_GET['db'] : '');
$dump_b64  = isset($input['dump']) ? $input['dump'] : '';
$file_mode = isset($_GET['file']) && $_GET['file'] === '1';

// File mode: read dump from a file on disk (uploaded via FTP) instead of POST body
if ($file_mode && $dbname !== '') {
    $dump_file = dirname(__FILE__) . '/_sync_dumps/' . basename($dbname) . '.b64gz';
    if (file_exists($dump_file)) {
        $dump_b64 = trim(file_get_contents($dump_file));
    } else {
        header('HTTP/1.1 404 Not Found');
        header('Content-Type: application/json');
        echo json_encode(array('error' => 'Dump file not found: ' . basename($dbname) . '.b64gz'));
        exit;
    }
}

if ($dbname === '' || $dump_b64 === '') {
    header('HTTP/1.1 400 Bad Request');
    header('Content-Type: application/json');
    echo json_encode(array('error' => 'Missing db or dump field'));
    exit;
}

if (!preg_match('/^[a-zA-Z0-9_]+$/', $dbname)) {
    header('HTTP/1.1 400 Bad Request');
    header('Content-Type: application/json');
    echo json_encode(array('error' => 'Invalid database name'));
    exit;
}

// ── Decode dump ───────────────────────────────────────────────────────────────
$compressed = base64_decode($dump_b64);
if ($compressed === false) {
    header('HTTP/1.1 400 Bad Request');
    echo json_encode(array('error' => 'Invalid base64 data'));
    exit;
}

$sql = gzdecode($compressed);
if ($sql === false) {
    header('HTTP/1.1 400 Bad Request');
    echo json_encode(array('error' => 'Failed to decompress dump'));
    exit;
}

// ── Import via mysql CLI (fastest) ───────────────────────────────────────────
$import_ok = false;

$_dis_raw = explode(',', ini_get('disable_functions'));
$_dis_fns = array();
foreach ($_dis_raw as $_df) { $_dis_fns[] = trim($_df); }
if (function_exists('exec') && !in_array('exec', $_dis_fns)) {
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
        $pdo = new PDO("mysql:host=$db_host;dbname=$dbname;charset=utf8mb4", $db_user, $db_pass, array(
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        ));
        $pdo->setAttribute(PDO::MYSQL_ATTR_USE_BUFFERED_QUERY, true);

        $statements = preg_split('/;\s*\n/', $sql, -1, PREG_SPLIT_NO_EMPTY);
        $executed = 0;
        $pdo_errors = array();
        foreach ($statements as $stmt) {
            $stmt = trim($stmt);
            if ($stmt === '' || substr($stmt, 0, 2) === '--') continue;
            try {
                $pdo->exec($stmt);
                $executed++;
            } catch (PDOException $e) {
                $pdo_errors[] = substr($e->getMessage(), 0, 200);
            }
        }
        $import_ok = (count($pdo_errors) === 0);
    } catch (Exception $e) {
        header('Content-Type: application/json');
        header('HTTP/1.1 500 Internal Server Error');
        echo json_encode(array('error' => 'PDO connection failed: ' . $e->getMessage()));
        exit;
    }
}

header('Content-Type: application/json');
echo json_encode(array(
    'status'    => $import_ok ? 'ok' : 'error',
    'db'        => $dbname,
    'timestamp' => date('c'),
));
