<?php
error_reporting(0);
ini_set('display_errors', '0');

$host = isset($_SERVER['HTTP_HOST']) ? $_SERVER['HTTP_HOST'] : '';
if (strpos($host, 'findtorontoevents.ca') !== false || file_exists('/home/www/findtorontoevents.ca')) {
    $servername = 'mysql.50webs.com';
    $username   = 'ejaguiar1_stocks';
    // Password must be set in the server environment — never commit credentials.
    $password   = getenv('DB_STOCKS_PASSWORD') !== false ? getenv('DB_STOCKS_PASSWORD') : '';
    $dbname     = 'ejaguiar1_stocks';
} else {
    $servername = 'localhost';
    $username   = 'admin';
    $password   = getenv('DB_STOCKS_PASSWORD') !== false ? getenv('DB_STOCKS_PASSWORD') : 'DEPLOY_WILL_REPLACE_THIS';
    $dbname     = 'ejaguiar1_stocks';
}

// API keys — always read from environment; never hardcode in source control.
$FREECRYPTO_API_KEY    = getenv('FREECRYPTO_API_KEY') !== false ? getenv('FREECRYPTO_API_KEY') : '';
$CURRENCYLAYER_API_KEY = getenv('CURRENCY_LAYER_API_KEY') !== false ? getenv('CURRENCY_LAYER_API_KEY') : '';
$FINNHUB_API_KEY       = getenv('FINNHUB_API_KEY') !== false ? getenv('FINNHUB_API_KEY') : '';

if (strpos($host, 'findtorontoevents.ca') !== false || file_exists('/home/www/findtorontoevents.ca')) {
    // Sports DB has its own MySQL user on 50webs (see goldmine_tracker.php — ejaguiar1_stocks may lack GRANT on this DB).
    $sports_servername = 'mysql.50webs.com';
    $sports_username   = 'ejaguiar1_sportsbet';
    $sports_password   = getenv('DB_SPORTS_PASSWORD') !== false ? getenv('DB_SPORTS_PASSWORD') : '';
    $sports_dbname     = 'ejaguiar1_sportsbet';
} else {
    $sports_servername = 'localhost';
    $sports_username   = 'admin';
    $sports_password   = getenv('DB_SPORTS_PASSWORD') !== false ? getenv('DB_SPORTS_PASSWORD') : 'DEPLOY_WILL_REPLACE_THIS';
    $sports_dbname     = 'ejaguiar1_sportsbet';
}

$THE_ODDS_API_KEY = getenv('THE_ODDS_API_KEY') !== false ? getenv('THE_ODDS_API_KEY') : '';
$ODDS_API_IO_KEY  = getenv('ODDS_API_IO_KEY') !== false ? getenv('ODDS_API_IO_KEY') : '';
$FMP_API_KEY      = getenv('FMP_API_KEY') !== false ? getenv('FMP_API_KEY') : '';
$MASSIVE_API_KEY  = getenv('MASSIVE_API_KEY') !== false ? getenv('MASSIVE_API_KEY') : '';

// Mercury feedback (April 2026) — Tier-1/Tier-2 paid services. Read from env
// only; never commit keys here. PR 1 ships schema + free-tier wiring; the
// callers below are added in PR 2/3 once budget is approved.
$PREDICTION_HUNT_API_KEY = getenv('PREDICTION_HUNT_API_KEY') ? getenv('PREDICTION_HUNT_API_KEY') : '';
$OPENWEATHER_API_KEY     = getenv('OPENWEATHER_API_KEY') ? getenv('OPENWEATHER_API_KEY') : '';

// Server-only overrides for 50webs: PHP rarely sees DB_* env vars unless php.ini /
// Apache SetEnv is configured. CI deploy scripts inline credentials into a
// generated db_config.php; FTP deploys must NOT overwrite that file OR you must
// upload db_secrets_50webs.php (see db_secrets_50webs.php.example). Never commit
// the live secrets file.
$_sb_sec = dirname(__FILE__) . '/db_secrets_50webs.php';
if (file_exists($_sb_sec)) {
    require_once $_sb_sec;
}
?>
