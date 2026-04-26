<?php
error_reporting(0);
ini_set('display_errors', '0');

$host = isset($_SERVER['HTTP_HOST']) ? $_SERVER['HTTP_HOST'] : '';
if (strpos($host, 'findtorontoevents.ca') !== false || file_exists('/home/www/findtorontoevents.ca')) {
    $servername = 'mysql.50webs.com';
    $username   = 'ejaguiar1_stocks';
    $password   = 'stocks';
    $dbname     = 'ejaguiar1_stocks';
} else {
    $servername = 'localhost';
    $username   = 'admin';
    $password   = 'DEPLOY_WILL_REPLACE_THIS';
    $dbname     = 'ejaguiar1_stocks';
}

$FREECRYPTO_API_KEY    = 'qb8ddikglknpseumlz4w';
$CURRENCYLAYER_API_KEY = getenv('CURRENCY_LAYER_API_KEY') ? getenv('CURRENCY_LAYER_API_KEY') : '';
$FINNHUB_API_KEY       = 'cvstlkhr01qhup0t0j7gcvstlkhr01qhup0t0j80';

if (strpos($host, 'findtorontoevents.ca') !== false || file_exists('/home/www/findtorontoevents.ca')) {
    // Sports DB has its own MySQL user on 50webs (see goldmine_tracker.php — ejaguiar1_stocks may lack GRANT on this DB).
    $sports_servername = 'mysql.50webs.com';
    $sports_username   = 'ejaguiar1_sportsbet';
    $sports_password   = 'eltonsportsbets';
    $sports_dbname     = 'ejaguiar1_sportsbet';
} else {
    $sports_servername = 'localhost';
    $sports_username   = 'admin';
    $sports_password   = 'DEPLOY_WILL_REPLACE_THIS';
    $sports_dbname     = 'ejaguiar1_sportsbet';
}

$THE_ODDS_API_KEY = 'b91c3bedfe2553cf90a5fa2003417b2a';
$ODDS_API_IO_KEY = getenv('ODDS_API_IO_KEY') ? getenv('ODDS_API_IO_KEY') : '';
$FMP_API_KEY     = 'iF4K10WedJZINDhUWGXlGAiA57rn4sRD';
$MASSIVE_API_KEY = 'fy4jr0InvOwOQuK43jLspga5xqhQr0Lq';

// Mercury feedback (April 2026) — Tier-1/Tier-2 paid services. Read from env
// only; never commit keys here. PR 1 ships schema + free-tier wiring; the
// callers below are added in PR 2/3 once budget is approved.
$PREDICTION_HUNT_API_KEY = getenv('PREDICTION_HUNT_API_KEY') ? getenv('PREDICTION_HUNT_API_KEY') : '';
$OPENWEATHER_API_KEY     = getenv('OPENWEATHER_API_KEY') ? getenv('OPENWEATHER_API_KEY') : '';
?>
