<?php
/**
 * Kimi's Claw - Algorithm Competition API (REAL DATA)
 * Tracks algorithm performance using actual stock_picks data
 * PHP 5.2 compatible
 */

require_once dirname(__FILE__) . '/db_connect.php';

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

// Calculate algorithm performance from real picks
function calculateAlgorithmPerformance($conn, $algo_name) {
    $safe_algo = $conn->real_escape_string($algo_name);
    
    // Get all picks for this algorithm
    $sql = "SELECT sp.ticker, sp.pick_date, sp.entry_price, sp.score
            FROM stock_picks sp 
            WHERE sp.algorithm_name='$safe_algo' AND sp.entry_price > 0
            ORDER BY sp.pick_date ASC";
    $res = $conn->query($sql);
    
    $picks = array();
    $portfolio_history = array();
    $current_picks = array();
    $capital = 10000;
    $starting_capital = 10000;
    $wins = 0;
    $losses = 0;
    $total_return = 0;
    $returns = array();
    $max_capital = $capital;
    $max_drawdown = 0;
    
    // Track daily portfolio value
    $daily_values = array();
    
    if ($res) {
        while ($pick = $res->fetch_assoc()) {
            $ep = (float)$pick['entry_price'];
            $ticker = $pick['ticker'];
            $pick_date = $pick['pick_date'];
            
            // Simulate position sizing (10% of capital per trade)
            $position_size = $capital * 0.10;
            if ($position_size < $ep) continue;
            $shares = floor($position_size / $ep);
            if ($shares <= 0) continue;
            
            // Get exit price (30-day momentum ride with TP 50% / SL 10%)
            $safe_t = $conn->real_escape_string($ticker);
            $safe_d = $conn->real_escape_string($pick_date);
            $pr = $conn->query("SELECT trade_date, high_price, low_price, close_price 
                                FROM daily_prices 
                                WHERE ticker='$safe_t' AND trade_date > '$safe_d'
                                ORDER BY trade_date ASC LIMIT 30");
            
            $exit_price = $ep;
            $exit_date = $pick_date;
            $hold_days = 0;
            $result = 'pending';
            
            if ($pr && $pr->num_rows > 0) {
                while ($day = $pr->fetch_assoc()) {
                    $hold_days++;
                    $high = (float)$day['high_price'];
                    $low = (float)$day['low_price'];
                    $close = (float)$day['close_price'];
                    
                    $tp_price = $ep * 1.50;
                    $sl_price = $ep * 0.90;
                    
                    if ($low <= $sl_price) {
                        $exit_price = $sl_price;
                        $exit_date = $day['trade_date'];
                        $result = 'loss';
                        break;
                    }
                    if ($high >= $tp_price) {
                        $exit_price = $tp_price;
                        $exit_date = $day['trade_date'];
                        $result = 'win';
                        break;
                    }
                    if ($hold_days >= 30) {
                        $exit_price = $close;
                        $exit_date = $day['trade_date'];
                        $result = ($exit_price > $ep) ? 'win' : 'loss';
                        break;
                    }
                    $exit_price = $close;
                    $exit_date = $day['trade_date'];
                }
            }
            
            // Calculate return
            $trade_pnl = ($exit_price - $ep) * $shares;
            $trade_return_pct = ($ep > 0) ? (($exit_price - $ep) / $ep * 100) : 0;
            $capital += $trade_pnl;
            $total_return += $trade_return_pct;
            $returns[] = $trade_return_pct;
            
            if ($trade_pnl > 0) $wins++;
            else $losses++;
            
            // Track max drawdown
            if ($capital > $max_capital) {
                $max_capital = $capital;
            } else {
                $dd = ($max_capital - $capital) / $max_capital * 100;
                if ($dd > $max_drawdown) $max_drawdown = $dd;
            }
            
            // Record portfolio value for this date
            $daily_values[$exit_date] = $capital;
            
            $pick_data = array(
                'ticker' => $ticker,
                'entryPrice' => round($ep, 2),
                'currentPrice' => round($exit_price, 2),
                'return' => round($trade_return_pct, 2),
                'date' => $pick_date,
                'exitDate' => $exit_date,
                'holdDays' => $hold_days,
                'result' => $result
            );
            
            $picks[] = $pick_data;
            
            // If this pick closed recently (within 14 days), add to current picks
            $days_ago = (time() - strtotime($exit_date)) / 86400;
            if ($days_ago <= 14) {
                $current_picks[] = $pick_data;
            }
        }
    }
    
    // Calculate metrics
    $total_trades = $wins + $losses;
    $win_rate = ($total_trades > 0) ? round($wins / $total_trades * 100, 2) : 0;
    $total_return_pct = ($starting_capital > 0) ? round((($capital - $starting_capital) / $starting_capital) * 100, 2) : 0;
    
    // Sharpe ratio (simplified)
    $sharpe = 0;
    if (count($returns) > 1) {
        $mean = array_sum($returns) / count($returns);
        $variance = 0;
        foreach ($returns as $r) {
            $variance += ($r - $mean) * ($r - $mean);
        }
        $std = sqrt($variance / count($returns));
        if ($std > 0) {
            $sharpe = round(($mean / $std) * sqrt(252), 4);
        }
    }
    
    // Build portfolio history from daily values
    ksort($daily_values);
    $portfolio_history = array();
    foreach ($daily_values as $date => $value) {
        $portfolio_history[] = array(
            'date' => $date,
            'value' => round($value, 2),
            'return' => 0 // Calculated on frontend
        );
    }
    
    return array(
        'name' => $algo_name,
        'startingValue' => $starting_capital,
        'currentValue' => round($capital, 2),
        'totalReturn' => $total_return_pct,
        'wins' => $wins,
        'losses' => $losses,
        'winRate' => $win_rate,
        'sharpeRatio' => $sharpe,
        'maxDrawdown' => round($max_drawdown, 2),
        'portfolioHistory' => $portfolio_history,
        'picks' => $picks,
        'currentPicks' => array_slice($current_picks, 0, 5)
    );
}

// ═══════════════════════════════════════════
// DASHBOARD - Main competition data
// ═══════════════════════════════════════════
if ($action === 'dashboard') {
    $cached = _kc_cache_get('dashboard', 600);
    if ($cached !== false && !$is_admin) {
        $cached['from_cache'] = true;
        echo json_encode($cached);
        exit;
    }
    
    // Get distinct algorithm names from real picks
    $algorithms = array();
    $algo_res = $conn->query("SELECT DISTINCT algorithm_name FROM stock_picks WHERE entry_price > 0 ORDER BY algorithm_name");
    
    if ($algo_res) {
        while ($row = $algo_res->fetch_assoc()) {
            $algo_name = $row['algorithm_name'];
            
            // Calculate real performance
            $perf = calculateAlgorithmPerformance($conn, $algo_name);
            
            // Determine type based on name
            $type = 'Custom';
            $status = 'active';
            $name_lower = strtolower($algo_name);
            
            if (strpos($name_lower, 'momentum') !== false) {
                $type = 'Momentum';
            } elseif (strpos($name_lower, 'sector') !== false) {
                $type = 'Sector';
            } elseif (strpos($name_lower, 'blue') !== false || strpos($name_lower, 'value') !== false) {
                $type = 'Value';
            } elseif (strpos($name_lower, 'technical') !== false || strpos($name_lower, 'trend') !== false) {
                $type = 'Trend';
            } elseif (strpos($name_lower, 'etf') !== false) {
                $type = 'ETF';
            } elseif (strpos($name_lower, 'composite') !== false || strpos($name_lower, 'rating') !== false) {
                $type = 'Composite';
            } elseif (strpos($name_lower, 'cursor') !== false || strpos($name_lower, 'genius') !== false) {
                $type = 'AI/ML';
            }
            
            // Check if algorithm has recent picks (within 30 days)
            $safe_name = $conn->real_escape_string($algo_name);
            $recent_res = $conn->query("SELECT COUNT(*) as cnt FROM stock_picks 
                                        WHERE algorithm_name='$safe_name' 
                                        AND pick_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)");
            $recent_count = 0;
            if ($recent_res) {
                $recent_count = (int)$recent_res->fetch_assoc()['cnt'];
            }
            
            // Pause algorithms with no recent picks
            if ($recent_count === 0 && $perf['totalReturn'] < 0) {
                $status = 'paused';
            }
            
            $algorithms[] = array(
                'id' => count($algorithms) + 1,
                'name' => $algo_name,
                'type' => $type,
                'status' => $status,
                'startingValue' => $perf['startingValue'],
                'currentValue' => $perf['currentValue'],
                'totalReturn' => $perf['totalReturn'],
                'portfolioHistory' => $perf['portfolioHistory'],
                'wins' => $perf['wins'],
                'losses' => $perf['losses'],
                'winRate' => $perf['winRate'],
                'sharpeRatio' => $perf['sharpeRatio'],
                'maxDrawdown' => $perf['maxDrawdown'],
                'currentPicks' => $perf['currentPicks']
            );
        }
    }
    
    // Sort by total return
    usort($algorithms, create_function('$a,$b', 'if ($a["totalReturn"] == $b["totalReturn"]) return 0; return ($a["totalReturn"] > $b["totalReturn"]) ? -1 : 1;'));
    
    $result = array(
        'ok' => true,
        'action' => 'dashboard',
        'algorithms' => $algorithms,
        'startDate' => '2026-01-01',
        'lastUpdated' => date('Y-m-d H:i:s'),
        'data_source' => 'stock_picks table (real data)'
    );
    
    _kc_cache_set('dashboard', $result);
    echo json_encode($result);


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
    $algo_res = $conn->query("SELECT DISTINCT algorithm_name FROM stock_picks WHERE entry_price > 0 ORDER BY algorithm_name");
    
    if ($algo_res) {
        while ($row = $algo_res->fetch_assoc()) {
            $algo_name = $row['algorithm_name'];
            $perf = calculateAlgorithmPerformance($conn, $algo_name);
            
            // Determine type
            $type = 'Custom';
            $name_lower = strtolower($algo_name);
            if (strpos($name_lower, 'momentum') !== false) $type = 'Momentum';
            elseif (strpos($name_lower, 'sector') !== false) $type = 'Sector';
            elseif (strpos($name_lower, 'value') !== false) $type = 'Value';
            elseif (strpos($name_lower, 'trend') !== false) $type = 'Trend';
            elseif (strpos($name_lower, 'etf') !== false) $type = 'ETF';
            elseif (strpos($name_lower, 'composite') !== false) $type = 'Composite';
            elseif (strpos($name_lower, 'cursor') !== false) $type = 'AI/ML';
            
            // Check recent activity
            $safe_name = $conn->real_escape_string($algo_name);
            $recent_res = $conn->query("SELECT COUNT(*) as cnt FROM stock_picks 
                                        WHERE algorithm_name='$safe_name' 
                                        AND pick_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)");
            $recent_count = ($recent_res) ? (int)$recent_res->fetch_assoc()['cnt'] : 0;
            $status = ($recent_count > 0 || $perf['totalReturn'] >= 0) ? 'active' : 'paused';
            
            $board[] = array(
                'algorithm' => $algo_name,
                'type' => $type,
                'status' => $status,
                'totalReturn' => $perf['totalReturn'],
                'winRate' => $perf['winRate'],
                'sharpeRatio' => $perf['sharpeRatio'],
                'maxDrawdown' => $perf['maxDrawdown'],
                'trades' => $perf['wins'] + $perf['losses'],
                'wins' => $perf['wins'],
                'losses' => $perf['losses']
            );
        }
    }
    
    // Sort by total return
    usort($board, create_function('$a,$b', 'if ($a["totalReturn"] == $b["totalReturn"]) return 0; return ($a["totalReturn"] > $b["totalReturn"]) ? -1 : 1;'));
    
    // Add rank
    foreach ($board as $idx => &$item) {
        $item['rank'] = $idx + 1;
    }
    
    $result = array(
        'ok' => true,
        'leaderboard' => $board,
        'generated_at' => date('Y-m-d H:i:s'),
        'data_source' => 'stock_picks table (real data)'
    );
    
    _kc_cache_set('leaderboard', $result);
    echo json_encode($result);


// ═══════════════════════════════════════════
// ALGORITHM_DETAIL - Deep dive on one algorithm
// ═══════════════════════════════════════════
} elseif ($action === 'algorithm_detail') {
    $algo_name = isset($_GET['algorithm']) ? trim($_GET['algorithm']) : '';
    if ($algo_name === '') {
        echo json_encode(array('ok' => false, 'error' => 'algorithm parameter required'));
        exit;
    }
    
    $perf = calculateAlgorithmPerformance($conn, $algo_name);
    
    // Get recent pick dates for activity chart
    $safe_name = $conn->real_escape_string($algo_name);
    $activity = array();
    $act_res = $conn->query("SELECT pick_date, COUNT(*) as cnt FROM stock_picks 
                             WHERE algorithm_name='$safe_name' 
                             GROUP BY pick_date 
                             ORDER BY pick_date DESC LIMIT 30");
    if ($act_res) {
        while ($row = $act_res->fetch_assoc()) {
            $activity[] = array(
                'date' => $row['pick_date'],
                'picks' => (int)$row['cnt']
            );
        }
    }
    $perf['activity'] = $activity;
    
    echo json_encode(array(
        'ok' => true,
        'algorithm' => $perf
    ));


// ═══════════════════════════════════════════
// COMPARE - Compare multiple algorithms
// ═══════════════════════════════════════════
} elseif ($action === 'compare') {
    $algos_param = isset($_GET['algorithms']) ? trim($_GET['algorithms']) : '';
    if ($algos_param === '') {
        echo json_encode(array('ok' => false, 'error' => 'algorithms parameter required (comma-separated)'));
        exit;
    }
    
    $algo_names = explode(',', $algos_param);
    $comparison = array();
    
    foreach ($algo_names as $name) {
        $name = trim($name);
        if ($name === '') continue;
        $comparison[] = calculateAlgorithmPerformance($conn, $name);
    }
    
    echo json_encode(array(
        'ok' => true,
        'comparison' => $comparison
    ));


// ═══════════════════════════════════════════
// TOP_PICKS - Best performing picks across all algorithms
// ═══════════════════════════════════════════
} elseif ($action === 'top_picks') {
    $limit = isset($_GET['limit']) ? min(50, max(1, (int)$_GET['limit'])) : 10;
    
    // Get all closed picks with returns
    $sql = "SELECT sp.algorithm_name, sp.ticker, sp.pick_date, sp.entry_price,
                   dp.close_price as exit_price,
                   ROUND(((dp.close_price - sp.entry_price) / sp.entry_price * 100), 2) as return_pct
            FROM stock_picks sp
            JOIN daily_prices dp ON sp.ticker = dp.ticker
            WHERE sp.entry_price > 0
            AND dp.trade_date = (
                SELECT MIN(trade_date) FROM daily_prices 
                WHERE ticker = sp.ticker AND trade_date > sp.pick_date 
                LIMIT 30
            )
            ORDER BY return_pct DESC
            LIMIT $limit";
    
    $picks = array();
    $res = $conn->query($sql);
    if ($res) {
        while ($row = $res->fetch_assoc()) {
            $picks[] = $row;
        }
    }
    
    echo json_encode(array(
        'ok' => true,
        'top_picks' => $picks
    ));


// ═══════════════════════════════════════════
// UNKNOWN
// ═══════════════════════════════════════════
} else {
    header('HTTP/1.0 400 Bad Request');
    echo json_encode(array('ok' => false, 'error' => 'Unknown action. Use: dashboard, leaderboard, algorithm_detail, compare, top_picks'));
}

$conn->close();
