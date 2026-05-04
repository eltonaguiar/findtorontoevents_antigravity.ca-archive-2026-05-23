<?php
error_reporting(0);
ini_set('display_errors', '0');

/**
 * Read a single key from a .env file in the same directory.
 * Returns null if the file or key is not found.
 */
function _lm_read_env_file($key) {
    $env_file = __DIR__ . '/.env';
    if (!file_exists($env_file)) return null;
    $lines = file($env_file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    foreach ($lines as $line) {
        $line = trim($line);
        if ($line === '' || $line[0] === '#') continue;
        $pos = strpos($line, '=');
        if ($pos === false) continue;
        if (trim(substr($line, 0, $pos)) === $key) {
            return trim(substr($line, $pos + 1));
        }
    }
    return null;
}

/**
 * Get a credential value: tries getenv() → $_ENV → .env file → $default.
 * On 50webs shared hosting, getenv() returns false for custom vars; the
 * .env file in the same directory is the intended server-side override.
 */
function _lm_cred($key, $default = '') {
    $v = getenv($key);
    if ($v !== false && $v !== '') return $v;
    if (isset($_ENV[$key]) && $_ENV[$key] !== '') return $_ENV[$key];
    $v = _lm_read_env_file($key);
    if ($v !== null && $v !== '') return $v;
    return $default;
}

$host = isset($_SERVER['HTTP_HOST']) ? $_SERVER['HTTP_HOST'] : '';
if (strpos($host, 'findtorontoevents.ca') !== false || file_exists('/home/www/findtorontoevents.ca')) {
    $servername = 'mysql.50webs.com';
    $username   = 'ejaguiar1_stocks';
    // Password via _lm_cred(): getenv → $_ENV → .env file (50webs can't set env vars for PHP).
    $password   = _lm_cred('DB_STOCKS_PASSWORD');
    $dbname     = 'ejaguiar1_stocks';
} else {
    $servername = 'localhost';
    $username   = 'admin';
    $password   = _lm_cred('DB_STOCKS_PASSWORD', 'DEPLOY_WILL_REPLACE_THIS');
    $dbname     = 'ejaguiar1_stocks';
}

// API keys — always read from environment; never hardcode in source control.
$FREECRYPTO_API_KEY    = _lm_cred('FREECRYPTO_API_KEY');
$CURRENCYLAYER_API_KEY = _lm_cred('CURRENCY_LAYER_API_KEY');
$FINNHUB_API_KEY       = _lm_cred('FINNHUB_API_KEY');

if (strpos($host, 'findtorontoevents.ca') !== false || file_exists('/home/www/findtorontoevents.ca')) {
    // Sports DB has its own MySQL user on 50webs (see goldmine_tracker.php — ejaguiar1_stocks may lack GRANT on this DB).
    $sports_servername = 'mysql.50webs.com';
    $sports_username   = 'ejaguiar1_sportsbet';
    $sports_password   = _lm_cred('DB_SPORTS_PASSWORD');
    $sports_dbname     = 'ejaguiar1_sportsbet';
} else {
    $sports_servername = 'localhost';
    $sports_username   = 'admin';
    $sports_password   = _lm_cred('DB_SPORTS_PASSWORD', 'DEPLOY_WILL_REPLACE_THIS');
    $sports_dbname     = 'ejaguiar1_sportsbet';
}

$THE_ODDS_API_KEY = _lm_cred('THE_ODDS_API_KEY');
$ODDS_API_IO_KEY  = _lm_cred('ODDS_API_IO_KEY');
$FMP_API_KEY      = _lm_cred('FMP_API_KEY');
$MASSIVE_API_KEY  = _lm_cred('MASSIVE_API_KEY');

// Mercury feedback (April 2026) — Tier-1/Tier-2 paid services. Read from env
// only; never commit keys here. PR 1 ships schema + free-tier wiring; the
// callers below are added in PR 2/3 once budget is approved.
$PREDICTION_HUNT_API_KEY = _lm_cred('PREDICTION_HUNT_API_KEY');
$OPENWEATHER_API_KEY     = _lm_cred('OPENWEATHER_API_KEY');
?>
