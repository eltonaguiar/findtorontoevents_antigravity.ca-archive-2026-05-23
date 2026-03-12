<?php
/**
 * Database configuration for Live Trading Monitor (live-monitor/api/)
 * Credentials are injected at deploy time by the torontoevent-deploy-live-monitor workflow.
 * Do NOT commit real credentials here — this file is overwritten on each deploy.
 */
error_reporting(0);
ini_set('display_errors', '0');

$servername = 'localhost';
$username   = 'admin';
$password   = 'DEPLOY_WILL_REPLACE_THIS';
$dbname     = 'ejaguiar1_stocks';

// API Keys for real-time data sources
$FREECRYPTO_API_KEY    = 'qb8ddikglknpseumlz4w';
$CURRENCYLAYER_API_KEY = getenv('CURRENCY_LAYER_API_KEY') ?: '';
$FINNHUB_API_KEY       = 'cvstlkhr01qhup0t0j7gcvstlkhr01qhup0t0j80';

// Sports Betting — separate database (same admin user on torontoevent.net)
$sports_servername = 'localhost';
$sports_username   = 'admin';
$sports_password   = 'DEPLOY_WILL_REPLACE_THIS';
$sports_dbname     = 'ejaguiar1_sportsbet';

// The Odds API (free tier: 500 credits/month)
$THE_ODDS_API_KEY = 'b91c3bedfe2553cf90a5fa2003417b2a';

// Supplemental data API keys
$FMP_API_KEY     = 'iF4K10WedJZINDhUWGXlGAiA57rn4sRD';
$MASSIVE_API_KEY = 'fy4jr0InvOwOQuK43jLspga5xqhQr0Lq';
?>
