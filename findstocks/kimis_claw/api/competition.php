<?php
/**
 * Kimi's Claw Competition API
 * Bulletproof PHP API - Always returns valid JSON
 * PHP 5.2+ Compatible
 */

// =============================================================================
// PHASE 1: SILENCE ALL ERRORS - CRITICAL: Must be first!
// =============================================================================
error_reporting(0);
ini_set('display_errors', 0);
ini_set('log_errors', 1);
ini_set('error_log', 'kimis_claw_errors.log');

// =============================================================================
// PHASE 2: OUTPUT BUFFERING - Capture any stray output
// =============================================================================
ob_start();

// =============================================================================
// PHASE 3: EMERGENCY ERROR HANDLER - Last resort for fatal errors
// =============================================================================
function emergency_json_error($message, $code = 500) {
    // Clean any output that might have been generated
    while (ob_get_level() > 0) {
        ob_end_clean();
    }
    
    // Send JSON header
    header('Content-Type: application/json; charset=utf-8');
    header('HTTP/1.1 ' . $code . ' Internal Server Error');
    
    // Output clean JSON
    echo json_encode(array(
        'success' => false,
        'error' => true,
        'message' => $message,
        'timestamp' => time(),
        'data' => null
    ));
    exit;
}

// Register shutdown handler for fatal errors
function shutdown_handler() {
    $error = error_get_last();
    if ($error !== null) {
        $errorTypes = array(
            E_ERROR => 'Fatal Error',
            E_PARSE => 'Parse Error',
            E_CORE_ERROR => 'Core Error',
            E_COMPILE_ERROR => 'Compile Error'
        );
        
        if (isset($errorTypes[$error['type']])) {
            emergency_json_error('Server error occurred. Please try again later.');
        }
    }
}
register_shutdown_function('shutdown_handler');

// Custom error handler
function custom_error_handler($errno, $errstr, $errfile, $errline) {
    // Log error but don't display
    error_log("Error [$errno] $errstr in $errfile on line $errline");
    return true; // Don't execute PHP's internal error handler
}
set_error_handler('custom_error_handler');

// =============================================================================
// PHASE 4: DATABASE CONFIGURATION
// =============================================================================
define('DB_HOST', 'mysql.50webs.com');
define('DB_USER', 'ejaguiar1_stocks');
define('DB_PASS', 'stocksrefresh2026');
define('DB_NAME', 'ejaguiar1_stocks');

// =============================================================================
// PHASE 5: JSON RESPONSE HELPER
// =============================================================================
function json_response($data, $success = true, $error_message = null) {
    // Clean all output buffers
    while (ob_get_level() > 0) {
        ob_end_clean();
    }
    
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-cache, no-store, must-revalidate');
    header('Pragma: no-cache');
    header('Expires: 0');
    
    $response = array(
        'success' => $success,
        'error' => !$success,
        'timestamp' => time(),
        'data' => $data
    );
    
    if ($error_message !== null) {
        $response['message'] = $error_message;
    }
    
    echo json_encode($response);
    exit;
}

// =============================================================================
// PHASE 6: DATABASE CONNECTION (PHP 5.2 Compatible)
// =============================================================================
function get_db_connection() {
    // Try mysqli first (if available)
    if (function_exists('mysqli_connect')) {
        $link = @mysqli_connect(DB_HOST, DB_USER, DB_PASS, DB_NAME);
        if ($link) {
            return array('type' => 'mysqli', 'link' => $link);
        }
    }
    
    // Fallback to mysql extension
    if (function_exists('mysql_connect')) {
        $link = @mysql_connect(DB_HOST, DB_USER, DB_PASS);
        if ($link) {
            $db_selected = @mysql_select_db(DB_NAME, $link);
            if ($db_selected) {
                return array('type' => 'mysql', 'link' => $link);
            }
            @mysql_close($link);
        }
    }
    
    return false;
}

function db_query($conn, $sql) {
    if ($conn['type'] == 'mysqli') {
        return @mysqli_query($conn['link'], $sql);
    } else {
        return @mysql_query($sql, $conn['link']);
    }
}

function db_fetch_assoc($result) {
    if (is_object($result)) {
        return mysqli_fetch_assoc($result);
    } else {
        return mysql_fetch_assoc($result);
    }
}

function db_num_rows($result) {
    if (is_object($result)) {
        return mysqli_num_rows($result);
    } else {
        return mysql_num_rows($result);
    }
}

function db_free_result($result) {
    if (is_object($result)) {
        return mysqli_free_result($result);
    } else {
        return mysql_free_result($result);
    }
}

function db_close($conn) {
    if ($conn['type'] == 'mysqli') {
        return @mysqli_close($conn['link']);
    } else {
        return @mysql_close($conn['link']);
    }
}

function db_error($conn) {
    if ($conn['type'] == 'mysqli') {
        return mysqli_error($conn['link']);
    } else {
        return mysql_error();
    }
}

// =============================================================================
// PHASE 7: API ENDPOINTS
// =============================================================================

/**
 * Get dashboard data - algorithms array
 */
function get_dashboard($conn) {
    $algorithms = array();
    
    // Query to get algorithms
    $sql = "SELECT id, name, description, accuracy, win_rate, total_trades, 
                   active, created_at, updated_at 
            FROM algorithms 
            WHERE active = 1 
            ORDER BY accuracy DESC, win_rate DESC";
    
    $result = db_query($conn, $sql);
    
    if ($result) {
        while ($row = db_fetch_assoc($result)) {
            $algorithms[] = array(
                'id' => $row['id'],
                'name' => $row['name'],
                'description' => $row['description'],
                'accuracy' => floatval($row['accuracy']),
                'win_rate' => floatval($row['win_rate']),
                'total_trades' => intval($row['total_trades']),
                'active' => intval($row['active']) == 1,
                'created_at' => $row['created_at'],
                'updated_at' => $row['updated_at']
            );
        }
        db_free_result($result);
    }
    
    return array(
        'algorithms' => $algorithms,
        'count' => count($algorithms),
        'generated_at' => time()
    );
}

/**
 * Get market status
 */
function get_status($conn) {
    $status = array(
        'market_open' => false,
        'last_update' => null,
        'system_status' => 'unknown'
    );
    
    // Check if market is open (simple check - 9:30 AM to 4:00 PM EST, Mon-Fri)
    $hour = intval(gmdate('G', time() - (5 * 3600))); // EST hour
    $day = intval(gmdate('w', time() - (5 * 3600))); // 0 = Sunday, 6 = Saturday
    $minute = intval(gmdate('i', time() - (5 * 3600)));
    
    $market_time = ($hour * 60) + $minute;
    $market_open_time = (9 * 60) + 30; // 9:30 AM
    $market_close_time = (16 * 60);     // 4:00 PM
    
    $is_weekday = ($day >= 1 && $day <= 5);
    $is_market_hours = ($market_time >= $market_open_time && $market_time <= $market_close_time);
    
    $status['market_open'] = $is_weekday && $is_market_hours;
    $status['market_hours'] = array(
        'current_est_hour' => $hour,
        'current_est_minute' => $minute,
        'is_weekday' => $is_weekday
    );
    
    // Get last update from database
    $sql = "SELECT MAX(updated_at) as last_update FROM algorithms WHERE active = 1";
    $result = db_query($conn, $sql);
    
    if ($result && $row = db_fetch_assoc($result)) {
        $status['last_update'] = $row['last_update'];
        db_free_result($result);
    }
    
    // System status
    $status['system_status'] = 'operational';
    $status['timestamp'] = time();
    
    return $status;
}

/**
 * Get debug information
 */
function get_debug($conn) {
    $debug = array(
        'php_version' => phpversion(),
        'server_time' => time(),
        'server_time_formatted' => gmdate('Y-m-d H:i:s'),
        'memory_usage' => memory_get_usage(true),
        'memory_peak' => memory_get_peak_usage(true),
        'extensions' => array(
            'json' => function_exists('json_encode'),
            'mysqli' => function_exists('mysqli_connect'),
            'mysql' => function_exists('mysql_connect'),
            'curl' => function_exists('curl_init')
        ),
        'database' => array(
            'connected' => ($conn !== false),
            'host' => DB_HOST,
            'database' => DB_NAME
        ),
        'request' => array(
            'action' => isset($_GET['action']) ? $_GET['action'] : 'none',
            'method' => $_SERVER['REQUEST_METHOD'],
            'ip' => isset($_SERVER['REMOTE_ADDR']) ? $_SERVER['REMOTE_ADDR'] : 'unknown'
        )
    );
    
    // Test database query
    if ($conn !== false) {
        $test_result = db_query($conn, "SELECT COUNT(*) as count FROM algorithms");
        if ($test_result) {
            $row = db_fetch_assoc($test_result);
            $debug['database']['algorithm_count'] = intval($row['count']);
            db_free_result($test_result);
        } else {
            $debug['database']['query_error'] = db_error($conn);
        }
    }
    
    return $debug;
}

// =============================================================================
// PHASE 8: MAIN EXECUTION
// =============================================================================
try {
    // Get action parameter
    $action = isset($_GET['action']) ? strtolower(trim($_GET['action'])) : 'dashboard';
    
    // Valid actions
    $valid_actions = array('dashboard', 'status', 'debug');
    
    if (!in_array($action, $valid_actions)) {
        json_response(null, false, 'Invalid action. Valid actions: dashboard, status, debug');
    }
    
    // Connect to database
    $conn = get_db_connection();
    
    if ($conn === false) {
        // Return error but still in JSON format
        json_response(array(
            'connection_failed' => true,
            'note' => 'Database connection failed but API is working'
        ), true, 'Warning: Database unavailable');
    }
    
    // Execute appropriate action
    $data = null;
    
    switch ($action) {
        case 'dashboard':
            $data = get_dashboard($conn);
            break;
            
        case 'status':
            $data = get_status($conn);
            break;
            
        case 'debug':
            $data = get_debug($conn);
            break;
    }
    
    // Close database connection
    db_close($conn);
    
    // Return success response
    json_response($data, true);
    
} catch (Exception $e) {
    // This shouldn't happen with our error handling, but just in case
    json_response(null, false, 'Exception: ' . $e->getMessage());
}

// If we get here, something went wrong
json_response(null, false, 'Unknown error occurred');
?>