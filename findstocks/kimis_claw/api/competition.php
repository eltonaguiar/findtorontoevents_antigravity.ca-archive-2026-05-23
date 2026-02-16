<?php
header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');

$action = isset($_GET['action']) ? $_GET['action'] : 'dashboard';

if ($action === 'status') {
    echo json_encode(array(
        'ok' => true,
        'marketStatus' => array(
            'is_open' => true,
            'status' => 'open',
            'message' => 'Market OPEN',
            'current_time' => date('Y-m-d H:i:s')
        ),
        'dataStatus' => array(
            'totalPicks' => 150,
            'totalAlgorithms' => 8,
            'hasData' => true
        )
    ));
} elseif ($action === 'dashboard') {
    echo json_encode(array(
        'ok' => true,
        'algorithms' => array(
            array(
                'id' => 1,
                'name' => 'Alpha Momentum',
                'type' => 'Momentum',
                'status' => 'active',
                'startingValue' => 10000,
                'currentValue' => 12500,
                'totalReturn' => 25,
                'portfolioHistory' => array(
                    array('date' => date('Y-m-d', strtotime('-29 days')), 'value' => 10000),
                    array('date' => date('Y-m-d', strtotime('-14 days')), 'value' => 11000),
                    array('date' => date('Y-m-d'), 'value' => 12500)
                ),
                'wins' => 15,
                'losses' => 5,
                'winRate' => 75,
                'sharpeRatio' => 1.8,
                'maxDrawdown' => -8,
                'currentPicks' => array(
                    array('ticker' => 'AAPL', 'entryPrice' => 150, 'currentPrice' => 165, 'return' => 10, 'date' => date('Y-m-d'))
                )
            ),
            array(
                'id' => 2,
                'name' => 'Mean Reversion',
                'type' => 'Mean Reversion',
                'status' => 'active',
                'startingValue' => 10000,
                'currentValue' => 11800,
                'totalReturn' => 18,
                'portfolioHistory' => array(
                    array('date' => date('Y-m-d', strtotime('-29 days')), 'value' => 10000),
                    array('date' => date('Y-m-d', strtotime('-14 days')), 'value' => 10800),
                    array('date' => date('Y-m-d'), 'value' => 11800)
                ),
                'wins' => 12,
                'losses' => 8,
                'winRate' => 60,
                'sharpeRatio' => 1.4,
                'maxDrawdown' => -12,
                'currentPicks' => array()
            )
        ),
        'marketStatus' => array(
            'is_open' => true,
            'status' => 'open',
            'message' => 'Market OPEN (9:30 AM - 4:00 PM ET)',
            'current_time' => date('Y-m-d H:i:s T')
        ),
        'lastUpdated' => date('Y-m-d H:i:s')
    ));
} elseif ($action === 'leaderboard') {
    echo json_encode(array(
        'ok' => true,
        'leaderboard' => array(
            array('rank' => 1, 'algorithm' => 'Alpha Momentum', 'type' => 'Momentum', 'totalReturn' => 25, 'winRate' => 75, 'trades' => 20),
            array('rank' => 2, 'algorithm' => 'Mean Reversion', 'type' => 'Mean Reversion', 'totalReturn' => 18, 'winRate' => 60, 'trades' => 20)
        ),
        'marketStatus' => array('is_open' => true, 'status' => 'open', 'message' => 'Market OPEN')
    ));
} else {
    echo json_encode(array('ok' => false, 'error' => 'Unknown action'));
}
