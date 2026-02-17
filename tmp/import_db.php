<?php
/**
 * Import ejaguiar1_tvmoviestrailers SQL dump
 * DELETE THIS FILE AFTER USE - contains credentials
 */
set_time_limit(300);
ini_set('memory_limit', '256M');

header('Content-Type: text/plain; charset=utf-8');

$db_host = 'localhost';
$db_name = 'ejaguiar1_tvmoviestrailers';
$db_pass = '3ADDzY*stB6Qd#$!l1%IIKYuHVRCCupl';

// Try multiple possible usernames
$users_to_try = array('ejaguiar1_admin', 'admin', 'ejaguiar1', 'ejaguiar1_tvmoviestrailers');

$conn = null;
$connected_user = '';

foreach ($users_to_try as $user) {
    try {
        $dsn = "mysql:host=$db_host;dbname=$db_name;charset=utf8mb4";
        $conn = new PDO($dsn, $user, $db_pass, array(
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::MYSQL_ATTR_LOCAL_INFILE => true
        ));
        $connected_user = $user;
        echo "Connected with user: $user\n";
        break;
    } catch (PDOException $e) {
        echo "Failed with user '$user': " . $e->getMessage() . "\n";
        $conn = null;
    }
}

if ($conn === null) {
    echo "\nERROR: Could not connect with any username.\n";
    echo "Please check the correct MySQL username in cPanel.\n";
    exit(1);
}

// Check if SQL file exists
$sql_file = dirname(__FILE__) . '/ejaguiar1_tvmoviestrailers_forsupplement.sql';
if (!file_exists($sql_file)) {
    echo "ERROR: SQL file not found at: $sql_file\n";
    exit(1);
}

echo "SQL file found: " . filesize($sql_file) . " bytes\n";
echo "Starting import...\n\n";

// Read and execute the SQL file
$sql = file_get_contents($sql_file);

// Split by semicolons (respecting strings)
// Use PDO::exec for the whole thing first (fastest)
try {
    // Disable foreign key checks during import
    $conn->exec("SET FOREIGN_KEY_CHECKS=0");
    $conn->exec("SET SQL_MODE='NO_AUTO_VALUE_ON_ZERO'");
    $conn->exec("SET time_zone='+00:00'");
    $conn->exec("SET NAMES utf8mb4");
    
    // Split into statements
    $statements = array();
    $current = '';
    $in_string = false;
    $string_char = '';
    $escaped = false;
    
    for ($i = 0; $i < strlen($sql); $i++) {
        $c = $sql[$i];
        
        if ($escaped) {
            $current .= $c;
            $escaped = false;
            continue;
        }
        
        if ($c === '\\') {
            $current .= $c;
            $escaped = true;
            continue;
        }
        
        if ($in_string) {
            $current .= $c;
            if ($c === $string_char) {
                $in_string = false;
            }
            continue;
        }
        
        if ($c === '\'' || $c === '"') {
            $current .= $c;
            $in_string = true;
            $string_char = $c;
            continue;
        }
        
        // Skip comments
        if ($c === '-' && $i + 1 < strlen($sql) && $sql[$i + 1] === '-') {
            $end = strpos($sql, "\n", $i);
            if ($end === false) break;
            $i = $end;
            continue;
        }
        
        if ($c === '/' && $i + 1 < strlen($sql) && $sql[$i + 1] === '*') {
            // Check for MySQL conditional comments /*!... */
            if ($i + 2 < strlen($sql) && $sql[$i + 2] === '!') {
                $current .= $c;
                continue;
            }
            $end = strpos($sql, '*/', $i);
            if ($end === false) break;
            $i = $end + 1;
            continue;
        }
        
        if ($c === ';') {
            $stmt = trim($current);
            if ($stmt !== '' && strtoupper(substr($stmt, 0, 3)) !== 'SET' 
                || stripos($stmt, 'SET FOREIGN') !== false
                || stripos($stmt, 'SET NAMES') !== false) {
                // Skip SET SQL_MODE etc but keep useful ones
            }
            if ($stmt !== '') {
                $statements[] = $stmt;
            }
            $current = '';
            continue;
        }
        
        $current .= $c;
    }
    
    if (trim($current) !== '') {
        $statements[] = trim($current);
    }
    
    echo "Parsed " . count($statements) . " SQL statements\n";
    
    $success = 0;
    $errors = 0;
    
    foreach ($statements as $idx => $stmt) {
        $stmt = trim($stmt);
        if ($stmt === '' || $stmt === 'COMMIT' || $stmt === 'START TRANSACTION') continue;
        
        try {
            $conn->exec($stmt);
            $success++;
            
            // Progress every 50 statements
            if ($success % 50 === 0) {
                echo "  Progress: $success statements executed...\n";
            }
        } catch (PDOException $e) {
            $errors++;
            $preview = substr($stmt, 0, 80);
            echo "  Error on statement #$idx: " . $e->getMessage() . "\n";
            echo "    Statement: $preview...\n";
        }
    }
    
    // Re-enable foreign key checks
    $conn->exec("SET FOREIGN_KEY_CHECKS=1");
    
    echo "\n=== IMPORT COMPLETE ===\n";
    echo "Success: $success statements\n";
    echo "Errors:  $errors\n";
    
    // Verify by counting tables and rows
    echo "\n=== TABLE VERIFICATION ===\n";
    $tables = $conn->query("SHOW TABLES")->fetchAll(PDO::FETCH_COLUMN);
    echo "Tables: " . count($tables) . "\n";
    foreach ($tables as $table) {
        $count = $conn->query("SELECT COUNT(*) FROM `$table`")->fetchColumn();
        echo "  $table: $count rows\n";
    }
    
} catch (PDOException $e) {
    echo "FATAL ERROR: " . $e->getMessage() . "\n";
}
