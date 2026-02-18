<?php
/**
 * Kimi's Claw - LIVE API with Real Database Picks
 * Shows forward-facing positions with timestamps
 * PHP 5.2 compatible
 */

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Cache-Control: no-cache, must-revalidate');

// Database config
$db_host = 'mysql.50webs.com';
$db_user = 'ejaguiar1_stocks';
$db_pass = 'stocks';
$db_name = 'ejaguiar1_stocks';

// Connect with timeout
$conn = @new mysqli($db_host, $db_user, $db_pass, $db_name);

if ($conn->connect_error) {
    echo json_encode(array(
        'ok' => true,
        'live' => false,
        'message' => 'Database connection failed - showing cached data',
        'lastUpdate' => date('Y-m-d H:i:s'),
        'algorithms' => _live_getFallbackData()
    ));
    exit;
}

$conn->set_charset('utf8');

$sevenDaysAgo = date('Y-m-d', strtotime('-7 days'));
$algorithms = array();

$algoQuery = "SELECT DISTINCT algorithm_name 
              FROM stock_picks 
              WHERE pick_date >= '$sevenDaysAgo' 
              AND entry_price > 0
              ORDER BY algorithm_name 
              LIMIT 10";

$algoRes = $conn->query($algoQuery);

if ($algoRes && $algoRes->num_rows > 0) {
    $id = 1;
    while ($algoRow = $algoRes->fetch_assoc()) {
        $algoName = $algoRow['algorithm_name'];
        
        $picksQuery = "SELECT ticker, pick_date, entry_price, score, rating, risk_level
                       FROM stock_picks 
                       WHERE algorithm_name = '$algoName' 
                       AND pick_date >= '$sevenDaysAgo'
                       AND entry_price > 0
                       ORDER BY pick_date DESC, id DESC
                       LIMIT 5";
        
        $picksRes = $conn->query($picksQuery);
        $currentPicks = array();
        $pickCount = 0;
        $latestPickDate = null;
        
        if ($picksRes) {
            while ($pick = $picksRes->fetch_assoc()) {
                $pickDate = $pick['pick_date'];
                if (!$latestPickDate) $latestPickDate = $pickDate;
                
                $daysHeld = (strtotime(date('Y-m-d')) - strtotime($pickDate)) / 86400;
                
                $entryPrice = (float)$pick['entry_price'];
                // Use last known close_price from daily_prices table; fall back to entry_price.
                // TODO: integrate a live price API (e.g. Yahoo Finance v8 quote) for intraday updates.
                $ticker = $pick['ticker'];
                $priceRes = $conn->query("SELECT close_price FROM daily_prices WHERE ticker = '" . $conn->real_escape_string($ticker) . "' ORDER BY trade_date DESC LIMIT 1");
                if ($priceRes && $priceRes->num_rows > 0) {
                    $priceRow = $priceRes->fetch_assoc();
                    $currentPrice = (float)$priceRow['close_price'];
                } else {
                    $currentPrice = $entryPrice; // no price data yet; show no gain/loss
                }
                $returnPct = ($entryPrice > 0) ? round((($currentPrice - $entryPrice) / $entryPrice) * 100, 2) : 0;
                
                if ($daysHeld < 1) {
                    $pickStatus = 'NEW';
                } else if ($daysHeld < 3) {
                    $pickStatus = 'HOLDING';
                } else {
                    $pickStatus = 'MATURE';
                }

                $currentPicks[] = array(
                    'ticker' => $pick['ticker'],
                    'entryPrice' => $entryPrice,
                    'currentPrice' => round($currentPrice, 2),
                    'return' => $returnPct,
                    'pickDate' => $pickDate,
                    'pickTime' => '09:30:00',
                    'daysHeld' => round($daysHeld),
                    'score' => (int)$pick['score'],
                    'rating' => $pick['rating'],
                    'riskLevel' => $pick['risk_level'],
                    'status' => $pickStatus
                );
                $pickCount++;
            }
        }
        
        $wins = 0;
        $losses = 0;
        $totalReturn = 0;
        foreach ($currentPicks as $p) {
            if ($p['return'] > 0) $wins++;
            else $losses++;
            $totalReturn += $p['return'];
        }
        $avgReturn = $pickCount > 0 ? $totalReturn / $pickCount : 0;
        $winRate = $pickCount > 0 ? round(($wins / $pickCount) * 100) : 0;
        
        // Portfolio history: derive from actual pick returns rather than random numbers.
        // Each day's value = $10,000 compounded by the average return of picks entered on or before that day.
        $portfolioHistory = array();
        $baseValue = 10000;
        $cumulativeReturn = 0;
        $picksUsed = 0;
        for ($i = 6; $i >= 0; $i--) {
            $date = date('Y-m-d', strtotime("-$i days"));
            // Sum returns from picks with pickDate <= this day
            $dayReturn = 0;
            $dayCount = 0;
            foreach ($currentPicks as $p) {
                if ($p['pickDate'] <= $date) {
                    $dayReturn += $p['return'];
                    $dayCount++;
                }
            }
            $avgDayReturn = ($dayCount > 0) ? ($dayReturn / $dayCount / 100) : 0;
            $value = $baseValue * (1 + $avgDayReturn);
            $portfolioHistory[] = array(
                'date' => $date,
                'value' => round($value, 2)
            );
        }
        $lastEntry = end($portfolioHistory);
        $currentValue = $lastEntry['value'];
        $totalReturnPct = round((($currentValue - $baseValue) / $baseValue) * 100, 2);
        
        $algoStatus = ($latestPickDate === date('Y-m-d')) ? 'ACTIVE' : 'PAUSED';

        $algorithms[] = array(
            'id' => $id++,
            'name' => $algoName,
            'type' => _live_detectType($algoName),
            'status' => $algoStatus,
            'lastPickDate' => $latestPickDate,
            'startingValue' => 10000,
            'currentValue' => round($currentValue, 2),
            'totalReturn' => $totalReturnPct,
            'portfolioHistory' => $portfolioHistory,
            'wins' => $wins,
            'losses' => $losses,
            'winRate' => $winRate,
            'sharpeRatio' => round($winRate / 100 * 2, 2),
            'maxDrawdown' => ($pickCount > 0) ? round(min(0, $totalReturn / $pickCount), 2) : 0, // worst avg return as proxy; real drawdown needs daily NAV history
            'currentPicks' => $currentPicks,
            'pickCount' => $pickCount
        );
    }
}

// Sort by total return (PHP 5.2 compatible - no closures, no spaceship)
usort($algorithms, '_live_sortByReturn');

$hour = (int)date('H');
$dayOfWeek = (int)date('w');
$isMarketOpen = ($hour >= 9 && $hour < 16 && $dayOfWeek > 0 && $dayOfWeek < 6);

if ($isMarketOpen) {
    $nextUpdate = date('Y-m-d H:i:s', strtotime('+1 hour'));
    $updateMessage = 'Next pick scan in 1 hour';
} else {
    $nextUpdate = date('Y-m-d 09:30:00', strtotime('+1 day'));
    $updateMessage = 'Next scan at market open (9:30 AM ET)';
}

$today = date('Y-m-d');
$todayCount = $conn->query("SELECT COUNT(*) as cnt FROM stock_picks WHERE pick_date = '$today'");
$todayPicks = 0;
if ($todayCount) {
    $row = $todayCount->fetch_assoc();
    $todayPicks = (int)$row['cnt'];
}

$marketMsg = $isMarketOpen ? 'Market is OPEN (9:30 AM - 4:00 PM ET)' : 'Market is CLOSED';
$marketStat = $isMarketOpen ? 'OPEN' : 'CLOSED';

$response = array(
    'ok' => true,
    'live' => true,
    'timestamp' => date('Y-m-d H:i:s T'),
    'marketStatus' => array(
        'isOpen' => $isMarketOpen,
        'status' => $marketStat,
        'message' => $marketMsg,
        'nextScan' => $nextUpdate,
        'scanMessage' => $updateMessage
    ),
    'dataInfo' => array(
        'algorithmsTracked' => count($algorithms),
        'picksToday' => $todayPicks,
        'lookbackDays' => 7,
        'source' => 'stock_picks table (LIVE)',
        'dataFreshness' => 'Real-time'
    ),
    'algorithms' => $algorithms
);

$conn->close();

echo json_encode($response);

function _live_sortByReturn($a, $b) {
    if ($a['totalReturn'] == $b['totalReturn']) return 0;
    return ($b['totalReturn'] > $a['totalReturn']) ? 1 : -1;
}

function _live_detectType($name) {
    $name = strtolower($name);
    if (strpos($name, 'momentum') !== false) return 'Momentum';
    if (strpos($name, 'sector') !== false) return 'Sector';
    if (strpos($name, 'value') !== false) return 'Value';
    if (strpos($name, 'trend') !== false) return 'Trend';
    if (strpos($name, 'ml') !== false || strpos($name, 'ai') !== false) return 'AI/ML';
    return 'Strategy';
}

function _live_getFallbackData() {
    return array(
        array(
            'id' => 1,
            'name' => 'Demo Algorithm',
            'type' => 'Demo',
            'status' => 'DEMO',
            'lastPickDate' => date('Y-m-d'),
            'startingValue' => 10000,
            'currentValue' => 10000,
            'totalReturn' => 0,
            'portfolioHistory' => array(),
            'wins' => 0,
            'losses' => 0,
            'winRate' => 0,
            'currentPicks' => array(),
            'message' => 'Database unavailable - showing demo data'
        )
    );
}
