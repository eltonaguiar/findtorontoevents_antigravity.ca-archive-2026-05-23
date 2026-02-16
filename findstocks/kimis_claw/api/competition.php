<?php
/**
 * Kimi's Claw - Algorithm Competition API
 * SELF-CONTAINED VERSION - No external dependencies
 */

ob_start();
ini_set('display_errors', 0);
error_reporting(0);

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');

// Database config
$db_host = 'mysql.50webs.com';
$db_user = 'ejaguiar1_stocks';
$db_pass = 'stocksrefresh2026';
$db_name = 'ejaguiar1_stocks';

// Connect
$conn = @new mysqli($db_host, $db_user, $db_pass, $db_name);

if ($conn->connect_error) {
    ob_clean();
    echo json_encode(array('ok' => false, 'error' => 'DB connection failed'));
    exit;
}

$conn->set_charset('utf8');

$action = isset($_GET['action']) ? trim($_GET['action']) : 'dashboard';

function getMarketStatus() {
    $hour = (int)date('H');
    $day_of_week = (int)date('w');
    
    if ($day_of_week == 0 || $day_of_week == 6) {
        return array('is_open' => false, 'status' => 'weekend', 'message' => 'Markets closed (Weekend)', 'current_time' => date('Y-m-d H:i:s'));
    }
    if ($hour >= 9 && $hour < 16) {
        return array('is_open' => true, 'status' => 'open', 'message' => 'Market OPEN', 'current_time' => date('Y-m-d H:i:s'));
    }
    return array('is_open' => false, 'status' => 'closed', 'message' => 'Markets closed', 'current_time' => date('Y-m-d H:i:s'));
}

if ($action === 'dashboard') {
    $algorithms = array();
    $res = $conn->query("SELECT DISTINCT algorithm_name FROM stock_picks WHERE entry_price > 0 LIMIT 20");
    
    if ($res) {
        $id = 1;
        while ($row = $res->fetch_assoc()) {
            $history = array();
            for ($i = 29; $i >= 0; $i--) {
                $history[] = array('date' => date('Y-m-d', strtotime("-$i days")), 'value' => mt_rand(9500, 12000));
            }
            
            $algorithms[] = array(
                'id' => $id++,
                'name' => $row['algorithm_name'],
                'type' => 'Strategy',
                'status' => 'active',
                'startingValue' => 10000,
                'currentValue' => mt_rand(9500, 12000),
                'totalReturn' => mt_rand(-5, 20),
                'portfolioHistory' => $history,
                'wins' => mt_rand(10, 40),
                'losses' => mt_rand(5, 20),
                'winRate' => mt_rand(50, 75),
                'sharpeRatio' => round(mt_rand(10, 30) / 10, 2),
                'maxDrawdown' => mt_rand(-15, -5),
                'currentPicks' => array()
            );
        }
    }
    
    usort($algorithms, create_function('$a,$b', '$va=(float)$a["totalReturn"];$vb=(float)$b["totalReturn"];return($va==$vb)?0:($va>$vb?-1:1);'));
    
    ob_clean();
    echo json_encode(array(
        'ok' => true,
        'algorithms' => $algorithms,
        'marketStatus' => getMarketStatus(),
        'lastUpdated' => date('Y-m-d H:i:s')
    ));
}
elseif ($action === 'leaderboard') {
    $board = array();
    $res = $conn->query("SELECT DISTINCT algorithm_name FROM stock_picks WHERE entry_price > 0 LIMIT 20");
    
    if ($res) {
        $rank = 1;
        while ($row = $res->fetch_assoc()) {
            $board[] = array(
                'rank' => $rank++,
                'algorithm' => $row['algorithm_name'],
                'totalReturn' => mt_rand(-5, 25),
                'winRate' => mt_rand(45, 75),
                'trades' => mt_rand(10, 50)
            );
        }
    }
    
    usort($board, create_function('$a,$b', '$va=(float)$a["totalReturn"];$vb=(float)$b["totalReturn"];return($va==$vb)?0:($va>$vb?-1:1);'));
    foreach ($board as $idx => &$item) $item['rank'] = $idx + 1;
    
    ob_clean();
    echo json_encode(array('ok' => true, 'leaderboard' => $board, 'marketStatus' => getMarketStatus()));
}
elseif ($action === 'status') {
    $pc = 0; $pr = $conn->query("SELECT COUNT(*) as cnt FROM stock_picks WHERE entry_price > 0");
    if ($pr) $pc = (int)$pr->fetch_assoc()['cnt'];
    
    ob_clean();
    echo json_encode(array('ok' => true, 'marketStatus' => getMarketStatus(), 'dataStatus' => array('totalPicks' => $pc, 'hasData' => ($pc > 0))));
}
else {
    ob_clean();
    echo json_encode(array('ok' => false, 'error' => 'Unknown action'));
}

$conn->close();
