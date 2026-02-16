<?php
/**
 * Kimi's Claw - Algorithm Competition API
 * Tracks algorithm performance in real-time battle arena
 * PHP 5.2 compatible
 */

require_once dirname(__FILE__) . '/db_connect.php';
require_once dirname(__FILE__) . '/competition_schema.php';

$action = isset($_GET['action']) ? trim($_GET['action']) : 'dashboard';
$admin_key = 'kimisclaw2026';
$is_admin = (isset($_GET['key']) && $_GET['key'] === $admin_key);

// Cache helpers
$cache_dir = dirname(__FILE__) . '/cache';
if (!is_dir($cache_dir)) @mkdir($cache_dir, 0755, true);

function _kc_cache_get($key, $ttl) {
    global $cache_dir;
    $file = $cache_dir . '/kc_' . md5($key) . '.json';
    if (file_exists($file) && (time() - filemtime($file)) < $ttl) {
        $data = @file_get_contents($file);
        if ($data !== false) return json_decode($data, true);
    }
    return false;
}

function _kc_cache_set($key, $data) {
    global $cache_dir;
    $file = $cache_dir . '/kc_' . md5($key) . '.json';
    @file_put_contents($file, json_encode($data));
}

// ═══════════════════════════════════════════
// DASHBOARD - Main competition data
// ═══════════════════════════════════════════
if ($action === 'dashboard') {
    $cached = _kc_cache_get('dashboard', 300);
    if ($cached !== false && !$is_admin) {
        $cached['from_cache'] = true;
        echo json_encode($cached);
        exit;
    }
    
    $algorithms = array();
    
    // Get all algorithms with their current stats
    $res = $conn->query("SELECT * FROM kc_algorithms ORDER BY total_return_pct DESC");
    if ($res) {
        while ($row = $res->fetch_assoc()) {
            $algo_id = (int)$row['id'];
            
            // Get portfolio history
            $history = array();
            $hres = $conn->query("SELECT * FROM kc_portfolio_history 
                                   WHERE algorithm_id = $algo_id 
                                   ORDER BY snapshot_date ASC");
            if ($hres) {
                while ($hrow = $hres->fetch_assoc()) {
                    $history[] = array(
                        'date' => $hrow['snapshot_date'],
                        'value' => (float)$hrow['portfolio_value'],
                        'return' => (float)$hrow['daily_return_pct']
                    );
                }
            }
            
            // Get current picks
            $picks = array();
            $pres = $conn->query("SELECT * FROM kc_algorithm_picks 
                                  WHERE algorithm_id = $algo_id AND status = 'open'
                                  ORDER BY pick_date DESC LIMIT 5");
            if ($pres) {
                while ($prow = $pres->fetch_assoc()) {
                    $picks[] = array(
                        'ticker' => $prow['ticker'],
                        'entryPrice' => (float)$prow['entry_price'],
                        'currentPrice' => (float)$prow['current_price'],
                        'return' => (float)$prow['return_pct'],
                        'date' => $prow['pick_date']
                    );
                }
            }
            
            $algorithms[] = array(
                'id' => $algo_id,
                'name' => $row['algorithm_name'],
                'type' => $row['algorithm_type'],
                'status' => $row['status'],
                'startingValue' => (float)$row['starting_value'],
                'currentValue' => (float)$row['current_value'],
                'totalReturn' => (float)$row['total_return_pct'],
                'portfolioHistory' => $history,
                'wins' => (int)$row['total_wins'],
                'losses' => (int)$row['total_losses'],
                'winRate' => (float)$row['win_rate'],
                'sharpeRatio' => (float)$row['sharpe_ratio'],
                'maxDrawdown' => (float)$row['max_drawdown_pct'],
                'currentPicks' => $picks
            );
        }
    }
    
    $result = array(
        'ok' => true,
        'action' => 'dashboard',
        'algorithms' => $algorithms,
        'startDate' => '2026-01-01',
        'lastUpdated' => date('Y-m-d H:i:s')
    );
    
    _kc_cache_set('dashboard', $result);
    echo json_encode($result);


// ═══════════════════════════════════════════
// UPDATE - Record algorithm pick/result
// ═══════════════════════════════════════════
} elseif ($action === 'update') {
    if (!$is_admin) {
        header('HTTP/1.0 403 Forbidden');
        echo json_encode(array('ok' => false, 'error' => 'Admin key required'));
        exit;
    }
    
    $algo_name = isset($_GET['algorithm']) ? $conn->real_escape_string($_GET['algorithm']) : '';
    $ticker = isset($_GET['ticker']) ? strtoupper($conn->real_escape_string($_GET['ticker'])) : '';
    $result = isset($_GET['result']) ? $conn->real_escape_string($_GET['result']) : ''; // win/loss
    $return_pct = isset($_GET['return_pct']) ? (float)$_GET['return_pct'] : 0;
    
    if ($algo_name === '' || $ticker === '') {
        echo json_encode(array('ok' => false, 'error' => 'Algorithm and ticker required'));
        exit;
    }
    
    // Find algorithm
    $ares = $conn->query("SELECT id FROM kc_algorithms WHERE algorithm_name = '$algo_name' LIMIT 1");
    if (!$ares || $ares->num_rows === 0) {
        echo json_encode(array('ok' => false, 'error' => 'Algorithm not found'));
        exit;
    }
    
    $algo_id = $ares->fetch_assoc()['id'];
    $today = date('Y-m-d');
    $now = date('Y-m-d H:i:s');
    
    // Update pick result
    $conn->query("UPDATE kc_algorithm_picks SET 
        status = 'closed',
        close_date = '$today',
        return_pct = $return_pct,
        result = '$result',
        updated_at = '$now'
        WHERE algorithm_id = $algo_id AND ticker = '$ticker' AND status = 'open'");
    
    // Update algorithm stats
    $wins = 0;
    $losses = 0;
    $total_return = 0;
    
    $sres = $conn->query("SELECT 
        SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END) as wins,
        SUM(CASE WHEN result = 'loss' THEN 1 ELSE 0 END) as losses,
        SUM(return_pct) as total_return
        FROM kc_algorithm_picks 
        WHERE algorithm_id = $algo_id AND status = 'closed'");
    
    if ($sres && $sres->num_rows > 0) {
        $srow = $sres->fetch_assoc();
        $wins = (int)$srow['wins'];
        $losses = (int)$srow['losses'];
        $total_return = (float)$srow['total_return'];
    }
    
    $win_rate = ($wins + $losses > 0) ? round($wins / ($wins + $losses) * 100, 2) : 0;
    $starting_value = 10000;
    $current_value = $starting_value * (1 + $total_return / 100);
    $total_return_pct = round((($current_value - $starting_value) / $starting_value) * 100, 2);
    
    $conn->query("UPDATE kc_algorithms SET
        total_wins = $wins,
        total_losses = $losses,
        win_rate = $win_rate,
        current_value = $current_value,
        total_return_pct = $total_return_pct,
        updated_at = '$now'
        WHERE id = $algo_id");
    
    // Record portfolio snapshot
    $conn->query("INSERT INTO kc_portfolio_history 
        (algorithm_id, snapshot_date, portfolio_value, daily_return_pct, created_at)
        VALUES ($algo_id, '$today', $current_value, $return_pct, '$now')
        ON DUPLICATE KEY UPDATE
        portfolio_value = $current_value,
        daily_return_pct = $return_pct");
    
    // Clear cache
    $cache_glob = glob($cache_dir . '/kc_*.json');
    if ($cache_glob) { foreach ($cache_glob as $cf) @unlink($cf); }
    
    echo json_encode(array(
        'ok' => true,
        'algorithm' => $algo_name,
        'ticker' => $ticker,
        'result' => $result,
        'return_pct' => $return_pct,
        'new_total_return' => $total_return_pct,
        'updated_at' => $now
    ));


// ═══════════════════════════════════════════
// ADD_PICK - Add new algorithm pick
// ═══════════════════════════════════════════
} elseif ($action === 'add_pick') {
    if (!$is_admin) {
        header('HTTP/1.0 403 Forbidden');
        echo json_encode(array('ok' => false, 'error' => 'Admin key required'));
        exit;
    }
    
    $algo_name = isset($_GET['algorithm']) ? $conn->real_escape_string($_GET['algorithm']) : '';
    $ticker = isset($_GET['ticker']) ? strtoupper($conn->real_escape_string($_GET['ticker'])) : '';
    $entry_price = isset($_GET['entry_price']) ? (float)$_GET['entry_price'] : 0;
    $current_price = isset($_GET['current_price']) ? (float)$_GET['current_price'] : $entry_price;
    
    if ($algo_name === '' || $ticker === '' || $entry_price <= 0) {
        echo json_encode(array('ok' => false, 'error' => 'Algorithm, ticker, and entry_price required'));
        exit;
    }
    
    // Find or create algorithm
    $ares = $conn->query("SELECT id FROM kc_algorithms WHERE algorithm_name = '$algo_name' LIMIT 1");
    if (!$ares || $ares->num_rows === 0) {
        // Create new algorithm
        $conn->query("INSERT INTO kc_algorithms 
            (algorithm_name, algorithm_type, starting_value, current_value, created_at)
            VALUES ('$algo_name', 'Custom', 10000, 10000, NOW())");
        $algo_id = $conn->insert_id;
    } else {
        $algo_id = $ares->fetch_assoc()['id'];
    }
    
    $today = date('Y-m-d');
    $now = date('Y-m-d H:i:s');
    $return_pct = round((($current_price - $entry_price) / $entry_price) * 100, 2);
    
    // Get company name from stocks table
    $company = '';
    $cres = $conn->query("SELECT company_name FROM stocks WHERE ticker = '$ticker' LIMIT 1");
    if ($cres && $cres->num_rows > 0) {
        $company = $cres->fetch_assoc()['company_name'];
    }
    $safe_company = $conn->real_escape_string($company);
    
    $conn->query("INSERT INTO kc_algorithm_picks
        (algorithm_id, ticker, company_name, pick_date, entry_price, current_price, 
         return_pct, status, created_at, updated_at)
        VALUES ($algo_id, '$ticker', '$safe_company', '$today', $entry_price, $current_price,
                $return_pct, 'open', '$now', '$now')
        ON DUPLICATE KEY UPDATE
        current_price = $current_price,
        return_pct = $return_pct,
        updated_at = '$now'");
    
    echo json_encode(array(
        'ok' => true,
        'algorithm' => $algo_name,
        'ticker' => $ticker,
        'entry_price' => $entry_price,
        'return_pct' => $return_pct,
        'added_at' => $now
    ));


// ═══════════════════════════════════════════
// LEADERBOARD - Ranked algorithms
// ═══════════════════════════════════════════
} elseif ($action === 'leaderboard') {
    $cached = _kc_cache_get('leaderboard', 300);
    if ($cached !== false) {
        echo json_encode($cached);
        exit;
    }
    
    $board = array();
    $res = $conn->query("SELECT 
        a.*,
        COUNT(p.id) as open_picks,
        AVG(p.return_pct) as avg_pick_return
        FROM kc_algorithms a
        LEFT JOIN kc_algorithm_picks p ON a.id = p.algorithm_id AND p.status = 'open'
        GROUP BY a.id
        ORDER BY a.total_return_pct DESC");
    
    if ($res) {
        $rank = 1;
        while ($row = $res->fetch_assoc()) {
            $board[] = array(
                'rank' => $rank++,
                'algorithm' => $row['algorithm_name'],
                'type' => $row['algorithm_type'],
                'totalReturn' => (float)$row['total_return_pct'],
                'winRate' => (float)$row['win_rate'],
                'sharpeRatio' => (float)$row['sharpe_ratio'],
                'maxDrawdown' => (float)$row['max_drawdown_pct'],
                'wins' => (int)$row['total_wins'],
                'losses' => (int)$row['total_losses'],
                'trades' => (int)$row['total_wins'] + (int)$row['total_losses'],
                'openPicks' => (int)$row['open_picks'],
                'avgPickReturn' => round((float)$row['avg_pick_return'], 2)
            );
        }
    }
    
    $result = array(
        'ok' => true,
        'leaderboard' => $board,
        'generated_at' => date('Y-m-d H:i:s')
    );
    
    _kc_cache_set('leaderboard', $result);
    echo json_encode($result);


// ═══════════════════════════════════════════
// INIT - Initialize algorithms (admin only)
// ═══════════════════════════════════════════
} elseif ($action === 'init') {
    if (!$is_admin) {
        header('HTTP/1.0 403 Forbidden');
        echo json_encode(array('ok' => false, 'error' => 'Admin key required'));
        exit;
    }
    
    $algorithms = array(
        array('Alpha Momentum', 'Momentum', 'active'),
        array('Mean Reversion', 'Mean Reversion', 'active'),
        array('Sector Rotation', 'Sector', 'active'),
        array('ML Ranker', 'Machine Learning', 'active'),
        array('Quality Value', 'Value', 'active'),
        array('Earnings Drift', 'Earnings', 'paused'),
        array('Breakout Hunter', 'Breakout', 'active'),
        array('Trend Follower', 'Trend', 'active')
    );
    
    $created = 0;
    foreach ($algorithms as $algo) {
        $name = $conn->real_escape_string($algo[0]);
        $type = $conn->real_escape_string($algo[1]);
        $status = $conn->real_escape_string($algo[2]);
        
        // Check if exists
        $check = $conn->query("SELECT id FROM kc_algorithms WHERE algorithm_name = '$name' LIMIT 1");
        if ($check && $check->num_rows === 0) {
            $conn->query("INSERT INTO kc_algorithms 
                (algorithm_name, algorithm_type, status, starting_value, current_value, created_at)
                VALUES ('$name', '$type', '$status', 10000, 10000, NOW())");
            $created++;
        }
    }
    
    echo json_encode(array(
        'ok' => true,
        'algorithms_created' => $created,
        'message' => "Initialized $created algorithms"
    ));


// ═══════════════════════════════════════════
// UNKNOWN
// ═══════════════════════════════════════════
} else {
    header('HTTP/1.0 400 Bad Request');
    echo json_encode(array('ok' => false, 'error' => 'Unknown action. Use: dashboard, update, add_pick, leaderboard, init'));
}

$conn->close();
