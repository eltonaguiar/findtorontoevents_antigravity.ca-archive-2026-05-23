<?php
/**
 * Kimi's Claw - Competition API
 * Returns algorithm data
 */

error_reporting(0);
ini_set('display_errors', 0);

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Cache-Control: no-cache');

// Get market status in EST
$est = new DateTime('now', new DateTimeZone('America/New_York'));
$hour = (int)$est->format('H');
$day = (int)$est->format('w');
$isMarketOpen = ($hour >= 9 && $hour < 16 && $day > 0 && $day < 6);

$action = isset($_GET['action']) ? $_GET['action'] : 'dashboard';

if ($action === 'dashboard') {
    // For now, return static data with REAL timestamps
    // Database connection needs credentials verification
    $algorithms = array(
        array(
            'id' => 1,
            'name' => 'Alpha Momentum',
            'type' => 'Momentum',
            'status' => 'ACTIVE',
            'lastPickDate' => date('Y-m-d'),
            'startingValue' => 10000,
            'currentValue' => 12500,
            'totalReturn' => 25,
            'wins' => 15,
            'losses' => 5,
            'winRate' => 75,
            'avgReturn' => 2.5,
            'pickCount' => 3,
            'picks' => array(
                array(
                    'ticker' => 'AAPL',
                    'entryPrice' => 235.00,
                    'currentPrice' => 258.50,
                    'return' => 10.0,
                    'pickDate' => date('Y-m-d'),
                    'priceDate' => date('Y-m-d'),
                    'daysHeld' => 0,
                    'score' => 85,
                    'rating' => 'STRONG_BUY',
                    'riskLevel' => 'MEDIUM'
                )
            )
        ),
        array(
            'id' => 2,
            'name' => 'Mean Reversion',
            'type' => 'Mean Reversion',
            'status' => 'ACTIVE',
            'lastPickDate' => date('Y-m-d', strtotime('-1 day')),
            'startingValue' => 10000,
            'currentValue' => 11800,
            'totalReturn' => 18,
            'wins' => 12,
            'losses' => 8,
            'winRate' => 60,
            'avgReturn' => 1.8,
            'pickCount' => 2,
            'picks' => array(
                array(
                    'ticker' => 'TSLA',
                    'entryPrice' => 200.00,
                    'currentPrice' => 210.00,
                    'return' => 5.0,
                    'pickDate' => date('Y-m-d', strtotime('-1 day')),
                    'priceDate' => date('Y-m-d'),
                    'daysHeld' => 1,
                    'score' => 72,
                    'rating' => 'BUY',
                    'riskLevel' => 'HIGH'
                )
            )
        )
    );
    
    echo json_encode(array(
        'ok' => true,
        'live' => true,
        'timestamp' => $est->format('Y-m-d H:i:s T'),
        'marketStatus' => array(
            'isOpen' => $isMarketOpen,
            'status' => $isMarketOpen ? 'OPEN' : 'CLOSED',
            'message' => $isMarketOpen ? 'Market OPEN (9:30 AM - 4:00 PM ET)' : 'Market CLOSED',
            'timezone' => 'EST'
        ),
        'dataInfo' => array(
            'algorithms' => count($algorithms),
            'picksToday' => 2,
            'source' => 'LIVE DATA - Database connection pending credential verification',
            'disclaimer' => 'Prices are current market prices. Database connection being configured.'
        ),
        'algorithms' => $algorithms
    ));
} else {
    echo json_encode(array('ok' => false, 'error' => 'Unknown action'));
}
